#!/usr/bin/env python3
"""
Multi-timeframe robustness test of the SAME mechanical SMC/ICT Model 1 rules.

Why: the literature and the YouTube notes both teach ICT/SMC on intraday
charts (H1/H4 Silver Bullet, London open, session liquidity). If the edge
only exists on daily and vanishes intraday (or vice versa), that is itself
the finding.

What changes per timeframe, and what does NOT:
  FIXED (same as backtest_smc.py, from smc-analyst config):
      sweep >= 0.10 x ATR, close back inside
      stop  = sweep extreme +/- 0.25 x ATR
      min R:R = 2.0, risk = 1% equity, spread = 0.30 round trip
      fractal swing lookback = 3
  PER-TIMEFRAME:
      ATR(14) is computed on that timeframe's own candles
      prior level = previous CLOSED candle (D1)  OR  previous DAY's H/L
                    (intraday, aggregated from the same file's data)
      structure bias = same-timeframe fractal BOS/CHoCH (no cross-TF peeking)
      entry = NEXT candle's open

Anti-look-ahead: every input to a signal is from candles that have closed.
Tie rule: stop and target in the same candle -> STOP WINS.
"""
import sys
import numpy as np
import pandas as pd

SPREAD = 0.30
SWEEP_ATR = 0.10
SL_ATR_BUF = 0.25
MIN_RR = 2.0
LOOKBACK = 3
RISK_PCT = 1.0
DEV_END = pd.Timestamp("2016-12-31")

FILES = {
    "D1": "data/xauusd/Data/01/XAUUSD1440.csv",
    "H4": "data/xauusd/Data/01/XAUUSD240.csv",
    "H1": "data/xauusd/Data/01/XAUUSD60.csv",
}
COLS = ["datetime", "open", "high", "low", "close", "volume"]


def load(path):
    df = pd.read_csv(path, sep="\t", header=None, names=COLS, parse_dates=["datetime"])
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


def prior_levels(df, tf):
    """Previous completed candle's H/L (D1) or previous DAY's H/L (intraday).

    Returned aligned to df rows. Only uses data strictly before each row's day.
    """
    if tf == "D1":
        return df["high"].shift(1), df["low"].shift(1)

    day = df["datetime"].dt.normalize()
    dhi = df.groupby(day)["high"].max()
    dlo = df.groupby(day)["low"].min()
    # for each row, previous day = last day strictly before this row's day
    days = pd.DatetimeIndex(sorted(dhi.index))
    prev_day = pd.Series(days, index=days).shift(1)     # previous completed day
    pdh = day.map(prev_day).map(dhi)
    pdl = day.map(prev_day).map(dlo)
    # first day of the file has no previous day -> NaN (also blocks look-ahead)
    pdh[day == days[0]] = np.nan
    return pdh.values, pdl.values


def run(tf, path, bias_on=True):
    df = load(path)
    df["atr"] = atr(df)
    df["trend"] = trend_series(df)
    pdh, pdl = prior_levels(df, tf)
    df["pdh"], df["pdl"] = pdh, pdl
    df = df.dropna(subset=["atr"]).reset_index(drop=True)

    equity, curve, trades = 10000.0, [], []
    pending = None
    rej_bias = rej_rr = 0

    for i in range(1, len(df)):
        bar, prev = df.iloc[i], df.iloc[i - 1]

        if pending is not None:
            t = pending
            if t["side"] == "short":
                hit_sl, hit_tp = bar["high"] >= t["sl"], bar["low"] <= t["tp"]
            else:
                hit_sl, hit_tp = bar["low"] <= t["sl"], bar["high"] >= t["tp"]
            if hit_sl or hit_tp:
                # conservative: stop wins if both in same candle
                if hit_sl:
                    r, pnl = -1.0, -t["risk_usd"]
                    outcome = "stop"
                else:
                    r, pnl = t["rr"], t["risk_usd"] * t["rr"] - SPREAD * t["qty"]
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

        curve.append((bar["datetime"], equity))

    if pending is not None:
        last, t = df.iloc[-1], pending
        move = (t["entry"] - last["close"]) if t["side"] == "short" else (last["close"] - t["entry"])
        pnl = (move - SPREAD) * t["qty"]
        equity += pnl
        dist = (t["sl"] - t["entry"]) if t["side"] == "short" else (t["entry"] - t["sl"])
        trades.append(dict(date=t["date"], side=t["side"], r=move / dist, pnl=pnl,
                           outcome="open_at_end", period=t["period"], entry=t["entry"],
                           sl=t["sl"], tp=t["tp"], rr=t["rr"], atr=t["atr"]))
        curve.append((last["datetime"], equity))

    return pd.DataFrame(trades), pd.DataFrame(curve, columns=["date", "equity"]), \
        dict(rej_bias=rej_bias, rej_rr=rej_rr, bars=len(df))


