export default async function handler(req, res) {
  const method = req.method || "GET";
  if (method === "OPTIONS") {
    res.setHeader("access-control-allow-origin", "*");
    res.setHeader("access-control-allow-methods", "GET, POST, OPTIONS");
    res.setHeader("access-control-allow-headers", "authorization, content-type");
    res.setHeader("access-control-max-age", "86400");
    res.status(204).end();
    return;
  }
  if (method !== "GET" && method !== "POST") {
    res.status(405).json({ error: "Method not allowed" });
    return;
  }
  const path = String(req.query?.path || "");
  const reviewMatch = /^predictions\/[0-9a-fA-F-]{36}\/manual-review$/.test(path);
  const isMarket = path.startsWith("market/") && (path.endsWith("/candles") || path.endsWith("/analysis"));
  const isAutoPrediction = /^predictions\/auto\/[A-Z]{3}\/[A-Z]{3}$/.test(path);
  // Single-pair mode: only EUR/USD is live on Qpoxy.buzz — handle encoded slash %2F
  const decodedPath = (() => { try { return decodeURIComponent(path); } catch { return path; } })();
  const allowedMarkets = new Set(["EUR/USD"]);
  // Extract symbol for single-pair check (supports both encoded and decoded)
  const marketSymbol = (() => {
    if (!isMarket) return null;
    const p = decodedPath;
    // p like market/EUR/USD/candles -> split -> ["market","EUR","USD","candles"]
    const parts = p.split("/");
    if (parts.length >= 3) return parts[1] + "/" + parts[2];
    return null;
  })();
  const isAllowedMarket = isMarket && allowedMarkets.has(marketSymbol);
  // Also allow encoded variant explicitly
  const decodedAllowed = decodedPath === "market/EUR/USD/candles" || decodedPath === "market/EUR/USD/analysis";
  const getAllowed = new Set([
    "health",
    "predictions",
    "predictions/shared",
    "predictions/live",
    "predictions/diagnostics",
    "analytics",
    "analytics/by-horizon",
    "models/monitoring",
    "models/training/status",
    "models/shadow",
    "metrics",
    "news/status",
    "ai-signal-config",
    "market/EUR/USD/analysis",
    "market/EUR/USD/candles"
  ]);
  if (!(getAllowed.has(path) || getAllowed.has(decodedPath) || isAllowedMarket || decodedAllowed || (isAutoPrediction && method === "POST") || (reviewMatch && method === "GET") || (reviewMatch && method === "POST"))) {
    res.status(400).json({ error: "Route not allowed" });
    return;
  }
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(req.query || {})) {
    if (key !== "path" && value !== undefined) {
      params.set(key, Array.isArray(value) ? value.join(",") : String(value));
    }
  }
  const suffix = params.toString() ? "?" + params.toString() : "";
  const headers = { accept: "application/json" };
  if (req.headers.authorization) headers.authorization = req.headers.authorization;
  let body;
  if (method === "POST") {
    headers["content-type"] = "application/json";
    body = typeof req.body === "string" ? req.body : JSON.stringify(req.body || {});
  }
  const upstreamBase = "https://vektor-prediction-api-production.up.railway.app/";
  // Use decoded path for upstream to avoid %2F in market symbol
  const upstreamPath = (isMarket && decodedPath.startsWith("market/")) ? decodedPath : path;
  const upstreamUrl = upstreamBase + upstreamPath + suffix;
  // Retry with timeout + backoff for Railway cold start / 5xx
  for (let attempt = 0; attempt < 3; attempt++) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 8000);
    try {
      const upstream = await fetch(upstreamUrl, { method, headers, body, cache: "no-store", signal: controller.signal });
      clearTimeout(timer);
      // Don't retry on 401/404/409 — these are intentional (auth/missing/stale), not transient
      if ([401,404,409].includes(upstream.status)) {
        const responseBody = await upstream.text();
        res.status(upstream.status);
        res.setHeader("content-type", upstream.headers.get("content-type") || "application/json");
        res.setHeader("cache-control", "no-store, max-age=0");
        res.setHeader("access-control-allow-origin", "*");
        res.setHeader("x-content-type-options", "nosniff");
        res.send(responseBody);
        return;
      }
      // Retry on 5xx
      if (upstream.status >= 500 && attempt < 2) {
        await new Promise(r => setTimeout(r, 600 * (attempt + 1)));
        continue;
      }
      const responseBody = await upstream.text();
      res.status(upstream.status);
      res.setHeader("content-type", upstream.headers.get("content-type") || "application/json");
      res.setHeader("cache-control", "no-store, max-age=0");
      res.setHeader("access-control-allow-origin", "*");
      res.setHeader("x-content-type-options", "nosniff");
      res.send(responseBody);
      return;
    } catch (e) {
      clearTimeout(timer);
      const isAbort = e && e.name === "AbortError";
      if (attempt < 2) {
        await new Promise(r => setTimeout(r, 600 * (attempt + 1)));
        continue;
      }
      res.setHeader("access-control-allow-origin", "*");
      res.status(502).json({ error: isAbort ? "Upstream timeout" : "Backend unavailable" });
      return;
    }
  }
}
