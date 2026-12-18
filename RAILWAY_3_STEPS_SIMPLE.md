# Railway — Sirf 3 Steps (Bina Github)

## Step 1: Railway Project Banao
railway.app → New Project → Empty Project → Naam: `Q-BOT`

## Step 2: Backend Deploy Karo
```bash
# Terminal me:
npm install -g @railway/cli
railway login
unzip Q-BOT-STANDALONE-NAYA-BINA-GITHUB.zip
cd Q-BOT-STANDALONE-NAYA-BINA-GITHUB/backend
railway link  # Q-BOT select karo
railway up   # Upload ho jayega, Github nahi lagega
```

## Step 3: Variables Dalo
Railway Dashboard → Variables → Add:

```
SUPABASE_URL=https://atnkvecpnljolefuvfsw.supabase.co
SUPABASE_SERVICE_ROLE_KEY=PASTE_YOUR_KEY
PREDICTION_ADMIN_TOKEN=random_string_40
CORS_ORIGINS=https://vector-trading-qbot-qpoxywebsite-6140.vercel.app
```

Service Role Key: Supabase → Settings → API → service_role copy karo

Domain generate karo: Railway → Settings → Networking → Generate Domain → Copy URL → Health check: `https://TUMHARA-URL/health`

Bas ho gaya.
