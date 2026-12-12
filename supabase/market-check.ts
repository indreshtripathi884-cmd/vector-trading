// Supabase Edge Function: a protected, read-only market API probe.
// Deployment must set verify_jwt=true. Never expose TWELVEDATA_API_KEY in a response.
Deno.serve(async (request) => {
  const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' } });
  if (request.method !== 'GET') return json({ error: 'Method not allowed' }, 405);
  const configured = Deno.env.get('TWELVEDATA_API_KEY');
  if (!configured) return json({ status: 'NOT CONFIGURED', detail: 'TWELVEDATA_API_KEY missing' }, 503);
  const ctrl = new AbortController(); const timer = setTimeout(() => ctrl.abort(), 8000);
  try {
    const url = new URL('https://api.twelvedata.com/time_series');
    url.searchParams.set('symbol', 'EUR/USD'); url.searchParams.set('interval', '1min');
    url.searchParams.set('outputsize', '5'); url.searchParams.set('timezone', 'UTC');
    url.searchParams.set('apikey', configured);
    const response = await fetch(url, { signal: ctrl.signal, redirect: 'error' });
    if (response.status === 401 || response.status === 403) return json({ status: 'AUTHENTICATION FAILED' }, 502);
    if (response.status === 429) return json({ status: 'RATE LIMITED' }, 502);
    if (!response.ok) return json({ status: 'SERVICE UNAVAILABLE', http_status: response.status }, 502);
    const body = await response.json();
    if (body.status === 'error') return json({ status: 'PROVIDER ERROR', code: body.code ?? null, detail: String(body.message ?? 'Request rejected').slice(0, 160) }, 502);
    if (!Array.isArray(body.values) || !body.values.length || !body.values.every((v: Record<string, unknown>) => v.datetime && v.open && v.high && v.low && v.close)) return json({ status: 'DATA UNAVAILABLE', detail: 'No validated 1-minute OHLC for EUR/USD' }, 502);
    const newest = body.values[0];
    return json({ status: 'CONNECTED', symbol: 'EUR/USD', interval: '1min', returned_candles: body.values.length, latest_timestamp: newest.datetime, note: 'Connectivity only; six-month depth and live monitoring not verified' });
  } catch { return json({ status: 'CONNECTION ERROR', detail: 'Provider timed out or returned invalid data' }, 502); }
  finally { clearTimeout(timer); }
});
