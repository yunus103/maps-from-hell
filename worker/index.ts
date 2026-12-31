// Cloudflare Worker in front of the static assets. wrangler.jsonc runs it only for /api/* and the videos in /media;
// every other request is served straight from the assets (cache rules in public/_headers). Bundled by wrangler, not by Vite.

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

// Static assets ignore Range and always send the whole file, and Safari plays no video from a host that does.
declare class FixedLengthStream extends TransformStream<Uint8Array, Uint8Array> {
  constructor(length: number); // workerd's own: the response gets this Content-Length
}
const VIDEO = /^\/media\/[\w-]+\.mp4$/;
const CHUNK = 1 << 20; // bytes in memory per request; few, large reads keep the CPU time low
const sizes = new Map<string, number>(); // ETag -> bytes

type Range = { start: number; end: number }; // both inclusive

// null: no range, or one this server ignores (several at once, another unit, nonsense). The whole file answers those.
function parseRange(header: string | null, size: number): Range | 'outside' | null {
  const m = /^bytes=(\d*)-(\d*)$/i.exec(header?.trim() ?? '');
  if (!m || (!m[1] && !m[2])) return null;
  const last = size - 1;
  if (!m[1]) return Number(m[2]) > 0 ? { start: Math.max(0, size - Number(m[2])), end: last } : 'outside';
  const start = Number(m[1]);
  if (m[2] && Number(m[2]) < start) return null;
  return start > last ? 'outside' : { start, end: m[2] ? Math.min(Number(m[2]), last) : last };
}

// The next `count` bytes in pieces of up to CHUNK, each only valid until the next one is asked for.
async function* pieces(reader: ReadableStreamBYOBReader, count: number): AsyncGenerator<Uint8Array<ArrayBuffer>> {
  let buffer = new ArrayBuffer(Math.min(count, CHUNK));
  while (count > 0) {
    const want = Math.min(count, CHUNK);
    const { value }: { value?: Uint8Array<ArrayBuffer> } = await reader.read(new Uint8Array(buffer, 0, want), { min: want });
    if (!value?.byteLength) return;
    count -= value.byteLength;
    yield value;
    buffer = value.buffer;
  }
}

// The assets don't always say how long a file is: then it is read through once and remembered.
async function sizeOf(asset: Response, etag: string, url: string, env: Env): Promise<number> {
  const known = Number(asset.headers.get('content-length')) || sizes.get(etag);
  if (known) return known;
  let size = 0;
  const reader = (await env.ASSETS.fetch(new Request(url))).body!.getReader({ mode: 'byob' });
  for await (const piece of pieces(reader, Infinity)) size += piece.byteLength;
  sizes.set(etag, size);
  return size;
}

async function copyRange(from: ReadableStream<Uint8Array>, to: WritableStream<Uint8Array>, { start, end }: Range) {
  const reader = from.getReader({ mode: 'byob' });
  const writer = to.getWriter();
  try {
    for await (const _ of pieces(reader, start));
    for await (const piece of pieces(reader, end - start + 1)) await writer.write(piece);
    await writer.close();
  } catch (e) {
    await writer.abort(e).catch(() => {}); // the viewer sought elsewhere or left
  } finally {
    await reader.cancel().catch(() => {});
  }
}

async function video(request: Request, env: Env): Promise<Response> {
  const asset = await env.ASSETS.fetch(request); // answers If-None-Match and other methods by itself
  if (asset.status !== 200) return asset;
  const etag = asset.headers.get('etag') ?? '';
  const size = await sizeOf(asset, etag, request.url, env);
  const headers = new Headers({
    'content-type': 'video/mp4', 'accept-ranges': 'bytes', 'cache-control': 'public, max-age=86400', etag,
    'content-length': String(size),
  });
  if (request.method === 'HEAD') return new Response(null, { headers });
  const ifRange = request.headers.get('if-range');
  const range = ifRange && ifRange !== etag ? null : parseRange(request.headers.get('range'), size);
  if (!range) return new Response(asset.body, { headers });
  if (range === 'outside') {
    await asset.body?.cancel();
    headers.set('content-range', `bytes */${size}`);
    headers.set('content-length', '0');
    return new Response(null, { status: 416, headers });
  }
  const length = range.end - range.start + 1;
  headers.set('content-range', `bytes ${range.start}-${range.end}/${size}`);
  headers.set('content-length', String(length));
  if (length === size) return new Response(asset.body, { status: 206, headers }); // how browsers open a video: nothing to cut
  const { readable, writable } = new FixedLengthStream(length);
  void copyRange(asset.body!, writable, range);
  return new Response(readable, { status: 206, headers });
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const { pathname } = new URL(request.url);
    if (VIDEO.test(pathname)) return video(request, env);
    if (pathname === '/api/feedback') {
      try {
        return await feedback(request, env);
      } catch {
        return reply(500, { error: 'server' });
      }
    }
    if (pathname.startsWith('/api/')) return reply(404, { error: 'not_found' });
    return env.ASSETS.fetch(request);
  },
};
