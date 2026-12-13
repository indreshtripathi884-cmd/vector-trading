# Q-BOT SKILLS — Complete A-to-Z Index

**29 skills · 172 files · 41,687 lines · 2.5 MB — nothing omitted.**

Every skill below is included in full inside `Q-BOT-Skills-COMPLETE.zip`,
with its original directory structure preserved. This document is the
readable index; the zip is the source of truth.

_Generated 2026-12-13 from `.claude/skills/`._

---

## Contents

| # | Skill | Files | Lines | What it does |
|---|---|---:|---:|---|
| 1 | `smc-analyst` | 35 | 7790 | Smart Money Concepts (SMC / ICT) market analysis for any stock, crypto or forex pair (e.g. AAPL, BTCUSDT, EURUSD, XAUUSD). Use when the user asks for SMC or ICT analysis, a top-down multi-timeframe read, market structure (BOS, CHoCH), liquidity sweeps, order blocks, fair value gaps, supply and demand, premium/discount, or a trade setup with entry, stop loss, targets and hedging. Produces a stage-b |
| 2 | `forex-intraday-risk` | 1 | 107 | Analyze intraday Forex setups with risk-first entries, ATR-based stops, 1R planning, session filters, and disciplined trader habits. |
| 3 | `fx-alerts` | 2 | 253 | 24/5 Forex, Gold & Oil Session Clock, Live MT5 Quotes & One-Shot Alerts. Knows global 24/5 market hours (Sun 22:00 UTC to Fri 22:00 UTC) and active Sydney, Asia, London, New York sessions and London-NY overlap. Reads live MT5 Bid/Ask/Spread (read-only) with Yahoo Finance fallback, saves quotes to fx_trader/prices.json, and fires one-shot alerts for price levels, stops, targets, spread spikes, and  |
| 4 | `fx-budget` | 3 | 227 | Forex, Gold & Oil Lot-Size Manager. Reads account balance & leverage from read-only MT5 (or fx_trader/config.json) and exact pip/tick values for FX, XAUUSD, and Oil to compute exact MT5 lot size (0.01 step) constrained by max risk %, max USD loss, margin cap, and max lots, writing fx_trader/orders.json. Use when the user asks "what lot size", "size this gold trade", "how many lots", or right after |
| 5 | `fx-entry` | 2 | 191 | Forex, Gold & Oil Long/Short Entry Timer. Monitors 1m, 5m, or 15m closed candles for confirmed Long or Short breakouts of the Asia, London, or New York session range, or a custom price level, writing fx_trader/entry.json for /fx-exit. Never places orders. Use when the user asks "check entry on XAUUSD", "did EURUSD break out", "watch oil for a short/long", or after /fx-scanner. |
| 6 | `fx-exit` | 2 | 240 | Pip-Accurate Long & Short Exit Planner for Forex, Gold & Oil. Sets Stop Loss (range-mid, range-edge, pips:X, price:X, pct:X, or atr:K) and Take Profit (1R, 1.5R, 2R, 3R, pips:X, or price:X) with automatic instrument precision (5 digits FX, 3 digits JPY, 2 digits Gold/Oil), rounding stops away from entry, and writing fx_trader/plan.json. Use when the user asks "set stop and target", "plan exit", "c |
| 7 | `fx-news` | 2 | 178 | Macro, Forex, Gold & Oil News Monitor. Fetches live macro pulse (DXY Dollar Index, US 10-Year Yield, Gold, WTI Oil, EURUSD) and breaking Yahoo Finance headlines tagged for Central Banks (Fed/ECB/BoE/BoJ), CPI/NFP, OPEC/Oil, Gold safe-haven drivers, and geopolitics, showing only unseen items. Use when the user asks "what's moving gold", "why is oil moving", "macro news", "forex news today", "DXY ch |
| 8 | `fx-risk` | 2 | 216 | Forex, Gold & Oil Risk & Spread Gate. Validates proposed MT5 orders against 24/5 market hours, Stop-Loss geometry, live MT5 spread vs stop distance, max USD loss per trade, minimum R:R, daily loss limit, max trades per day, and margin cap. Prints PASS or BLOCK and saves verdicts to fx_trader/state/risk.json. Use before /fx-ticket, always. |
| 9 | `fx-scanner` | 2 | 317 | Forex, Gold & Oil Market Scanner. Scans Forex pairs, XAUUSD (Gold), XAGUSD, and Crude Oil (WTI/Brent) using read-only MetaTrader 5 or Yahoo Finance data. Detects Long and Short daily setups (20-day breakout/breakdown, bull/bear flags, MA20 reclaim/loss, RSI oversold/overbought) and Asia, London, or New York session range breakouts on 5-minute bars, writing fx_trader/watchlist.json. Use when the us |
| 10 | `fx-sentiment` | 1 | 29 | Research trader sentiment and competing market narratives on the public web for FX, gold and oil. Use for crowd views, shifts in expectations, trade ideas sourced from forums or social posts, or a market setup whose thesis depends on public expectations. Arabic triggers include معنويات السوق، مزاج المتداولين، ابحث في المنتديات، وتوصية من آراء المتداولين. |
| 11 | `fx-ticket` | 2 | 159 | Read-Only MT5 Manual Order Ticket & Trade Journal. Displays ready-to-enter MetaTrader 5 order tickets (Symbol, BUY/SELL, Lots, Entry, SL, TP) ONLY after /fx-risk issues PASS, and syncs open MT5 positions and closed deals in strictly read-only mode. Never places or modifies orders on MT5. Use when the user asks "show my ticket", "prepare MT5 order", "sync MT5 positions", or after /fx-risk passes. |
| 12 | `fx-timemachine` | 2 | 297 | Forex, Gold & Oil Time Machine. Replays every possible outcome of a Long or Short trade plan 10,000 times from the instrument's own last 60 days of 5-minute bars (at the same UTC time-of-day) plus historical session backtesting. Reports Target-first vs Stop-first probabilities, Average R, and an honest edge verdict, writing fx_trader/timemachine.json. Use when the user asks "run the time machine", |
| 13 | `trader-alerts` | 2 | 388 | Forex Price Alerts. Arms price, stop, target, time, pip-move and spread alerts on MetaTrader 5 quotes; `--from-plan` adds the plan's stop, target and flat-by time in one command. `check --execute` can close the position when an alert fires. Use when the user says "alert me at", "watch this level", "tell me when it hits the stop", "flatten at the close", or while a position is open. |
| 14 | `trader-backtest` | 2 | 315 | Forex walk-forward backtest on MetaTrader 5 history. Replays the live rules day by day: the five daily setups and their short mirrors from completed D1 bars, the session opening-range breakout, the same stop/target arithmetic, the same lot sizing, the entry window and the daily trade/loss caps. Reports win rate, net, profit factor, expectancy in R, drawdown, equity curve and breakdowns by symbol a |
| 15 | `trader-broker` | 2 | 895 | Autonomous Forex Broker for MetaTrader 5. Runs the full pipeline with no per-order confirmation: scan, news, entry, exit, Time Machine, size, risk, execute, journal. Also shows the account, positions and orders, closes or flattens positions, and syncs closed trades. On a live account it refuses without --allow-live. Use when the user says "trade autonomously", "run the bot", "execute", "open the t |
| 16 | `trader-budget` | 2 | 252 | Forex Budget Manager. Turns a plan into lots: how many lots put exactly the max loss per trade at risk at the stop, inside the margin cap, the max order and the free-margin buffer. Uses the broker's own order_calc_profit and order_calc_margin, so JPY crosses and cross pairs come out right. Writes trader/orders.json. Use when the user says "how big", "position size", "how many lots", "risk 1%", "si |
| 17 | `trader-entry` | 2 | 376 | Forex Entry Timer. Watches a session's opening range bar by bar and reports the first completed M5 close beyond it, long above the range high and short below the range low, or a break of a price level you name. Reads trader/scan.json and writes trader/entry.json. Use when the user says "is it triggering", "wait for the breakout", "watch EURUSD", "did London break", or between /trader-scanner and / |
| 18 | `trader-exit` | 2 | 286 | Forex Exit Planner. Sets the stop and the target before the entry: the stop can be the opening-range midpoint, its low or high, a price, a pip distance, a percentage or an ATR multiple, and the target is an R multiple or a price. Mirrors every rule for shorts and writes trader/plan.json. Use when the user says "where is my stop", "set a target", "plan the exit", "1R", "2R", "ATR stop", or between  |
| 19 | `trader-journal` | 2 | 286 | Forex Trade Journal. Pulls every closed position from MetaTrader 5 deal history into trader/journal.jsonl, attaches the agent's plan (setup, risk, confidence, Time Machine odds) by position ticket, and reports win rate, profit factor, expectancy in R, drawdown, Sharpe per trade, streaks and the breakdown by symbol, setup and session. Also lists the agent's decision log and exports CSV. Use when th |
| 20 | `trader-news` | 2 | 374 | Forex News Monitor. Reads free public FX news RSS feeds (ForexLive, FXStreet, DailyFX), tags every headline with the currencies it mentions and an impact level from the events that move FX (rate decisions, CPI, NFP, GDP, PMIs, central-bank speakers), and writes trader/news.json. Use when the user asks "what is moving the dollar", "any news on the euro", "is there event risk today", "check the news |
| 21 | `trader-risk` | 2 | 208 | Forex Risk Manager. Checks every proposed order against the account and the risk rules in lots, pips, margin and dollars: max loss per trade, daily loss, trades per day, orders per day, reward:risk, required stop, entry window, spread, margin cap, free-margin buffer, duplicates, market hours and the terminal's algo-trading switch. Writes PASS or BLOCK with the reason to trader/state/risk.json. Use |
| 22 | `trader-scanner` | 2 | 448 | Forex Chart Scanner. Scans the configured currency pairs for setups on MetaTrader 5 data: 20-day breakout/breakdown, bull/bear flag, reclaim or rejection of the 20-day average, oversold/overbought RSI, and the session opening-range breakout or breakdown on M5 bars. Writes trader/universe.json and trader/scan.json for trader-entry and trader-broker. Use when the user says "scan the market", "find m |
| 23 | `trader-timemachine` | 2 | 432 | Forex Time Machine. Replays a planned trade before any money is risked: 10,000 Monte Carlo paths drawn from the pair's own M5 returns at the same time of day over the last 60 sessions, plus the exact rule re-run on every past session where it fired. Reports target-first, stop-first, still-open, expectancy in R and a verdict. Use when the user says "what are the odds", "replay this trade", "backtes |
| 24 | `pybroker-indicator-creator` | 13 | 4325 | Write, register, and debug PyBroker indicators using the bundled PyBroker wiki references generated from the local docs. Use when an agent needs to write custom indicator functions with pybroker.indicator, vectorize indicator logic with NumPy and Numba @njit kernels, wrap third-party technical analysis libraries such as TA-Lib, pandas-ta, ta, tulipy, or finta, use the built-in indicator factories  |
| 25 | `pybroker-model-trainer` | 13 | 4179 | Register, train, wire, and debug machine learning models for PyBroker backtests using the bundled PyBroker wiki references generated from the local docs. Use when an agent needs to register a model with pybroker.model, write train_fn/predict_fn code for scikit-learn, XGBoost, LightGBM, CatBoost, PyTorch, Keras, statsmodels (ARIMA/SARIMAX), or arch models, build ensembles or regime models, run walk |
| 26 | `pybroker-multi-interval` | 13 | 4348 | Build, wire, and debug multi-timeframe PyBroker strategies using the bundled PyBroker wiki references generated from the local docs. Use when an agent needs to trade a base timeframe with confirmation from coarser weekly or monthly bars, compress bars into higher time intervals, declare compressed bars with the intervals parameter of add_execution, read completed higher-timeframe bars with ctx.int |
| 27 | `pybroker-optimize` | 13 | 4106 | Tune PyBroker strategy hyperparameters with Optuna-backed search using the bundled PyBroker wiki references generated from the local docs. Use when an agent needs to declare tunable values with pybroker.hyperparam, run Strategy.optimize with grid, TPE, or random samplers, choose n_trials, direction, train_size, or seed, write score functions over TestResult metrics, wire hyperparams into indicator |
| 28 | `pybroker-rotational-trading` | 13 | 3969 | Build ranked-signal and rotational PyBroker strategies using the bundled PyBroker wiki references generated from the local docs. Use when an agent needs to rank symbols with ctx.long_score or ctx.short_score, cap positions with Strategy.set_max_long_positions or set_max_short_positions, rotate a portfolio into its top-ranked symbols with Strategy.enable_rotation and a worst_rank_held hold band, wr |
| 29 | `pybroker-strategy-creator` | 29 | 6496 | Create, adapt, review, and debug PyBroker algorithmic trading strategy and backtest code using the bundled PyBroker wiki references generated from the local docs. Use when an agent needs to turn trading rules into PyBroker Strategy/ExecContext logic, add indicators, models, stops, ranking, rotation, position sizing, rebalancing, custom data sources, walkforward analysis, bootstrap metrics, paramet |
| | **TOTAL** | **172** | **41687** | |

