---
name: skill-34
description: FOREX SKILL PACK — 13 actionable skills + journal/pine/backtest templates distilled from 456 video notes (TTrades, Trader Dale, Smart Risk etc). Candle model, POI, sweep, wick, ADR, continuation, prop math, risk, VP, orderflow, sessions, VWAP, pre-check. Paper only — no guaranteed edge.
---

# Skill 34 — FOREX SKILL PACK (13 Skills in 1)

**Source:** `FOREX SKILL PACK` Google Drive folder `1gtYlWLQS7hIHBRSfTjdGwKVfJnT5zQHW` — README + SKILLS_INDEX.csv + 13 skill files + 3 templates + DATA/BACKTEST_PLAN
**Created:** 13 Dec 2026 · **Evidence:** 456 video notes (round 1-4), ~65-70% repetition removed, only actionable distinct rules kept
**Mode:** PAPER EDUCATIONAL — no live orders, no guaranteed edge. Validate via `templates/BACKTEST_PLAN.md` (8 tests)

## Kya hai ye
Har skill ek chhoti file hai jise padhkar **kal subah** apply kar sakte ho. Har file ka format: 1) Kya hai 2) Core rules 3) Parameters 4) Invalidation 5) Limitations 6) Test tareeka

## Kab kaunsi padhni hai

| Aapki problem | Skill |
|---|---|
| Entry sahi jagah nahi milti | **02** (POI) + **13** (pre-check) |
| Jaldi entry, SL hit hota hai | **04** (wick test) |
| Sweep hai ya breakout samajh nahi aata | **03** (classifier) |
| Top/bottom pick karne me loss | **06** (continuation) |
| Prop challenge fail ho jata hai | **07** (maths) + **08** (risk) |
| Din me bahut trades le leta hoon | **05** (ADR) + **11** (session) |
| Levels kahan se lu | **09** (VP) + **12** (VWAP) |
| Reversal confirm karna hai | **10** (order flow) |
| Poora framework chahiye | **01** (candle model) -> **13** |

**Padhne ka order (2 din):** Din 1: README -> 01->02->03->04->05 · Din 2: 06->07->08->13 -> journal template copy

> Pehle hafte ka rule: sirf **skill 13 checklist** follow karo. 20 trades ke baad dekho kaunsa step sabse zyada "no" de raha hai — wahi aapka real problem hai.

## 13 Skills index

1. **HTF Candle Model** (`skills/SKILL_01_HTF_CANDLE_MODEL.md`) — Direction + 3-candle entry (expansion/reversal/consolidation, candle-2 closure, EQ)
2. **POI Hierarchy** (`skills/SKILL_02_POI_HIERARCHY.md`) — FVG > Swing > CISD level, double-POI rule, IFVG
3. **Liquidity Sweep Classifier** (`skills/SKILL_03_LIQUIDITY_SWEEP_CLASSIFIER.md`) — grab vs stop-hunt vs sweep vs breakout, CISD, Dale 4-step
4. **Wick Test Timing** (`skills/SKILL_04_WICK_TEST_TIMING.md`) — wick form gatekeeper, protected swing, time-based exit
5. **ADR Fuel Filter** (`skills/SKILL_05_ADR_FUEL_FILTER.md`) — ADR calc, 70%+ = no continuation
6. **Continuation over Reversal** (`skills/SKILL_06_CONTINUATION_OVER_REVERSAL.md`) — reversal banne do, phir continuation lo
7. **Prop Firm Math** (`skills/SKILL_07_PROP_FIRM_MATH.md`) — $2k real account, 0.25% sizing, variance trap, 177k traders data (2-2.5RR 60% payout, 60%+ WR 80%)
8. **Risk and Correlation** (`skills/SKILL_08_RISK_AND_CORRELATION.md`) — EURUSD-USDCHF -94, 3 correlated = half size, barrier method, guardrails
9. **Volume Profile** (`skills/SKILL_09_VOLUME_PROFILE.md`) — POC/VAH-VAL/HVN-LVN, D/P/B shapes, 4 setups + naked POC, barrier rule
10. **Order Flow** (`skills/SKILL_10_ORDER_FLOW.md`) — absorption/imbalance 3x/stacked/delta divergence/failed auction/big print, forex limitation
11. **Session Time Models** (`skills/SKILL_11_SESSION_TIME_MODELS.md`) — London 04:00-09:00 range → 09:30-11:00 breakout, NY 9:30 1m scalp, IST table
12. **VWAP Anchored** (`skills/SKILL_12_VWAP_ANCHORED.md`) — daily 5h/weekly 2d develop, 3 anchors, slope filter 60% WR
13. **Entry Pre-Check** (`skills/SKILL_13_ENTRY_PRECHECK.md`) — 17 Q checklist (context/structure/precision/risk), 0 NO=A+, 1=B half, 2+=no trade

## Templates

- **Trade Journal** (`templates/TRADE_JOURNAL_TEMPLATE.md`) — per-trade fields + weekly/monthly review
- **Pine Starter** (`templates/PINE_INDICATOR_STARTER.md`) — ADR + Candle-2 + EQ + session window pinescript
- **Backtest Plan** (`templates/BACKTEST_PLAN.md`) — 8 tests (drop-off, wick, ADR buckets, 2R vs time, POI hierarchy, POC→LVN, prop Monte Carlo, NY 1m)

## Honest disclosure
- Video transcripts se nikli hain, live trading se verify nahi hui — koi guaranteed edge nahi
- Costs 0.8 pip spread + 0.3 slippage, out-of-sample 2024 train / 2025-2026 test
- Limitations section skip na karo — jo fake/unsupported claims mile wahan likhe hain

## Agla step
1. `TRADE_JOURNAL_TEMPLATE.md` ko Sheets me import karo
2. `PINE_INDICATOR_STARTER.md` chart par lagao
3. `BACKTEST_PLAN.md` se T1 (A+ checklist) pehle chalao

## References
- Drive folder: https://drive.google.com/drive/folders/1gtYlWLQS7hIHBRSfTjdGwKVfJnT5zQHW
- Full data (456 notes): `pack/01_data/notes_master.csv` + `notes.json` (1.1M zip me, 345MB repos included nahi)
- Reports 1-4, data_README, old notes — Drive + FOREX_SKILL_PACK_REMAINING.zip
