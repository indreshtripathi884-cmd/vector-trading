export default function handler(req, res) {
  res.setHeader("Cache-Control", "no-store, max-age=0, must-revalidate");
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("X-Content-Type-Options", "nosniff");
  res.setHeader("Vary", "Origin");
  res.status(200).json({
    supabaseUrl: process.env.VITE_SUPABASE_URL || "",
    supabasePublishableKey: process.env.VITE_SUPABASE_ANON_KEY || ""
  });
}