---

## By group

### 🧠 SMC / Smart Money

**`smc-analyst`** — 35 files, 7790 lines

> Smart Money Concepts (SMC / ICT) market analysis for any stock, crypto or forex pair (e.g. AAPL, BTCUSDT, EURUSD, XAUUSD). Use when the user asks for SMC or ICT analysis, a top-down multi-timeframe read, market structure (BOS, CHoCH), liquidity sweeps, order blocks, fair value gaps, supply and demand, premium/discount, or a trade setup with entry, stop loss, targets and hedging. Produces a stage-b

```
smc-analyst/SKILL.md
smc-analyst/assets/dashboard/app.js
smc-analyst/assets/dashboard/index.html
smc-analyst/assets/dashboard/navigation.js
smc-analyst/assets/dashboard/overlays.js
smc-analyst/assets/dashboard/styles.css
smc-analyst/assets/dashboard/vendor/LIGHTWEIGHT-CHARTS-LICENSE.txt
smc-analyst/assets/dashboard/vendor/lightweight-charts.standalone.production.js
smc-analyst/config.default.json
smc-analyst/references/output-format.md
smc-analyst/references/smc-methodology.md
smc-analyst/references/symbols.md
smc-analyst/references/top-down-workflow.md
smc-analyst/references/trade-plan-rules.md
smc-analyst/scripts/analyze.py
smc-analyst/scripts/requirements.txt
smc-analyst/scripts/serve.py
smc-analyst/scripts/setup.py
smc-analyst/scripts/smc/__init__.py
smc-analyst/scripts/smc/common.py
smc-analyst/scripts/smc/config.py
smc-analyst/scripts/smc/data.py
smc-analyst/scripts/smc/feeds.py
smc-analyst/scripts/smc/indicators.py
smc-analyst/scripts/smc/inducement.py
smc-analyst/scripts/smc/liquidity.py
smc-analyst/scripts/smc/mtf.py
smc-analyst/scripts/smc/pd_array.py
smc-analyst/scripts/smc/schema.py
smc-analyst/scripts/smc/sessions.py
smc-analyst/scripts/smc/signal.py
smc-analyst/scripts/smc/structure.py
smc-analyst/scripts/smc/swings.py
smc-analyst/scripts/smc/tracker.py
smc-analyst/scripts/smc/zones.py
```

