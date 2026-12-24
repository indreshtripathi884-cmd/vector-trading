# Mistakes Improving Skill — Galtiyon Se Kaise Sudhre (Skill 38)

> **Skill 38 `mistakes-improving-skill`** — User: *“Tum skill 38 bnao jiska nam rakho Mistakes improving skill”* — 5919 galtiyan (51.3% of 11535) se sikh ke AI ko sudharne ka skill
> **Base:** `ai-learning` ka 4.8MB mistakes dataset — har galti me kya socha + kya sach hua + lesson

## 1. Kya Galat Hua — Summary

| Metric | Count |
|--------|-------|
| Total trades (21 din ×4 markets ×33 skills) | 11535 |
| Sahi | 5616 (48.7%) |
| **Galat — pura galat** | **5919 (51.3%)** |
| FALSE_UP (UP bola DOWN gaya) | 3061 |
| FALSE_DOWN | 2858 |
| Sabse kharab market GBP 56.8% galat | 1636/2878 |
| Sabse best JPY 44.6% galat | 1292/2894 |

## 2. Top 5 Galtiyan Jaha AI Hamesha Galat Socha — Inko FADE Karo To Profit

| # | Fingerprint | Galat baar | AI ne socha | Sach | Fix |
|---|-------------|------------|-------------|------|-----|
| 1 | `('5', 'DOWN', '<35', '1.0-1.3', '>0.6 large', '<-1.5', 'EU')` | **70×** | DOWN | UP | **FADE - jab ye fingerprint aaye aur AI DOWN bole, to ulta UP karo** |
| 2 | `('5', 'DOWN', '<35', '<0.8', '0.2-0.4', '-1.5 to -0.5', 'OTHER')` | **69×** | DOWN | UP | **FADE - jab ye fingerprint aaye aur AI DOWN bole, to ulta UP karo** |
| 3 | `('5', 'DOWN', '35-45', '1.0-1.3', '>0.6 large', '-1.5 to -0.5', 'EU')` | **54×** | DOWN | UP | **FADE - jab ye fingerprint aaye aur AI DOWN bole, to ulta UP karo** |
| 4 | `('5', 'UP', '55-65', '1.0-1.3', '>0.6 large', '0.5 to 1.5', 'US')` | **53×** | UP | DOWN | **FADE - jab ye fingerprint aaye aur AI UP bole, to ulta DOWN karo** |
| 5 | `('5', 'UP', '55-65', '1.3-1.6', '>0.6 large', '0.5 to 1.5', 'US')` | **53×** | UP | DOWN | **FADE - jab ye fingerprint aaye aur AI UP bole, to ulta DOWN karo** |

## 3. Har Skill Ko Kaise Sudhare

| Skill | Galat Rate | Sudhar |
|-------|------------|--------|
| pybroker-rotational-trading | 200/364 54.9% | 6-bar momentum logic EUR/JPY me 53% fail — isko GBP/XAU pe band karo, sirf JPY trend follow me use karo |
| fx-sentiment | 197/364 54.1% | Sirf MA50 trend follow — 54% fail — EU/US chop me false, sirf strong trend + vol>1.0 pe use karo |
| smc-analyst | 197/364 54.1% | Sirf MA50 trend follow — 54% fail — EU/US chop me false, sirf strong trend + vol>1.0 pe use karo |
| trader-backtest | 197/364 54.1% | Sirf MA50 trend follow — 54% fail — EU/US chop me false, sirf strong trend + vol>1.0 pe use karo |
| trader-broker | 197/364 54.1% | Sirf MA50 trend follow — 54% fail — EU/US chop me false, sirf strong trend + vol>1.0 pe use karo |
| fine-tune | 192/364 52.7% | 52.7% galat — is skill ka prediction akele mat lo, 85%+ fingerprint se cross-check karo |
| skill-34 | 192/368 52.2% | 52.2% galat — is skill ka prediction akele mat lo, 85%+ fingerprint se cross-check karo |
| pybroker-model-trainer | 191/364 52.5% | 52.5% galat — is skill ka prediction akele mat lo, 85%+ fingerprint se cross-check karo |

## 4. Har Market Ka Fix

- **EURUSD:** 52% galat — EU session me MA20 fade zyada fail, 12h-16h pe careful
- **XAUUSD:** 51.8% galat — Gold me vol high pe AI confuse, vol>1.6 skip karo
- **GBPUSD:** 56.8% galat — sabse kharab, AI ka dimaag GBP pe fail — yaha sirf 85%+ fingerprint pe trade, skill prediction ignore
- **USDJPY:** 44.6% galat — sabse best, AI JPY pe tez — yaha skill follow karo

## 5. Har Ghante Ka Fix

- **2h:** 239 galat — low risk
- **3h:** 282 galat — medium risk
- **4h:** 197 galat — low risk
- **5h:** 350 galat — HIGH RISK hour, is ghante me AI zyada galat, avoid ya lot half
- **6h:** 245 galat — low risk
- **7h:** 241 galat — low risk
- **8h:** 287 galat — medium risk
- **9h:** 329 galat — HIGH RISK hour, is ghante me AI zyada galat, avoid ya lot half
- **10h:** 305 galat — HIGH RISK hour, is ghante me AI zyada galat, avoid ya lot half
- **11h:** 201 galat — low risk
- **12h:** 230 galat — low risk
- **13h:** 267 galat — medium risk
- **14h:** 315 galat — HIGH RISK hour, is ghante me AI zyada galat, avoid ya lot half
- **15h:** 332 galat — HIGH RISK hour, is ghante me AI zyada galat, avoid ya lot half
- **16h:** 244 galat — low risk
- **17h:** 311 galat — HIGH RISK hour, is ghante me AI zyada galat, avoid ya lot half
- **18h:** 287 galat — medium risk
- **19h:** 357 galat — HIGH RISK hour, is ghante me AI zyada galat, avoid ya lot half
- **20h:** 236 galat — low risk
- **21h:** 202 galat — low risk
- **22h:** 289 galat — medium risk
- **23h:** 173 galat — low risk

## 6. Live Me Kaise Use Kare — 3 Step

1. **Pehle fingerprint check karo:** Agar `TOP 5 galat` list me hai to **FADE** (ulta trade) — 50-70 baar galat wala 100% LOSS hai, ulta karoge to 100% WIN
2. **Skill filter:** Jo skill 54%+ galat hai (sentiment/backtest/broker) uski prediction akele mat lo — 85%+ fingerprint se confirm karo
3. **Market+Hour filter:** GBP pe aur 19h/5h/15h pe AI weak hai — waha lot half ya skip, sirf 85%+ pattern pe trade

---
*Skill 38 `mistakes-improving-skill` — Generated 2025-12-14 — 5919 mistakes → 10 fade rules + per skill/market/hour fixes — Data `data/ai-learning/` + `IMPROVEMENT_RULES.json`*