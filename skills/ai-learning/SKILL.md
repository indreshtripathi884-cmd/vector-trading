---
name: ai-learning
description: AI Sikhne Ke Liye Galtiyan — har skill ne kaha kya socha aur kaha pura galat hua, 5919 mistakes (51.3% of 11535), per skill/market/hour/fingerprint lesson ke saath. AI ko sikhane ka dataset.
version: 1.0.0
---

# AI Learning — Kaha Galti Hui, Kya Socha, Prediction Pura Galat Kyu Hua

> **User:** *“Yrr tum in data ko aesa rakho ki Ai sikh sake, Ki usne Kaha Kaha kya socha aur usseey glti ho gayi, aur prediction pura tarah glat ho gaya”*  
> **Data:** 21 din Dec1-21, 30000×1m →6001×5m, 33 skills ×11535 executed → **5919 galat (51.3%)** — har galat me thought + lesson

## 0. Summary

| Metric | Count | Rate |
|--------|-------|------|
| Total trades | 11535 | 100% |
| Sahi | 5616 | 48.7% |
| **Galat — pura galat** | **5919** | **51.3%** |
| FALSE_UP (UP bola DOWN gaya) | 3061 | 51.7% of galat |
| FALSE_DOWN | 2858 | 48.3% |

**By market:** GBP 1636/2878 **56.8% galat** (sabse zyada bewakoof) | EUR 1496/2879 52% | XAU 1495/2884 51.8% | JPY 1292/2894 **44.6%** (sabse kam)

**Files:**
- `references/AI_MISTAKES_4markets.json` (4.8MB, 5919 entries) — har galat trade ka full context
- `references/AI_MISTAKES_summary.json` (24K) — by skill/market/hour/fingerprint
- `references/AI_LEARNING_MISTAKES_NOTE.md` (112L) — analysis + sikhne ke rules
- `data/ai-learning/` — same copies for training pipeline

---

## 1. Entry Format — AI Kaise Sikhega

```json
{
  "market": "EURUSD",
  "skill": "pybroker-rotational-trading",
  "datetime": "2025-12-05 14:25:00+00:00",
  "predicted": "UP",
  "actual": "DOWN",
  "error_type": "FALSE_UP",
  "price": 1.08123, "next_price": 1.08091, "price_change_pct": -0.03,
  "features": {"rsi": 54.2, "vol_bar": 1.2, "body_ratio": 0.65, "dist_ma20": 0.8, "hour": 14},
  "fingerprint": "('5', 'UP', '45-55', '1.0-1.3', '>0.6 large', '0.5 to 1.5', 'US')",
  "thought": "6-bar return momentum — upar gaya to UP socha",
  "lesson": "AI ne UP socha par DOWN gaya (-0.03%) — is fingerprint par UP kabhi nahi jeetta, FADE karo"
}
```

**Training:** Input = market+skill+features+fingerprint+thought → Label = actual (opposite of predicted) — AI ko sikhana hai ki ye fingerprint par uska socha galat hai

---

## 2. Top Galat Jagah — Kaha AI Hamesha Galat Socha

| Fingerprint | Galat baar | Thought → Sach |
|-------------|------------|----------------|
| `('5','DOWN','<35','1.0-1.3','>0.6 large','<-1.5','EU')` | **70×** | DOWN socha → UP gaya — isko hamesha FADE |
| `('5','DOWN','<35','<0.8','0.2-0.4','-1.5 to -0.5','OTHER')` | **69×** | DOWN → UP |
| `('5','UP','55-65','1.0-1.3','>0.6 large','0.5 to 1.5','US')` | **53×** | UP → DOWN |
| `('5','DOWN','35-45','1.0-1.3','>0.6 large','-1.5 to -0.5','EU')` | 54× | DOWN → UP |

**Hour:** 19h 357 galat, 5h 350, 15h 332 — raat + US open me AI sabse zyada galat

**Skill:** rotational 200 galat, fx-sentiment/smc/backtest 197 galat — top 5 me

---

## 3. Sikhne Ke 3 Rule

1. **Fingerprint dekho, skill nahi:** Jo fingerprint 70× galat, chahe koi skill bole, hamesha opposite karo
2. **GBP se bacho, JPY pe bharosa:** GBP 56.8% galat vs JPY 44.6% — JPY me AI ka dimaag tez
3. **FALSE_UP vs FALSE_DOWN alag sikhao:** UP galat (3061) thoda zyada — iska pattern alag hai

---

*Generated 2025-12-14 — 5919 mistakes /11535 — Data 4.8MB — Skill ai-learning*