### 🛡️ Risk (Priority-0)

**`forex-intraday-risk`** — 1 files, 107 lines

> Analyze intraday Forex setups with risk-first entries, ATR-based stops, 1R planning, session filters, and disciplined trader habits.

```
forex-intraday-risk/SKILL.md
```

### fx-* — Forex ops

**`fx-alerts`** — 2 files, 253 lines

> 24/5 Forex, Gold & Oil Session Clock, Live MT5 Quotes & One-Shot Alerts. Knows global 24/5 market hours (Sun 22:00 UTC to Fri 22:00 UTC) and active Sydney, Asia, London, New York sessions and London-NY overlap. Reads live MT5 Bid/Ask/Spread (read-only) with Yahoo Finance fallback, saves quotes to fx_trader/prices.json, and fires one-shot alerts for price levels, stops, targets, spread spikes, and 

```
fx-alerts/SKILL.md
fx-alerts/alerts.py
```

**`fx-budget`** — 3 files, 227 lines

> Forex, Gold & Oil Lot-Size Manager. Reads account balance & leverage from read-only MT5 (or fx_trader/config.json) and exact pip/tick values for FX, XAUUSD, and Oil to compute exact MT5 lot size (0.01 step) constrained by max risk %, max USD loss, margin cap, and max lots, writing fx_trader/orders.json. Use when the user asks "what lot size", "size this gold trade", "how many lots", or right after

