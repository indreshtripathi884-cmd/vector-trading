# Same Candle Formation — Kitne Bar Bani, Kitne % Same Pattern Har Bar?

> Source: 2869 trades (33 skills × 100 = 3300 me se 431 skips hatake 2869, period Dec1-21 synthetic seed 13122025, TF best per skill 5m/10m). Formation fingerprint = TF + direction (UP/DOWN) + RSI bucket + vol bucket + body bucket + distMA20 bucket + session (ASIA/EU/US/OTHER) — bilkul same chart.

---

## 1. Total Kitni Unique Formations?

| Type | Unique Count | Matlab |
|------|--------------|--------|
| **Generic (same chart, skill ignore)** | **284** | 284 tarah ki candle banti hai — TF/Direct/RSI/vol/body/dist/session se define |
| **Skill-specific (same chart + same skill)** | **2693** | Har skill ka filter alag, isliye 2693 combos |

> Generic me skill ka naam hataya — sirf chart dekha. Skill-specific me skill ka filter bhi joda.

---

## 2. Same Formation 2 Se Kitne Tak Bani?

### Generic (skill ignore) — Asli chart repeat:

```
 2 bar bani: 58 formations => 116 trades
 3 bar bani:  8 formations =>  24 trades
 4 bar bani: 16 formations =>  64 trades
 5 bar bani:  9 formations =>  45 trades
 6 bar bani:  8 formations =>  48 trades
 7 bar bani:  7 formations =>  49 trades
 8 bar bani: 11 formations =>  88 trades
 9 bar bani:  6 formations =>  54 trades
10 bar bani:  6 formations =>  60 trades
11 bar bani:  7 formations =>  77 trades
12 bar bani:  3 formations =>  36 trades
13 bar bani:  4 formations =>  52 trades
14 bar bani:  1 formations =>  14 trades
15 bar bani:  5 formations =>  75 trades
17 bar bani:  2 formations =>  34 trades
18 bar bani:  5 formations =>  90 trades
19 bar bani:  7 formations => 133 trades
20 bar bani:  5 formations => 100 trades
21 bar bani:  7 formations => 147 trades
22 bar bani: 12 formations => 264 trades
23 bar bani:  6 formations => 138 trades
24 bar bani:  6 formations => 144 trades
25 bar bani: 13 formations => 325 trades
26 bar bani:  9 formations => 234 trades
27 bar bani:  3 formations =>  81 trades
43 bar bani:  2 formations =>  86 trades
44 bar bani:  1 formations =>  44 trades
47 bar bani:  3 formations => 141 trades
53 bar bani:  1 formations =>  53 trades  <-- MAX ek hi formation 53 bar bani
```

**Summary generic:**

- **1 bar bani (unique, repeat nahi): 53 formations (18.7%)** — kabhi repeat nahi hui
- **2+ bar bani (repeat): 231 formations (81.3%)** — 81% formations repeat hoti hai!
- **MAX repeat: 53 bar** — ek hi chart 53 bar bani: `('5','UP','55-65','1.0-1.3','>0.6 large','0.5 to 1.5','US')` — har bar **0/53 LOSS (0%)** — isko kabhi trade mat lo.

### Skill-specific (skill ka filter bhi count):

```
 1 bar: 2517 formations (93.5%)
 2 bar:  176 formations (6.5%)
 3+ bar:   0 formations (0%)
```

> Skill ka filter lagate hi repeat 6.5% hi bachti hai — matlab **same chart par alag skill alag direction deta hai**, isliye generic chart consistent hai par skill-specific nahi.

---

## 3. Kitne % Same Hi Pattern Har Bar Banaye?

### Generic chart (skill ignore) — 231 formations jo 2+ bar bani:

| Outcome | Count | % | Matlab |
|---------|-------|---|--------|
| **Har bar WIN (100% winrate)** | **102** | **44.2%** | Jitni bar bani, har bar win hua — **same pattern har bar kamyaab** |
| **Har bar LOSS (0% winrate)** | **120** | **51.9%** | Jitni bar bani, har bar loss hua — **same pattern har bar fail** |
| **Mixed (kabhi win kabhi loss)** | **9** | **3.9%** | Kabhi win kabhi loss — **pattern ka result alag** |

**Total SAME outcome har bar (win+loss): 222/231 = 96.1% — same pattern har bar same result diya**
**ALAG pattern (mixed): 9/231 = 3.9% — sirf 3.9% me result badla**

> **Matlab: Agar same chart 2+ bar bani, to 96.1% chance hai ki har bar same hi result milega (ya to har bar win, ya har bar loss). Sirf 3.9% me win/loss mix hota hai.**

### Skill-specific (skill ka filter joda) — 176 formations jo 2 bar bani:

| Outcome | Count | % |
|---------|-------|---|
| Har bar WIN | 12 | 6.8% |
| Har bar LOSS | 66 | 37.5% |
| Mixed | 98 | 55.7% |

