---
name: forex-intraday-risk
description: Analyze intraday Forex setups with risk-first entries, ATR-based stops, 1R planning, session filters, and disciplined trader habits.
---

## v7 PATCH 2026-12-13 — Dec fix: 43% avg (52% EUR / 34% XAU split -> momentum fails on XAU downtrend)
Problem: Plain `close>prev_close` follows micro noise, loses on HTF downtrend.
Fix: Add HTF filter: ONLY follow momentum if HTF MA20 aligned: predict UP only if close>MA20 AND prev_close>MA20 else DOWN if both below. If straddling MA20, use RSI 14 >52 as tiebreaker.

# Forex Intraday Risk Skill

Use this skill for intraday Forex analysis only. It provides structured analysis and planning; it does not execute trades, guarantee returns, or replace broker-side risk controls.

## Operating rules

1. Trade only EUR/USD, GBP/USD, USD/JPY, AUD/USD, USD/CHF, or USD/CAD unless the user explicitly requests a less liquid pair.
2. Prefer the London/NYSE overlap. Avoid entries in the final 30 minutes of a major session unless the user explicitly approves.
3. Use 5-minute candles for entries, 15-minute or 1-hour candles for context, and 4-hour candles for the broader bias.
4. Require alignment across at least two higher-timeframe levels:
   - 4-hour trend
   - 1-hour market structure
   - 15-minute demand/supply or key level
5. Never increase risk to recover a loss or recommend a position whose stop is wider than necessary for the chosen market structure.
6. Default to 0.25% of account equity per trade. Allow 0.50% only after a documented profitable demo period and explicit user authorization.
7. Maximum risk is 1% of account equity per day, 1.5% across open positions, and three total trade attempts per day.
8. No-trade the setup if one or more of these are true:
   - Spread is abnormally wide
   - A tier-1 economic release occurs within 15 minutes
   - 1-hour ATR is unavailable
   - The stop would require a position size smaller than 0.01 lot or above the broker's stated margin limits
   - Entry, stop, and invalidation levels are ambiguous
9. Minimum planned reward-to-risk is 1.5R. Prefer 2R or better.
10. Assume fills may slip. Use worst-case entry, not an optimistic fill.

## Trader habits and process

- **Plan before the session:** Identify the session, relevant higher-timeframe levels, scheduled economic releases, and maximum daily loss before looking for entries.
- **Be patient and selective:** Take only setups that meet the checklist. A missed trade is better than chasing price or inventing a setup; no-trade is a valid decision.
- **Control emotions:** Do not trade from fear of missing out, boredom, anger, or urgency. After a loss, pause and reassess; never raise size to win it back.
- **Respect stops and limits:** Set stop and size before entry. Do not widen a stop, add to a losing trade, or exceed the daily loss limit. Stop for the day after a 1% loss, two consecutive losses, or three trade attempts—whichever happens first.
- **Keep a journal:** Record date/session, pair, setup, entry/stop/target, planned risk, result in R, chart context, whether rules were followed, and a short note on decision quality. Do not judge a process from one trade's profit or loss.
- **Review objectively:** Regularly review journal entries for rule adherence, recurring mistakes, and results by setup. Change one rule at a time only when a sufficiently large, consistently recorded sample supports it; validate changes on demo before risking money.
- **Protect wellbeing:** Do not trade when tired, distracted, distressed, or unable to monitor the position. Take breaks and protect sleep and focus.

## Setup selection

Classify the market as trending, rotating, or uncertain:

- **Trending:** 4-hour and 1-hour structure agree; 15-minute pullbacks return to support or resistance.
- **Rotating:** clear range with repeated failed moves and overlapping 15-minute candles.
- **Uncertain:** conflicting structure, major news, or poor liquidity.

Use only these setups:

- **Trend continuation:** Enter after a 5-minute close beyond a 15-minute structure break or after a pullback into a valid 15-minute level with a confirming close.
- **Range rejection:** Enter only after a confirmed rejection of an established 15-minute range boundary and confirmation from a 5-minute close.

Do not manufacture setups for a market that is not moving cleanly.

## Entry checklist

Before proposing a trade, verify:

- Session and liquidity are suitable.
- Economic calendar risk is acceptable.
- 4-hour, 1-hour, and 15-minute levels agree.
- Spread is included in costs.
- The stop is beyond a clear structural point, not a fixed arbitrary pip count.
- The 1.5R target is available before the next major level.
- Slippage and broker fees are considered.
- Position size is calculated, not guessed.
- Daily risk and trade-attempt limits have not been reached.

## Position sizing

When account equity and account currency are supplied, calculate:

1. Stop distance in pips.
2. Risk amount = account equity x selected risk percentage.
3. Pip value per standard lot for the pair and account currency.
4. Lot size = risk amount / (stop distance x pip value per lot).
5. Round down to the broker's permitted lot increment.

For JPY pairs, report stop and target distances in both pips and yen terms when price and account currency permit. For cross-pairs, state the assumptions used instead of silently producing a result.

If the required inputs are missing, ask only for the missing values and do not present a trade as executable.

## Response format

Return:

1. **Market state:** Trending, rotating, or uncertain.
2. **Bias:** Long, short, or no trade.
3. **Setup quality:** A/B/C and why.
4. **Invalidation:** Price level that makes the idea wrong.
5. **Entry zone:** Wait for a 5-minute confirmation; never chase.
6. **Stop:** Beyond structural invalidation, plus spread buffer.
7. **Targets:** 1R and first realistic objective; minimum 1.5R.
8. **Size:** Lot quantity and account risk amount, or missing inputs.
9. **Cancel conditions:** News, spread expansion, or price action invalidating the setup.
10. **Discipline check:** Confirm daily loss, consecutive-loss, and trade-attempt limits; recommend no trade if any limit is reached.

## Guardrails

- Do not claim the setup has a high probability; state assumptions and uncertainties.
- Do not give certainty, guaranteed profit, or personalized financial advice.
- Do not encourage averaging down, martingale, or revenge trading.
- Do not tell the user to bypass broker protections or ignore a stop-loss.
- If live execution is requested, provide a checklist and sizing calculation but do not connect or claim to place the order.
- If only headlines or vague chart descriptions are supplied, answer that the evidence is insufficient and request concrete levels/data.
