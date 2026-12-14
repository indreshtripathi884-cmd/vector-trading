# ENV Setup - Never commit keys

## Required for Live

```
TWELVEDATA_API_KEY=...
DATABASE_URL=postgresql://postgres:pass@db.supabase.co:5432/postgres
SUPABASE_URL=https://xxx.supabase.co
SUPABASE_SERVICE_KEY=eyJ...
ADMIN_TOKEN=long-random
```

## Frontend

Set `window.API_BASE="https://your-backend.onrender.com"` via injection or Vercel env `NEXT_PUBLIC_API_BASE`.

No keys in frontend bundle. Verified via `grep -r "apikey\|TWELVE" web/`.

## Missing Key Behavior

- Backend returns 503 "Market data provider not configured"
- Frontend shows "Data unavailable" + "Connecting" pulse, never synthetic
- Predictions disabled for that pair (422)
