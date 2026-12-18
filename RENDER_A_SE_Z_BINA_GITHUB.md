# RENDER PAR Q BOT — A SE Z (Bina GitHub)

> Railway ka dusra option. UI se deploy, par Worker free nahi (Koyeb free deta hai isliye pehle KOYEB guide dekho).

## Kab Render lena?
- Agar tumhe sirf API chahiye (worker abhi nahi)
- Ya $7/mo de sakte ho worker ke liye
- UI super clean chahiye, Railway se bhi simple

---

## Steps (Bina GitHub)

### 1. DockerHub image banao (same as Koyeb guide)
Apne laptop pe:

```bash
cd Q-BOT-STANDALONE-NAYA-BINA-GITHUB
docker login
docker build -f backend/Dockerfile.prediction -t DOCKERHUB_USERNAME/qbot-api:latest .
docker push DOCKERHUB_USERNAME/qbot-api:latest

docker build -f backend/Dockerfile.ingestion -t DOCKERHUB_USERNAME/qbot-worker:latest .
docker push DOCKERHUB_USERNAME/qbot-worker:latest
```

### 2. Render Dashboard
1. https://dashboard.render.com → Sign up (Gmail)
2. **New → Web Service** → **Deploy existing image** → Image URL: `docker.io/DOCKERHUB_USERNAME/qbot-api:latest`
3. Name: `q-bot-api`, Region: Singapore, Plan: Free
4. Port: `8080`
5. Env Vars:

```
SUPABASE_URL=https://atnkvecpnljolefuvfsw.supabase.co
SUPABASE_SERVICE_ROLE_KEY=eyJ...
PREDICTION_ADMIN_TOKEN=...
CORS_ORIGINS=https://vector-trading-qbot-qpoxywebsite-6140.vercel.app
```

6. Create → URL: `https://q-bot-api-xxxx.onrender.com` → `/health` test karo

### 3. Worker (Paid)
1. **New → Background Worker** → Image: `docker.io/DOCKERHUB_USERNAME/qbot-worker:latest`
2. Plan: Starter $7/mo (free me nahi milta, isliye Koyeb better)
3. Env vars: SIFTINGIO_API_KEY etc.

### 4. Vercel connect
Same as Koyeb guide — `api/backend.js` me naya Render URL daalo.

---

## Railway vs Koyeb vs Render (Short)

| | Railway | Koyeb (Recommended) | Render |
|--|---------|-------------------|--------|
| Free Worker | Nahi ($5 trial ke baad pay) | Haan | Nahi ($7) |
| Sleep | Nahi | Nahi | Free API 15min me sleep |
| Bina GitHub | CLI se haan, UI mushkil | Docker image se easy | Docker image se easy |
| India payment | Card only | Card, free start | Card, free start |
| Setup | Medium | Easy | Easy |

**Final advice:** `Free + Easy` chahiye → **Koyeb** lo. Render pe free me worker nahi milega.
