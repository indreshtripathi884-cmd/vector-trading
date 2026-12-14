export default function handler(req, res) {
  res.setHeader("Cache-Control", "public, max-age=300, s-maxage=300");
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  res.status(200).json({
    supabaseUrl: process.env.VITE_SUPABASE_URL || "",
    supabasePublishableKey: process.env.VITE_SUPABASE_ANON_KEY || ""
  });
}