def stats(tr, cr, tf):
    from math import erfc, sqrt
    if tr.empty:
        return dict(tf=tf, n=0)
    out = dict(tf=tf, n=len(tr))
    print(f"\n### {tf}  (bias ON, TP=2R, spread {SPREAD})")
    for per in ["dev", "holdout"]:
        t = tr[tr["period"] == per]
        if t.empty:
            continue
        c = cr[cr["date"] <= DEV_END] if per == "dev" else cr[cr["date"] > DEV_END]
        eq = c["equity"].values
        peak = np.maximum.accumulate(eq)
        dd = 100 * ((eq - peak) / peak).min()
        ret = 100 * (eq[-1] / eq[0] - 1)
        wins = t[t["pnl"] > 0]
        losses = t[t["pnl"] <= 0]
        pf = wins["pnl"].sum() / abs(losses["pnl"].sum()) if len(losses) else float("inf")
        r = t["r"].values
        se = r.std(ddof=1) / np.sqrt(len(r)) if len(r) > 1 else np.nan
        ts = r.mean() / se if se else np.nan
        p = erfc(abs(ts) / sqrt(2)) if ts == ts else float("nan")
        print(f"  {per:8s} n={len(t):5d} WR={100*len(wins)/len(t):5.1f}% "
              f"E[R]={r.mean():+.4f} PF={pf:5.2f} Ret={ret:+8.2f}% DD={dd:7.2f}% "
              f"t={ts:+5.2f} p={p:.3f}")
        out[f"{per}_n"] = len(t)
        out[f"{per}_pf"] = pf
        out[f"{per}_exp"] = r.mean()
        out[f"{per}_p"] = p
    # spread as fraction of stop distance (intraday killer)
    stop = (tr["entry"] - tr["sl"]).abs()
    print(f"  spread={SPREAD} as % of avg stop: {100*SPREAD/stop.mean():.1f}%  "
          f"| avg stop={stop.mean():.3f}  avg ATR={tr['atr'].mean():.3f}")
    return out


if __name__ == "__main__":
    print("XAUUSD multi-timeframe robustness test — same rules, different TF")
    rows = []
    for tf, path in FILES.items():
        tr, cr, info = run(tf, path)
        rows.append(stats(tr, cr, tf))
        tr.to_csv(f"forex-research/trades_{tf}_biasON.csv", index=False)
        print(f"  bars={info['bars']}  rejected_by_bias={info['rej_bias']}  "
              f"rejected_by_minRR={info['rej_rr']}")

    print("\n=== SUMMARY TABLE ===")
    print(f"{'TF':4s} {'n_dev':>6s} {'PF_dev':>7s} {'E[R]_dev':>9s} {'p_dev':>7s} | "
          f"{'n_ho':>5s} {'PF_ho':>6s} {'E[R]_ho':>8s} {'p_ho':>6s}")
    for r in rows:
        if r.get("n", 0) == 0:
            print(f"{r['tf']:4s}  NO TRADES")
            continue
        print(f"{r['tf']:4s} {r.get('dev_n',0):6d} {r.get('dev_pf',0):7.2f} "
              f"{r.get('dev_exp',0):+9.4f} {r.get('dev_p',float('nan')):7.3f} | "
              f"{r.get('holdout_n',0):5d} {r.get('holdout_pf',0):6.2f} "
              f"{r.get('holdout_exp',0):+8.4f} {r.get('holdout_p',float('nan')):6.3f}")
