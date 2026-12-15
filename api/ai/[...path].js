export default async function handler(req, res) {
  const method = req.method || "GET";
  if (method !== "GET" && method !== "POST") {
    res.status(405).json({ error: "Method not allowed" });
    return;
  }
  // req.query.path is array for [...path] catch-all, or string
  let segs = req.query.path;
  if (!segs) segs = req.query["path"];
  // Next.js style: path is array of segments
  let pathPart = "";
  if (Array.isArray(segs)) pathPart = segs.join("/");
  else if (typeof segs === "string") pathPart = segs;
  else {
    // fallback: extract from URL
    try {
      const url = new URL(req.url, "https://qpoxy.buzz");
      pathPart = url.pathname.replace(/^\/api\/ai\/?/, "");
    } catch {}
  }
  const fullPath = "api/ai/" + pathPart;
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(req.query || {})) {
    if (key === "path" || key === "path[]") continue;
    if (value !== undefined) {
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
  const upstreamUrl = upstreamBase + fullPath + suffix;
  for (let attempt = 0; attempt < 3; attempt++) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 12000);
    try {
      const upstream = await fetch(upstreamUrl, { method, headers, body, cache: "no-store", signal: controller.signal });
      clearTimeout(timer);
      if (upstream.status >= 500 && attempt < 2) {
        await new Promise(r => setTimeout(r, 700 * (attempt + 1)));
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
        await new Promise(r => setTimeout(r, 700 * (attempt + 1)));
        continue;
      }
      res.setHeader("access-control-allow-origin", "*");
      res.status(502).json({ error: isAbort ? "Upstream timeout" : "Backend unavailable", detail: String(e).slice(0,200) });
      return;
    }
  }
}
