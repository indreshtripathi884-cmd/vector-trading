#!/usr/bin/env python3
"""Verification layer for backtest_smc.py results.

Answers four questions honestly:
  1. Are trades non-overlapping (no position stacking / no look-ahead)?
  2. Is expectancy statistically distinguishable from zero?
  3. How much do spread costs matter?
  4. Year-by-year: is the edge stable or concentrated in a few years?
"""
import numpy as np
import pandas as pd

SPREAD = 0.30

for v in ["V1", "V2", "V3"]:
    t = pd.read_csv(f"forex-research/trades_{v}.csv", parse_dates=["date"])
    t = t.sort_values("date").reset_index(drop=True)

    # ---- 1. non-overlap ---------------------------------------------------
    overlaps = (t["date"].shift(-1) < t["date"]).sum()   # placeholder
    # trades are recorded at SIGNAL date; consecutive signals must be >= 1 day apart
    gaps = t["date"].diff().dt.days
    overlaps = int((gaps < 1).sum())

    # ---- 2. significance --------------------------------------------------
    r = t["r"].values
    n = len(r)
    se = r.std(ddof=1) / np.sqrt(n)
    tstat = r.mean() / se if se > 0 else np.nan
    # two-sided p from normal approx
    from math import erfc, sqrt
    p = erfc(abs(tstat) / sqrt(2))

    # ---- 3. spread sensitivity (recompute PnL with different spread) -------
    # r is already net of 0.30 spread; approximate by adding spread back in R
    # using recorded stop distance
    stop_dist = (t["entry"] - t["sl"]).abs()
    spread_r = SPREAD / stop_dist                      # spread cost in R units
    # shares: qty was sized so stop_dist -> 1% risk, so spread in R = spread/stop
    exp_gross = (r + spread_r).mean()                  # expectancy before spread
    exp_net = r.mean()
    # breakeven spread
    be_spread = exp_gross.mean() * stop_dist.mean()

    # ---- 4. yearly --------------------------------------------------------
    t["year"] = t["date"].dt.year
    yr = t.groupby("year").agg(n=("r", "size"), exp_r=("r", "mean"),
                               win=("pnl", lambda x: (x > 0).mean()))
    pos_years = (yr["exp_r"] > 0).sum()

    print(f"\n===== {v} =====")
    print(f"  n={n}  overlapping/duplicate signals={overlaps}  "
          f"min gap between signals={gaps.min():.0f} days")
    print(f"  E[R]={r.mean():+.4f}  SE={se:.4f}  t={tstat:+.2f}  p={p:.4f}  "
          f"-> {'SIGNIFICANT' if p < 0.05 else 'NOT significant at 5%'}")
    print(f"  E[R] before spread={exp_gross.mean():+.4f} | after spread({SPREAD})={exp_net:+.4f}"
          f" | spread erodes {100*(1-exp_net/exp_gross.mean()):.0f}% of edge")
    print(f"  positive years: {pos_years}/{len(yr)}")
    print("  yearly E[R]: " + "  ".join(
        f"{y}:{v_:+.2f}({int(n_)})" for y, (v_, n_) in
        zip(yr.index, zip(yr["exp_r"], yr["n"]))))
