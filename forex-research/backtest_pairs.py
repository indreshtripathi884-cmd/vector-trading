#!/usr/bin/env python3
"""
Multi-pair test: same SMC/ICT Model 1 rules on EURUSD, GBPUSD, USDJPY daily.

This addresses the #1 limitation of the XAUUSD-only report.

Data : ddm-j/NNFX-Backtrader -> Data/*.csv
       1,572 daily bars each, 2014-09-10 -> 2019-09-20 (5 years)
Split: development  <= 2017-09-30   (~3 years)
       holdout      >  2017-09-30   (~2 years)

Rules: identical thresholds to the XAUUSD test (smc-analyst config), NOT
re-tuned for these pairs.
  sweep >= 0.10 x ATR(14), close back inside
  stop  = sweep extreme +/- 0.25 x ATR
  min R:R 2.0, risk 1%, fractal lookback 3

Spread is per-instrument and DISCLOSED as an assumption (typical retail):
  EURUSD 1.0 pip = 0.00010 | GBPUSD 1.0 pip = 0.00010 | USDJPY 1.0 pip = 0.010
Gold used 0.30 price units; FX uses pip-based costs here.

Anti-look-ahead: closed-bar signals, next-bar-open entry, stop-wins tie rule.
"""
import numpy as np
import pandas as pd
from math import erfc, sqrt

SWEEP_ATR = 0.10
SL_ATR_BUF = 0.25
MIN_RR = 2.0
LOOKBACK = 3
RISK_PCT = 1.0
DEV_END = pd.Timestamp("2017-09-30")

PAIRS = {
    # file, spread (price units), pip size (for reporting)
    "EURUSD": ("data/nnfx/Data/EURUSD.csv", 0.00010, 0.0001),
    "GBPUSD": ("data/nnfx/Data/GBPUSD.csv", 0.00010, 0.0001),
    "USDJPY": ("data/nnfx/Data/USDJPY.csv", 0.010, 0.01),
}


def load(path):
    df = pd.read_csv(path)
    df.columns = [c.strip() for c in df.columns]
    # "Gmt time" -> DD.MM.YYYY HH:MM:SS.fff
    df["datetime"] = pd.to_datetime(df["Gmt time"], dayfirst=True, errors="coerce")
    df = df.dropna(subset=["datetime"])
    df = df.rename(columns={"Open": "open", "High": "high",
                            "Low": "low", "Close": "close", "Volume": "volume"})
    df = df[["datetime", "open", "high", "low", "close", "volume"]]
    df = df.drop_duplicates("datetime").sort_values("datetime").reset_index(drop=True)
    return df


def atr(df, n=14):
    tr = pd.concat([
        df["high"] - df["low"],
        (df["high"] - df["close"].shift()).abs(),
        (df["low"] - df["close"].shift()).abs(),
    ], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / n, min_periods=n, adjust=False).mean()


def trend_series(df, lb=LOOKBACK):
    h, l, c = df["high"].values, df["low"].values, df["close"].values
    n = len(df)
    sh = np.full(n, np.nan)
    sl = np.full(n, np.nan)
    for i in range(lb, n - lb):
        wh, wl = h[i - lb:i + lb + 1], l[i - lb:i + lb + 1]
        if h[i] == wh.max() and (wh == h[i]).sum() == 1:
            sh[i] = h[i]
        if l[i] == wl.min() and (wl == l[i]).sum() == 1:
            sl[i] = l[i]
    trend = np.zeros(n, dtype=int)
    lb_h = lb_l = np.nan
    t = 0
    for i in range(n):
        ci = i - lb
        if ci >= 0 and not np.isnan(sh[ci]):
            lb_h = sh[ci]
        if ci >= 0 and not np.isnan(sl[ci]):
            lb_l = sl[ci]
        if not np.isnan(lb_h) and c[i] > lb_h:
            t, lb_h = 1, np.nan
        elif not np.isnan(lb_l) and c[i] < lb_l:
            t, lb_l = -1, np.nan
        trend[i] = t
    return trend


