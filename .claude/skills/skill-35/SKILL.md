---
name: skill-35
description: YouTube Forex Complete Research 456 videos (101+152+151+52) — 13 skills + 4 round reports + per-video notes (16) + raw 456 notes + 20 scripts +Runnable 15m XAUUSD backtest (K0-K6 PF 0.968 verdict zero edge) — honest, paper-only
---

# Skill 35 — YouTube Forex Complete Research (All Rounds 1-4)

**Source:** Drive `1QaawN-ev3FV84HuUZKx5u9mTG-hBq5b5` → `YOUTUBE_FOREX_COMPLETE_ALL.zip` (84 files, 2.9MB) + `YOUTUBE_SKILLS_ROUND1-4.zip` (27 files) — Round 1=101, R2=152, R3=151, R4=52 = **456 videos** 2025-01→2026-12-13
**Includes:** `00_START_HERE/` `01_skills_and_templates/` (13 skills+3 templates) `02_reports_final/` (4) `03_per_video_notes_round1_2/` (16) `04_raw_data/` `05_scripts/` (20) `06_backtest/` (runnable + 7 variants)
**Verdict inside:** XAUUSD 15m 10yr A+ checklist PF **0.968 = zero edge** — filters cut trades not WR. Read backtest before live.


## Master Index (00_START_HERE/MASTER_INDEX.md)

# MASTER INDEX — YouTube Forex Research (Round 1-4)
**Banaya:** 13 December 2026 · **Kul:** 456 videos · **72 files**

---

## Folder structure

| Folder | Files | Kya hai |
|---|---|---|
| **00_START_HERE** | 2 | Ye index + skills index CSV. **Yahan se shuru karo.** |
| **01_skills_and_templates** | 16 | 13 skill files + journal template + Pine starter + backtest plan |
| **02_reports_final** | 4 | Round 1-4 ke master reports (analysed) |
| **03_per_video_notes_round1_2** | 16 | Round 1-2 ke per-video notes (25-25 videos ke parts, master index) |
| **04_raw_data** | 2 | notes.json (456 entries) + notes_master.csv (Sheets ready) |
| **05_scripts** | 20 | Harvest + report generators + candidate lists + excluded list |
| **06_backtest** | 12 | Runnable backtest script + 15m results (7 variants) |

---

## Round breakdown

| Round | Videos | Report file | Notes |
|---|---|---|---|
| 1 | 101 | `YOUTUBE_100_VIDEOS_2025_2026_STRATEGY_ANALYSIS.md` | Per-video parts 1-4 bhi hain |
| 2 | 152 | `YOUTUBE_150_MORE_VIDEOS_STRATEGY_ANALYSIS.md` | Per-video parts 101-300 |
| 3 | 151 | `YOUTUBE_ROUND3_151_SOURCES_STRATEGY_ANALYSIS.md` | notes.json me |
| 4 | 52 | `YOUTUBE_ROUND4_52_NEW_SOURCES.md` | notes.json me |
| **Total** | **456** | | |

**Video window:** 2025-01 → 2026-12-13

---

## Har skill file ka format
```
1. Kya hai / kis kaam ka
2. Core rules (numbered)
3. Parameters (copy-paste YAML)
4. Invalidation (kab NA karo)
5. Honest limitations
6. Test karne ka tareeka
```

**Limitations section skip na karo** — research me jo unsupported claims mile, wo wahan likhe hain.

---

## Backtest ka result (padhna zaroori)

`06_backtest/` me runnable script hai jo Skill 01-05 ko XAUUSD 15m (10 saal) par chalata hai.

| Variant | Trades | WR | PF | avg R |
|---|---|---|---|---|
| K0 baseline (all filters) | 62 | 33.87% | 0.968 | -0.021 |
| K1 wick test OFF | 166 | 34.34% | 0.972 | -0.018 |
| K2 ADR filter OFF | 185 | 29.73% | 0.735 | -0.185 |
| K3 session OFF | 127 | 34.65% | 1.034 | +0.022 |
| K5 RR 1:1 | 64 | 51.56% | 1.028 | +0.014 |
| K6 RR 3:1 | 62 | 17.74% | 0.507 | -0.406 |

