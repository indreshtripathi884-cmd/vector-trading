import fs from 'fs';
import path from 'path';

export default function handler(req, res) {
  res.setHeader('Cache-Control', 'no-store, max-age=0, must-revalidate');
  res.setHeader('Content-Type', 'application/json; charset=utf-8');
  res.setHeader('Access-Control-Allow-Origin', '*');
  res.setHeader('X-Content-Type-Options', 'nosniff');
  if (req.method === 'OPTIONS') {
    res.setHeader('Access-Control-Allow-Methods', 'GET, OPTIONS');
    res.setHeader('Access-Control-Allow-Headers', 'authorization, content-type');
    res.status(204).end();
    return;
  }
  // Try DATA_DIR (Railway volume) then repo data/, return 200 fallback instead of 404 to avoid browser error
  const candidates = [
    process.env.DATA_DIR ? path.join(process.env.DATA_DIR, 'AI_SKILL_PAIR_MAP.json') : null,
    path.join(process.cwd(), 'data', 'AI_SKILL_PAIR_MAP.json'),
    path.join(process.cwd(), 'backend', 'data', 'AI_SKILL_PAIR_MAP.json'),
  ].filter(Boolean);
  for (const p of candidates) {
    try {
      const raw = fs.readFileSync(p, 'utf8');
      JSON.parse(raw);
      res.status(200).send(raw);
      return;
    } catch {}
  }
  // No 404 — return empty map so frontend falls back to local, no browser error
  res.status(200).json({ version: 'fallback-empty', pairs: {}, note: 'No AI skill map found — using local fallback' });
}
