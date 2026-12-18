# Q BOT LIVE — AI Prediction

This project is the live AI Prediction interface. It is prediction-only: it does not connect to a broker, place trades, or execute orders.

## Production data flow

- The browser loads verified one-minute candles through the same-origin Vercel API proxy at `/api/backend`.
- The Vercel proxy forwards market and prediction requests to the Railway prediction API.
- Railway reads source-attributed market candles from Supabase. Higher chart intervals are aggregated from verified one-minute candles; sub-minute intervals are not fabricated.
- The chart displays the source and freshness state. If candles are missing or stale, the interface shows an unavailable/stale state and does not generate substitute prices.
- Predictions are requested from the backend using the validated 3, 5, 15, or 30-minute horizons. The backend requires a valid Supabase user session and an eligible source-matched model. A blocked request remains NO SIGNAL.
- Prediction history and outcomes are read from the backend database. The browser never settles an outcome using a locally simulated price.

## Sign in

Use the account control in the top-right of the live interface to create an account or sign in. Supabase Auth sessions are stored in browser local storage and refreshed with the rotating refresh token. The browser uses only the project's publishable key; service-role credentials remain on the Railway backend.

## Local React source

The editable React/TypeScript implementation is in this folder. Use Node.js 20.19+ and npm:

```sh
npm ci
npm test
npm run dev
```

To build the React source:

```sh
npm run build
npm run preview
```

The production Vercel project currently serves the repository-root `index.html` and serverless routes in `api/`. The React source is maintained alongside it and must preserve the same fail-closed rules: never add random price jitter, synthetic candles, or local settlement.

## Core source files

| Path | Purpose |
| --- | --- |
| `src/live/api.ts` | Same-origin Railway proxy client |
| `src/live/useLiveCandles.ts` | Verified candles, freshness and interval aggregation |
| `src/live/useLiveSignal.ts` | Backend prediction history and expiry display |
| `src/MarketChart.tsx` | Chart rendering |
| `src/Predictions.tsx` | Prediction controls and result display |
| `src/App.tsx` | Main application UI |
| `../index.html` | Current production static interface |
| `../../api/backend.js` | Allow-listed Railway API proxy |
| `../../api/config.js` | Public Supabase Auth client configuration only |
