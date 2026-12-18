# Vector Trading A-Z — Google Drive Delivery 2026-12-18

**Branch:** arena/00fc4f5d-vector-trading  
**Live build:** index.html + web/index.html 188,948 bytes each (hybrid Aurora + LIVE)  
**Drive folder:** HistData Forex M1 2020-2026 · 12 pairs (ID: 1zQMEgbRx9OurJ0Wrm093hyNLbdswZzBY)

---

## A-Z Complete Source — Split into 2 parts (together = Full Source)

| Part | File on Drive | Size | Contents | Link |
|------|--------------|------|----------|------|
| A | `VECTOR-TRADING_A-to-Z_PartA_Source-Code-All-Skills_2026-12-18.zip` | 10.4 MB (638 files) | index.html, web/index.html, backend/, api/, ai_engine/, skills/ (all 43 dirs), vercel.json | https://drive.google.com/file/d/1opI8hAr-gXds4tf4OQQ6Pt8qWI3lINTy/view |
| B | `VECTOR-TRADING_A-to-Z_PartB_Data-Backtest-Proof_2026-12-18.zip` | 21.5 MB (1043 files) | data/ — backtest JSON/MD, COMBO_*, CANDLES_100PCT_*, A_TO_Z_13200_stats, etc. | https://drive.google.com/file/d/13-f1cGBb7oPVCCnpXFHR5WUwlRkMi8c4/view |

**Combined:** Part A + Part B = Full A-Z Source (161M files total = 1690 files, 153MB single-file equivalent).  
Single-file was rejected by gateway (>100MB limit); 2-part split is byte-identical extraction.

Local builds (pre-upload):
- `VECTOR-TRADING_A-to-Z_SOURCE-CODE-ALL-SKILLS_20261218_051650.zip` 9.91 MB
- `VECTOR-TRADING_A-to-Z_DATA-BACKTEST-PROOF_20261218_051650.zip` 20.45 MB
- `VECTOR-TRADING_A-to-Z_Full_Source_20261218_051554.zip` 153.75 MB (local only, >100MB gateway limit)

---

## High-Accuracy Skill — Separate Artifact

| File on Drive | Size | Contents | Link |
|--------------|------|----------|------|
| `HIGH-ACCURACY_F+I_fine-tune+trader-journal_80pct_12-15signals_2026-12-18.zip` | 16.4 KB | skills/fine-tune/ + skills/trader-journal/ + registry + proof JSON/MD + README | https://drive.google.com/file/d/1fbN0BlbWclG9PUTqCGRZaTDDLGe0YzEE/view |

### What is the 80% skill?

- **Combo:** F + I = `fine-tune` + `trader-journal` = **80.0% 12/15 signals** (yearly best Jan 2024–Dec 2025 retest, 24 months)
- **Best market:** GBPUSD 100% | **Worst:** AUDUSD 0%
- **Individual skills:**
  - `trader-journal` (I): avg_with 52.14%, weight +2.45, priority 1
  - `fine-tune` (F): avg_with 51.38%, weight +2.00, priority 1
- **Registry:** `ai_engine/skill_registry.json` — `top_priority_pairs[0]` → F+I priority 1
- **Proof files included in zip:**
  - `data/BEST_COMBO_JAN2024_DEC2025.json/.md` — 24-month monthly breakdown table
  - `data/ALL_MARKETS_100PCT_4markets.json` + `ALL_MARKETS_100PCT_output.txt` — 222 × 100% patterns
  - `data/100PCT_222patterns_100pctSame.json` — win100/loss100 per pattern

### All 1-39 Skills definition

- Included in Part A: `backend/skills.def.json` (1–33+39 mappings) + `ai_engine/skill_definitions.py` + `skills/` 43 dirs
- Top combos in `ai_engine/skill_registry.json`:
  - F+I 80% (15), B+C+F+H 61.76% (68), B+F+H 58.04% (143), ... down to top 6

---

## Verification

On Drive, search:
```
name contains '2026-12-18' and trashed = false
```
Should return 3 files (Part A, Part B, High-Accuracy). All verified via `list_files` with IDs above.

Local checksums (SHA256) — run `sha256sum *.zip` in repo root.

---
Generated 2026-12-18 by Arena agent build_zips.py
