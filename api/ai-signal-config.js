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
  try {
    const p = path.join(process.cwd(), 'data', 'AI_SKILL_PAIR_MAP.json');
    const raw = fs.readFileSync(p, 'utf8');
    // Validate JSON
    JSON.parse(raw);
    res.status(200).send(raw);
  } catch (e) {
    res.status(404).json({ error: 'AI skill pair map not found', detail: String(e).slice(0,200) });
  }
}