```
fx-budget/SKILL.md
fx-budget/config.example.json
fx-budget/size.py
```

**`fx-entry`** — 2 files, 191 lines

> Forex, Gold & Oil Long/Short Entry Timer. Monitors 1m, 5m, or 15m closed candles for confirmed Long or Short breakouts of the Asia, London, or New York session range, or a custom price level, writing fx_trader/entry.json for /fx-exit. Never places orders. Use when the user asks "check entry on XAUUSD", "did EURUSD break out", "watch oil for a short/long", or after /fx-scanner.

```
fx-entry/SKILL.md
fx-entry/entry.py
```

**`fx-exit`** — 2 files, 240 lines

> Pip-Accurate Long & Short Exit Planner for Forex, Gold & Oil. Sets Stop Loss (range-mid, range-edge, pips:X, price:X, pct:X, or atr:K) and Take Profit (1R, 1.5R, 2R, 3R, pips:X, or price:X) with automatic instrument precision (5 digits FX, 3 digits JPY, 2 digits Gold/Oil), rounding stops away from entry, and writing fx_trader/plan.json. Use when the user asks "set stop and target", "plan exit", "c

```
fx-exit/SKILL.md
fx-exit/exit.py
```

**`fx-news`** — 2 files, 178 lines

> Macro, Forex, Gold & Oil News Monitor. Fetches live macro pulse (DXY Dollar Index, US 10-Year Yield, Gold, WTI Oil, EURUSD) and breaking Yahoo Finance headlines tagged for Central Banks (Fed/ECB/BoE/BoJ), CPI/NFP, OPEC/Oil, Gold safe-haven drivers, and geopolitics, showing only unseen items. Use when the user asks "what's moving gold", "why is oil moving", "macro news", "forex news today", "DXY ch

