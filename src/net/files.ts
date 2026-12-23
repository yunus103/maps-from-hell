// Every file the game fetches goes through here: nobody downstream has to think about a connection that drops, stalls
// or sits on an old deploy. index.html loads this ahead of the game, so three's loaders, rapier and the voice packs all
// get this fetch without knowing.
// - A request that fails, or during which the whole connection has been silent for STALL_S, is made again (with a pause
//   that grows) as long as it gets further than before. Only then does the caller hear of it.
// - The host can't send the rest of a file (no Range on Cloudflare's static assets): every try starts at its first
//   byte. So models come in parts of about 1 MB, which a line that keeps dropping still gets through.
// - Models come gzipped (.z), which no host does by itself for them (kit3.glb 8.3 -> 5.7 MB), and are unpacked here.
// - Map, model and decoder files come from the hashed copies a build makes (vite.config.ts), which browsers may cache
//   for good. When a copy is missing (a page left open across a deploy), broken or won't come, the plain file is used.
// - Under /assets the host has the browser keep a 404 for a year as well: what is missing is asked for once more past
//   the cache.
import { bootBytes, bootFailed } from '../ui/boot';
import { hashedNames, type Copy } from './hashedNames';

declare const __HASHED__: Record<string, Copy>; // "map/kit3.glb" -> its copy; empty on the dev server

const TRIES = 6; // in a row without a byte more; one less for a hashed copy, which has the plain file to go to
const PAUSE_MS = [500, 2000, 4000]; // before the 2nd, the 3rd and every further one: they outlast a short outage
const STALL_S = 10;
const STALL_TRIES = 3; // what a silent try counts: it took long enough
const OFFLINE_MS = 30000; // how long an offline browser is believed before asking the network again
const REFRESH_MS = 5000;
const FILE = /\.(glb|bin|wasm|json|webp|png|jpg|gif|ktx2|mp3|js)$/;

const BASE = new URL(import.meta.env.BASE_URL, location.href).href;
const native = window.fetch.bind(window);
const absolute = (url: string) => new URL(url, location.href).href;

// Some hosts answer a missing file with the page itself.
const missing = (r: Response) => r.status === 404 || (r.headers.get('content-type') ?? '').includes('text/html');

// Silence is counted over all requests together: on a slow line one of them may well wait for minutes behind the
// others. And in ticks, not in clock time: a long block of the main thread or a sleeping phone is not a silent line.
const live = new Map<AbortController, number>(); // and the ticks since it was asked for: a new one has its STALL_S too
let silent = 0;
let ticker = 0;
class Stalled extends Error {}
function tick() {
  if (!live.size) {
    clearInterval(ticker);
    ticker = 0;
    return;
  }
  silent++;
  for (const [a, age] of [...live]) {
    live.set(a, age + 1);
    if (Math.min(silent, age + 1) < STALL_S) continue;
    bootFailed('slow'); // the boot screen says so until something moves again
    a.abort(new Stalled(`no data for ${STALL_S} s`));
  }
}

function untilRetry(tries: number): Promise<unknown> {
  if (navigator.onLine) return new Promise((r) => setTimeout(r, PAUSE_MS[Math.min(Math.max(tries, 1), PAUSE_MS.length) - 1]));
  bootFailed('slow');
  return new Promise((r) => {
    addEventListener('online', r, { once: true });
    setTimeout(r, OFFLINE_MS);
  });
}

class GaveUp extends Error {}

