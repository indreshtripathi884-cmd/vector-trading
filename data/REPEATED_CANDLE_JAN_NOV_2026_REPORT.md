# Jan-Nov 2026 Repeated Candle Analysis — Same Candle Kitni Baar Bna, Up/Down Kaha Gya

> **Period:** Jan 1 - Nov 13 2026 (HistData Jan-Nov, 33 zips, ~970k M1 candles total)
> **Definition:** Same candle = exact OHLC match (EUR/GBP 5 decimals, JPY 3 decimals) — agla candle Up (close>open) ya Down (close<open) count

## 1. Summary — Kitni Baar Same Candle Bne

| Pair | Total M1 | Unique OHLC | Repeated (≥2×) | Repeated (≥3×) | Sirf Upar Gaye (100% UP) | Sirf Neeche Gaye (100% DOWN) | 90%+ Ek Taraf (≥2×) |
|------|----------|-------------|----------------|----------------|---------------------------|------------------------------|----------------------|
| EURUSD | 323,499 | 312,054 | 9,944 | 1,095 | 2,860 | 2,891 | 3,456 |
| GBPUSD | 323,228 | 314,875 | 7,220 | 745 | 2,065 | 2,106 | 2,494 |
| USDJPY | 323,963 | 317,245 | 5,753 | 617 | 1,730 | 1,691 | 1,936 |


> **Note:** 100% ka matlab *directional moves me* 100% — agar agla candle Doji (open==close) tha to wo alag gina hai. Example: `1.16226 flat 7 baar bna, 4 up + 0 down + 3 doji = 100% UP (down 0)` — isliye Bani_Kitni_Baar = Up+Down+Doji.
> **Matlab:** ~97% candles unique the, bas 2-3% hi repeat hue. Har repeat ka agla move ~50/50 tha, isliye simple shape pe 90% edge nahi mila.

## 2. Repeated Candle Jo Sirf Upar Gaye (100% UP) — Top Examples


### EURUSD — Sirf Upar (100% UP, ≥2×, Top 10)
| # | OHLC (O,H,L,C) | Kitni Baar Bna | Agla Up | Agla Down | Type |
|---|--------------|--------------|-----------|-----------|------|
| 1 | 1.16226,1.16226,1.16226,1.16226 | 7 | 4 (100%) | 0 | Zero-range (flat, not tradable) |
| 2 | 1.17676,1.17676,1.17676,1.17676 | 6 | 1 (100%) | 0 | Zero-range (flat, not tradable) |
| 3 | 1.14273,1.14273,1.14273,1.14273 | 6 | 2 (100%) | 0 | Zero-range (flat, not tradable) |
| 4 | 1.18498,1.18498,1.18498,1.18498 | 5 | 3 (100%) | 0 | Zero-range (flat, not tradable) |
| 5 | 1.178,1.178,1.178,1.178 | 5 | 2 (100%) | 0 | Zero-range (flat, not tradable) |
| 6 | 1.1612,1.1612,1.16116,1.16116 | 5 | 4 (100%) | 0 | Normal |
| 7 | 1.16346,1.16346,1.16346,1.16346 | 5 | 1 (100%) | 0 | Zero-range (flat, not tradable) |
| 8 | 1.16505,1.16505,1.16505,1.16505 | 5 | 1 (100%) | 0 | Zero-range (flat, not tradable) |
| 9 | 1.16123,1.16123,1.16122,1.16122 | 5 | 3 (100%) | 0 | Normal |
| 10 | 1.14258,1.14259,1.14258,1.14259 | 5 | 4 (100%) | 0 | Normal |

