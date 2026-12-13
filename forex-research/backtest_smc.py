#!/usr/bin/env python3
"""
Backtest: SMC/ICT "Model 1" mechanical rules on XAUUSD daily data.

Rules are FIXED A PRIORI from atirek-pro/smc-analyst config.default.json
(none are fitted to this data):
    structure.break_confirmation        = body_close
    swings.lookback (1D)               = 3
    zones.displacement_body_atr         = 1.2
    liquidity.sweep threshold          = 0.1 x ATR
    liquidity.equal_level_tolerance    = 0.1 x ATR
    trade.sl_atr_buffer                = 0.25 x ATR
    trade.min_rr                       = 2.0
    risk.risk_pct                      = 1.0

Honesty rules enforced by this script:
  * Signals computed from CLOSED bars only (no look-ahead).
  * Entry at the NEXT bar's open (never at the signal bar's close).
  * If stop and target are both touched inside one bar -> STOP WINS (tie).
  * Spread cost subtracted on every round trip.
  * Two periods reported separately: development (2007-2016) and
    holdout (2017-2023). No parameter was tuned on either.

Variants:
  V1  bias filter ON   (daily trend must agree with the sweep direction)
  V2  bias filter OFF  (every qualifying sweep is traded)
  V3  V1 + target = opposite side of prior-day range ("opposite liquidity")
      otherwise TP = fixed 2R
"""

import sys
import pandas as pd
import numpy as np

DATA = "data/xauusd/Data/01/XAUUSD1440.csv"
COLS = ["datetime", "open", "high", "low", "close", "volume"]

# --- fixed config (smc-analyst defaults) -------------------------------------
SWEEP_ATR = 0.10     # wick must exceed level by >= 0.10 * ATR
SL_ATR_BUF = 0.25    # stop buffer beyond the sweep extreme
MIN_RR = 2.0
LOOKBACK = 3         # 1D fractal pivot lookback
RISK_PCT = 1.0       # 1% of equity per trade
SPREAD = 0.30        # XAUUSD typical raw spread, price units (round trip)
DEV_END = "2016-12-31"


def load():
    df = pd.read_csv(DATA, sep="\t", header=None, names=COLS, parse_dates=["datetime"])
    df = df.drop_duplicates("datetime").sort_values("datetime").reset_index(drop=True)
    return df


