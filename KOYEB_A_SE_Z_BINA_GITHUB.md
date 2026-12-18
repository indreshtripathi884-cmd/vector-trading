# KOYEB PAR Q BOT — A SE Z (Bina GitHub, Bina CLI)

> Railway ka sabse same-to-same replacement. UI se hi 2 click me deploy, GitHub ka 0% use nahi.
> Q-BOT-STANDALONE-NAYA-BINA-GITHUB.zip (2.8MB, Drive pe public) isi ke liye bana hai.

**Kyun Koyeb? (Render se better tere liye)**
- Render pe `Background Worker` free nahi hai ($7/mo lagta hai), sleeping bhi hota hai
- Koyeb pe **API + Tick Collector dono free tier me chal jaate hain**, auto-sleep nahi
- Dashboard super easy — Railway jaisa hi
- Singapore region (Supabase `atnkvecpnljolefuvfsw` ke paas, latency kam)
- Bina GitHub ke: DockerHub image se deploy (1 baar image push, phir sirf UI)

---

## OPTION 1 — Dashboard se (No GitHub, 10 min me live) — RECOMMENDED

### Step 0 — Account banao
1. https://app.koyeb.com → Sign up (Gmail se)
2. Organization name: `Q-BOT-PRODUCTION`

### Step 1 — Docker Image banao (1 baar, apne laptop pe)
Ye hi ek baar Terminal chahiye, uske baad kabhi GitHub nahi.

Tere laptop (Windows/Mac) pe Docker Desktop install kar: https://docs.docker.com/desktop/
Phir Q-BOT ZIP ko unzip kar:

```bash
cd Q-BOT-STANDALONE-NAYA-BINA-GITHUB
# ab andar backend/ folder dikhega
```

```bash
# 1. DockerHub pe account banao (agar nahi hai): https://hub.docker.com

# 2. Login
docker login

# 3. API ke liye image build + push (Dockerfile.prediction use hoga)
docker build -f backend/Dockerfile.prediction -t DOCKERHUB_USERNAME/qbot-api:latest .
docker push DOCKERHUB_USERNAME/qbot-api:latest

# 4. Worker ke liye image build + push (Dockerfile.ingestion use hoga)
docker build -f backend/Dockerfile.ingestion -t DOCKERHUB_USERNAME/qbot-worker:latest .
docker push DOCKERHUB_USERNAME/qbot-worker:latest
```

> `DOCKERHUB_USERNAME` ko apne DockerHub naam se replace kar, e.g. `indresh123/qbot-api:latest`

**Docker nahi install karna chahte?** Koyeb khud build kar dega agar tum public DockerHub se nahi karna chahte — niche Step 1B dekho.

