# BACKTEST LOG — 8 ready-to-run tests

> Har test: **hypothesis → data → method → metrics → pass/fail threshold**.
> Ye woh 8 sawaal hain jo research se nikle aur abhi **unanswered** hain.

---

## T1. A+ Entry Checklist ka step-by-step drop-off

- **Hypothesis:** 4-step checklist ka har filter edge badhata hai; sabse zyada filter karne wala step = asli edge.
- **Data:** EURUSD + GBPUSD, 1h/5m, 2024-01 se 2026-12
- **Method:** har candle-2 closure par funnel — (1) candle-2 closure (2) CISD pass (3) POI valid (4) 2R hit
- **Metrics:** har stage ka survival %, final WR, expectancy, PF
- **Pass:** final stage PF > 1.2 after costs
- **Fail:** stage 4 < 5% of stage 1 (filter bahut selective = no sample)

## T2. Wick-test rule (skill 04)

- **Hypothesis:** "wick ban gaya" ke baad entry ka SL-hit rate 15-20 points kam hota hai.
- **Method:** same setup, do variants — (a) wick se pehle (b) wick confirm hone ke baad
- **Metrics:** WR, avg MAE, % stopped within 5 candles
- **Pass:** variant (b) ka WR >= +10 percentage points

## T3. ADR filter (skill 05)

- **Hypothesis:** ADR 70%+ used hone ke baad continuation ka expectancy **negative**.
- **Method:** buckets — range used 0-40 / 40-70 / 70-100 / 100+
- **Metrics:** expectancy (R), WR, avg MFE per bucket
- **Pass:** monotonic decrease aur 70%+ bucket me expectancy < 0

## T4. 2R vs time-based exit (skill 04)

- **Hypothesis:** expansion-candle close exit ka avg R > fixed 2R, trending days par.
- **Method:** same entries, do exit rules; day type classify (trend vs range)
- **Metrics:** avg R, max DD, % trades jo 2R ke baad reverse
- **Pass:** avg R gain > 0.5R aur DD same ya kam

## T5. POI hierarchy (skill 02)

- **Hypothesis:** FVG entries > swing entries > CISD-level entries.
- **Method:** teen POI types alag label, 300+ trades
- **Metrics:** WR + expectancy per type
- **Pass:** FVG >= swing >= CISD (monotonic)

## T6. POC fail → LVN vacuum (skill 09)

- **Hypothesis:** POC ke paar close hone ke baad LVN tak ka move random se bada hota hai.
- **Method:** POC break events → next 20 candles ka MFE vs random-level control
- **Metrics:** avg move to LVN, hit rate, time-to-target
- **Pass:** hit rate > 55% aur avg R > 1.5

## T7. Prop-firm variance simulation (skill 07)

- **Hypothesis:** 70% WR @ 0.5:1 par pass rate > 55% WR @ 1:1 (0.25% risk).
- **Method:** Monte Carlo, 10,000 runs, random order
- **Metrics:** pass %, expected days, max consecutive loss
- **Pass:** pass % difference >= 15 points

## T8. 1-min NY scalping extend (skill 11)

- **Hypothesis:** 66% WR 15 trades se ~55% par aa jayega (regression to mean).
- **Method:** 09:30 EST 5-min range + 1m FVG, 300 trades
- **Metrics:** WR, DD, avg R
- **Pass (edge real):** WR >= 60% aur DD < $3,000
- **Fail:** WR < 55% → setup dead

---

## Common test rules (sab par lagu)

```
costs: spread 0.8 pip EURUSD + 0.3 pip slippage per trade
no-overlap: ek waqt me ek hi trade per pair
news filter: NFP/CPI/FOMC alag run karo (with/without)
out-of-sample: 2024 train, 2025-2026 test
report: WR, PF, expectancy, max DD, trade count, avg duration
```
