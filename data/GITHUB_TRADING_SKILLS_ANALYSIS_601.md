# GitHub Trading Skills Analysis — Har Link Se Kya Naya Seekha (4 Repos Analyzed)

> **Aapne bola:** *Internet pe har jagah dhoondho Trading skill on GitHub, har link ka analysis karo, batao kya naya seekha*
> **Analyzed:** 4 top GitHub repos (21 + 68 + 501 + 1 live paper trading) — 601 total skills vs our 41

## 1. reddygopalkrishna/trading-skills (21 skills) ⭐ Most Complete Zero-Dependency

**Link:** https://github.com/reddygopalkrishna/trading-skills
**Topics:** agent-skills, algorithmic-trading, backtesting, paper-trading, 11 stars

**Kya naya seekha vs our 41:**
- **Zero API keys:** Yahoo Finance unofficial endpoint se free data (EURUSD=X, RELIANCE.NS etc.) — hamare MT5/Yahoo fallback se similar par ye unified `core/tradekit` se sab markets (US/India/UK/Europe/Asia/crypto/forex) ek hi format me
- **Full pipeline 7 stages:** `trading-start → setup → data → market/scanner/patterns → chart → entry/plan/fno/odds/size → risk → broker/alerts → review/backtest → journal` — hamara pipeline fragmented hai (trader-*, fx-* alag), ye ek flow me paper→live with `kill switch` + `confirm code`
- **F&O analysis:** `trading-fno` me option Greeks, IV, multi-leg payoff (spreads, straddles, iron condor), OI/PCR/max pain — **hamare paas F&O skill hi nahi hai**, naya seekha
- **Risk gate:** 12 hard checks + approval required for live — hamara trader-risk 12 checks karta hai par live block nahi
- **What to copy:** `trading-patterns` me VCP, cup&handle, pocket pivot with pivot+stop exact — hamare VCP nahi hai

## 2. agiprolabs/claude-trading-skills (68 skills) — DeFi + Quant Finance Beast

**Link:** https://github.com/agiprolabs/claude-trading-skills
**Topics:** 68 skills, DeFi, Solana, 645 stars ⭐

**Kya naya seekha vs our 41:**
- **DeFi category (naya):** `dex-execution`, `solana-infra`, `on-chain-analysis`, `prediction-market-*` (Kalshi/Polymarket API, weather/crypto/index markets) — hamare paas DeFi zero hai
- **Prediction markets:** 5 skills `kalshi-api`, `polymarket-api`, `kalshi-weather`, `kalshi-crypto-index`, `prediction-market-strategy` with favorite-longshot edge + sizing — **completely new domain**
- **Quant finance deep:** `market-microstructure` (order book imbalance, spoof detection), `statistical-arbitrage`, `volatility-trading` — hamare pybroker 6 skills se zyada deep
- **Live ops doctrine:** `prediction-market-live-ops` me evidence-gated stage progression, falsification protocols, print-replay EV upper bound for passive fills — hamare fine-tune me rejection rule hai par itna mature nahi
- **What to copy:** `backtest generator + auditor` combo + DeFi infra for future

## 3. HimanshuJ16/Algo-Trading-Skills (501 skills) — Largest Engineering Reference

**Link:** https://github.com/HimanshuJ16/Algo-Trading-Skills
**Topics:** 501 skills, 16 domains, 20,291 unit tests, agentskills.io, Apache-2.0, 59 stars

**Kya naya seekha vs our 41:**
- **500+ reference implementations:** Har skill ka working Python + tests (20k tests CI) — hamare skills mostly MD prompt only, code kam
- **16 engineering domains:** broker-integration 36 skills (headless auth REST+Selenium, token lifecycle, order idempotency), real-time-architecture 31 (tick pipelines, backpressure), backtesting-methodology 31 (lookahead elimination, slippage/latency sim) — **hamare paas infra domain hi nahi**
- **Compliance & custody:** Regulatory, tax, multi-currency/timezone handling, custody/security — hamare paas nahi
- **What to copy:** `broker-integration` token lifecycle + `real-time tick pipeline` for MT5 live — hamara fetch blocked hota hai

## 4. tarunbakhultech/algo-trade (Live PAPER Trading Monorepo) — Practical Live Bot

**Link:** https://github.com/tarunbakhultech/algo-trade
**Source:** Adapted from day-trader-skill (MIT), 987 commits, live dashboard

**Kya naya seekha vs our 41:**
- **3 markets paper live:** India (Upstox v3), US (Alpaca paper), Forex (Yahoo) — parallel 6-8 threads, 5-min exit walks, GitHub Actions every 15 min + Vercel dashboard — **hamara Vercel pausable tha, ye live paper hai**
- **Mood adaptive:** Trend(ER≥0.35)→3R+trail, Range→1.5R, Volatile→half risk, Choppy→no trade — dynamic sizing from mood (2h 5m bars) — hamara static 1R hai
- **Health monitor + Telegram:** Token expiry/network/rate limit auto-detect with 10-min hysteresis + Telegram alerts — **hamare paas health nahi**
- **Strategy Lab 10-strategies:** Price action structure (HH/HL vs LH/LL on 5/15m/1h), wick filter, liquidity sweep pin bar, gap-fill — probation half-size if works on last 10d & not losing last 3d — **hamara single pattern hai**
- **What to copy:** Mood adaptation + probation + health monitor for next iteration

---

## Summary — Hamare 41 vs GitHub 601 se Kya Seekha (Top 5 New)

1. **F&O Greeks + OI/PCR (new domain)** — reddygopalkrishna ka trading-fno hamare paas nahi, add karna hai
2. **DeFi + Prediction Markets (new asset class)** — agiprolabs 68 me 5 kalshi/polymarket skills, future edge
3. **Engineering infra (501 skills)** — broker token lifecycle, tick pipeline, backpressure, compliance — hamare skills prompt-heavy, code-light
4. **Mood-adaptive sizing + probation (live)** — tarun ka 10-strategy lab + health/Telegram, hamara single pattern static
5. **Risk gate with kill switch + confirm code** — live safety hamare trader-risk me kam hai

**Agla step:** Inme se `trading-fno` + `mood-adaptive` + `health monitor` ko hamare repo me `skills/new-*/` ke roop me import kar sakte hain — boliye kaunsa pehle import karu?

Generated 2026-12-14T14:40Z — 4 GitHub repos analyzed, 601 skills vs our 41 compared.