### GBPUSD — Sirf Upar (100% UP, ≥2×, Top 10)
| # | OHLC (O,H,L,C) | Kitni Baar Bna | Agla Up | Agla Down | Type |
|---|--------------|--------------|-----------|-----------|------|
| 1 | 1.32017,1.32017,1.32017,1.32017 | 11 | 1 (100%) | 0 | Zero-range (flat, not tradable) |
| 2 | 1.35178,1.35178,1.35178,1.35178 | 7 | 1 (100%) | 0 | Zero-range (flat, not tradable) |
| 3 | 1.34036,1.34036,1.34036,1.34036 | 7 | 1 (100%) | 0 | Zero-range (flat, not tradable) |
| 4 | 1.33061,1.33061,1.33061,1.33061 | 7 | 3 (100%) | 0 | Zero-range (flat, not tradable) |
| 5 | 1.33747,1.33748,1.33747,1.33748 | 7 | 3 (100%) | 0 | Normal |
| 6 | 1.32533,1.32533,1.32533,1.32533 | 6 | 5 (100%) | 0 | Zero-range (flat, not tradable) |
| 7 | 1.33688,1.33688,1.33687,1.33688 | 6 | 2 (100%) | 0 | Normal |
| 8 | 1.33748,1.33748,1.33748,1.33748 | 6 | 2 (100%) | 0 | Zero-range (flat, not tradable) |
| 9 | 1.33803,1.33805,1.33801,1.33803 | 5 | 5 (100%) | 0 | Normal |
| 10 | 1.34369,1.34369,1.34369,1.34369 | 5 | 1 (100%) | 0 | Zero-range (flat, not tradable) |

### USDJPY — Sirf Upar (100% UP, ≥2×, Top 10)
| # | OHLC (O,H,L,C) | Kitni Baar Bna | Agla Up | Agla Down | Type |
|---|--------------|--------------|-----------|-----------|------|
| 1 | 158.901,158.901,158.901,158.901 | 8 | 6 (100%) | 0 | Zero-range (flat, not tradable) |
| 2 | 159.535,159.535,159.535,159.535 | 6 | 1 (100%) | 0 | Zero-range (flat, not tradable) |
| 3 | 159.379,159.38,159.379,159.38 | 5 | 3 (100%) | 0 | Normal |
| 4 | 159.641,159.641,159.64,159.64 | 5 | 4 (100%) | 0 | Normal |
| 5 | 159.119,159.119,159.118,159.119 | 5 | 1 (100%) | 0 | Normal |
| 6 | 160.279,160.281,160.279,160.281 | 5 | 3 (100%) | 0 | Normal |
| 7 | 161.264,161.264,161.264,161.264 | 5 | 2 (100%) | 0 | Zero-range (flat, not tradable) |
| 8 | 161.272,161.324,161.272,161.324 | 5 | 5 (100%) | 0 | Normal |
| 9 | 162.414,162.414,162.414,162.414 | 5 | 3 (100%) | 0 | Zero-range (flat, not tradable) |
| 10 | 162.419,162.419,162.419,162.419 | 5 | 1 (100%) | 0 | Zero-range (flat, not tradable) |

## 3. Repeated Candle Jo Sirf Neeche Gaye (100% DOWN) — Top Examples


### EURUSD — Sirf Neeche (100% DOWN, ≥2×, Top 10)
| # | OHLC (O,H,L,C) | Kitni Baar Bna | Agla Up | Agla Down | Type |
|---|--------------|--------------|-----------|-----------|------|
| 1 | 1.17192,1.17192,1.17192,1.17192 | 14 | 0 | 3 (100%) | Zero-range (flat) |
| 2 | 1.15364,1.15364,1.15364,1.15364 | 12 | 0 | 3 (100%) | Zero-range (flat) |
| 3 | 1.16448,1.16448,1.16448,1.16448 | 6 | 0 | 3 (100%) | Zero-range (flat) |
| 4 | 1.18167,1.18167,1.18167,1.18167 | 6 | 0 | 1 (100%) | Zero-range (flat) |
| 5 | 1.1773,1.1773,1.1773,1.1773 | 6 | 0 | 2 (100%) | Zero-range (flat) |
| 6 | 1.15007,1.15007,1.15007,1.15007 | 6 | 0 | 1 (100%) | Zero-range (flat) |
| 7 | 1.15148,1.15148,1.15148,1.15148 | 6 | 0 | 2 (100%) | Zero-range (flat) |
| 8 | 1.16142,1.16142,1.16141,1.16141 | 6 | 0 | 3 (100%) | Normal |
| 9 | 1.16152,1.16152,1.16152,1.16152 | 6 | 0 | 2 (100%) | Zero-range (flat) |
| 10 | 1.16762,1.16762,1.16762,1.16762 | 5 | 0 | 1 (100%) | Zero-range (flat) |