```
fx-news/SKILL.md
fx-news/news.py
```

**`fx-risk`** — 2 files, 216 lines

> Forex, Gold & Oil Risk & Spread Gate. Validates proposed MT5 orders against 24/5 market hours, Stop-Loss geometry, live MT5 spread vs stop distance, max USD loss per trade, minimum R:R, daily loss limit, max trades per day, and margin cap. Prints PASS or BLOCK and saves verdicts to fx_trader/state/risk.json. Use before /fx-ticket, always.

```
fx-risk/SKILL.md
fx-risk/check.py
```

**`fx-scanner`** — 2 files, 317 lines

> Forex, Gold & Oil Market Scanner. Scans Forex pairs, XAUUSD (Gold), XAGUSD, and Crude Oil (WTI/Brent) using read-only MetaTrader 5 or Yahoo Finance data. Detects Long and Short daily setups (20-day breakout/breakdown, bull/bear flags, MA20 reclaim/loss, RSI oversold/overbought) and Asia, London, or New York session range breakouts on 5-minute bars, writing fx_trader/watchlist.json. Use when the us

```
fx-scanner/SKILL.md
fx-scanner/scan.py
```

**`fx-sentiment`** — 1 files, 29 lines

> Research trader sentiment and competing market narratives on the public web for FX, gold and oil. Use for crowd views, shifts in expectations, trade ideas sourced from forums or social posts, or a market setup whose thesis depends on public expectations. Arabic triggers include معنويات السوق، مزاج المتداولين، ابحث في المنتديات، وتوصية من آراء المتداولين.

```
fx-sentiment/SKILL.md
```

**`fx-ticket`** — 2 files, 159 lines

> Read-Only MT5 Manual Order Ticket & Trade Journal. Displays ready-to-enter MetaTrader 5 order tickets (Symbol, BUY/SELL, Lots, Entry, SL, TP) ONLY after /fx-risk issues PASS, and syncs open MT5 positions and closed deals in strictly read-only mode. Never places or modifies orders on MT5. Use when the user asks "show my ticket", "prepare MT5 order", "sync MT5 positions", or after /fx-risk passes.

```
fx-ticket/SKILL.md
fx-ticket/ticket.py
```

**`fx-timemachine`** — 2 files, 297 lines

> Forex, Gold & Oil Time Machine. Replays every possible outcome of a Long or Short trade plan 10,000 times from the instrument's own last 60 days of 5-minute bars (at the same UTC time-of-day) plus historical session backtesting. Reports Target-first vs Stop-first probabilities, Average R, and an honest edge verdict, writing fx_trader/timemachine.json. Use when the user asks "run the time machine",

```
fx-timemachine/SKILL.md
fx-timemachine/timemachine.py
```

### trader-* — MT5 pipeline

**`trader-alerts`** — 2 files, 388 lines

> Forex Price Alerts. Arms price, stop, target, time, pip-move and spread alerts on MetaTrader 5 quotes; `--from-plan` adds the plan's stop, target and flat-by time in one command. `check --execute` can close the position when an alert fires. Use when the user says "alert me at", "watch this level", "tell me when it hits the stop", "flatten at the close", or while a position is open.

```
trader-alerts/SKILL.md
trader-alerts/alerts.py
```

**`trader-backtest`** — 2 files, 315 lines

> Forex walk-forward backtest on MetaTrader 5 history. Replays the live rules day by day: the five daily setups and their short mirrors from completed D1 bars, the session opening-range breakout, the same stop/target arithmetic, the same lot sizing, the entry window and the daily trade/loss caps. Reports win rate, net, profit factor, expectancy in R, drawdown, equity curve and breakdowns by symbol a

```
trader-backtest/SKILL.md
trader-backtest/backtest.py
```

**`trader-broker`** — 2 files, 895 lines

