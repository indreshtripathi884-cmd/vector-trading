"""
APLUS_BACKTEST.py
=================
Skill Pack (Skill 01-05) ko XAUUSD data par chalane wala runnable backtester.

Skill mapping:
  Skill 01  HTF Candle Model ..... 4h candle-2 closure -> candle 3 entry
  Skill 02  POI Hierarchy ........ FVG > swing > CISD level (score)
  Skill 03  Sweep Classifier ..... sweep vs breakout (close back inside)
  Skill 04  Wick Test ............ HTF wick already formed before LTF entry
  Skill 05  ADR Fuel Filter ...... din ka range bacha hai? (bucket analysis)

Engine credit: design walk-forward hai (no lookahead, next-bar entry, intrabar
SL/TP), gizzyfx-skills/skills/_shared/backtest.py se inspired. Poora code
self-contained hai - koi external dependency nahi (sirf pandas/numpy).

Run:
    python APLUS_BACKTEST.py --data <csv> --tf-min 15 --htf-mult 16
    python APLUS_BACKTEST.py --data <csv> --report

CSV format (tab separated, MT4 export):
    datetime  open  high  low  close  volume
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd


# ----------------------------------------------------------------------------
# 1. DATA LOADING
# ----------------------------------------------------------------------------
def load_csv(path: str) -> pd.DataFrame:
    """MT4 tab-export ya normal CSV dono chalti hai. Columns lowercase kiye jate hain."""
    p = Path(path)
    # pehle header ke saath try karo
    raw = pd.read_csv(p, sep=None, engine="python")
    cols = [str(c).strip().lower() for c in raw.columns]
    looks_headerless = (
        len(cols) < 5
        or not any(c in ("dt", "time", "date", "datetime", "timestamp") for c in cols)
    )
    if looks_headerless:
        # MT4 style: koi header nahi, tab separated
        raw = pd.read_csv(p, sep=None, engine="python", header=None,
                          names=["dt", "o", "h", "l", "c", "v"][: len(cols)] if len(cols) <= 6
                          else None)
    raw.columns = [str(c).strip().lower() for c in raw.columns]
    ren = {}
    for c in raw.columns:
        if c in ("dt", "time", "date", "datetime", "timestamp"):
            ren[c] = "dt"
        elif c in ("o", "open"):
            ren[c] = "o"
        elif c in ("h", "high"):
            ren[c] = "h"
        elif c in ("l", "low"):
            ren[c] = "l"
        elif c in ("c", "close", "price"):
            ren[c] = "c"
        elif c in ("v", "volume", "vol", "tickvol"):
            ren[c] = "v"
    df = raw.rename(columns=ren)
    need = ["dt", "o", "h", "l", "c"]
    for c in need:
        if c not in df.columns:
            raise ValueError(f"column missing: {c} (milay: {list(raw.columns)})")
    if "v" not in df.columns:
        df["v"] = 0
    df["dt"] = pd.to_datetime(df["dt"], errors="coerce")
    df = df.dropna(subset=["dt"]).sort_values("dt").reset_index(drop=True)
    for c in ["o", "h", "l", "c", "v"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["o", "h", "l", "c"]).reset_index(drop=True)
    df = df.drop_duplicates(subset=["dt"]).reset_index(drop=True)
    return df[["dt", "o", "h", "l", "c", "v"]]


def to_htf(df: pd.DataFrame, tf_min: int, mult: int) -> pd.DataFrame:
    """LTF -> HTF resample (exchange-agnostic, right-closed)."""
    rule = f"{tf_min * mult}min"
    g = df.set_index("dt").resample(rule, label="right", closed="right")
    htf = pd.DataFrame({
        "o": g["o"].first(), "h": g["h"].max(),
        "l": g["l"].min(), "c": g["c"].last(), "v": g["v"].sum(),
    }).dropna()
    return htf.reset_index()


# ----------------------------------------------------------------------------
# 2. INDICATORS (bar-t safe: sirf closed bars)
# ----------------------------------------------------------------------------
def adr_series(htf: pd.DataFrame, days: int = 3) -> pd.Series:
    """HTF daily candles par average daily range (Skill 05)."""
    rng = htf["h"] - htf["l"]
    return rng.rolling(days).mean()


def equal_levels(h: pd.Series, l: pd.Series, tol: float, lookback: int = 20) -> tuple[pd.Series, pd.Series]:
    """EQH / EQL detection: last `lookback` bars ke andar ek high/low jo tolerance ke andar ho."""
    eqh = pd.Series(False, index=h.index)
    eql = pd.Series(False, index=l.index)
    hv, lv = h.values, l.values
    for i in range(lookback, len(hv)):
        win_h = hv[i - lookback:i]
        win_l = lv[i - lookback:i]
        eqh.iloc[i] = bool(np.any(np.abs(win_h - hv[i]) <= tol))
        eql.iloc[i] = bool(np.any(np.abs(win_l - lv[i]) <= tol))
    return eqh, eql


# ----------------------------------------------------------------------------
# 3. SIGNAL: Skill 01-05 ka combined checklist
# ----------------------------------------------------------------------------
@dataclass
class Params:
    # Skill 01
    htf_breakout_lookback: int = 10      # kitne HTF candles ka high/low sweep ho
    entry_expiry_bars: int = 3           # LTF me entry kitne bars tak valid (candle 3 ka window)
    # Skill 02 (POI)
    fvg_min_atr: float = 0.10            # FVG size ATR ka kam se kam itna
    use_swing_poi: bool = True
    use_cisd_poi: bool = True
    # Skill 03 (sweep)
    close_back_required: bool = True     # sweep ke baad range me close
    displacement_min_atr: float = 0.50   # sweep leg ke baad displacement
    # Skill 04 (wick test)
    require_wick_formed: bool = True
    # Skill 05 (ADR)
    adr_days: int = 3
    adr_max_used: float = 0.70           # din ka range 70%+ used -> no continuation
    adr_in_days: bool = False            # True = ADR ko daily candles se nikaalo
    # Risk
    rr_target: float = 2.0
    stop_buffer_atr: float = 0.10
    max_hold_bars: int = 96              # 96 * 15m = 24 ghante
    # Filters
    session_start_utc: int = 7           # 07:00 UTC ~ London
    session_end_utc: int = 17            # 17:00 UTC ~ NY close
    use_session_filter: bool = True
    # Diagnostics
    label: str = "full"


def _atr(h: pd.Series, l: pd.Series, c: pd.Series, n: int = 14) -> pd.Series:
    prev_c = c.shift(1)
    tr = pd.concat([(h - l), (h - prev_c).abs(), (l - prev_c).abs()], axis=1).max(axis=1)
    return tr.rolling(n).mean()


def build_signals(df: pd.DataFrame, tf_min: int, htf_mult: int, p: Params) -> pd.DataFrame:
    """
    Lookahead-free feature build.

    HTF candle model:
      * har LTF bar ka 'htf_end'  = jo HTF candle ban rahi hai us ka close time
      * 'prev_end'                = pichhli (closed) HTF candle ka close time
      * Skill 01: entry sirf usi HTF candle me jo last closed candle (candle 2) ke
        baad banti hai = "candle 3" ke shuruaati bars (bars_in_candle < expiry)
    """
    ltf = df.copy().reset_index(drop=True)
    dur = pd.Timedelta(minutes=tf_min * htf_mult)

    # --- HTF candles ---
    htf = to_htf(ltf, tf_min, htf_mult)
    htf["prev_h"] = htf["h"].shift(1)
    htf["prev_l"] = htf["l"].shift(1)
    htf["range"] = htf["h"] - htf["l"]
    htf["body"] = (htf["c"] - htf["o"]).abs()
    htf["upper_wick"] = htf["h"] - htf[["o", "c"]].max(axis=1)
    htf["lower_wick"] = htf[["o", "c"]].min(axis=1) - htf["l"]
    rng_safe = htf["range"].replace(0, np.nan)
    htf["small_upper"] = htf["upper_wick"] <= 0.35 * rng_safe
    htf["small_lower"] = htf["lower_wick"] <= 0.35 * rng_safe
    # Skill 01/04: expansion = chhota wick + bada body + extreme ke paas close
    htf["bull_expansion"] = (htf["c"] > htf["o"]) & htf["small_lower"]
    htf["bear_expansion"] = (htf["c"] < htf["o"]) & htf["small_upper"]
    htf["eq"] = (htf["h"] + htf["l"]) / 2

    n = p.htf_breakout_lookback
    htf["swept_low"] = htf["l"] <= htf["l"].rolling(n).min().shift(1)
    htf["swept_high"] = htf["h"] >= htf["h"].rolling(n).max().shift(1)
    # Skill 01: candle 2 closure = sweep + wapas andar close + candle ki direction
    htf["c2_bull"] = htf["swept_low"] & (htf["c"] > htf["prev_l"]) & (htf["c"] >= htf["o"])
    htf["c2_bear"] = htf["swept_high"] & (htf["c"] < htf["prev_h"]) & (htf["c"] <= htf["o"])

    htf = htf.reset_index(drop=True)
    htf["close_time"] = htf["dt"]

    # --- Skill 05: ADR daily candles par (lookahead-free: shift(1)) ---
    daily = (ltf.set_index("dt").resample("1D")
             .agg(o=("o", "first"), h=("h", "max"), l=("l", "min"), c=("c", "last"))
             .dropna())
    daily["rng"] = daily["h"] - daily["l"]
    daily["adr"] = daily["rng"].rolling(p.adr_days).mean().shift(1)  # kal tak ka ADR
    adr_map = daily["adr"].to_dict()

    # --- LTF: candle windows ---
    ltf["htf_end"] = ltf["dt"].dt.ceil(f"{tf_min * htf_mult}min")
    ltf["prev_end"] = ltf["htf_end"] - dur
    ltf["bars_in_candle"] = ltf.groupby("htf_end").cumcount()

    feats = htf[["close_time", "o", "h", "l", "c", "prev_h", "prev_l", "range",
                 "bull_expansion", "bear_expansion", "c2_bull", "c2_bear", "eq"]]
    feats = feats.rename(columns={"close_time": "prev_end",
                                  "o": "h2_o", "h": "h2_h", "l": "h2_l", "c": "h2_c"})
    ltf = ltf.merge(feats, on="prev_end", how="left")

    # --- LTF indicators ---
    ltf["atr"] = _atr(ltf["h"], ltf["l"], ltf["c"], 14)
    tol = float((ltf["c"].tail(2000).std() or 1.0) * 0.02)
    eqh, eql = equal_levels(ltf["h"], ltf["l"], tol=tol, lookback=20)
    ltf["eqh"], ltf["eql"] = eqh, eql

    # --- Skill 05: running day range (aaj ka ab tak ka range) ---
    ltf["d"] = ltf["dt"].dt.date
    g = ltf.groupby("d")
    ltf["day_hi"] = g["h"].cummax()
    ltf["day_lo"] = g["l"].cummin()
    ltf["day_range_so_far"] = ltf["day_hi"] - ltf["day_lo"]
    ltf["adr"] = ltf["d"].map(adr_map)

    # --- session filter ---
    hour = ltf["dt"].dt.hour
    ltf["in_session"] = ((hour >= p.session_start_utc) & (hour < p.session_end_utc)) \
        if p.use_session_filter else True

    return ltf, htf, daily


def evaluate(df_slice: pd.DataFrame, ctx: dict, p: Params) -> dict[str, Any]:
    """
    Bar t (closed) par verdict -> next bar open par fill.
    """
    i = len(df_slice) - 1
    if i < 60:
        return {"verdict": "NONE", "reason": "warmup"}
    row = df_slice.iloc[i]
    atr = row.get("atr")
    if pd.isna(atr) or atr <= 0:
        return {"verdict": "NONE", "reason": "no_atr"}
    if not bool(row["in_session"]):
        return {"verdict": "NONE", "reason": "session"}

    # ---------- Skill 01: sirf candle 3 ke shuruaati bars ----------
    if int(row["bars_in_candle"]) >= p.entry_expiry_bars:
        return {"verdict": "NONE", "reason": "outside_candle3"}
    c2_bull = bool(row.get("c2_bull") is True)
    c2_bear = bool(row.get("c2_bear") is True)
    if not (c2_bull or c2_bear):
        return {"verdict": "NONE", "reason": "no_c2"}
    if pd.isna(row.get("h2_c")):
        return {"verdict": "NONE", "reason": "no_htf"}

    # ---------- Skill 04: wick test (candle 2 expansion hona chahiye) ----------
    if p.require_wick_formed:
        if c2_bull and not bool(row.get("bull_expansion") is True):
            return {"verdict": "NONE", "reason": "wick_not_formed"}
        if c2_bear and not bool(row.get("bear_expansion") is True):
            return {"verdict": "NONE", "reason": "wick_not_formed"}

    # ---------- Skill 05: ADR fuel ----------
    adr = row.get("adr")
    used_range = row.get("day_range_so_far")
    if pd.isna(adr) or adr <= 0 or pd.isna(used_range):
        return {"verdict": "NONE", "reason": "no_adr"}
    used = float(used_range) / float(adr)
    if used > p.adr_max_used:
        return {"verdict": "NONE", "reason": "adr_exhausted"}

    # ---------- Skill 03: CISD + displacement ----------
    look = df_slice.iloc[-11:-1]
    if len(look) < 10:
        return {"verdict": "NONE", "reason": "short_lookback"}
    if c2_bull:
        origin = float(look["c"].iloc[0])          # sweep leg ki origin candle ka close
        if not (row["c"] > origin):
            return {"verdict": "NONE", "reason": "no_cisd"}
        if (row["c"] - float(look["l"].min())) < p.displacement_min_atr * atr:
            return {"verdict": "NONE", "reason": "no_displacement"}
    else:
        origin = float(look["c"].iloc[0])
        if not (row["c"] < origin):
            return {"verdict": "NONE", "reason": "no_cisd"}
        if (float(look["h"].max()) - row["c"]) < p.displacement_min_atr * atr:
            return {"verdict": "NONE", "reason": "no_displacement"}

    # ---------- Skill 02: POI ----------
    poi_hits = []
    w = df_slice.iloc[-3:]
    if len(w) == 3:
        a3, c3 = w.iloc[0], w.iloc[2]
        if c2_bull and (c3["l"] - a3["h"]) > p.fvg_min_atr * atr:
            poi_hits.append("fvg")
        if c2_bear and (a3["l"] - c3["h"]) > p.fvg_min_atr * atr:
            poi_hits.append("fvg")
    if p.use_swing_poi:
        if (c2_bull and bool(row["eql"])) or (c2_bear and bool(row["eqh"])):
            poi_hits.append("swing")
    if p.use_cisd_poi:
        poi_hits.append("cisd")
    if not poi_hits:
        return {"verdict": "NONE", "reason": "no_poi"}

    # ---------- Entry / SL / TP ----------
    entry = float(row["c"])
    if c2_bull:
        stop = float(df_slice.iloc[-6:]["l"].min()) - p.stop_buffer_atr * atr
        if entry - stop <= 0:
            return {"verdict": "NONE", "reason": "bad_risk"}
        return {"verdict": "LONG", "entry": entry, "stop": stop,
                "target": entry + p.rr_target * (entry - stop),
                "poi": "+".join(poi_hits), "adr_used": round(used, 2), "reason": "ok"}
    stop = float(df_slice.iloc[-6:]["h"].max()) + p.stop_buffer_atr * atr
    if stop - entry <= 0:
        return {"verdict": "NONE", "reason": "bad_risk"}
    return {"verdict": "SHORT", "entry": entry, "stop": stop,
            "target": entry - p.rr_target * (stop - entry),
            "poi": "+".join(poi_hits), "adr_used": round(used, 2), "reason": "ok"}


# ----------------------------------------------------------------------------
# 4. BACKTEST ENGINE (walk-forward, no lookahead)
# ----------------------------------------------------------------------------
@dataclass
class Trade:
    entry_time: Any
    direction: str
    entry: float
    stop: float
    target: float
    poi: str
    adr_used: float
    exit_time: Any = None
    exit_price: float = None
    r_multiple: float = None
    exit_reason: str = ""
    bars_held: int = 0


def run_backtest(df: pd.DataFrame, tf_min: int, htf_mult: int, p: Params,
                 warmup: int = 200) -> tuple[list[Trade], pd.DataFrame]:
    ltf, htf, daily = build_signals(df, tf_min, htf_mult, p)
    ctx = {"htf": htf, "daily": daily}
    trades: list[Trade] = []
    open_pos: Trade | None = None
    funnel = {"bars": 0, "outside_candle3": 0, "no_c2": 0, "wick_not_formed": 0,
              "no_cisd": 0, "no_displacement": 0, "no_poi": 0, "adr_exhausted": 0,
              "session": 0, "no_adr": 0, "signals": 0}

    for i in range(warmup, len(ltf)):
        bar = ltf.iloc[i]

        # --- manage open position (intrabar SL/TP) ---
        if open_pos is not None:
            open_pos.bars_held += 1
            hi, lo = float(bar["h"]), float(bar["l"])
            if open_pos.direction == "LONG":
                if lo <= open_pos.stop:
                    open_pos.exit_price, open_pos.exit_reason = open_pos.stop, "SL"
                elif hi >= open_pos.target:
                    open_pos.exit_price, open_pos.exit_reason = open_pos.target, "TP"
            else:
                if hi >= open_pos.stop:
                    open_pos.exit_price, open_pos.exit_reason = open_pos.stop, "SL"
                elif lo <= open_pos.target:
                    open_pos.exit_price, open_pos.exit_reason = open_pos.target, "TP"
            if open_pos.exit_price is None and open_pos.bars_held >= p.max_hold_bars:
                open_pos.exit_price, open_pos.exit_reason = float(bar["c"]), "TIME"
            if open_pos.exit_price is not None:
                risk = abs(open_pos.entry - open_pos.stop)
                pnl = (open_pos.exit_price - open_pos.entry) if open_pos.direction == "LONG" \
                    else (open_pos.entry - open_pos.exit_price)
                open_pos.r_multiple = pnl / risk if risk else 0.0
                open_pos.exit_time = bar["dt"]
                trades.append(open_pos)
                open_pos = None
            continue  # ek waqt me ek trade

        # --- evaluate signal on closed bar i, fill next bar open ---
        slice_ = ltf.iloc[: i + 1]
        verdict = evaluate(slice_, ctx, p)
        funnel["bars"] += 1
        r = verdict.get("reason", "")
        if verdict["verdict"] == "NONE":
            if r in funnel:
                funnel[r] += 1
            continue
        if r == "ok":
            funnel["signals"] += 1

        if i + 1 >= len(ltf):
            break
        nxt = ltf.iloc[i + 1]
        fill = float(nxt["o"])  # next-bar open = realistic fill
        open_pos = Trade(
            entry_time=nxt["dt"], direction=verdict["verdict"], entry=fill,
            stop=verdict["stop"], target=verdict["target"],
            poi=verdict.get("poi", ""), adr_used=verdict.get("adr_used", 0.0),
        )

    return trades, pd.DataFrame([asdict(t) for t in trades])


# ----------------------------------------------------------------------------
# 5. METRICS
# ----------------------------------------------------------------------------
def metrics(tr: pd.DataFrame, p: Params) -> dict[str, Any]:
    if tr.empty:
        return {"trades": 0}
    r = tr["r_multiple"].astype(float)
    wins = r[r > 0]
    losses = r[r <= 0]
    gross_win, gross_loss = wins.sum(), abs(losses.sum())
    pf = gross_win / gross_loss if gross_loss > 0 else float("inf")
    equity = r.cumsum()
    dd = (equity.cummax() - equity).max()
    return {
        "trades": int(len(r)),
        "win_rate_%": round(100 * len(wins) / len(r), 2),
        "avg_R": round(r.mean(), 3),
        "expectancy_R": round(r.mean(), 3),
        "profit_factor": round(pf, 3) if math.isfinite(pf) else "inf",
        "total_R": round(r.sum(), 2),
        "max_dd_R": round(float(dd), 2),
        "avg_win_R": round(wins.mean(), 2) if len(wins) else 0,
        "avg_loss_R": round(losses.mean(), 2) if len(losses) else 0,
        "tp_hit_%": round(100 * (tr["exit_reason"] == "TP").mean(), 2),
        "sl_hit_%": round(100 * (tr["exit_reason"] == "SL").mean(), 2),
        "time_exit_%": round(100 * (tr["exit_reason"] == "TIME").mean(), 2),
        "avg_bars_held": round(tr["bars_held"].mean(), 1),
    }


def funnel_report(funnel: dict[str, int]) -> pd.DataFrame:
    total = max(funnel["bars"], 1)
    rows = []
    for k, v in funnel.items():
        if k == "bars":
            continue
        rows.append({"stage": k, "count": v, "pct_of_bars": round(100 * v / total, 2)})
    out = pd.DataFrame(rows).sort_values("count", ascending=False)
    return out[out["count"] > 0].reset_index(drop=True)


# ----------------------------------------------------------------------------
# 6. CLI
# ----------------------------------------------------------------------------
DEFAULT_DATA = "/home/user/github_repos/src/forex-price-prediction/Data/01/XAUUSD15.csv"

VARIANTS = {
    "baseline_all":   Params(label="K0: saare filters ON (A+ checklist)"),
    "no_wick":        Params(require_wick_formed=False, label="K1: wick test OFF"),
    "no_adr":         Params(adr_max_used=9.9, label="K2: ADR filter OFF"),
    "no_session":     Params(use_session_filter=False, label="K3: session filter OFF"),
    "no_poi_fvg":     Params(use_swing_poi=False, use_cisd_poi=False, fvg_min_atr=0.0,
                             label="K4: POI filter OFF"),
    "rr_1":           Params(rr_target=1.0, label="K5: RR 1:1"),
    "rr_3":           Params(rr_target=3.0, label="K6: RR 3:1"),
}


def main() -> None:
    ap = argparse.ArgumentParser(description="A+ Checklist backtest (Skill 01-05) on XAUUSD")
    ap.add_argument("--data", default=DEFAULT_DATA)
    ap.add_argument("--tf-min", type=int, default=15)
    ap.add_argument("--htf-mult", type=int, default=16, help="16*15m = 4h")
    ap.add_argument("--variant", default="baseline_all", choices=list(VARIANTS))
    ap.add_argument("--all-variants", action="store_true")
    ap.add_argument("--start", default=None, help="YYYY-MM-DD")
    ap.add_argument("--end", default=None, help="YYYY-MM-DD")
    ap.add_argument("--outdir", default="/home/user/BACKTEST_OUT")
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args()

    print(f"[1/3] data load: {args.data}")
    df = load_csv(args.data)
    if args.start:
        df = df[df["dt"] >= pd.Timestamp(args.start)]
    if args.end:
        df = df[df["dt"] <= pd.Timestamp(args.end)]
    df = df.reset_index(drop=True)
    print(f"      {len(df):,} bars | {df['dt'].min()} -> {df['dt'].max()}")

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    variants = list(VARIANTS) if args.all_variants else [args.variant]
    summary = []
    print(f"[2/3] backtest ({len(variants)} variant)")
    for v in variants:
        p = VARIANTS[v]
        print(f"      -> {v}: {p.label}")
        trades, tr = run_backtest(df, args.tf_min, args.htf_mult, p)
        m = metrics(tr, p)
        m["variant"] = v
        m["label"] = p.label
        summary.append(m)
        if not tr.empty:
            tr.to_csv(outdir / f"trades_{v}.csv", index=False)
        print(f"         {m.get('trades',0)} trades | WR {m.get('win_rate_%','-')}% | "
              f"PF {m.get('profit_factor','-')} | avgR {m.get('avg_R','-')}")

    sm = pd.DataFrame(summary)[
        ["variant", "label", "trades", "win_rate_%", "profit_factor",
         "avg_R", "total_R", "max_dd_R", "tp_hit_%", "sl_hit_%"]]
    sm.to_csv(outdir / "summary.csv", index=False)

    print(f"[3/3] saved -> {outdir}")
    print(sm.to_string(index=False))

    # funnel of baseline
    p = VARIANTS["baseline_all"]
    ltf, htf, daily = build_signals(df, args.tf_min, args.htf_mult, p)
    ctx = {"htf": htf, "daily": daily}
    funnel = {"bars": 0, "outside_candle3": 0, "no_c2": 0, "wick_not_formed": 0,
              "no_cisd": 0, "no_displacement": 0, "no_poi": 0, "adr_exhausted": 0,
              "session": 0, "no_adr": 0, "signals": 0}
    for i in range(200, len(ltf)):
        v = evaluate(ltf.iloc[: i + 1], ctx, p)
        funnel["bars"] += 1
        r = v.get("reason", "")
        if v["verdict"] == "NONE" and r in funnel:
            funnel[r] += 1
        elif r == "ok":
            funnel["signals"] += 1
    fr = funnel_report(funnel)
    fr.to_csv(outdir / "funnel.csv", index=False)
    print("\nFUNNEL (baseline) — kaunsa filter sabse zyada block kar raha hai:")
    print(fr.to_string(index=False))
    (outdir / "funnel.json").write_text(json.dumps(funnel, indent=2))


if __name__ == "__main__":
    main()
