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
