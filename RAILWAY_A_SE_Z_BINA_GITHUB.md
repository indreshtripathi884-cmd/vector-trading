# RAILWAY PAR Q BOT — A SE Z (Bina Kisi Github Ke)

Ye guide sirf Railway ke liye hai. Github ka 1% bhi use nahi.

---

## STEP 0 — Railway Account

1. https://railway.app → Login (Gmail se)
2. Dashboard khulega

---

## STEP 1 — Naya Project Banao (Naye Sire Se)

1. Dashboard → **New Project** → **Empty Project** pe click karo
2. Project ka naam do: `Q-BOT-PRODUCTION`

Ab is project me 2 Services banenge:

### Service 1 = Backend API (Prediction Engine)
### Service 2 = Tick Collector (Live Data)

---

## STEP 2 — Backend API Service Banao

1. New Project ke andar → **+ New** → **Service** → **Docker Image / Dockerfile** nahi, **GitHub Repo** bhi nahi
2. **Deploy from Local / CLI** select karo ya **Empty Service** → phir **Settings → Source → Upload files**

**Simpler tareeka (No CLI):**

Aapke paas jo `Q-BOT-Railway-Backend.zip` hai usko unzip karo. Usme ye files hain:
```
backend/
ingestion_worker.py
scripts/
requirements.txt
Dockerfile
Dockerfile.prediction
Dockerfile.ingestion
```

**Upload kaise kare bina Github ke:**

**Option A — Railway CLI (Sabse Fast, Bina Github):**
```bash
# 1. Railway CLI install (1 baar)
npm install -g @railway/cli

# 2. Login
railway login
# Browser khulega → Allow

# 3. Folder me jao jahan Q-BOT files hain
cd Q-BOT-Railway-Backend
# Ya jahan Dockerfile.prediction hai

# 4. Railway project se link
railway link
# → Q-BOT-PRODUCTION select karo

# 5. Deploy (Github bilkul nahi lagega, direct upload)
railway up --service q-bot-api
```

**Option B — Dashboard Upload (CLI nahi chahiye):**
1. Railway → Service → **Settings** → **Source** → **Upload** → `Dockerfile.prediction` select karo
2. Ya `railway.json` banao:
```json
{
  "build": { "builder": "dockerfile", "dockerfilePath": "Dockerfile.prediction" },
  "deploy": { "startCommand": "uvicorn supabase_app:app --host 0.0.0.0 --port 8080" }
}
```

---

## STEP 3 — Environment Variables Set Karo (Sabse Jaruri)

Railway → Service `q-bot-api` → **Variables** tab → **+ New Variable** pe click karke ye ek-ek karke dalo:

```
SUPABASE_URL=https://atnkvecpnljolefuvfsw.supabase.co
SUPABASE_SERVICE_ROLE_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9... (tumhara service_role key)
PREDICTION_ADMIN_TOKEN=jaise_random_40_char_string
PREDICTION_API_TOKEN=jaise_random_40_char_string
CORS_ORIGINS=https://vector-trading-qbot-qpoxywebsite-6140.vercel.app
NEWS_FILTER_MODE=market_only
MAX_CANDLE_AGE_SECONDS=120
```

**Key kaise banaye?**
Apne laptop me terminal kholo:
```bash
python3 -c "import secrets; print(secrets.token_urlsafe(40))"
```
Jo string aaye usko copy karke `PREDICTION_ADMIN_TOKEN` me dalo. Same dusra generate karke `PREDICTION_API_TOKEN` me.

**SUPABASE_SERVICE_ROLE_KEY kahan se milega?**
1. https://supabase.com → Project `atnkvecpnljolefuvfsw` → **Project Settings** (gear icon)
2. **API** → **Project API keys** → `service_role` → Copy (kabhi bhi public me share mat karo)

Bas **Save** karte hi Railway auto-deploy shuru karega (1-2 min).

---

## STEP 4 — Tick Collector Worker (Live Data ke liye)

Ye dusra service hai jo live ticks laayega. Bina iske candles update nahi honge.

