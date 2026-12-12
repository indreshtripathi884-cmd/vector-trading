export default async function handler(req, res) {
  const method = req.method || "GET";
  if (method !== "GET" && method !== "POST") {
    res.status(405).json({ error: "Method not allowed" });
    return;
  }
  const path = String(req.query?.path || "");
  const reviewMatch = /^predictions\/[0-9a-fA-F-]{36}\/manual-review$/.test(path);
  const isMarket = path.startsWith("market/") && (path.endsWith("/candles") || path.endsWith("/analysis"));
  const getAllowed = new Set([
    "health",
    "predictions",
    "predictions/diagnostics",
    "analytics",
    "analytics/by-horizon",
    "models/monitoring",
    "models/training/status",
    "models/shadow",
    "metrics",
    "news/status",
    "market/EUR/USD/analysis",
    "market/EUR/USD/candles",
    "market/BTC/USD/candles",
    "market/BTC/USD/analysis",
    // OTC — keep open while EUR/USD weekend-closed
    "market/AUD/USD/candles",
    "market/AUD/USD/analysis",
    "market/CHF/JPY/candles",
    "market/CHF/JPY/analysis",
    "market/EUR/CAD/candles",
    "market/EUR/CAD/analysis",
    "market/EUR/GBP/candles",
    "market/EUR/GBP/analysis",
    "market/GBP/CHF/candles",
    "market/GBP/CHF/analysis",
    "market/GBP/JPY/candles",
    "market/GBP/JPY/analysis",
    "market/GBP/NZD/candles",
    "market/GBP/NZD/analysis",
    "market/GBP/USD/candles",
    "market/GBP/USD/analysis",
    "market/NZD/USD/candles",
    "market/NZD/USD/analysis",
    "market/USD/CAD/candles",
    "market/USD/CAD/analysis",
    "market/USD/JPY/candles",
    "market/USD/JPY/analysis"
  ]);
  if (!(getAllowed.has(path) || isMarket || (reviewMatch && method === "GET") || (reviewMatch && method === "POST"))) {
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
  try {
    const upstream = await fetch(
      "https://vektor-prediction-api-production.up.railway.app/" + path + suffix,
      { method, headers, body, cache: "no-store" }
    );
    const responseBody = await upstream.text();
    res.status(upstream.status);
    res.setHeader("content-type", upstream.headers.get("content-type") || "application/json");
    // Market chart and analysis are read-only GETs. A short edge cache keeps the
    // first paint fast, so the UI does not show its demo series while waiting.
    const cacheable = method === "GET" && isMarket;
    res.setHeader(
      "cache-control",
      cacheable ? "public, s-maxage=20, stale-while-revalidate=300" : "no-store, max-age=0"
    );
    res.send(responseBody);
  } catch {
    res.status(502).json({ error: "Backend unavailable" });
  }
}