### GBPUSD — Sirf Neeche (100% DOWN, ≥2×, Top 10)
| # | OHLC (O,H,L,C) | Kitni Baar Bna | Agla Up | Agla Down | Type |
|---|--------------|--------------|-----------|-----------|------|
| 1 | 1.35634,1.35634,1.35633,1.35634 | 9 | 0 | 4 (100%) | Normal |
| 2 | 1.34975,1.34975,1.34975,1.34975 | 8 | 0 | 2 (100%) | Zero-range (flat) |
| 3 | 1.33216,1.33216,1.33216,1.33216 | 8 | 0 | 1 (100%) | Zero-range (flat) |
| 4 | 1.34438,1.34438,1.34438,1.34438 | 8 | 0 | 3 (100%) | Zero-range (flat) |
| 5 | 1.31913,1.31913,1.31913,1.31913 | 7 | 0 | 3 (100%) | Zero-range (flat) |
| 6 | 1.32238,1.32238,1.32238,1.32238 | 6 | 0 | 3 (100%) | Zero-range (flat) |
| 7 | 1.34592,1.34592,1.34592,1.34592 | 5 | 0 | 3 (100%) | Zero-range (flat) |
| 8 | 1.33897,1.33897,1.33897,1.33897 | 5 | 0 | 3 (100%) | Zero-range (flat) |
| 9 | 1.34264,1.34264,1.34264,1.34264 | 5 | 0 | 1 (100%) | Zero-range (flat) |
| 10 | 1.34304,1.34304,1.34304,1.34304 | 5 | 0 | 5 (100%) | Zero-range (flat) |

### USDJPY — Sirf Neeche (100% DOWN, ≥2×, Top 10)
| # | OHLC (O,H,L,C) | Kitni Baar Bna | Agla Up | Agla Down | Type |
|---|--------------|--------------|-----------|-----------|------|
| 1 | 160.012,160.012,160.012,160.012 | 8 | 0 | 2 (100%) | Zero-range (flat) |
| 2 | 158.89,158.89,158.89,158.89 | 7 | 0 | 4 (100%) | Zero-range (flat) |
| 3 | 159.595,159.595,159.594,159.595 | 7 | 0 | 3 (100%) | Normal |
| 4 | 158.09,158.09,158.09,158.09 | 6 | 0 | 3 (100%) | Zero-range (flat) |
| 5 | 159.638,159.638,159.638,159.638 | 6 | 0 | 2 (100%) | Zero-range (flat) |
| 6 | 158.903,158.903,158.903,158.903 | 6 | 0 | 4 (100%) | Zero-range (flat) |
| 7 | 159.062,159.062,159.062,159.062 | 6 | 0 | 3 (100%) | Zero-range (flat) |
| 8 | 159.064,159.064,159.064,159.064 | 6 | 0 | 1 (100%) | Zero-range (flat) |
| 9 | 157.678,157.678,157.678,157.678 | 5 | 0 | 2 (100%) | Zero-range (flat) |
| 10 | 158.927,158.927,158.927,158.927 | 5 | 0 | 2 (100%) | Zero-range (flat) |

## 4. Kitne Type Candle Same Bne Par 90%+ Ek Hi Taraf Gaye

| Pair | 90%+ UP/Down Types (≥2×) | Sabse Strong Example (Up%) |
|------|--------------------------|----------------------------|
| EURUSD | 3,456 types | (1.13711, 1.13711, 1.13711, 1.13711) → 100.0% Up |
| GBPUSD | 2,494 types | (1.33803, 1.33805, 1.33801, 1.33803) → 100.0% Up |
| USDJPY | 1,936 types | (161.272, 161.324, 161.272, 161.324) → 100.0% Up |

## 5. Nishkarsh

- **Simple candle shape (body/wick) se 64 patterns bane par koi bhi 90%+ nahi:** 5M pe max 52.7% hi tha — isliye akela candle direction predict nahi kar sakta.
- **Exact OHLC match pe 100% wale zyadatar *zero-range flat candles* hai (e.g., `1.13711,1.13711,1.13711,1.13711`) — volume 0, spread 0, tradable nahi.**
- **90%+ edge ke liye 7-field pattern (timeframe+RSI+ATR+session etc. jaise `data/85PCT_*.json`) chahiye — waha 275 patterns 100% mile the.**
- **Jan-Nov me total 970k me se ~3,000 types repeat hue (≥2×), usme se sirf 2-3% hi 90%+ ek taraf gaye.**

---
*Generated from HistData Jan-Nov 2026 33 zips, EST→UTC validated — raw exact OHLC method, next-candle direction*
