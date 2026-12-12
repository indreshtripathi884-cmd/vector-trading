# Q bot — By Qpoxy

A responsive forex chart and timed-signal interface. **For the ready-to-open app, use `Q-bot.html` in the extracted `Q-bot` folder, not the development `index.html`.** A server, internet connection and Node.js are not required to run the portable HTML. The illustrated Hinglish guide is `Q-bot-Features.pdf`; the written feature list is `FEATURES.txt`.

This interface uses **paused, illustrative market snapshots**. Quotes and candle data stay fixed. Time advances only for the signal countdown and progress. The account figures and baseline results are examples, not verified performance. There is no live market feed, broker, external model API, payment system or trade execution. Target and stop levels are display references, not orders.

## Quick start for developers

This folder contains the editable React and TypeScript project. Use Node.js 20.19+ and npm. Run these commands from the directory containing `package.json`:

```sh
npm ci
npm test
npm run dev
```

To produce a fresh portable file:

```sh
npm run build
npm run preview
```

`npm run build` type-checks the source, creates the static hosting entry `dist/index.html`, embeds license notices and exports an identical `Q-bot.html` in this source folder. A build here does not overwrite the separate copy one level above it. `npm run preview` is optional. Dependencies are needed only to edit or rebuild the app.

## Single-signal analysis

- A single session-wide schedule owns the active signal. Dashboard, chart and watchlist refer to the same deadline. There is no predetermined direction sequence and no random direction selector.
- Every start evaluates the selected market's saved one-minute candles afresh. For each of 1, 2, 3, 4, 5, 10 and 15 minutes, the local nearest-neighbor model normalizes the last `min(5 × duration, 20)` closes and compares the shape with earlier patterns whose subsequent move is already known.
- It counts higher and lower closes among up to 11 nearest completed, non-flat matches per duration. Windows with fewer than five matches or no majority are not eligible. The strongest majority selects both the direction and duration. Ties use the lowest mean pattern distance, rounded to 0.01, then the shorter duration. With no qualifying window, no timed signal is started.
- **Confidence is historical pattern agreement, not a probability of profit.** The AI Timeframe panel shows the actual match counts, not additional active signals. Unchanged inputs produce the same analysis: the packaged EUR/USD data returns BUY for one minute (9/11 higher); EUR/GBP returns SELL for two minutes (10/11 lower). The last direction is not an input.
- The line begins at the entry candle's close. The dot and solid segment show elapsed time, the dashed segment shows remaining time and the purple marker is the deadline. This is a relative time strip, not a forecast price path. Chart timestamps use UTC, session start and expiry use the local clock.
- An unchanged quote closes `FLAT`. A deadline is reconciled once even if the tab has been suspended. Auto next starts another analysis after three seconds on a visible chart. With Auto next off, use Next signal after expiry. Switching markets replaces an unfinished signal without recording a result. Switching chart views or intervals does not restart it.

## Chart and controls

- **Chart views:** Candles, Line and Area; six display intervals (1m, 5m, 15m, 1H, 4H, 1D); price, grid, signal line and past marker toggles. Tap a candle to inspect OHLC, or use left/right arrows with focus on the chart. On narrow dashboard views, adjacent candles are grouped for display only.
- **Full screen:** The expanded chart uses raw saved bars. Pinch, use +/−, or scroll the mouse wheel to zoom. Swipe or drag left for older candles and right to return. Navigate with the arrow controls, mini-chart, Latest and Reset. The available data covers 86 bars per asset and interval; 12–86 can be visible at once. Zoom in to pan if all bars are visible. The live line is hidden when its entry candle is out of view; the clock continues.
- **Keyboard in full screen:** `+` or `-` for zoom, `Page Up` / `Page Down` for older/newer ranges, `Home` / `End` for oldest/latest, `0` to reset. `Escape` leaves inspection or exits the current overlay. Finish drawing to resume gestures.
- **AI Draw:** Auto draw compares 20-, 34- and 55-bar regression fits and chooses an EMA period and trend rail or support/resistance zones. Override layers, price channel and EMA periods, or draw with Pen, Line, Arrow, Level and Box in five colors. Drawings use candle and price coordinates, so they remain anchored through zoom, pan and resize. Undo and clear work per asset and interval. The last 50 marks per chart are kept in memory.
- **Past predictions:** Separate historical replays use examples available at the original marked candle. The later close determines only the outcome. The original direction is retained above a check, cross or flat mark. Tap for the original call and realized price move. The latest timed result is shown separately in the chart corner.

## Markets, reports and privacy

- The OTC picker contains 12 assets with flags and watchlist stars. Its 80% label is illustrative. The eye icon hides or shows balance and equity. Notifications include a read state.
- History shows the latest five calls for an asset and a full view with pair, direction and outcome filters, ten rows per page. Analytics shows net pips, direction breakdown and asset-level win rates. The initial 128 archived examples and account accuracy figure are distinct from the timed calls. Flat outcomes count toward total calls, not the win-rate denominator.
- Profile editing is available in recognized Google Chrome browsers. Use a name up to 32 characters and optionally a PNG, JPG or WebP up to 5 MB. Photos are center-cropped to a local 192 × 192 PNG. Browser detection is a UI compatibility check, not authentication. No profile information is uploaded.
- Where supported, local storage retains the profile, watchlist, balance privacy and notification read state. A restricted preview may allow temporary changes only. Timers, the current session's past 24 hours of results, chart settings and drawings are held in memory and reset on reload.

## Project map

| Location | Purpose |
| --- | --- |
| `src/data/` | Quotes, candle offsets, archived history and price formatting. Integer prices use tenths of a pip. |
| `src/studies.ts` | Pattern matching, direction and duration scoring, historical replay, EMA and trend studies. |
| `src/signalClock.ts`, `src/Predictions.tsx` | Single schedule, countdown, expiry ledger and analysis details. |
| `src/MarketChart.tsx`, `src/PredictionMarkers.tsx` | Responsive SVG chart, OHLC, visible signals and outcomes. |
| `src/chartViewport.ts`, `src/ChartNavigator.tsx` | Viewport bounds, mouse and touch gestures, overview strip and keyboard controls. |
| `src/ChartStudies.tsx` | Analysis layers and anchored manual drawings. |
| `src/App.tsx`, `src/ui.tsx`, `src/Overview.tsx` | Navigation, common controls, branding and the dashboard. |
| `src/Profile.tsx`, `src/History.tsx`, `src/Reports.tsx` | Profile, ledger, watchlist and reports. |
| `src/assets/`, `src/styles/` | Qpoxy logo, default avatar, artwork and responsive styles. |
| `scripts/test-signals.mjs` | Tests all assets, seven windows, mirrored and flat inputs, repeat directions, timing, retention and zoom limits. |
| `scripts/export.mjs` | Produces the offline HTML with bundled third-party notices. |