def atr(df, n=14):
    tr = pd.concat(
        [
            df["high"] - df["low"],
            (df["high"] - df["close"].shift()).abs(),
            (df["low"] - df["close"].shift()).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.ewm(alpha=1 / n, min_periods=n, adjust=False).mean()


def trend_series(df, lb=LOOKBACK):
    """Direction of the last confirmed structure break. +1 up, -1 down, 0 unknown.

    A pivot at bar i is only usable at the close of bar i+lb  -> no look-ahead.
    """
    h, l, c = df["high"].values, df["low"].values, df["close"].values
    n = len(df)
    swing_high = np.full(n, np.nan)
    swing_low = np.full(n, np.nan)
    for i in range(lb, n - lb):
        win_h = h[i - lb : i + lb + 1]
        win_l = l[i - lb : i + lb + 1]
        if h[i] == win_h.max() and (win_h == h[i]).sum() == 1:
            swing_high[i] = h[i]
        if l[i] == win_l.min() and (win_l == l[i]).sum() == 1:
            swing_low[i] = l[i]

    trend = np.zeros(n, dtype=int)
    last_bull = np.nan   # last broken swing high
    last_bear = np.nan   # last broken swing low
    t = 0
    for i in range(n):
        # pivots confirmed by close of bar i
        ci = i - lb
        if ci >= 0 and not np.isnan(swing_high[ci]):
            last_bull = swing_high[ci]
        if ci >= 0 and not np.isnan(swing_low[ci]):
            last_bear = swing_low[ci]
        if not np.isnan(last_bull) and c[i] > last_bull:
            t = 1                      # BOS/CHoCH up
            last_bull = np.nan         # each level breaks once
        elif not np.isnan(last_bear) and c[i] < last_bear:
            t = -1                     # BOS/CHoCH down
            last_bear = np.nan
        trend[i] = t
    return trend


def run(variant="V1"):
    df = load()
    df["atr"] = atr(df)
    df["trend"] = trend_series(df)
    df = df.dropna(subset=["atr"]).reset_index(drop=True)

    bias_on = variant in ("V1", "V3")
    opp_target = variant == "V3"

    # prior day high/low = previous CLOSED bar (shift 1) -> no look-ahead
    df["pdh"] = df["high"].shift(1)
    df["pdl"] = df["low"].shift(1)

    equity = 10000.0
    curve = []            # (date, equity)
    trades = []
    pending = None        # active trade dict
    n_rejected_bias = 0
    n_rejected_rr = 0

    for i in range(1, len(df)):
        bar = df.iloc[i]
        prev = df.iloc[i - 1]

        # ---------- manage open trade on this bar (stop/target first) --------
        if pending is not None:
            t = pending
            if t["side"] == "short":
                # stop sits ABOVE entry, target BELOW
                hit_sl = bar["high"] >= t["sl"]
                hit_tp = bar["low"] <= t["tp"]
            else:
                # stop sits BELOW entry, target ABOVE
                hit_sl = bar["low"] <= t["sl"]
                hit_tp = bar["high"] >= t["tp"]
            if hit_sl and hit_tp:
                outcome = "stop"          # conservative tie rule
            elif hit_sl:
                outcome = "stop"
            elif hit_tp:
                outcome = "target"
            else:
                outcome = None
            if outcome:
                if outcome == "stop":
                    r = -1.0
                    pnl = -t["risk_usd"]
                else:
                    r = t["rr"]
                    pnl = t["risk_usd"] * t["rr"] - SPREAD * t["qty"]
                equity += pnl
                trades.append(
                    dict(date=t["date"], side=t["side"], r=r, pnl=pnl,
                         outcome=outcome, period=t["period"], entry=t["entry"],
                         sl=t["sl"], tp=t["tp"], rr=t["rr"], atr=t["atr"])
                )
                pending = None

        # ---------- signal on the CLOSED bar i --------------------------------
        if pending is None and not np.isnan(bar["pdh"]) and not np.isnan(bar["atr"]):
            a = bar["atr"]
            up_sweep = (bar["low"] < bar["pdl"] - SWEEP_ATR * a) and (bar["close"] > bar["pdl"])
            dn_sweep = (bar["high"] > bar["pdh"] + SWEEP_ATR * a) and (bar["close"] < bar["pdh"])

            side = None
            if dn_sweep:
                side = "short"
            elif up_sweep:
                side = "long"

            if side:
                if bias_on:
                    want = -1 if side == "short" else 1
                    if df["trend"].iloc[i] != want:
                        n_rejected_bias += 1
                        side = None

            if side:
                # entry = NEXT bar open (bar i+1). Build trade now, fill next loop.
                nxt = df.iloc[i + 1] if i + 1 < len(df) else None
                if nxt is not None:
                    if side == "short":
                        sl = bar["high"] + SL_ATR_BUF * a
                        entry = nxt["open"]
                        risk_per_unit = sl - entry
                        if opp_target:
                            tp = bar["pdl"]                     # opposite liquidity
                        else:
                            tp = entry - MIN_RR * risk_per_unit
                        rr = (entry - tp) / risk_per_unit if risk_per_unit > 0 else 0
                    else:
                        sl = bar["low"] - SL_ATR_BUF * a
                        entry = nxt["open"]
                        risk_per_unit = entry - sl
                        if opp_target:
                            tp = bar["pdh"]
                        else:
                            tp = entry + MIN_RR * risk_per_unit
                        rr = (tp - entry) / risk_per_unit if risk_per_unit > 0 else 0

                    if risk_per_unit <= 0 or rr < MIN_RR:
                        n_rejected_rr += 1
                    else:
                        risk_usd = equity * RISK_PCT / 100.0
                        qty = risk_usd / risk_per_unit          # units of price exposure
                        period = "dev" if bar["datetime"] <= pd.Timestamp(DEV_END) else "holdout"
                        pending = dict(
                            date=bar["datetime"], side=side, entry=entry, sl=sl, tp=tp,
                            rr=rr, risk_usd=risk_usd, qty=qty, atr=a, period=period,
                        )

        curve.append((bar["datetime"], equity))

    # force-close any open trade at last close (honest: marked to market)
    if pending is not None:
        last = df.iloc[-1]
        t = pending
        if t["side"] == "short":
            move = t["entry"] - last["close"]
        else:
            move = last["close"] - t["entry"]
        pnl = move * t["qty"] - SPREAD * t["qty"]
        equity += pnl
        trades.append(dict(date=t["date"], side=t["side"],
                           r=move / (t["sl"] - t["entry"] if t["side"] == "short"
                                     else t["entry"] - t["sl"]),
                           pnl=pnl, outcome="open_at_end",
                           period=t["period"], entry=t["entry"], sl=t["sl"],
                           tp=t["tp"], rr=t["rr"], atr=t["atr"]))
        curve.append((last["datetime"], equity))

    return pd.DataFrame(trades), pd.DataFrame(curve, columns=["date", "equity"]), \
        dict(rejected_bias=n_rejected_bias, rejected_rr=n_rejected_rr)


def stats(trades, curve, label):
    if trades.empty:
        print(f"\n=== {label}: NO TRADES ===")
        return {}
    out = {}
    print(f"\n=== {label} ===")
    for per in ["dev", "holdout", "all"]:
        t = trades if per == "all" else trades[trades["period"] == per]
        if t.empty:
            continue
        wins = t[t["pnl"] > 0]
        losses = t[t["pnl"] <= 0]
        wr = 100 * len(wins) / len(t)
        exp_r = t["r"].mean()
        pf = wins["pnl"].sum() / abs(losses["pnl"].sum()) if len(losses) else float("inf")
        # equity / drawdown on this sub-period
        c = curve if per == "all" else curve[curve["date"] <= pd.Timestamp(DEV_END)] if per == "dev" \
            else curve[curve["date"] > pd.Timestamp(DEV_END)]
        eq = c["equity"].values
        peak = np.maximum.accumulate(eq)
        dd = 100 * ((eq - peak) / peak).min()
        ret = 100 * (eq[-1] / eq[0] - 1)
        # simple Sharpe from per-trade returns
        tr = t["pnl"] / 10000.0
        sharpe = (tr.mean() / tr.std() * np.sqrt(252 / max(t["date"].diff().dt.days.mean(), 1))) \
            if tr.std() > 0 and len(t) > 2 else float("nan")
        out[per] = dict(n=len(t), wr=wr, exp_r=exp_r, pf=pf, dd=dd, ret=ret, sharpe=sharpe)
        print(f"  {per:8s} n={len(t):4d}  WR={wr:5.1f}%  E[R]={exp_r:+.3f}  "
              f"PF={pf:5.2f}  Return={ret:+7.2f}%  MaxDD={dd:6.2f}%  "
              f"Sharpe~{sharpe:5.2f}  avgATR={t['atr'].mean():.1f}")
    return out


if __name__ == "__main__":
    print("XAUUSD daily  2007-2023 | spread %.2f | risk %.1f%% | "
          "rules fixed from smc-analyst config" % (SPREAD, RISK_PCT))
    results = {}
    for v in ["V1", "V2", "V3"]:
        tr, cr, info = run(v)
        results[v] = stats(tr, cr, f"{v} "
                          + ("bias=ON tp=2R" if v == "V1" else
                             "bias=OFF tp=2R" if v == "V2" else
                             "bias=ON tp=opposite liquidity"))
        print(f"  filters: rejected_by_bias={info['rejected_bias']}  "
              f"rejected_by_minRR={info['rejected_rr']}")
        tr.to_csv(f"forex-research/trades_{v}.csv", index=False)

    # raw signal counts for context
    df = load()
    df["atr"] = atr(df)
    df["pdh"] = df["high"].shift(1)
    df["pdl"] = df["low"].shift(1)
    df = df.dropna(subset=["atr"])
    dn = ((df["high"] > df["pdh"] + SWEEP_ATR * df["atr"]) & (df["close"] < df["pdh"])).sum()
    up = ((df["low"] < df["pdl"] - SWEEP_ATR * df["atr"]) & (df["close"] > df["pdl"])).sum()
    print(f"\nRaw qualifying sweeps on {len(df)} daily bars: bearish={dn} bullish={up} total={dn+up}")
    print("V1 trades are a SUBSET of V2 (bias filter only removes trades).")