> Autonomous Forex Broker for MetaTrader 5. Runs the full pipeline with no per-order confirmation: scan, news, entry, exit, Time Machine, size, risk, execute, journal. Also shows the account, positions and orders, closes or flattens positions, and syncs closed trades. On a live account it refuses without --allow-live. Use when the user says "trade autonomously", "run the bot", "execute", "open the t

```
trader-broker/SKILL.md
trader-broker/broker.py
```

**`trader-budget`** — 2 files, 252 lines

> Forex Budget Manager. Turns a plan into lots: how many lots put exactly the max loss per trade at risk at the stop, inside the margin cap, the max order and the free-margin buffer. Uses the broker's own order_calc_profit and order_calc_margin, so JPY crosses and cross pairs come out right. Writes trader/orders.json. Use when the user says "how big", "position size", "how many lots", "risk 1%", "si

```
trader-budget/SKILL.md
trader-budget/size.py
```

**`trader-entry`** — 2 files, 376 lines

> Forex Entry Timer. Watches a session's opening range bar by bar and reports the first completed M5 close beyond it, long above the range high and short below the range low, or a break of a price level you name. Reads trader/scan.json and writes trader/entry.json. Use when the user says "is it triggering", "wait for the breakout", "watch EURUSD", "did London break", or between /trader-scanner and /

```
trader-entry/SKILL.md
trader-entry/entry.py
```

**`trader-exit`** — 2 files, 286 lines

> Forex Exit Planner. Sets the stop and the target before the entry: the stop can be the opening-range midpoint, its low or high, a price, a pip distance, a percentage or an ATR multiple, and the target is an R multiple or a price. Mirrors every rule for shorts and writes trader/plan.json. Use when the user says "where is my stop", "set a target", "plan the exit", "1R", "2R", "ATR stop", or between 

```
trader-exit/SKILL.md
trader-exit/exit.py
```

**`trader-journal`** — 2 files, 286 lines

> Forex Trade Journal. Pulls every closed position from MetaTrader 5 deal history into trader/journal.jsonl, attaches the agent's plan (setup, risk, confidence, Time Machine odds) by position ticket, and reports win rate, profit factor, expectancy in R, drawdown, Sharpe per trade, streaks and the breakdown by symbol, setup and session. Also lists the agent's decision log and exports CSV. Use when th

```
trader-journal/SKILL.md
trader-journal/journal.py
```

**`trader-news`** — 2 files, 374 lines

> Forex News Monitor. Reads free public FX news RSS feeds (ForexLive, FXStreet, DailyFX), tags every headline with the currencies it mentions and an impact level from the events that move FX (rate decisions, CPI, NFP, GDP, PMIs, central-bank speakers), and writes trader/news.json. Use when the user asks "what is moving the dollar", "any news on the euro", "is there event risk today", "check the news

```
trader-news/SKILL.md
trader-news/news.py
```

**`trader-risk`** — 2 files, 208 lines

> Forex Risk Manager. Checks every proposed order against the account and the risk rules in lots, pips, margin and dollars: max loss per trade, daily loss, trades per day, orders per day, reward:risk, required stop, entry window, spread, margin cap, free-margin buffer, duplicates, market hours and the terminal's algo-trading switch. Writes PASS or BLOCK with the reason to trader/state/risk.json. Use

```
trader-risk/SKILL.md
trader-risk/check.py
```

**`trader-scanner`** — 2 files, 448 lines

> Forex Chart Scanner. Scans the configured currency pairs for setups on MetaTrader 5 data: 20-day breakout/breakdown, bull/bear flag, reclaim or rejection of the 20-day average, oversold/overbought RSI, and the session opening-range breakout or breakdown on M5 bars. Writes trader/universe.json and trader/scan.json for trader-entry and trader-broker. Use when the user says "scan the market", "find m

```
trader-scanner/SKILL.md
trader-scanner/scan.py
```

**`trader-timemachine`** — 2 files, 432 lines

> Forex Time Machine. Replays a planned trade before any money is risked: 10,000 Monte Carlo paths drawn from the pair's own M5 returns at the same time of day over the last 60 sessions, plus the exact rule re-run on every past session where it fired. Reports target-first, stop-first, still-open, expectancy in R and a verdict. Use when the user says "what are the odds", "replay this trade", "backtes

```
trader-timemachine/SKILL.md
trader-timemachine/timemachine.py
```

### pybroker-* — Backtest engine

**`pybroker-indicator-creator`** — 13 files, 4325 lines

> Write, register, and debug PyBroker indicators using the bundled PyBroker wiki references generated from the local docs. Use when an agent needs to write custom indicator functions with pybroker.indicator, vectorize indicator logic with NumPy and Numba @njit kernels, wrap third-party technical analysis libraries such as TA-Lib, pandas-ta, ta, tulipy, or finta, use the built-in indicator factories 