**Verdict:** A+ checklist ka XAUUSD 15m par **PF 0.97 = zero edge**. Filters ne trades kam kiye par WR nahi badhaya. Sirf session filter hatana aur RR 1:1 thoda positive the. Isliye: **rules padho, par trade karne se pehle khud test karo.**

---

## Padhne ka order (2 din)
**Din 1:** 00_START_HERE → SKILL 01 → 02 → 03 → 04 → 05
**Din 2:** SKILL 06 → 07 → 08 → 13 → journal template copy karo

**Pehle hafte ka rule:** sirf Skill 13 checklist follow karo. 20 trades ke baad dekho kaunsa step sabse zyada "no" de raha hai.

---

## Honest disclosure
- Skills **video transcripts** se nikli hain, live verify nahi hui.
- 456 notes me ~65-70% repetition hai; skills me sirf distinct rules rakhe hain.
- Backtest **synthetic-free** hai (real XAUUSD data, no lookahead) par ek hi instrument par.


## Folder map

| Folder | Files | Kya hai |
|---|---|---|
| 00_START_HERE | 3 | MASTER_INDEX + README_ROUND1-4 + SKILLS_INDEX.csv — yahan se shuru |
| 01_skills_and_templates | 16 | 13 skills + journal + pine + backtest plan (same as skill-34) |
| 02_reports_final | 4 | Round-wise strategy analysis (100, 150, 151, 52 videos) |
| 03_per_video_notes_round1_2 | 16 | Per-video notes 25-video parts + master index (R1-2) |
| 04_raw_data | 2 | notes.json + notes_master.csv — 456 entries, Sheets/JSON |
| 05_scripts | 20 | harvest.py + gen_report*.py + meta.py + candidates/pool/excluded/queue lists |
| 06_backtest | 12 | aplus_backtest.py (synthetic-free, no lookahead) + results_15m 7 variants K0-K6 |

## Backtest results — padhna zaroori

`06_backtest/results_15m/summary.csv` — XAUUSD 15m 199,800 bars, Funnel: outside_candle3=67121 → no_c2=17594 → wick_not_formed=1197 → no_cisd=80 → no_displacement=2 → adr_exhausted=424 → session=113249 → signals=133 → **62 trades baseline**

| Variant | Trades | WR | PF | avg R | Verdict |
|---|---|---|---|---|---|
| K0 baseline_all (all filters ON) | 62 | 33.87% | 0.968 | -0.021 | **zero edge** |
| K1 no_wick OFF | 166 | 34.34% | 0.972 | -0.018 | filter just cuts trades |
| K2 no_adr OFF | 185 | 29.73% | 0.735 | -0.185 | ADR filter matters — without it worse |
| K3 no_session OFF | 127 | 34.65% | 1.034 | +0.022 | session filter hurts — best PF |
| K4 no_poi FVG OFF | 12 | 41.67% | 1.349 | +0.204 | tiny sample, not reliable |
| K5 RR 1:1 | 64 | 51.56% | 1.028 | +0.014 | slightly positive |
| K6 RR 3:1 | 62 | 17.74% | 0.507 | -0.406 | 3R destroys |

**Honest disclosure from inside:** skills transcript-based, ~65-70% repetition removed, not live-verified. Backtest honest — zero edge on this instrument/TF. Use Backtest Plan 8 tests before claiming edge.

## Padhne ka order (2 din)
Din 1: 00_START_HERE → 01 SKILL 01-05 · Din 2: SKILL 06-08-13 → journal copy · Pehle hafte sirf Skill 13 checklist, 20 trades after drop-off dekho

## Drive links
- Complete: https://drive.google.com/drive/folders/1QaawN-ev3FV84HuUZKx5u9mTG-hBq5b5
- Zips: YOUTUBE_FOREX_COMPLETE_ALL.zip (2.9MB 84 files) + YOUTUBE_SKILLS_ROUND1-4.zip (27 files)