// One file of the host, with its retries.
async function load(url: string, init: RequestInit, caller?: AbortSignal | null, maxTries = TRIES): Promise<Response> {
  let tries = 0;
  let got = 0; // bytes handed on so far
  let dropped = false; // by the reader
  let cache = init.cache;
  let abort!: AbortController;
  const done = () => void live.delete(abort);

  async function connect(): Promise<Response> {
    for (;;) {
      abort = new AbortController();
      live.set(abort, 0);
      ticker ||= window.setInterval(tick, 1000);
      try {
        const r = await native(url, { ...init, cache, signal: abort.signal });
        silent = 0;
        if (missing(r) && cache !== 'reload') {
          done();
          cache = 'reload';
          continue;
        }
        if (r.status >= 500 || r.status === 429) throw new Error(`HTTP ${r.status}`);
        return r;
      } catch (err) {
        await again(err);
      }
    }
  }
  // Waits for the next try, or gives up.
  async function again(err: unknown) {
    done();
    if (navigator.onLine) tries += err instanceof Stalled ? STALL_TRIES : 1; // offline costs none: the player may just be in a tunnel
    cache = 'reload'; // or the browser has this try wait for the answer to the last one, a preload's included
    if (caller?.aborted || dropped) throw err;
    if (tries >= maxTries) throw new GaveUp(`${url.slice(BASE.length)}: ${String(err)}`);
    console.warn(`[net] ${url.slice(BASE.length)}: ${String(err)}, trying again`);
    await untilRetry(err instanceof Stalled ? 1 : tries); // after a silence it has waited enough
    if (dropped) throw err;
  }

  const first = await connect();
  if (!first.ok || !first.body) {
    done();
    return first;
  }
  const body = new ReadableStream<Uint8Array<ArrayBuffer>>({
    // All of it as it comes, asked for or not: prefetch() has no reader yet.
    async start(out) {
      let res = first;
      let skip = 0; // already handed on, sent again
      for (;;) {
        try {
          const reader = res.body!.getReader();
          for (;;) {
            const { done: end, value } = await reader.read();
            silent = 0;
            if (end) break;
            const fresh = skip < value.length ? value.subarray(skip) : null;
            skip -= Math.min(skip, value.length);
            if (!fresh || dropped) continue;
            got += fresh.length;
            tries = 0;
            bootBytes(fresh.length);
            out.enqueue(fresh);
          }
          done();
          return dropped ? undefined : out.close();
        } catch (err) {
          try {
            await again(err);
            res = await connect();
            if (!res.ok || !res.body) throw new Error(`HTTP ${res.status}`);
            skip = got;
          } catch (last) {
            done();
            return dropped ? undefined : out.error(last);
          }
        }
      }
    },
    cancel() {
      dropped = true;
      abort.abort();
      done();
    },
  });
  const headers = new Headers(first.headers);
  if (headers.has('content-encoding')) headers.delete('content-length'); // `body` is decoded
  headers.delete('content-encoding');
  return new Response(body, { status: first.status, statusText: first.statusText, headers });
}

// The hashed copy of a file, whole and unpacked: only the end (gzip's checksum) tells that all of it is right.
async function loadCopy(urls: string[], init: RequestInit, caller?: AbortSignal | null): Promise<Response> {
  const asked = urls.map((url) => load(url, init, caller, TRIES - 1));
  try {
    const parts = await Promise.all(asked);
    const bad = parts.find((r) => !r.ok || !r.body || missing(r));
    if (bad) throw new Error(`copy: HTTP ${bad.status}`);
    if (!urls[0].endsWith('.z')) return new Response(await parts[0].arrayBuffer(), { headers: { 'content-type': parts[0].headers.get('content-type') ?? '' } });
    const gunzip = new DecompressionStream('gzip');
    const all = new Response(gunzip.readable).arrayBuffer();
    all.catch(() => {}); // the writing side fails as well
    for (const { body } of parts) await body!.pipeTo(gunzip.writable as WritableStream<Uint8Array>, { preventClose: true });
    await gunzip.writable.close();
    return new Response(await all, { headers: { 'content-type': 'model/gltf-binary' } });
  } catch (err) {
    for (const p of asked) void p.then((r) => r.body?.cancel()).catch(() => {});
    throw err;
  }
}

async function open(href: string, init: RequestInit, caller?: AbortSignal | null): Promise<Response> {
  const file = href.startsWith(BASE) ? href.slice(BASE.length) : '';
  const copy = __HASHED__[file];
  if (!copy || (copy[1] && typeof DecompressionStream === 'undefined')) return load(href, init, caller);
  try {
    return await loadCopy(hashedNames(file, copy).map((name) => BASE + name), init, caller);
  } catch (err) {
    if (caller?.aborted) throw err;
    console.warn(`[net] ${file}: ${String(err)}, taking the plain file`);
    return load(href, init, caller, err instanceof GaveUp ? 2 : TRIES);
  }
}

// What the browser loads by itself (scripts, styles, workers) has no retries: whatever it was told is missing is asked
// for past the cache, so that the next attempt finds it. Takes a few seconds at most.
const refresh = (urls: string[]) =>
  within(Promise.allSettled(urls.map(async (url) => missing(await native(url, { cache: 'force-cache' })) && native(url, { cache: 'reload' }))), REFRESH_MS);

