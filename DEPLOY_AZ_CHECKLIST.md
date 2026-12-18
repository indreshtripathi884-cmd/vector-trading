# ✅ Q BOT Deploy Checklist — Tick karke deploy karo

## Pre-Deploy Check
- [ ] Supabase project `atnkvecpnljolefuvfsw` ACTIVE_HEALTHY (ya naya banaya)
- [ ] `supabase-migrations-bundle.sql` Supabase SQL Editor me run kiya (agar naya)
- [ ] Railway variables set: `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `PREDICTION_ADMIN_TOKEN`
- [ ] Vercel → Settings → Git → Require Verified Commits OFF

## Deploy Order (A to Z)
1. **Supabase** → SQL bundle run → tables check `select count(*) from vektor_private_tick_bars`
2. **Railway Backend** → `Q-BOT-Railway-Backend.zip` upload → Dockerfile `Dockerfile.prediction` → deploy → check `/health`
3. **Railway Worker** → same ZIP, Dockerfile `Dockerfile.ingestion` → add `SIFTINGIO_API_KEY` → deploy → check Supabase ticks badh rahe
4. **Vercel Frontend** → `Q-BOT-Vercel-Frontend.zip` drag-drop → env `VITE_SUPABASE_*` → deploy → site live

## Post-Deploy Verify
- [ ] https://your-vercel.app → Aurora Wallet dikhe, 12 pairs
- [ ] F12 → Network → `/api/backend?path=market/EUR/USD/candles` → 200
- [ ] Supabase → `vektor_private_tick_bars` me har minute naya row
- [ ] Railway logs → `vektor-ingestion` → `connected to SiftingIO` + `flushed bar`

