export default async function handler(req, res) {
  const method = req.method || "GET";
  if (method !== "GET" && method !== "POST") {
    res.status(405).json({ error: "Method not allowed" });
    return;
  }

  const supplied = String(req.headers["x-site-password"] || "");
  const expected = String(process.env.SITE_PASSWORD || "");
  if (!expected || supplied !== expected) {
    res.status(401).json({ error: "Unauthorized" });
    return;
  }

  const path = String(req.query?.path || "");
  const reviewMatch = /^predictions\/[0-9a-fA-F-]{36}\/manual-review$/.test(path);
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
    "market/EUR/USD/candles"
  ]);
  if (!(getAllowed.has(path) || (reviewMatch && method === "GET") ||
        (reviewMatch && method === "POST"))) {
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
    res.setHeader("cache-control", "no-store, max-age=0");
    res.send(responseBody);
  } catch {
    res.status(502).json({ error: "Backend unavailable" });
  }
}
