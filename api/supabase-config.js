function isPublishableKey(value) {
  if (typeof value !== 'string' || !value) return false;
  if (/^sb_publishable_[A-Za-z0-9_-]+$/.test(value)) return true;
  const parts = value.split('.');
  if (parts.length !== 3) return false;
  try {
    const payload = JSON.parse(Buffer.from(parts[1], 'base64url').toString('utf8'));
    return payload.role === 'anon';
  } catch {
    return false;
  }
}

export default function handler(req, res) {
  res.setHeader('Cache-Control', 'no-store, max-age=0');
  res.setHeader('X-Content-Type-Options', 'nosniff');
  if (req.method !== 'GET') {
    res.status(405).json({ error: 'Method not allowed' });
    return;
  }

  const configuredUrl = process.env.VITE_SUPABASE_URL || process.env.SUPABASE_URL || '';
  const publishableKey = process.env.VITE_SUPABASE_ANON_KEY
    || process.env.VITE_SUPABASE_PUBLISHABLE_KEY
    || process.env.SUPABASE_PUBLISHABLE_KEY
    || process.env.SUPABASE_ANON_KEY
    || '';
  let supabaseUrl;
  try {
    const parsed = new URL(configuredUrl);
    if (parsed.protocol !== 'https:' || !parsed.hostname.endsWith('.supabase.co')) throw new Error('Invalid Supabase URL');
    supabaseUrl = parsed.origin;
  } catch {
    res.status(503).json({ error: 'Supabase client configuration unavailable' });
    return;
  }
  if (!isPublishableKey(publishableKey)) {
    res.status(503).json({ error: 'Supabase publishable client key unavailable' });
    return;
  }

  res.status(200).json({
    supabaseUrl,
    publishableKey,
    marketDataDisplayAllowed: process.env.QBOT_MARKET_DISPLAY_LICENSED === 'true'
  });
}
