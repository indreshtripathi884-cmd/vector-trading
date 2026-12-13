# Q bOt by Qpoxy · UI design & functional handoff

**Owner’s design reference • Original midnight interface • Mobile portrait, landscape & desktop**

Ye mera approved UI design hai. Pehle `Q-bot.html` browser mein kholkar dekho. Naya design banane ke bajay isi interface ko aage badhana hai. Sirf wahi badlo jo main request karun. Neeche ka technical note current working prototype ko explain karta hai.

## Prompt to give the next AI

> Read this note, inspect the eight reference images, then open Q-bot.html and review source/site/app.js and style.css. Treat the supplied HTML as my UI and interaction reference, not a loose inspiration. Keep the branding, screen order, responsive layout, animation timing, gestures, signal states, explanations and report behavior unless I explicitly ask for changes. Before editing, summarize the affected screens and state transitions. Distinguish simulated behavior from production requirements. Do not invent a live feed, model results or trading performance. Implement only my next request, test it at phone and desktop sizes, and return the updated standalone HTML plus synchronized source and a brief change log. My next request is: [insert task here].

## How to use the package

- **Q-bot.html** — open directly in a modern browser. It embeds the styles, JS, SVG icons, Inter font and flags. No server, npm install, API key or account required. Open outside a restricted preview if downloads or browser storage are blocked.
- **references/** — eight browser captures: Home, Flash, past decision, History, Analytics, Watchlist, full-screen landscape and desktop. Times, price paths and result counts are examples, not fixed design copy. The floating dock is viewport-fixed, even in a long screenshot.
- **source/** — edit `site/index.html`, `site/style.css` and `site/app.js` here. Run `python3 pack.py` **inside source** to generate `source/Q-bot.html`; copy that result to the package root. The included `site/icons.js` is already bundled. No rebuild needed just to view the app.
- **FUNCTION-INDEX.md** — exact source line numbers for named JavaScript functions. Use the names to find them after edits; line numbers may change.

## A–Z · What each part does

### A · App structure
Single-page vanilla JavaScript application. `render()` builds the header, main content and dock; `go()` changes pages. Visible page IDs: 0 AI Prediction / Home, 2 History, 3 Analytics, 4 Watchlist. ID 1 is intentionally skipped. Chart is part of Home, not a fifth tab.

### B · Brand and visual language
Transparent white Q with a red dot, exact mixed-case **Q bOt** in normal sans-serif and small **by Qpoxy**. No white logo tile. Preserve the midnight background, rounded blue-black cards, thin borders, white primary text, subdued metadata, lime controls, mint upward movement and coral downward movement. Use arrows and result labels alongside color. Later CSS overrides define the current design.

The chart uses a blue pen nib for Auto Draw and a bookmark for favourites. The asset list still uses stars. Flash Signal has a cyan radio-wave icon. The AI Signal card uses the supplied cream Q and gold sparkle on transparency, with the exact subtitle **Live Prediction by Qpoxy Ai**. This is a UI label, not a live market feed. A standalone copy is included as `Qpoxy-AI.png`; the app embeds the PNG in `art.chip` in `source/site/app.js`.

### C · Composition of Home
Brand, bell and profile → Market pulse → Flash Signal strip → candlestick chart and AI signal panel. The panel stacks below the chart on mobile and sits beside it on wide screens. No extra ticker, bottom history table or separate past-candle section. Market pulse shows the pair, simulated OTC status, moving quote, example percentage change, date and live Indian time. The header uses Asia/Kolkata; chart and History timestamps are UTC. Do not silently relabel one as the other.

### D · Dock and page motion
Desktop uses header navigation. At 950 CSS px and below, show the floating white four-icon capsule with a dark active bubble and a separate translucent plus button. Tap to switch or drag across icons: the nearest page previews while the finger moves, with coordinated squeeze/stretch. Release snaps into place. A cancelled drag restores the previous page. Keep `liquidTabs`, `scrubPage`, `releasePage` and `springPage` together. Honor reduced-motion preferences.

### E · Exchange pairs and selection
Search with or without a slash. Tap a pair to open it, or tap its star to change membership. Pairs in code order: EUR/USD, GBP/USD, USD/JPY, AUD/USD, USD/CAD, EUR/GBP, GBP/JPY, CHF/JPY, EUR/CAD, GBP/CHF, GBP/NZD and NZD/USD. Do not reorder the array without migrating index-based state. JPY and non-JPY pairs use different pip sizes and display precision.

### F · Favourites and Home default
Fresh Home defaults to GBP/USD. New stars are prepended, not appended. The most recently added favourite becomes the Home market. Removing it falls back to the next favourite, or GBP/USD if empty. Explicit selection can temporarily show a different pair. Watchlist rows show flags, illustrative 24h change, mini trend and remove star. The plus button opens asset selection, not an order form.

### G · Generated market data
`seed`, `book`, `quotes` and `tick` drive synthetic OHLC, volume and EMA values. Each pair has 320 candles per interval. The nominal update interval is 390 ms, not the candle duration. Browser background throttling can delay updates. This prototype has no exchange connection, broker, account balance, trading execution, hosted AI or backend. A simulated win is not financial profit.

### H · Hands-on chart controls
Canvas uses device pixel ratio and ResizeObserver. Choose 10s, 1m, 5m, 15m, 30m, 1h or 4h. Inspect candles, pan, zoom with +/− or wheel, reset, open full screen or exit it. Show the quote, current price line, right price scale, candle countdown and time axis. Chart settings toggle past signals, grid and drawing mode. Indicators toggle EMA 9/21 and volume. Changing visible timeframe does not change the prediction engine’s input intervals.

### I · Illustration tools
Auto Draw analyzes visible closed candles. Layer menu: support/resistance, trendlines, supply/demand zones, Fibonacci retracement, regression channel, swing highs/lows and breakout markers. Manual menu: Pan, Trendline, Horizontal, Vertical, Rectangle, Arrow, Freehand and Fibonacci. Undo, finish or clear drawings. Annotations are chart aids; enabling them does not change signal scores.

### J · Journey through Get Signal
Idle → tap or slide right → green fill/check → Please Wait → active prediction or no matching signal. Partial drags under 80% return to start. Preserve the fill, checkmark, stretch and rebound. Waiting shows centered text and a moving border light with a breathing pill, not a separate spinner. Tap waiting to stop scanning; no prediction was issued, so no cancelled trade is created.

### K · How the regular model chooses
`predict()` compares a normalized recent movement pattern with the 20 closest older patterns from the 10-second series. It tests 3, 6 and 18 candles ahead in those older examples, i.e. 30s, 1m and 3m. Each duration gets up/down votes; tiny moves can count for neither. Highest vote count wins; ties keep the first, shorter horizon. A 15/20 match is **75% historical agreement**, not a 75% chance of winning.

### L · Limits, thresholds and retries
Auto Accuracy Rate sets a minimum pattern match. Auto uses 60%, 65% or 70% based on similarity. Manual choices run 60–95% in five-point steps. `generate()` snapshots the setting, checks after about 1.15 seconds and retries roughly every second for up to two minutes. If nothing qualifies, show the missed/no-signal state rather than inventing a prediction. Only one scan or active regular ticket per pair.

### M · Monitoring an active signal
Capture direction, entry, timestamp, planned duration, votes and checks when accepted. Show Above/Below, price, remaining time, entry line and marker. The chart’s active badge opens running details. The green Expires in pill counts down independently of candle time. Auto next signal can request another scan after settlement. The recent panel shows up to three completed outcomes for the selected pair alongside the match display.

### N · Normal settlement versus cancellation
Above wins only if exit is higher than entry; Below wins only if lower. Equal is Flat. Win rate = wins / (wins + losses), not wins divided by every row. Stop Signal → Keep running or confirm. Confirm removes the active marker and entry line, disables repeat for that pair and writes a **Cancelled** History row. Cancelled rows do not contribute to recent results, chart pins, win/loss performance or exports.

### O · On-chart history and explanation
Pins indicate direction, duration, start time and outcome. Tap a pin, recent result or History row for details. **Why this signal?** explains direction, entry time in IST, threshold and duration comparisons. Show on chart locates the associated regular prediction when available. The initial sample rows are simulated replays: decisions use candles available before entry; later data settles the outcome. Do not use the eventual outcome to explain an earlier decision. Older records without evidence must not be given invented explanations.

### P · Proactive Flash Signal
`flashStart()` attempts analysis at startup. `flashTick()` checks again about every three seconds or when the viewed market changes, provided regular scans and tickets are idle. This is a polling interval, **not** a scheduled signal. No Next countdown. One-minute EMA trend, shorter-term momentum, quote position and 10s EMA direction must agree. The 20 nearest one-minute patterns must pass a similarity filter. `flashChoice()` tests 1–30 minute durations and requires at least 19/20 directional matches. Strongest wins, shorter first on ties. No qualifying setup is normal.

### Q · Separate Flash history and lock
While Flash is active, manual Get Signal is blocked with a retry message. The Flash panel shows the current setup or waiting state and up to ten completed Flash predictions, with correct/incorrect/flat counts and separate accuracy. Tap a row for its reasoning. Flash results never enter regular History, Analytics or reports. If the browser wakes three seconds or more after Flash expiry, the current code skips that result rather than using a late quote. The 95% filter does not guarantee 95% accuracy.

### R · Review in History
History has summary cards, pair and result filters, and a paged list. Result choices: All results, Win, Loss, Flat, Cancelled. Inspect pair, Buy/Sell, outcome, UTC start/end, planned duration and movement. Tap a row for the full decision. History entries can include cancellations; completed-performance metrics treat them differently.

### S · Statistics in Analytics
Win rate by asset with progress bars and tappable pairs; separate Buy and Sell performance with prediction, won and lost counts. View history navigates to History. Keep the four summary cards on History only, not duplicated above Analytics.

### T · Table and PDF exports
Report on History or Analytics snapshots all matching completed regular rows, not just visible rows. Preview scope, count, win rate, wins, losses and flats. Export UTF-8 CSV or branded A4 PDF with 20 rows per page, Qpoxy mark, website https://qpoxy.in/ and support@qpoxy.in. Times are UTC. If nothing qualifies, show the empty state. Downloads are generated locally using browser blobs.

### U · User name and notifications
Profile opens a display-name form. Save, edit or remove locally; it is not a login, synced account or report identity. The bell opens in-app information and a History shortcut, not a push service. Weekend copy is illustrative, not a real market-hours feed.

### V · Viewports and rotation
Portrait stacks cards. Landscape up to 540px high uses one compact chart toolbar. At widths up to 760px in that layout, use the timeframe menu. Full screen uses dynamic viewport height and safe-area padding, hiding the dock. Plots shorter than 265px use inline compact pins and smaller volume bars. Keep price, time, EMA and marker regions separate. On non-full landscape charts allow vertical page scrolling outside drawing mode.

### W · Windows and motion
The shared native dialog powers Flash, explanation, stop confirmation, settings, reports, profile, notifications and asset selection. Keep backdrop blur, smooth entry, content transitions, close motion and scrolling for long explanations. Preserve close button and Escape behavior. Do not replace interactive states with screenshots.

### X · Exact storage boundaries
Browser storage keys: `watch`, `watchOrderSet`, `accuracyThreshold`, `autoDraw`, `chartLayers`, `flash-selective-v2`, `qpoxy.qbot.displayName`. Storage availability depends on browser and origin. Regular history, pending work, drawing strokes and active tickets are in memory; reopening regenerates sample history. No cloud sync. Do not assume an HTML attachment contains the previous viewer’s browser data.

### Y · Your implementation map
`site/index.html` holds the shell; `site/style.css` contains responsive and motion rules; `site/app.js` contains state, timers, rendering and local PDF/CSV generation. Main structures: `book[pair][interval]`, `scans`, `tickets`, `historyRows`, `flash`, `flashes`. A signal stores `i` pair index, `t` epoch milliseconds, `p` duration in minutes, `b` true for up, `d` entry offset in pips, `conf` agreement percent, `tests` horizon evidence, `exit` final offset and `win` true/false/null. Format offsets using the pair’s base price and pip size. Check cancellation separately from flat. `render()` replaces DOM nodes; reattach slider, rail and chart listeners without duplicating timers.

### Z · Zero-regression checklist for the next edit

| Test | Expected behavior |
|---|---|
| Open offline, then reload | No network dependency; simulated data visible; saved settings survive where supported. |
| Star two new pairs; remove newest | Newest opens first; removal restores prior favourite. |
| Drag dock across all four tabs, cancel, then tap | Screen and active bubble agree; no stuck page transform. |
| Slide halfway, then finish; stop waiting | Partial resets; accepted motion and edge light survive; no phantom result. |
| Let a regular prediction finish; cancel another | First has a recorded outcome and reasons; second is History-only. |
| Open Flash with no setup and with a qualifying test fixture | Waiting is allowed; active blocks manual; log stays separate and capped at ten. |
| Filter History and export | Both formats cover matching completed rows; no cancelled or Flash records. |
| Rotate 390×844 → 844×390; also test 708×204, 568×320 and 1366×880 | Pins stay inside plot, timeframe reachable, dialogs scroll, full screen exits. |
| Open past decisions after price moves | Original evidence and entry time remain unchanged; no claims of guaranteed accuracy. |

**Boundary for future work:** Live feeds, accounts, server persistence and real prediction services are not included. If later requested, define their interfaces and failure states separately. Preserve a clearly labeled simulation mode and never merge simulated and real performance records.
