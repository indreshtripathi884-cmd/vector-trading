(function attachQbotSupabaseAuth(root, factory) {
  const api = factory(root);
  if (typeof module === 'object' && module.exports) module.exports = api;
  if (root) root.QbotSupabaseAuth = api;
})(typeof globalThis === 'undefined' ? this : globalThis, function createQbotSupabaseAuthModule(root) {
  'use strict';

  const SESSION_KEY = 'qbot.supabase.session.v1';
  const ALLOWED_VIEWS = new Set(['status', 'market', 'history', 'analytics']);

  function makeError(code, message, status) {
    const error = new Error(message);
    error.name = 'QbotAuthError';
    error.code = code;
    if (Number.isFinite(status)) error.status = status;
    return error;
  }

  function isPublishableKey(value) {
    if (typeof value !== 'string' || !value) return false;
    if (/^sb_publishable_[A-Za-z0-9_-]+$/.test(value)) return true;
    const parts = value.split('.');
    if (parts.length !== 3) return false;
    try {
      const decode = root && typeof root.atob === 'function' ? root.atob.bind(root) : globalThis.atob;
      const binary = decode(parts[1].replace(/-/g, '+').replace(/_/g, '/'));
      const bytes = Uint8Array.from(binary, character => character.charCodeAt(0));
      const payload = JSON.parse(new TextDecoder().decode(bytes));
      return payload.role === 'anon';
    } catch {
      return false;
    }
  }

  function defaultStorage() {
    try {
      return root && root.sessionStorage ? root.sessionStorage : null;
    } catch {
      return null;
    }
  }

  function createQbotSupabaseAuth(options = {}) {
    const fetchImpl = options.fetchImpl || (root && typeof root.fetch === 'function' ? root.fetch.bind(root) : null);
    const storage = options.storage === undefined ? defaultStorage() : options.storage;
    const configPath = options.configPath || '/api/supabase-config';
    let configPromise = null;
    let config = null;
    let session = null;
    let refreshPromise = null;

    function readSession() {
      if (!storage || typeof storage.getItem !== 'function') return null;
      try {
        const raw = storage.getItem(SESSION_KEY);
        if (!raw) return null;
        const value = JSON.parse(raw);
        if (!value || typeof value.access_token !== 'string' || !value.access_token
          || typeof value.refresh_token !== 'string' || !value.refresh_token
          || !Number.isFinite(Number(value.expires_at))) return null;
        return {
          access_token: value.access_token,
          refresh_token: value.refresh_token,
          expires_at: Number(value.expires_at),
          user: value.user && typeof value.user === 'object'
            ? { id: value.user.id || null, email: value.user.email || null }
            : null
        };
      } catch {
        return null;
      }
    }

    function clearSession() {
      session = null;
      if (storage && typeof storage.removeItem === 'function') {
        try { storage.removeItem(SESSION_KEY); } catch { /* Storage may be disabled by the browser. */ }
      }
    }

    function storeSession(payload) {
      if (!payload || typeof payload.access_token !== 'string' || !payload.access_token
        || typeof payload.refresh_token !== 'string' || !payload.refresh_token) {
        clearSession();
        throw makeError('INVALID_SESSION', 'Supabase did not return a usable user session.');
      }
      const expiresIn = Number(payload.expires_in);
      const suppliedExpiry = Number(payload.expires_at);
      const expiresAt = Number.isFinite(suppliedExpiry) && suppliedExpiry > 0
        ? suppliedExpiry
        : Math.floor(Date.now() / 1_000) + (Number.isFinite(expiresIn) && expiresIn > 0 ? expiresIn : 3_600);
      session = {
        access_token: payload.access_token,
        refresh_token: payload.refresh_token,
        expires_at: expiresAt,
        user: payload.user && typeof payload.user === 'object'
          ? { id: payload.user.id || null, email: payload.user.email || null }
          : null
      };
      if (storage && typeof storage.setItem === 'function') {
        try { storage.setItem(SESSION_KEY, JSON.stringify(session)); } catch { /* Keep this session in memory only. */ }
      }
      return session;
    }

    async function jsonResponse(response, fallbackMessage) {
      let body = null;
      try { body = await response.json(); } catch { /* A blank or non-JSON response is handled as HTTP failure. */ }
      if (!response.ok) {
        if (response.status === 429) throw makeError('RATE_LIMITED', 'Too many sign-in attempts. Wait before trying again.', response.status);
        if (response.status === 401 || response.status === 400) throw makeError('AUTH_REJECTED', fallbackMessage, response.status);
        throw makeError('AUTH_SERVICE_ERROR', fallbackMessage, response.status);
      }
      return body;
    }

    async function getConfig() {
      if (config) return config;
      if (configPromise) return configPromise;
      if (typeof fetchImpl !== 'function') throw makeError('CONFIG_UNAVAILABLE', 'Supabase client configuration is unavailable.');
      configPromise = (async () => {
        let response;
        try {
          response = await fetchImpl(configPath, {
            method: 'GET',
            headers: { Accept: 'application/json' },
            cache: 'no-store',
            credentials: 'same-origin'
          });
        } catch {
          throw makeError('CONFIG_UNAVAILABLE', 'Supabase client configuration could not be loaded.');
        }
        const payload = await jsonResponse(response, 'Supabase client configuration could not be loaded.');
        const supabaseUrl = typeof payload?.supabaseUrl === 'string' ? payload.supabaseUrl : '';
        const publishableKey = typeof payload?.publishableKey === 'string' ? payload.publishableKey : '';
        let parsedUrl;
        try { parsedUrl = new URL(supabaseUrl); } catch { parsedUrl = null; }
        const validHost = parsedUrl && (parsedUrl.hostname.endsWith('.supabase.co') || parsedUrl.hostname === 'localhost');
        if (!parsedUrl || (parsedUrl.protocol !== 'https:' && parsedUrl.hostname !== 'localhost')
          || !validHost || !isPublishableKey(publishableKey)) {
          throw makeError('CONFIG_INVALID', 'Supabase client configuration is missing or unsafe.');
        }
        config = {
          supabaseUrl: parsedUrl.origin,
          publishableKey,
          marketDataDisplayAllowed: payload.marketDataDisplayAllowed === true
        };
        return config;
      })();
      try {
        return await configPromise;
      } catch (error) {
        configPromise = null;
        throw error;
      }
    }

    async function requestToken(grant, body, errorMessage) {
      const cfg = await getConfig();
      let response;
      try {
        response = await fetchImpl(`${cfg.supabaseUrl}/auth/v1/token?grant_type=${encodeURIComponent(grant)}`, {
          method: 'POST',
          headers: { apikey: cfg.publishableKey, 'Content-Type': 'application/json', Accept: 'application/json' },
          body: JSON.stringify(body),
          cache: 'no-store',
          credentials: 'omit',
          redirect: 'error'
        });
      } catch {
        throw makeError('AUTH_NETWORK_ERROR', 'Supabase sign-in could not be reached.');
      }
      return jsonResponse(response, errorMessage);
    }

    async function refreshSession() {
      if (refreshPromise) return refreshPromise;
      if (!session || !session.refresh_token) {
        clearSession();
        throw makeError('LOGIN_REQUIRED', 'Sign in to access Q-bot market data.');
      }
      refreshPromise = (async () => {
        try {
          const payload = await requestToken('refresh_token', { refresh_token: session.refresh_token }, 'Your Supabase session expired. Sign in again.');
          return storeSession(payload);
        } catch (error) {
          clearSession();
          if (error.code === 'RATE_LIMITED') throw error;
          throw makeError('LOGIN_REQUIRED', 'Your Supabase session expired. Sign in again.', error.status);
        }
      })();
      try {
        return await refreshPromise;
      } finally {
        refreshPromise = null;
      }
    }

    async function activeSession() {
      if (!session) session = readSession();
      if (!session) return null;
      if (session.expires_at * 1_000 <= Date.now() + 60_000) return refreshSession();
      return session;
    }

    async function initialize() {
      await getConfig();
      session = readSession();
      if (!session) return null;
      try {
        session = await activeSession();
        return session ? session.user : null;
      } catch (error) {
        clearSession();
        if (error.code === 'RATE_LIMITED') throw error;
        return null;
      }
    }

    async function signIn(email, password) {
      const normalizedEmail = String(email || '').trim();
      const rawPassword = String(password || '');
      if (!normalizedEmail || !rawPassword) throw makeError('INVALID_CREDENTIALS', 'Enter your Supabase email and password.');
      const payload = await requestToken('password', { email: normalizedEmail, password: rawPassword }, 'Sign-in failed. Check your email and password.');
      return storeSession(payload).user;
    }

    async function signOut() {
      const previous = session || readSession();
      clearSession();
      if (!previous || !previous.access_token) return;
      try {
        const cfg = await getConfig();
        await fetchImpl(`${cfg.supabaseUrl}/auth/v1/logout`, {
          method: 'POST',
          headers: {
            apikey: cfg.publishableKey,
            Authorization: `Bearer ${previous.access_token}`,
            Accept: 'application/json'
          },
          cache: 'no-store',
          credentials: 'omit',
          redirect: 'error'
        });
      } catch { /* Local sign-out remains effective if the network is unavailable. */ }
    }

    async function request(view, params = {}) {
      if (!ALLOWED_VIEWS.has(view)) throw makeError('ROUTE_NOT_ALLOWED', 'This read-only Q-bot view is not allowed.');
      const cfg = await getConfig();
      const current = await activeSession();
      if (!current) throw makeError('LOGIN_REQUIRED', 'Sign in to access Q-bot market data.');
      const query = new URLSearchParams({ view });
      for (const [key, value] of Object.entries(params || {})) {
        if (value !== undefined && value !== null) query.set(key, String(value));
      }
      const url = new URL('/functions/v1/fx-client', cfg.supabaseUrl);
      url.search = query.toString();

      async function call(accessToken) {
        let response;
        try {
          response = await fetchImpl(url.toString(), {
            method: 'GET',
            headers: {
              apikey: cfg.publishableKey,
              Authorization: `Bearer ${accessToken}`,
              Accept: 'application/json'
            },
            cache: 'no-store',
            credentials: 'omit',
            redirect: 'error'
          });
        } catch {
          throw makeError('API_NETWORK_ERROR', 'The authenticated Supabase read request could not be reached.');
        }
        let body = null;
        try { body = await response.json(); } catch { /* The caller receives a generic contract error. */ }
        return { response, body };
      }

      let result = await call(current.access_token);
      if (result.response.status === 401) {
        const renewed = await refreshSession();
        result = await call(renewed.access_token);
      }
      if (result.response.status === 401) {
        clearSession();
        throw makeError('LOGIN_REQUIRED', 'Your Supabase session expired. Sign in again.', 401);
      }
      if (!result.response.ok) {
        const status = result.response.status;
        const message = status === 403
          ? 'This Supabase account is not authorized for Q-bot read access.'
          : status === 503
            ? 'The Supabase market-data service is temporarily unavailable.'
            : `Supabase read request failed (HTTP ${status}).`;
        throw makeError('API_REQUEST_FAILED', message, status);
      }
      if (!result.body || typeof result.body !== 'object' || Array.isArray(result.body)) {
        throw makeError('INVALID_API_RESPONSE', 'Supabase returned an invalid Q-bot response.');
      }
      return result.body;
    }

    return {
      initialize,
      signIn,
      signOut,
      request,
      async marketDataDisplayAllowed() {
        return (await getConfig()).marketDataDisplayAllowed;
      },
      currentUser() {
        if (!session) session = readSession();
        return session?.user || null;
      }
    };
  }

  const instance = createQbotSupabaseAuth();
  return { ...instance, createQbotSupabaseAuth };
});