1. Same Project `Q-BOT-PRODUCTION` me → **+ New Service** → **Empty Service**
2. Name do: `siftingio-tick-collector`
3. **Settings → Source** → Same `Q-BOT-Railway-Backend.zip` files use karo
4. **Settings → Build** → **Dockerfile Path** = `Dockerfile.ingestion` (ye select karna jaruri hai)
5. **Variables** me ye dalo (same Supabase + SiftingIO):

```
SUPABASE_URL=https://atnkvecpnljolefuvfsw.supabase.co
SUPABASE_SERVICE_ROLE_KEY=eyJhbGciOiJIUzI1NiIs... (same as above)
SIFTINGIO_API_KEY=tumhara_siftingio_key
SIFTINGIO_PRODUCT=fx
SIFTINGIO_SYMBOLS=EURUSD
LOG_LEVEL=INFO
```

**SIFTINGIO_API_KEY nahi hai to kya kare?**
- Abhi ke liye is service ko **skip** kar sakte ho. Backend `TwelveData` se bhi kaam chal jayega (4 models already ACTIVE hain).
- Baad me key mile to add kar dena.

Deploy → Logs me dekho:
```
INFO  vektor-ingestion - connected to SiftingIO
INFO  vektor-ingestion - flushed bar EURUSD 2026-12-18 05:31
```
Aaye to samjho live data chal raha.

---

## STEP 5 — Check Karo Sab Chal Raha Ya Nahi

**Railway Logs kaise dekhe?**
Service → **Deployments** → Latest → **View Logs**

**Health Check:**
Browser me kholo:
```
https://TUMHARA-RAILWAY-URL.up.railway.app/health
```
Response aana chahiye:
```json
{"status":"ok","version":"1.0.0"}
```

URL kahan milega?
Service → **Settings** → **Networking** → **Generate Domain** → Copy

**Example:** `https://vektor-prediction-api-production.up.railway.app/health` → yehi tumhara Railway URL hai.

**Supabase me data check:**
Supabase Dashboard → **Table Editor** → `vektor_private_tick_bars` → har minute naya row badh raha hona chahiye.

---

## STEP 6 — Vercel ko Railway se Connect Karo

Ye last step hai. Vercel frontend ko batana hai ki Railway kahan hai.

1. Vercel → Project `vector-trading-qbot` → **Settings** → **Environment Variables**
2. Add:
```
VITE_SUPABASE_URL=https://atnkvecpnljolefuvfsw.supabase.co
VITE_SUPABASE_ANON_KEY=eyJ... (anon key, service_role nahi)
```
3. **Deployments** → **Redeploy**

**api/backend.js me Railway URL hardcoded hai:**
```js
const upstreamBase = "https://vektor-prediction-api-production.up.railway.app/"
```
Agar tumhara Railway URL alag hai to isko apne URL se replace karke dobara deploy karo.

---

## COMMON ERRORS — Aur Fix

| Error | Fix |
|-------|-----|
| `SUPABASE_URL and SERVICE_ROLE_KEY required` | Variables me spelling check karo, value ke aas-paas space nahi hona chahiye |
| `Build failed: Dockerfile not found` | Dockerfile Path sahi hai? `Dockerfile.prediction` for API, `Dockerfile.ingestion` for worker |
| `CORS error` in browser | Railway Variables me `CORS_ORIGINS` me apna Vercel URL add karo: `https://xxx.vercel.app` |
| `No ticks in DB` | Worker logs me `SIFTINGIO_API_KEY invalid` ? Key sahi dalo ya worker skip karo |
| `502 Backend unavailable` on Vercel | Railway service so gaya? Railway → Service → **Restart** |

---

## QUICK RECAP — Kya Kya Kiya?

✅ Supabase already live (7797 ticks, 4 models)
✅ Railway Backend (`supabase_app.py` → 8080)
✅ Railway Worker (`ingestion_worker.py` → live ticks)
✅ Vercel Frontend (`index.html` → 12 pairs)

Github ka kahin use nahi. Sirf ZIP upload aur dashboard.

Koi doubt ho to seedha poochho — screenshot bhejo to step-by-step bata dunga.

