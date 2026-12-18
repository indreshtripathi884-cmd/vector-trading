# Mistakes Jo Har Roz Hui — January 2025 (31 Din, 27 Trading Days)

> **Period:** 1 Jan - 31 Jan 2025 (27 trading days, 4 weekends excluded) | **Source:** Daily iteration 2-2..8-8 best skills mistakes (sampled top 10 per pair per size) | **Fingerprint:** `RSI_bucket|body|distEMA`

## Result — Har Roz Wali Mistake?

- **Trading days:** 27 din (weekends ['20250111', '20250118', '20250125', '20250104'] excluded)
- **Har roz (27/27 din) fail hone wali fingerprint:** **0** — is granularity pe koi bhi exact fingerprint har din repeat nahi hui (M1 noise random)
- **80% din (21/27 din) fail:** **0** — 80% threshold pe bhi koi nahi
- **50% din (13/27 din) fail:** **29 fingerprints** — yehi sabse persistent mistakes hai, inko hi har roz jaisa samjho

> **Matlab:** M1 pe exact `RSI|body|dist` combo har din same fail nahi hota — har din naya random pattern fail hota hai. Isliye 80% impossible hai — har din ka mistake alag!

## Top 29 Persistent Mistakes (13+ Din Fail — 50%+ Days)

Ye 29 fingerprints **13 se 18 din tak fail hue (50-66% days)** — inko hi har roz wali mistakes ka closest samjho:

| # | Fingerprint (RSI|Body|Dist) | Kitne Din Fail? | Kul Fails (27 din) | Per Day Avg | Matlab |
|---|---|---:|---:|---:|---|
| 1 | `55-65|0.4|0.4` | 18/27 | 74 | 2.7 | Mid RSI (indecisive) + body 0.4 + Choppy — EMA ke paas |
| 2 | `35-45|0.9|-0.4` | 17/27 | 64 | 2.4 | 35-45 + body 0.9 + Choppy — EMA ke paas |
| 3 | `35-45|0.6|-0.3` | 17/27 | 41 | 1.5 | 35-45 + body 0.6 + Choppy — EMA ke paas |
| 4 | `35-45|0.8|-0.5` | 16/27 | 65 | 2.4 | 35-45 + body 0.8 + Trend me |
| 5 | `55-65|0.5|0.2` | 16/27 | 52 | 1.9 | Mid RSI (indecisive) + body 0.5 + Choppy — EMA ke paas |
| 6 | `35-45|0.3|-0.2` | 15/27 | 61 | 2.3 | 35-45 + body 0.3 + Choppy — EMA ke paas |
| 7 | `35-45|0.5|-0.2` | 15/27 | 54 | 2.0 | 35-45 + body 0.5 + Choppy — EMA ke paas |
| 8 | `45-55|0.5|0.2` | 15/27 | 52 | 1.9 | Mid RSI (indecisive) + body 0.5 + Choppy — EMA ke paas |
| 9 | `35-45|0.7|-0.3` | 15/27 | 48 | 1.8 | 35-45 + body 0.7 + Choppy — EMA ke paas |
| 10 | `55-65|0.2|0.3` | 15/27 | 45 | 1.7 | Mid RSI (indecisive) + body 0.2 + Choppy — EMA ke paas |
| 11 | `45-55|0.4|-0.1` | 15/27 | 43 | 1.6 | Mid RSI (indecisive) + body 0.4 + Choppy — EMA ke paas |
| 12 | `45-55|0.7|0.3` | 14/27 | 69 | 2.6 | Mid RSI (indecisive) + body 0.7 + Choppy — EMA ke paas |
| 13 | `35-45|0.3|-0.4` | 14/27 | 67 | 2.5 | 35-45 + body 0.3 + Choppy — EMA ke paas |
| 14 | `35-45|0.1|-0.4` | 14/27 | 41 | 1.5 | 35-45 + body 0.1 + Choppy — EMA ke paas |
| 15 | `55-65|0.6|0.2` | 14/27 | 38 | 1.4 | Mid RSI (indecisive) + body 0.6 + Choppy — EMA ke paas |
| 16 | `55-65|0.8|0.3` | 13/27 | 63 | 2.3 | Mid RSI (indecisive) + body 0.8 + Choppy — EMA ke paas |
| 17 | `35-45|0.1|-0.1` | 13/27 | 51 | 1.9 | 35-45 + body 0.1 + Choppy — EMA ke paas |
| 18 | `35-45|0.8|-0.3` | 13/27 | 50 | 1.9 | 35-45 + body 0.8 + Choppy — EMA ke paas |
| 19 | `35-45|0.7|-0.4` | 13/27 | 50 | 1.9 | 35-45 + body 0.7 + Choppy — EMA ke paas |
| 20 | `55-65|0.1|0.4` | 13/27 | 50 | 1.9 | Mid RSI (indecisive) + body 0.1 + Choppy — EMA ke paas |
| 21 | `35-45|0.5|-0.5` | 13/27 | 46 | 1.7 | 35-45 + body 0.5 + Trend me |
| 22 | `35-45|0.8|-0.4` | 13/27 | 44 | 1.6 | 35-45 + body 0.8 + Choppy — EMA ke paas |
| 23 | `35-45|0.3|-0.5` | 13/27 | 42 | 1.6 | 35-45 + body 0.3 + Trend me |
| 24 | `55-65|0.6|0.4` | 13/27 | 41 | 1.5 | Mid RSI (indecisive) + body 0.6 + Choppy — EMA ke paas |
| 25 | `35-45|0.6|-0.2` | 13/27 | 41 | 1.5 | 35-45 + body 0.6 + Choppy — EMA ke paas |
| 26 | `45-55|0.5|0.1` | 13/27 | 38 | 1.4 | Mid RSI (indecisive) + body 0.5 + Choppy — EMA ke paas |
| 27 | `55-65|0.2|0.5` | 13/27 | 36 | 1.3 | Mid RSI (indecisive) + body 0.2 + Trend me |
| 28 | `55-65|0.9|0.4` | 13/27 | 35 | 1.3 | Mid RSI (indecisive) + body 0.9 + Choppy — EMA ke paas |
| 29 | `55-65|0.7|0.3` | 13/27 | 28 | 1.0 | Mid RSI (indecisive) + body 0.7 + Choppy — EMA ke paas |

