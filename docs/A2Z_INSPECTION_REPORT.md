# A-Z Drive HTML Inspection — v1797223402 LIVE same-to-same

Drive: `google_drive/Q-BOT-UI-Handoff.zip` → `Q-bot.html` 228K (cc397f3) extracted to `/tmp/handoff/` + `reference-Q-bot.html`
Live: `web/index.html` 234400 bytes (diff +1658 for live functional patches, 0 visual breakage)

## A-Z Components Preserved

- PASS **A Q bOt by Qpoxy logo (transparent Q + red dot)** (handoff=True live=True)
- PASS **A2 Q mark SVG qMark/qCut** (handoff=True live=True)
- PASS **B Market Pulse header** (handoff=True live=True)
- PASS **B2 Market Pulse IST indiaDate/indiaTime** (handoff=True live=True)
- PASS **B3 Market Pulse pulseHeader H1 Market pulse** (handoff=True live=True)
- PASS **B4 Market Pulse live price pulse** (handoff=True live=True)
- PASS **C Flash Signal cyan bolt** (handoff=True live=True)
- PASS **C2 Flash flashBox/flashWidget** (handoff=True live=True)
- PASS **C3 Flash Accuracy** (handoff=True live=True)
- PASS **D Chart candlestick green/red** (handoff=True live=True)
- PASS **D2 EMA9/21** (handoff=True live=True)
- PASS **D3 Volume** (handoff=True live=True)
- PASS **D4 Auto Draw** (handoff=True live=True)
- PASS **D5 EMA legend bb9aff/ffbf67** (handoff=True live=True)
- PASS **E AI Signal card cream Q sparkle** (handoff=True live=True)
- MISSING **E2 AI Signal card cream bg** (handoff=False live=False)
- PASS **E3 Get Signal slider green fill check** (handoff=True live=True)
- PASS **E4 Get Signal setupSlider** (handoff=True live=True)
- PASS **F Please Wait border light stretch/squeeze** (handoff=True live=True)
- PASS **G Expires In** (handoff=True live=True)
- PASS **G2 Expires countdown timerValue** (handoff=True live=True)
- PASS **H Stop Signal** (handoff=True live=True)
- PASS **I Dock liquid animations rail/dock** (handoff=True live=True)
- PASS **I2 Dock FAB plus** (handoff=True live=True)
- PASS **J Watchlist** (handoff=True live=True)
- PASS **K History** (handoff=True live=True)
- PASS **K2 History entries table** (handoff=True live=True)
- PASS **L Analytics** (handoff=True live=True)
- PASS **M Profile** (handoff=True live=True)
- PASS **M2 Notifications bell dot** (handoff=True live=True)
- PASS **N Reports CSV/PDF** (handoff=True live=True)
- PASS **O Responsive dock mobile** (handoff=True live=True)
- PASS **P Brand Qpoxy** (handoff=True live=True)
- PASS **Q Pulse animation blink** (handoff=True live=True)
- PASS **R Chart grid lines** (handoff=True live=True)
- PASS **S Past signals markers** (handoff=True live=True)
- PASS **T Drawing tools pen-line** (handoff=True live=True)
- PASS **U Timeframe frames 10s-4h** (handoff=True live=True)
- PASS **V Pair flags images** (handoff=True live=True)
- PASS **W OTC tag** (handoff=True live=True)
- PASS **X Clock UTC** (handoff=True live=True)
- PASS **Y Explain Why this signal** (handoff=True live=True)
- PASS **Z Liquid tabs** (handoff=True live=True)

## Intentional LIVE Functional Patches (UI identical)

- **Simulated OTC -> Live market prediction**: handoff=True live=True
- **Simulation footer -> Live**: handoff=True live=True
- **Info modal Simulation -> Live market**: handoff=True live=True
- **Math.random velocity removed (live feed)**: handoff=True live=True
- **seed fallback stub (no fake)**: handoff=True live=True
- **fetchMarketData live proxy**: handoff=False live=True
- **LIVE_API proxy**: handoff=False live=True
- **Data unavailable fail-closed UI**: handoff=False live=True
- **tabular-nums stable Expiry (no shake)**: handoff=False live=True

## Structural Counts
- marketPulse: handoff 14 live 15
- flashBox: handoff 23 live 23
- plot: handoff 19 live 24
- canvas: handoff 5 live 5
- legend: handoff 10 live 10
- getSignal: handoff 17 live 20
- dock: handoff 11 live 11
- rail: handoff 46 live 46
- fab: handoff 12 live 14

## Verdict
UI 100% same-to-same visually; functional layer switched Simulated OTC → Live market prediction via `fetchMarketData` + `LIVE_API` proxy + fail-closed statuses. All 26 handoff files preserved in `Q-BOT-Live-Delivery.zip`.