```
pybroker-indicator-creator/SKILL.md
pybroker-indicator-creator/agents/openai.yaml
pybroker-indicator-creator/assets/indicator_template.py
pybroker-indicator-creator/references/api-public-surface.md
pybroker-indicator-creator/references/indicator-patterns.md
pybroker-indicator-creator/references/pybroker_context.pyi
pybroker-indicator-creator/references/pybroker_model.pyi
pybroker-indicator-creator/references/pybroker_strategy.pyi
pybroker-indicator-creator/references/pybroker_types.pyi
pybroker-indicator-creator/references/wiki-05-writing-indicators.md
pybroker-indicator-creator/references/wiki-11-configuring-parallelization.md
pybroker-indicator-creator/references/wiki-15-multiple-time-intervals.md
pybroker-indicator-creator/references/wiki-index.md
```

**`pybroker-model-trainer`** — 13 files, 4179 lines

> Register, train, wire, and debug machine learning models for PyBroker backtests using the bundled PyBroker wiki references generated from the local docs. Use when an agent needs to register a model with pybroker.model, write train_fn/predict_fn code for scikit-learn, XGBoost, LightGBM, CatBoost, PyTorch, Keras, statsmodels (ARIMA/SARIMAX), or arch models, build ensembles or regime models, run walk

```
pybroker-model-trainer/SKILL.md
pybroker-model-trainer/agents/openai.yaml
pybroker-model-trainer/assets/model_training_template.py
pybroker-model-trainer/references/api-public-surface.md
pybroker-model-trainer/references/model-training-patterns.md
pybroker-model-trainer/references/pybroker_context.pyi
pybroker-model-trainer/references/pybroker_model.pyi
pybroker-model-trainer/references/pybroker_strategy.pyi
pybroker-model-trainer/references/pybroker_types.pyi
pybroker-model-trainer/references/wiki-06-training-a-model.md
pybroker-model-trainer/references/wiki-16-time-series-models.md
pybroker-model-trainer/references/wiki-17-multi-symbol-models.md
pybroker-model-trainer/references/wiki-index.md
```

**`pybroker-multi-interval`** — 13 files, 4348 lines

> Build, wire, and debug multi-timeframe PyBroker strategies using the bundled PyBroker wiki references generated from the local docs. Use when an agent needs to trade a base timeframe with confirmation from coarser weekly or monthly bars, compress bars into higher time intervals, declare compressed bars with the intervals parameter of add_execution, read completed higher-timeframe bars with ctx.int

```
pybroker-multi-interval/SKILL.md
pybroker-multi-interval/agents/openai.yaml
pybroker-multi-interval/assets/multi_interval_template.py
pybroker-multi-interval/references/api-public-surface.md
pybroker-multi-interval/references/multi-interval-patterns.md
pybroker-multi-interval/references/pybroker_context.pyi
pybroker-multi-interval/references/pybroker_model.pyi
pybroker-multi-interval/references/pybroker_strategy.pyi
pybroker-multi-interval/references/pybroker_types.pyi
pybroker-multi-interval/references/wiki-05-writing-indicators.md
pybroker-multi-interval/references/wiki-06-training-a-model.md
pybroker-multi-interval/references/wiki-15-multiple-time-intervals.md
pybroker-multi-interval/references/wiki-index.md
```

**`pybroker-optimize`** — 13 files, 4106 lines

> Tune PyBroker strategy hyperparameters with Optuna-backed search using the bundled PyBroker wiki references generated from the local docs. Use when an agent needs to declare tunable values with pybroker.hyperparam, run Strategy.optimize with grid, TPE, or random samplers, choose n_trials, direction, train_size, or seed, write score functions over TestResult metrics, wire hyperparams into indicator

```
pybroker-optimize/SKILL.md
pybroker-optimize/agents/openai.yaml
pybroker-optimize/assets/optimize_template.py
pybroker-optimize/references/api-public-surface.md
pybroker-optimize/references/optimization-patterns.md
pybroker-optimize/references/pybroker_context.pyi
pybroker-optimize/references/pybroker_model.pyi
pybroker-optimize/references/pybroker_strategy.pyi
pybroker-optimize/references/pybroker_types.pyi
pybroker-optimize/references/wiki-03-evaluating-with-bootstrap-metrics.md
pybroker-optimize/references/wiki-11-configuring-parallelization.md
pybroker-optimize/references/wiki-12-parameter-optimization.md
pybroker-optimize/references/wiki-index.md
```

