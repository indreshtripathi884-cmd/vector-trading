# Q-Bot authenticated-data and freshness audit — 2026-12-14

## Scope and release status

This work is Q-Bot-only. The separate Vektor screens, Railway backend, and `api/backend.js` were left unchanged; the Q-Bot page no longer calls that Railway proxy. Its data path is now intended to be Supabase Auth → the existing JWT-protected, read-only `fx-client` Edge Function → stored FX rows.

The root `index.html`, `web/index.html`, and `source/Q-bot.html` are the same packed Q-Bot artifact. At this audit revision they have SHA-256 `e965aa007012053f6dbb4b93735a4d7e57689d33218059fc091914cca951a86c` and are 206,359 bytes. The changes are committed and pushed on `arena/68a4bff4-vector-trading`, but not deployed. Vercel rejected the preview deployment request with HTTP 402 because the project had exceeded its 100 API deployments/day limit; it reported that deployment creation can be retried after 24 hours. No alternate deployment path was used. The then-current production page remains an older deployment and is not evidence that this branch shipped.

## Authenticated read path

- The existing Vercel project has `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY` environment entries. Their values are not copied into source or documentation.
- `api/supabase-config.js` returns only the HTTPS Supabase project URL, a validated publishable/anon key, and a display-entitlement boolean. It refuses service/secret keys. The Twelve Data display entitlement is false unless `QBOT_MARKET_DISPLAY_LICENSED=true` is deliberately configured.
- `source/site/supabase-auth.js` implements password sign-in, session-only storage, token refresh, sign-out, and a GET-only allowlist for `status`, `market`, `history`, and `analytics` on `fx-client`. Passwords are not persisted. No account creation, prediction write, broker call, or trade request is exposed.
- The active `fx-client` Edge Function verifies a real Supabase user JWT before using its service credential internally. Its read-only `status` and `market` response contracts are covered by local tests. The function’s `status` contract reports `engine_active:false` and “INFERENCE UNVERIFIED.”
- The current Supabase Auth configuration enables email/password, but its configured redirect URL is for the separate Vektor site. Password sign-in does not need a redirect. This UI does not add a signup or email-link flow.
- **A live authenticated success response has not yet been verified:** no user session was available to this agent. Tests exercise the sign-in/refresh/read contract with mocks; they do not prove a real account can sign in or that `fx-client` accepts that account.

## Freshness and poller diagnosis

At database time `2026-12-14 06:28:12 UTC`, a read-only query returned:

- `fx_candles` EUR/USD / Twelve Data rows: 43,884;
- newest stored candle: `2026-12-14 06:26:00 UTC`;
- age: about 132.6 seconds;
- `fx_system_readiness.market_data`: `STALE`;
- `active_models`: 0; `prediction_engine`: `NOT READY`; `one_month_coverage`: `NOT READY`.

The SQL definition of `fx_system_readiness()` marks data `FRESH` only while the newest candle is within two minutes. The scheduled poller is active and its recent jobs/HTTP calls succeeded, but the deployed `fx-poll` code accepts any valid, closed candle in the preceding ten-minute window (`t >= cutoff - 10 minutes`) and returns `STORED`; it does not enforce the two-minute readiness SLA on the newest returned bar. Thus a successful poll means the response was stored, not that the series is fresh. The observed newest bar was about 12 seconds beyond the freshness threshold. Do not loosen the threshold to make that delayed feed appear fresh.

The Railway `/health` route is a separate service and was not suitable for this Q-Bot path: its SiftingIO bar was stale and its TwelveData provider was unverified. Q-Bot no longer uses it to validate Supabase candles.

## Fail-closed display and inference rules

- The Supabase adapter requires the authenticated status response to say `FRESH`, requires its newest UTC timestamp to exactly match the latest candle, and retains the existing symbol, source-label, OHLC, range, timestamp, freshness, and price-band checks.
- Prices labeled `Twelve Data` / `TwelveData` are withheld unless the Vercel-side display entitlement flag is explicitly enabled. The account’s applicable display rights were not verified, so the default remains blocked.
- When the freshness gate fails, the UI shows the stored candle age/status but no price or chart; the research scan stays disabled.
- Even if market data becomes fresh, no production prediction is available: the database reports zero active models and the Edge Function reports inference unverified / engine inactive. The UI must continue to show that blocker, not synthesize or imply a live signal.
- The optional historical-pattern scan remains on-demand research only. It exposes no probability or performance claim and creates no prediction or trade.

## Verification performed

- `node --test tests/test_qbot_market_data.js tests/test_qbot_no_synthetic_ui.js tests/test_qbot_app_boot.js tests/test_qbot_auth.js` — 24 tests passed.
- JavaScript syntax checks for `app.js`, `market-data.js`, `supabase-auth.js`, and `api/supabase-config.js` — passed.
- `python -m py_compile source/pack.py`, HTML parsing, packed-file equality, and `git diff --check` — passed.
- The tests include auth/config key-safety checks, mocked password sign-in and refresh, GET-only route allowlisting, stale-candle blocking, Twelve Data display-entitlement blocking, and no-synthetic-UI checks.
- No real user sign-in, live authenticated `fx-client` request, browser interaction, Supabase function deployment, database write, or trade was performed. The full Python suite was not run (`pytest` is unavailable in this environment).

## Remaining blockers

1. A user must sign in on the deployed Q-Bot to verify the live authenticated read path.
2. The Twelve Data stream observed here is about two minutes behind the freshness SLA, and its Q-Bot display rights are unverified. Until a compliant, sufficiently fresh feed is available, Q-Bot will withhold its price/chart.
3. Production inference is not deployed or verified. No forecast should be shown until there is an active, source-matched, validated model.
