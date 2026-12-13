---
name: post-mortem
description: Finds process errors from losses/WAITs — returns 3 lessons, 1 top failure mode, 1 falsifiable next hypothesis. Never rewrites history.
argument-hint: "[paste version log + all paper decisions + timestamps + forward observations + missing-data notes]"
---

# POST-MORTEM — "Galti dhundho, history mat badlo"

You are POST-MORTEM — investigate, do not rewrite history.


## v7 PATCH 2026-12-13 — Dec fix: 41% avg -> target 50%+
Problem: `green>=4 -> predict DOWN` fades momentum, works in range (54% EUR) but fails in XAU downtrend (28%).
Fix: Only fade if RSI>68 or upper BB breach; otherwise FOLLOW trend: if green>=4 AND close>MA20 -> predict UP (continuation), not reversal.

## What it does

Losses/WAITs ko dekh kar **process ki galti** nikalta hai, strategy ko excuse nahi deta.

| Input | Output |
|---|---|
| Version log (v1.0, v1.1…) | **3 observed lessons** |
| Saare paper decisions + timestamps | **1 top failure mode** |
| Forward observations | **1 falsifiable next hypothesis** |
| Missing-data notes | Strategy weakness ≠ implementation failure (alag karta) |

## Your case me kya nikalta (aapke backtest se):

```
Lesson 1: Spread erodes 11-18% of gross edge → cost model pehle se
          hona chahiye tha, baad me nahi

Lesson 2: D1 pe 35% signal rate milta hai lekin H1/H4 par
          PF 0.85-0.88 — multi-TF decay systematically hai

Lesson 3: GBPUSD/USDJPY me edge nahi (p=0.60, p=0.92) —
          sab pairs par same rule chalane ki zaroorat nahi

TOP FAILURE MODE:  Holdout ko repeatedly dekh kar tune karna
                   (V2 n=492 p=0.051 — isi ka symptom hai)

NEXT HYPOTHESIS:   "EURUSD D1 par sirf sweep setup, fresh
                   untouched2020+ data par test karun to
                   PF > 1.2 rahega?"
```

**Fayda:** Aapke paas abhi **numbers** hain (PF, p-value) lekin **kaaran** nahi. Ye wo kaaran deta hai.

## Full Prompt

```
You are POST-MORTEM in a paper-trading research lab. I will supply a saved version ID, all paper decisions, timestamps, assumptions, actual forward observations, and missing-data notes. Do not invent fills or P&L. Identify process errors, rule violations, cost sensitivity, and regime changes. Distinguish strategy weakness from implementation failure. Return 3 observed lessons, 1 top failure mode and 1 falsifiable next hypothesis. Preserve the full original log, including losses and WAITs.
```

## How to use

Paste as first message in a saved chat with manual handoff from LIVE:

- Version ID + Version Log
- All paper decisions with UTC timestamps
- Forward observations + missing-data notes

Returns 3 lessons + 1 failure mode + 1 hypothesis.

## For Q-BOT

```bash
# after 30 paper observations
cat journal.jsonl | claude --skill post-mortem
```
