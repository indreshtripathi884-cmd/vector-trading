# Full A-Z Scan 100% UI → Backend — 2026-12-18 (v3 final)

Date: 2026-12-18 IST. Branch arena/00fc4f5d-vector-trading fd004f5. Deploy promoted via 4aaca24 merge.

## 1) HTML
- index.html 449 lines 190556 bytes, web/index.html identical mirror
- 3 scripts: 12943 / 4677 / 70422 chars, brace diff 0/0/0, node --check OK
- type="text/javascript" ×2, no rocket-loader, no cdn-cgi
- body.dark with --page #141416 visible, <header><main><dialog> present

## 2) Render path (no silent blank)
- render() try/catch → red jsErrorOverlay with stack
- window.onerror global handler (paint async, setup async) → same overlay
- <noscript> fallback banner
- skillsView() + perSkill21View() stubs added (pages 5,6 no longer ReferenceError)

## 3) LIVE crash fix (the chart-blank / overlay-stuck)
- LIVE_ENABLED seeded book={} left data undefined → data.slice(first,end) threw
- Fixes:
  - series() fallback: book[pair][interval] || book[pair][1] || []
  - ensureBookSeeded() seeds all 6 frames per pair if missing
  - LIVE init now does book[i]={} then ensureBookSeeded()
  - setup() try/catch + re-seed if empty
  - paint() try{ if(!data||!data.length){ensureBookSeeded();...if(!data.length) return}
  - 35s auto-fallback + Retry/Use demo buttons both call ensureBookSeeded() before render()
- Chart overlay: spinner → 6s "Still connecting…Retry/Use demo" → 35s auto-demo

## 4) Backend / CSP / CORS
- api/backend.js: OPTIONS 204, allowlist 12 OTC + BTC/USD + health/predictions/analytics/monitoring, retry 3× 8s
- vercel.json: 4 headers, CSP connect-src self https://*.vercel.app, frame-ancestors wildcard
- Railway supabase_app.py: ACTIVE_PAIRS 12, PAIRS 14, candles limit 300-1000

## 5) Deploy
- Project prj_sURm0S9HBqWxnQQbry6LTS0VmjN9 node 26.x cleanUrls true buildCommand "" ssoProtection null
- Deployment dpl_21EXWMsF READY 739ms, promoted via PR #35 (4aaca24)
- Latest push fd004f5 will auto-deploy; verify with ?v=3 hard refresh

## Verify
- Local: node --check all 3 script blocks OK
- Expected production: header + chart renders; if LIVE fails → spinner → retry/demo → demo candles
- No silent blank: any JS error shows red overlay with message+stack
