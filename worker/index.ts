// Cloudflare Worker in front of the static assets. wrangler.jsonc runs it only for /api/*; every other request is
// served straight from the assets (cache rules in public/_headers). Bundled by wrangler, not by Vite.

interface D1Statement {
  bind(...values: unknown[]): D1Statement;
  run(): Promise<unknown>;
  first<T>(): Promise<T | null>;
}
interface D1Database {
  prepare(sql: string): D1Statement;
}
interface RateLimiter {
  limit(options: { key: string }): Promise<{ success: boolean }>;
}
interface Env {
  ASSETS: { fetch(request: Request): Promise<Response> };
  DB?: D1Database; // absent until the D1 database is created and bound in wrangler.jsonc
  FEEDBACK_LIMIT?: RateLimiter;
}

const MAX_BODY = 8 * 1024; // bytes; the longest valid message is 2000 characters plus a few short fields
const MAX_TEXT = 2000; // characters
const MAX_CONTACT = 200;
// All senders together: a flood fills this, not the table. Counted from the table, so nothing about the sender is kept.
const HOURLY_CAP = 120;
const DEVICES = ['mobile', 'tablet', 'desktop'];

const reply = (status: number, body: Record<string, unknown>, headers: Record<string, string> = {}) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store', ...headers },
  });

// Characters as SQLite's length() counts them (code points), so the table's CHECK and this limit agree.
const chars = (s: string) => [...s].length;

// A short optional label (build id, language, page): trimmed and cut, never a reason to reject the message.
function label(v: unknown, max: number): string | null {
  if (typeof v !== 'string') return null;
  const s = [...v.trim()].slice(0, max).join('');
  return s || null;
}

async function feedback(request: Request, env: Env): Promise<Response> {
  if (request.method !== 'POST') return reply(405, { error: 'method' }, { allow: 'POST' });
  // Same-origin only: the game posts from its own page; a cross-site form or script is turned away.
  const origin = request.headers.get('origin');
  if (origin && origin !== new URL(request.url).origin) return reply(403, { error: 'origin' });
  if (!(request.headers.get('content-type') ?? '').includes('application/json')) return reply(415, { error: 'type' });
  if (Number(request.headers.get('content-length') ?? 0) > MAX_BODY) return reply(413, { error: 'size' });

  const raw = await request.text();
  if (raw.length > MAX_BODY) return reply(413, { error: 'size' });
  let body: Record<string, unknown>;
  try {
    const parsed: unknown = JSON.parse(raw);
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) return reply(400, { error: 'body' });
    body = parsed as Record<string, unknown>;
  } catch {
    return reply(400, { error: 'body' });
  }

  const text = typeof body.text === 'string' ? body.text.trim() : '';
  if (!text || chars(text) > MAX_TEXT) return reply(400, { error: 'text' });
  const contactRaw = body.contact === undefined || body.contact === null ? '' : body.contact;
  if (typeof contactRaw !== 'string') return reply(400, { error: 'contact' });
  const contact = contactRaw.trim();
  if (chars(contact) > MAX_CONTACT) return reply(400, { error: 'contact' });
  const device = typeof body.device === 'string' && DEVICES.includes(body.device) ? body.device : null;

  if (!env.DB) return reply(503, { error: 'unavailable' });

  // Per sender, counted in memory at the Cloudflare location; the address is only the counter's key, never stored.
  if (env.FEEDBACK_LIMIT) {
    const key = request.headers.get('cf-connecting-ip') ?? 'unknown';
    if (!(await env.FEEDBACK_LIMIT.limit({ key })).success) return reply(429, { error: 'rate' });
  }
  const recent = await env.DB.prepare(
    "SELECT COUNT(*) AS n FROM feedback WHERE created_at > strftime('%Y-%m-%dT%H:%M:%SZ', 'now', '-1 hour')",
  ).first<{ n: number }>();
  if ((recent?.n ?? 0) >= HOURLY_CAP) return reply(429, { error: 'rate' });

  // public/privacy.html: kept for at most two years.
  await env.DB.prepare("DELETE FROM feedback WHERE created_at < strftime('%Y-%m-%dT%H:%M:%SZ', 'now', '-2 years')").run();
  await env.DB.prepare('INSERT INTO feedback (text, contact, build, lang, device, page) VALUES (?, ?, ?, ?, ?, ?)')
    .bind(text, contact || null, label(body.build, 40), label(body.lang, 8), device, label(body.page, 200))
    .run();
  return reply(201, { ok: true });
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const { pathname } = new URL(request.url);
    if (pathname === '/api/feedback') {
      try {
        return await feedback(request, env);
      } catch {
        return reply(500, { error: 'server' });
      }
    }
    if (pathname.startsWith('/api/')) return reply(404, { error: 'not_found' });
    return env.ASSETS.fetch(request); // not reached while run_worker_first only lists /api/*
  },
};