### Step 1B — Bina Docker ke (Koyeb Builder)
Agar Docker Desktop nahi chalana:
1. https://hub.docker.com se nahi, seedha Koyeb → Create Service → **GitHub nahi, Docker** select kar
2. Koyeb ko bol do `Build from Dockerfile` — wo khud GitHub bina maange tumhare uploaded files se build kar dega (tum ZIP ko pehle https://file.io ya Drive public link se docker image me convert karke de sakte ho — easiest: Step 1 wala Docker push hi hai)

=> Isliye Step 1 wala push sabse clean hai, 1 baar karna hai.

### Step 2 — Koyeb pe API Service banao
1. Koyeb Dashboard → **Create Service** → **Docker image**
2. Image: `docker.io/DOCKERHUB_USERNAME/qbot-api:latest`
3. Name: `q-bot-api`
4. Port: `8080` (important! Dockerfile.prediction 8080 pe sunta hai)
5. Region: `Singapore (sin)` — Supabase ke sabse paas
6. Instance: `Eco / Nano` (free tier)
7. **Environment Variables** → Add:

```
SUPABASE_URL=https://atnkvecpnljolefuvfsw.supabase.co
SUPABASE_SERVICE_ROLE_KEY=eyJhbG...tumhara_service_role... (Supabase Dashboard → Project Settings → API → service_role se copy)
PREDICTION_ADMIN_TOKEN=jo_random_40_char_tumne_banaya
CORS_ORIGINS=https://vector-trading-qbot-qpoxywebsite-6140.vercel.app
```

Token kaise banaye?
```bash
python3 -c "import secrets; print(secrets.token_urlsafe(40))"
```

8. **Deploy** → 1-2 min me live. URL milega: `https://q-bot-api-XXXX.koyeb.app`
9. Test: browser me `https://q-bot-api-XXXX.koyeb.app/health` kholo → `{"status":"ok"}` aana chahiye

### Step 3 — Tick Collector Worker banao
1. Same Koyeb project → **Create Service** → **Docker image**
2. Image: `docker.io/DOCKERHUB_USERNAME/qbot-worker:latest`
3. Name: `siftingio-tick-collector`
4. **Service Type** → **Worker** (HTTP port nahi, hamesha chalta rahega)
5. Variables:

```
SUPABASE_URL=https://atnkvecpnljolefuvfsw.supabase.co
SUPABASE_SERVICE_ROLE_KEY=eyJhbG...same_as_above
SIFTINGIO_API_KEY=tumhara_siftingio_key (agar nahi hai to worker abhi skip kar sakte ho, 4 models TwelveData se already ACTIVE hain)
SIFTINGIO_PRODUCT=fx
SIFTINGIO_SYMBOLS=EURUSD,EURJPY,GBPUSD,USDJPY
LOG_LEVEL=INFO
```

6. Deploy → Logs me aana chahiye:
```
INFO vektor-ingestion - connected to SiftingIO
INFO vektor-ingestion - flushed bar EURUSD
```

### Step 4 — Vercel ko naya URL batao
1. Vercel → Project `vector-trading-qbot` → Settings → Environment Variables
2. Agar `api/backend.js` me Railway URL hardcoded hai to usko replace kar:
```js
const upstreamBase = "https://q-bot-api-XXXX.koyeb.app/" // apna Koyeb URL yahan
```
3. Vercel → Redeploy

**Supabase check:** Table Editor → `vektor_private_tick_bars` → har minute naya row badhna chahiye

---

## OPTION 2 — Render (Agar Koyeb nahi chahiye)

Render bhi same hai, bas difference:

| Cheez | Koyeb | Render |
|-------|-------|--------|
| API free? | Haan, Eco Nano free | Haan, but 15 min me sleep ho jata hai |
| Worker free? | Haan | Nahi, $7/mo Starter lagta hai |
| Deploy bina GitHub | DockerHub image se | DockerHub image se |
| Region | Singapore | Singapore |
| UI Easy? | Bahut easy (Railway jaisa) | Easy, par worker ke liye pay |

**Render Steps (short):**
1. https://dashboard.render.com → New → Web Service → Existing Image → `DOCKERHUB_USERNAME/qbot-api:latest` → Port 8080 → Env vars same as above
2. New → Background Worker → `DOCKERHUB_USERNAME/qbot-worker:latest` → Env vars → (paid lagta hai, isliye Koyeb recommend)

---

## Cost

- **Koyeb Eco:** ~Free (512MB RAM), 2 services free tier me cover. Paid Nano ~$2.6/mo agar scale karna ho. Bina card ke start ho jata hai.
- **Render:** API free (sleep), Worker $7/mo = ~₹580/mo
- Tumhara old Railway ~$5 credit ke baad $10-20/mo lagta tha, isse sasta.

---

## Tumhare ZIPs ka use

- `Q-BOT-STANDALONE-NAYA-BINA-GITHUB.zip` → isi se Docker image banta hai (backend + ingestion_worker.py + scripts)
- `Q-BOT-Vercel-Frontend.zip` → Vercel pe waise hi drag-drop
- `supabase-migrations-bundle.sql` → Supabase SQL Editor me paste (already applied, dobara karne ki zarurat nahi)

---

## Common Errors

| Error | Fix |
|-------|-----|
| `SUPABASE_URL required` | Variables me spelling/space check |
| `Build failed` | Image sahi push hua? `docker push` ke baad Koyeb pe image name sahi dala? |
| `CORS error` | Koyeb Variables me `CORS_ORIGINS` me apna Vercel URL add karo |
| `Worker not flushing` | `SIFTINGIO_API_KEY` galat, ya `LOG_LEVEL=DEBUG` karke logs dekho |

---

## Quick Recap

✅ Supabase LIVE (7797 ticks)
✅ Koyeb API (Dockerfile.prediction → 8080)
✅ Koyeb Worker (Dockerfile.ingestion → live ticks)
✅ Vercel Frontend (same)

GitHub = 0% use. Bas 1 baar Docker push, baaki UI.

Koi doubt ho to screenshot bhejo, step-by-step kara dunga.