def run(df, spread, bias_on=True):
    df = df.copy()
    df["atr"] = atr(df)
    df["trend"] = trend_series(df)
    df["pdh"] = df["high"].shift(1)
    df["pdl"] = df["low"].shift(1)
    df = df.dropna(subset=["atr"]).reset_index(drop=True)

    equity, trades = 10000.0, []
    pending = None
    rej_bias = rej_rr = 0

    for i in range(1, len(df)):
        bar = df.iloc[i]

        if pending is not None:
            t = pending
            if t["side"] == "short":
                hit_sl, hit_tp = bar["high"] >= t["sl"], bar["low"] <= t["tp"]
            else:
                hit_sl, hit_tp = bar["low"] <= t["sl"], bar["high"] >= t["tp"]
            if hit_sl or hit_tp:
                if hit_sl:                      # stop wins ties
                    r, pnl, outcome = -1.0, -t["risk_usd"], "stop"
                else:
                    r = t["rr"]
                    pnl = t["risk_usd"] * t["rr"] - spread * t["qty"]
                    outcome = "target"
                equity += pnl
                trades.append(dict(date=t["date"], side=t["side"], r=r, pnl=pnl,
                                   outcome=outcome, period=t["period"],
                                   entry=t["entry"], sl=t["sl"], tp=t["tp"],
                                   rr=t["rr"], atr=t["atr"]))
                pending = None

        if pending is None and not np.isnan(bar["pdh"]) and not np.isnan(bar["atr"]):
            a = bar["atr"]
            dn = (bar["high"] > bar["pdh"] + SWEEP_ATR * a) and (bar["close"] < bar["pdh"])
            up = (bar["low"] < bar["pdl"] - SWEEP_ATR * a) and (bar["close"] > bar["pdl"])
            side = "short" if dn else ("long" if up else None)

            if side and bias_on:
                want = -1 if side == "short" else 1
                if bar["trend"] != want:
                    rej_bias += 1
                    side = None

            if side and i + 1 < len(df):
                nxt = df.iloc[i + 1]
                if side == "short":
                    sl = bar["high"] + SL_ATR_BUF * a
                    entry = nxt["open"]
                    dist = sl - entry
                    tp = entry - MIN_RR * dist
                    rr = (entry - tp) / dist if dist > 0 else 0
                else:
                    sl = bar["low"] - SL_ATR_BUF * a
                    entry = nxt["open"]
                    dist = entry - sl
                    tp = entry + MIN_RR * dist
                    rr = (tp - entry) / dist if dist > 0 else 0

                if dist <= 0 or rr < MIN_RR:
                    rej_rr += 1
                else:
                    risk_usd = equity * RISK_PCT / 100.0
                    pending = dict(date=bar["datetime"], side=side, entry=entry,
                                   sl=sl, tp=tp, rr=rr, risk_usd=risk_usd,
                                   qty=risk_usd / dist, atr=a,
                                   period="dev" if bar["datetime"] <= DEV_END else "holdout")

    if pending is not None:
        last, t = df.iloc[-1], pending
        move = (t["entry"] - last["close"]) if t["side"] == "short" else (last["close"] - t["entry"])
        pnl = (move - spread) * t["qty"]
        equity += pnl
        dist = (t["sl"] - t["entry"]) if t["side"] == "short" else (t["entry"] - t["sl"])
        trades.append(dict(date=t["date"], side=t["side"], r=move / dist, pnl=pnl,
                           outcome="open_at_end", period=t["period"], entry=t["entry"],
                           sl=t["sl"], tp=t["tp"], rr=t["rr"], atr=t["atr"]))

    return pd.DataFrame(trades), dict(rej_bias=rej_bias, rej_rr=rej_rr, bars=len(df))


def report(tr, info, pair, spread):
    print(f"\n### {pair}  (daily, bias ON, TP=2R, spread {spread})  bars={info['bars']}")
    if tr.empty:
        print("   NO TRADES")
        return {}
    out = dict(pair=pair, n=len(tr))
    for per in ["dev", "holdout"]:
        t = tr[tr["period"] == per]
        if t.empty:
            continue
        r = t["r"].values
        wins = t[t["pnl"] > 0]
        losses = t[t["pnl"] <= 0]
        pf = wins["pnl"].sum() / abs(losses["pnl"].sum()) if len(losses) else float("inf")
        se = r.std(ddof=1) / np.sqrt(len(r)) if len(r) > 1 else np.nan
        ts = r.mean() / se if se else np.nan
        p = erfc(abs(ts) / sqrt(2)) if ts == ts else float("nan")
        # cumulative return on this sub-period (equity compounds per trade)
        eq = (1 + (t["pnl"] / 10000.0)).cumprod()
        ret = 100 * (eq.iloc[-1] / (1 + t["pnl"].iloc[0] / 10000.0) - 1) if len(t) else 0
        peak = (1 + (t["pnl"] / 10000.0)).cumprod().cummax()
        dd = 100 * (((1 + (t["pnl"] / 10000.0)).cumprod() - peak) / peak).min()
        print(f"   {per:8s} n={len(t):4d} WR={100*len(wins)/len(t):5.1f}% "
              f"E[R]={r.mean():+.4f} PF={pf:5.2f} Ret~{ret:+7.2f}% DD={dd:6.2f}% "
              f"t={ts:+5.2f} p={p:.3f}")
        out[f"{per}_n"] = len(t)
        out[f"{per}_pf"] = pf
        out[f"{per}_exp"] = r.mean()
        out[f"{per}_p"] = p
    stop = (tr["entry"] - tr["sl"]).abs()
    print(f"   spread as % of avg stop: {100*spread/stop.mean():.2f}%  "
          f"| avg stop={stop.mean():.5f}  avg ATR={tr['atr'].mean():.5f}  "
          f"| rejected bias={info['rej_bias']} minRR={info['rej_rr']}")
    return out


if __name__ == "__main__":
    print("MULTI-PAIR test — EURUSD / GBPUSD / USDJPY daily 2014-09 -> 2019-09")
    print("Rules identical to XAUUSD test (not re-tuned). Split at 2017-09-30.")
    rows = []
    for pair, (path, spread, pip) in PAIRS.items():
        df = load(path)
        tr, info = run(df, spread, bias_on=True)
        rows.append(report(tr, info, pair, spread))
        tr.to_csv(f"forex-research/trades_{pair}_daily.csv", index=False)

    print("\n=== MULTI-PAIR SUMMARY (bias ON, TP=2R) ===")
    print(f"{'pair':8s} {'n_dev':>6s} {'PF_dev':>7s} {'E[R]_dev':>9s} {'p_dev':>7s} | "
          f"{'n_ho':>5s} {'PF_ho':>6s} {'E[R]_ho':>8s} {'p_ho':>6s}")
    for r in rows:
        if not r or r.get("n", 0) == 0:
            print(f"{r.get('pair','?'):8s} NO TRADES")
            continue
        print(f"{r['pair']:8s} {r.get('dev_n',0):6d} {r.get('dev_pf',0):7.2f} "
              f"{r.get('dev_exp',0):+9.4f} {r.get('dev_p',float('nan')):7.3f} | "
              f"{r.get('holdout_n',0):5d} {r.get('holdout_pf',0):6.2f} "
              f"{r.get('holdout_exp',0):+8.4f} {r.get('holdout_p',float('nan')):6.3f}")