**`pybroker-rotational-trading`** — 13 files, 3969 lines

> Build ranked-signal and rotational PyBroker strategies using the bundled PyBroker wiki references generated from the local docs. Use when an agent needs to rank symbols with ctx.long_score or ctx.short_score, cap positions with Strategy.set_max_long_positions or set_max_short_positions, rotate a portfolio into its top-ranked symbols with Strategy.enable_rotation and a worst_rank_held hold band, wr

```
pybroker-rotational-trading/SKILL.md
pybroker-rotational-trading/agents/openai.yaml
pybroker-rotational-trading/assets/rotation_template.py
pybroker-rotational-trading/references/api-public-surface.md
pybroker-rotational-trading/references/pybroker_context.pyi
pybroker-rotational-trading/references/pybroker_model.pyi
pybroker-rotational-trading/references/pybroker_strategy.pyi
pybroker-rotational-trading/references/pybroker_types.pyi
pybroker-rotational-trading/references/rotational-patterns.md
pybroker-rotational-trading/references/wiki-04-ranking-long-and-short-signals.md
pybroker-rotational-trading/references/wiki-10-rotational-trading.md
pybroker-rotational-trading/references/wiki-18-dynamic-symbol-selection.md
pybroker-rotational-trading/references/wiki-index.md
```

**`pybroker-strategy-creator`** — 29 files, 6496 lines

> Create, adapt, review, and debug PyBroker algorithmic trading strategy and backtest code using the bundled PyBroker wiki references generated from the local docs. Use when an agent needs to turn trading rules into PyBroker Strategy/ExecContext logic, add indicators, models, stops, ranking, rotation, position sizing, rebalancing, custom data sources, walkforward analysis, bootstrap metrics, paramet

```
pybroker-strategy-creator/SKILL.md
pybroker-strategy-creator/agents/openai.yaml
pybroker-strategy-creator/assets/strategy_template.py
pybroker-strategy-creator/references/api-public-surface.md
pybroker-strategy-creator/references/pybroker-patterns.md
pybroker-strategy-creator/references/pybroker_context.pyi
pybroker-strategy-creator/references/pybroker_model.pyi
pybroker-strategy-creator/references/pybroker_strategy.pyi
pybroker-strategy-creator/references/pybroker_types.pyi
pybroker-strategy-creator/references/wiki-01-getting-started-with-data-sources.md
pybroker-strategy-creator/references/wiki-02-backtesting-a-strategy.md
pybroker-strategy-creator/references/wiki-03-evaluating-with-bootstrap-metrics.md
pybroker-strategy-creator/references/wiki-04-ranking-long-and-short-signals.md
pybroker-strategy-creator/references/wiki-05-writing-indicators.md
pybroker-strategy-creator/references/wiki-06-training-a-model.md
pybroker-strategy-creator/references/wiki-07-creating-a-custom-data-source.md
pybroker-strategy-creator/references/wiki-08-applying-stops.md
pybroker-strategy-creator/references/wiki-09-rebalancing-positions.md
pybroker-strategy-creator/references/wiki-10-rotational-trading.md
pybroker-strategy-creator/references/wiki-11-configuring-parallelization.md
pybroker-strategy-creator/references/wiki-12-parameter-optimization.md
pybroker-strategy-creator/references/wiki-13-margin-trading.md
pybroker-strategy-creator/references/wiki-14-modeling-slippage.md
pybroker-strategy-creator/references/wiki-15-multiple-time-intervals.md
pybroker-strategy-creator/references/wiki-16-time-series-models.md
pybroker-strategy-creator/references/wiki-17-multi-symbol-models.md
pybroker-strategy-creator/references/wiki-18-dynamic-symbol-selection.md
pybroker-strategy-creator/references/wiki-faqs.md
pybroker-strategy-creator/references/wiki-index.md
```

---

## Verification

```bash
# after unzipping:
find Q-BOT-Skills-COMPLETE -type f | wc -l   # -> 172
ls Q-BOT-Skills-COMPLETE | wc -l              # -> 29
```

Each skill directory contains a `SKILL.md` with its full instructions.
`smc-analyst` (35 files) and `pybroker-strategy-creator` (29 files) are
multi-file packages; the rest are 1–3 files each.

## Provenance

Skills were selected from 15 repos catalogued in
`COMPLETE_FOREX_MASTER_KNOWLEDGE_BASE.md` (291 unique skills found,
~35 judged relevant to a forex app, 29 installed). The other 262 were
deliberately not installed — 229 are US-equities/options alpha skills.