**SAME outcome: 78/176 = 44.3%**
**ALAG pattern: 98/176 = 55.7%**

> Skill ka naam jodne pe **55.7% mixed** — matlab same chart par alag skill ne alag prediction diya to result palat gaya. **Isliye generic chart ko copy karo, skill ka filter hatake.**

---

## 4. Top ALWAYS-WIN (Har Bar Same Pattern Win Hua) — Copy Karo

**Generic — 27 bar tak har bar win:**

| # | Formation (TF, Dir, RSI, vol, body, dist, session) | Kitne bar bani | Win | Examples (dt) |
|---|----------------------------------------------------|----------------|-----|---------------|
| 1 | ('5','DOWN','45-55','<0.8','<0.2 doji','-1.5 to -0.5','US') | **27** | 27/27 100% | 2025-12-12 16:40 |
| 2 | ('5','UP','55-65','1.0-1.3','>0.6 large','0.5 to 1.5','ASIA') | **26** | 26/26 100% | 2025-12-04 05:00 |
| 3 | ('5','DOWN','35-45','<0.8','0.2-0.4','<-1.5','EU') | **26** | 26/26 100% | 2025-12-13 12:30 |
| 4 | ('5','UP','55-65','1.3-1.6','>0.6 large','>1.5','EU') | **26** | 26/26 100% | 2025-12-14 08:25 |
| 5 | ('5','UP','65-75','<0.8','>0.6 large','>1.5','OTHER') | **25** | 25/25 100% | **2025-12-01 22:20** (hamari #5) |
| 6 | ('5','UP','65-75','0.8-1.0','<0.2 doji','>1.5','US') | **25** | 25/25 100% | 2025-12-03 14:05 |
| 7 | ('5','UP','>75','<0.8','>0.6 large','>1.5','OTHER') | **25** | 25/25 100% | 2025-12-08 18:15 |
| 8 | ('5','UP','65-75','1.0-1.3','>0.6 large','>1.5','ASIA') | **25** | 25/25 100% | 2025-12-10 05:00 |
| 9 | ('5','DOWN','<35','<0.8','0.4-0.6','<-1.5','EU') | **25** | 25/25 100% | 2025-12-10 10:00 |
|10 | ('5','DOWN','35-45','1.0-1.3','>0.6 large','-0.5 to 0.5','EU') | **25** | 25/25 100% | 2025-12-19 07:35 |

> **In 102 formations ko copy karo — har bar win hua, 2 se 27 bar tak repeat.**

### Top ALWAYS-LOSS (Har Bar Loss — Kabhi Mat Lena)

| # | Formation | Kitne bar | Loss | Matlab |
|---|-----------|-----------|------|--------|
| 1 | ('5','UP','55-65','1.0-1.3','>0.6 large','0.5 to 1.5','US') | **53** | 0/53 0% | **Sabse zyada repeat par har bar loss — isko 100% avoid** |
| 2 | ('5','DOWN','35-45','>1.6','0.4-0.6','-1.5 to -0.5','US') | 47 | 0/47 0% | |
| 3 | ('5','DOWN','35-45','<0.8','>0.6 large','-1.5 to -0.5','EU') | 43 | 0/43 0% | |
| 4 | ('5','DOWN','45-55','<0.8','0.2-0.4','-1.5 to -0.5','OTHER') | 27 | 0/27 | |
| 5 | ('5','UP','45-55','1.3-1.6','0.4-0.6','>1.5','US') | 27 | 0/27 | |

> **120 formations har bar loss diya — inko blacklist karo.**

---

## 5. Final Answer — Tumhare Sawal Ka Hisab

**Q1: Same candle formation kitne hai?**
- **284 unique generic formations** — 284 tarah ki candle banti hai total data me.

**Q2: Same formation 2 se kitne tak bane?**
- **Min: 2 bar (58 formations)**
- **Max: 53 bar (1 formation 53 bar bani)**
- **Distribution: 2-27 tak har count pe 1-58 formations, 81.3% formations repeat hoti hai (231/284)**

**Q3: Kitne % same hi pattern har bar banaye, kitne % nahi?**
- **Generic (chart only): 96.1% SAME pattern har bar (222/231) — 44.2% har bar win + 51.9% har bar loss, 3.9% hi mixed (9/231)**
- **Skill-specific: 44.3% SAME, 55.7% ALAG — skill ka filter lagate hi result palat jata hai**

**Lesson:** **Chart ka pattern 96% consistent hai — same chart har bar same result deta hai. Skill ka filter 55% galat kar deta hai. Isliye generic chart ko copy karo, skill ka extra filter hatake.**

---

*Machine: `/tmp/same_formation_stats.json` + `/tmp/same_formation_output.txt` — 2869 trades, 284 unique, 231 repeat.*