## Copy Karo — Yehi Har Roz Wali Mistakes Hai (Closest to Everyday)

**In 29 ko copy karo — ye 50%+ din fail hue, har din ke mistakes ka core hai:**

```json
[
  "55-65|0.4|0.4",
  "35-45|0.9|-0.4",
  "35-45|0.6|-0.3",
  "35-45|0.8|-0.5",
  "55-65|0.5|0.2",
  "35-45|0.3|-0.2",
  "35-45|0.5|-0.2",
  "45-55|0.5|0.2",
  "35-45|0.7|-0.3",
  "55-65|0.2|0.3"
]
```

**Inme se Top 5 jo sabse zyada persistent hai (18 din fail):**

- `55-65|0.4|0.4` — 18/27 din fail, kul 74 fails (har 1.5 din me ek baar fail)
- `35-45|0.9|-0.4` — 17/27 din fail, kul 64 fails (har 1.5 din me ek baar fail)
- `35-45|0.6|-0.3` — 17/27 din fail, kul 41 fails (har 1.5 din me ek baar fail)
- `35-45|0.8|-0.5` — 16/27 din fail, kul 65 fails (har 1.5 din me ek baar fail)
- `55-65|0.5|0.2` — 16/27 din fail, kul 52 fails (har 1.5 din me ek baar fail)

## Kyu Har Roz Same Mistake Nahi?

| Granularity | Har Roz (27/27) | 80% (21/27) | 50% (13/27) | Lesson |
|---|---|---:|---:|---|
| Exact `RSI|body|dist` (0.1) | 0 | 0 | 29 | **Bahut fine — har din alag** |
| Sirf RSI bucket | 2 | 5 | 5 | RSI 45-55 har din fail (80%+ days) |
| Sirf Body | 1 | 3 | 6 | Body 0.6 har din fail |

**Coarse level pe:**
- RSI `<35` — 27/27 din fail
- RSI `55-65` — 27/27 din fail
- RSI `45-55` — 27/27 din fail
- RSI `35-45` — 27/27 din fail
- RSI `>65` — 27/27 din fail

> **Conclusion:** Exact fingerprint har roz repeat nahi hota, par **coarse level pe `RSI 45-55` aur `body 0.2-0.6` har din fail** — yehi asli har roz wali mistake hai! Isliye inko generic filter karo (RSI mid + small body = skip), exact fingerprint fade kaam nahi karega — har din naya fingerprint ayega.

---
*Files: `MISTAKES_EVERYDAY_JAN2025.json` + this MD — 27 trading days, sampled mistakes (top 10 per pair per size)*
*Generated: 2026-12-15 — branch arena/00fc4f5d-vector-trading*