// The game does without a worker that didn't load; the next visit needn't.
if (window.Worker)
  window.Worker = class extends window.Worker {
    constructor(url: string | URL, options?: WorkerOptions) {
      super(url, options);
      this.addEventListener('error', () => void refresh([String(url)]), { once: true });
    }
  };

// import() with a second chance. chunk(() => import('./x')): the bundler has to see the import itself.
export async function chunk<T>(load: () => Promise<T>): Promise<T> {
  try {
    return await load();
  } catch (err) {
    console.warn('[net] a chunk did not load, trying again:', err);
    const links = [...document.querySelectorAll<HTMLLinkElement>('link[rel=modulepreload], link[rel=stylesheet]')];
    const named = /https?:\S+\.js/.exec(String(err)); // only Chrome says which
    await refresh([...new Set([...links.map((l) => l.href), ...(named ?? [])])]);
    for (const l of links) if (l.rel === 'stylesheet' && !l.sheet) l.replaceWith(l.cloneNode()); // the bundler asks for a style only once
    return load();
  }
}

const early = new Map<string, Promise<Response>>();
// Starts downloads whose user comes later in the boot; its fetch then finds them under way or done.
export function prefetch(urls: string[]) {
  for (const url of urls) {
    const href = absolute(url);
    if (early.has(href)) continue;
    const p = open(href, { priority: 'low', credentials: 'same-origin' });
    p.catch(() => {}); // whoever asks for it hears of it
    early.set(href, p);
  }
}

window.fetch = (input, init) => {
  const req = input instanceof Request ? input : null;
  const href = absolute(req ? req.url : String(input));
  const method = init?.method ?? req?.method ?? 'GET';
  if (method !== 'GET' || !href.startsWith(BASE) || !FILE.test(href)) return native(input, init);
  const waiting = early.get(href);
  early.delete(href);
  const opts: RequestInit = { credentials: req?.credentials, headers: req?.headers, ...init };
  return waiting ?? open(href, opts, init?.signal ?? req?.signal);
};

// The preloads in index.html, taken over at once: a <link> can stall without anybody noticing.
const links = [...document.querySelectorAll<HTMLLinkElement>('link[rel=preload][as=fetch]')].filter((l) => !l.href.endsWith('.wasm')); // rapier asks for it right away
prefetch(links.map((l) => l.dataset.file ?? l.href));

// An <img> gives neither progress nor a second try.
export async function loadImage(url: string): Promise<HTMLImageElement> {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
  const src = URL.createObjectURL(await r.blob());
  const img = new Image();
  img.src = src;
  try {
    await img.decode(); // off the main thread
  } finally {
    URL.revokeObjectURL(src);
  }
  return img;
}

// The same as a bitmap, decoded once and for all: uploading an <img> decodes and converts it on the main thread (a
// 2048 atlas 650 ms on a slow phone, a bitmap 50). A texture made of one is never flipped (flipY = false).
// Safari's early versions ignore the options, so it keeps to the <img>.
export const SAFARI = /^((?!chrome|android|crios|fxios).)*safari/i.test(navigator.userAgent);
export async function loadBitmap(url: string): Promise<HTMLImageElement | ImageBitmap> {
  if (SAFARI || typeof createImageBitmap === 'undefined') return loadImage(url);
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
  return createImageBitmap(await r.blob(), { premultiplyAlpha: 'none', colorSpaceConversion: 'none' });
}

export const within = <T>(p: Promise<T>, ms: number): Promise<T | undefined> =>
  Promise.race([p, new Promise<undefined>((r) => setTimeout(r, ms))]);

// Things the game can start without (skyline, boats, people, textures): whoever loads them adds them to the scene
// when they arrive. The boot gives them a moment before it warms up the shaders, and never waits for them otherwise.
const joining = new Set<Promise<unknown>>();
let arrived = () => {};
export function joinLater(p: Promise<unknown>, what: string) {
  const q: Promise<unknown> = p.then(
    () => arrived(),
    (err) => console.warn(`[net] going on without ${what}:`, err),
  ).finally(() => joining.delete(q));
  joining.add(q);
}
export const onArrival = (cb: () => void) => void (arrived = cb);
export async function lateArrivals(ms: number) {
  const end = performance.now() + ms;
  while (joining.size && performance.now() < end) await within(Promise.all(joining), end - performance.now());
}
