import { markTest, pageBack, pageClosing, pageInFront, pageOpened, person, played, reportPlay, setTelemetrySink, track, type EventProps } from '../game/telemetry';
import { getLang } from '../game/lang';
import { TIER } from '../quality';
import { readText, writeText } from '../storage';
import { BUILD } from './build';
import { currentStage } from './crashMark';
import { browserName, deviceClass, hostApp, systemName } from './device';

// Sends src/game/telemetry.ts events to PostHog EU with its plain capture API (no posthog-js): batched every few
// seconds and flushed when the page hides. No cookie, no name, no IP: a player is a random number kept in the
// browser, so PostHog can show one player's visits together (public/privacy.html says so). Off everywhere but on the live
// address, and when the browser asks not to be tracked (Do Not Track / Global Privacy Control).

const KEY = 'phc_yBBqXaWmnPdQaH4Nok5qhCUXcesJBgK47kkjfMbRbs3J'; // public by design: it can only write events
const LIVE_HOST = 'mapsfromhell.com';
const ENDPOINT = 'https://eu.i.posthog.com/batch/';
const PLAYER_KEY = 'mfh.player';
const FLUSH_MS = 4000;
const QUEUE_MAX = 50; // keeps a keepalive body far under the browser's 64 KB cap
const STALL_MS = 90_000; // index.html shows its retry button at the same point
const TICK_S = 5; // how often play time is counted
const IDLE_MS = 60_000; // without input
const ERRORS_MAX = 3; // js_error events per page load

type Captured = { event: string; timestamp: string; properties: Record<string, EventProps[string] | EventProps> };

const optedOut = (): boolean => {
  const nav = navigator as Navigator & { globalPrivacyControl?: boolean };
  return nav.globalPrivacyControl === true || nav.doNotTrack === '1';
};

const randomId = (): string =>
  typeof crypto.randomUUID === 'function' ? crypto.randomUUID() : `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;

// Made on the first visit, gone when the player clears the site's data. A damaged one ("null", "0") would be many players'.
function playerId(): string {
  const known = readText(PLAYER_KEY);
  if (known && /^[\w-]{10,64}$/.test(known)) return known;
  const id = randomId();
  writeText(PLAYER_KEY, id);
  return id;
}

// Where the player came from, as a word: ?utm_source, a friend's Daily Route link, else the app or site the link was opened
// in. Never the address. The assistants stand before the search engines whose names are in theirs.
const SITES: [RegExp, string][] = [
  [/chatgpt|openai/, 'chatgpt'], [/perplexity/, 'perplexity'], [/gemini\.google/, 'gemini'], [/copilot/, 'copilot'], [/claude\.ai/, 'claude'],
  [/instagram/, 'instagram'], [/threads\./, 'threads'], [/tiktok/, 'tiktok'], [/facebook/, 'facebook'], [/youtu/, 'youtube'], [/google\./, 'google'],
  [/bing\./, 'bing'], [/yandex\./, 'yandex'], [/duckduckgo/, 'duckduckgo'],
  [/(^|\.)(t\.co|x\.com|twitter\.com)$/, 'x'], [/reddit/, 'reddit'], [/whatsapp/, 'whatsapp'], [/discord/, 'discord'],
];
const siteOf = (host: string): string | undefined => SITES.find(([re]) => re.test(host))?.[1];
const query = new URLSearchParams(location.search);
function word(param: string): string | null {
  const v = query.get(param)?.toLowerCase();
  return v && /^[a-z0-9_.-]{1,32}$/.test(v) ? v : null;
}
function origin(): { source: string; medium: string | null } {
  const medium = word('utm_medium');
  const utm = word('utm_source');
  if (utm) return { source: (utm.includes('.') && siteOf(utm)) || utm, medium }; // some send their address: "chatgpt.com"
  if (query.has('rota')) return { source: 'friend', medium };
  const app = hostApp();
  if (app) return { source: app, medium };
  try {
    const { hostname, pathname } = new URL(document.referrer);
    if (hostname !== location.hostname) return { source: siteOf(hostname) ?? 'other', medium };
    // From one of our own pages (about, trailer): which one. The game itself is only a reload.
    if (pathname !== '/') return { source: 'site', medium: pathname.replaceAll('/', '') };
  } catch {
    // no referrer
  }
  return { source: 'direct', medium };
}

// The same for every event of the visit.
const visit = (): EventProps => ({
  build: BUILD, device: deviceClass(), os: systemName(), browser: browserName(), ...origin(), campaign: word('utm_campaign'),
  in_app: !!hostApp(), app: hostApp() ?? null,
  home_screen: matchMedia('(display-mode: fullscreen), (display-mode: standalone)').matches || (navigator as { standalone?: boolean }).standalone === true,
});

function createSender(key: string, from: EventProps) {
  const common: EventProps = { distinct_id: playerId(), $geoip_disable: true, ...from };
  let queue: Captured[] = [];
  let timer = 0;

  function flush(keepalive = false) {
    clearTimeout(timer);
    timer = 0;
    if (!queue.length) return;
    const body = JSON.stringify({ api_key: key, batch: queue, sent_at: new Date().toISOString() }); // sent_at: a device clock that is off gets corrected by it
    queue = [];
    // text/plain is a CORS-simple type: no preflight, so a keepalive send on page hide goes out.
    void fetch(ENDPOINT, { method: 'POST', body, keepalive, credentials: 'omit', headers: { 'content-type': 'text/plain' } }).catch(() => {});
  }

  function send(event: string, props: EventProps) {
    if (queue.length >= QUEUE_MAX) return;
    queue.push({
      event,
      timestamp: new Date().toISOString(),
      properties: {
        ...common, lang: getLang(), graphics: TIER, ...props,
        // The player's row in PostHog's list of people.
        $set: { ...person(), device: common.device, os: common.os },
        $set_once: { first_source: common.source, first_medium: common.medium, first_campaign: common.campaign },
      },
    });
    if (!timer) timer = window.setTimeout(flush, FLUSH_MS);
  }

  return { send, flush };
}

// Called once, first thing in main.ts, so boot failures are seen too.
export function initAnalytics() {
  const devLog: [string, EventProps][] | null = import.meta.env.DEV ? [] : null;
  const from = visit();
  if (devLog) Object.assign(window, { __mfhEvents: devLog, __mfhVisit: from, __mfhPerson: person }); // dev: inspect what would be sent
  const sender = location.hostname === LIVE_HOST && !optedOut() ? createSender(KEY, from) : null;
  if (from.source === 'test' || navigator.webdriver) markTest(); // our own visits (?utm_source=test, once is enough) and automated ones
  setTelemetrySink((event, props) => {
    devLog?.push([event, props]);
    sender?.send(event, props);
  });
  pageOpened();
  sender?.flush(); // a phone that kills the page while it loads leaves no other trace

  // A boot that never reaches the first frame: the first error, if any, goes with it.
  let firstError: string | null = null;
  let failed = false;
  const bootEl = document.getElementById('boot');
  const booting = () => !!bootEl?.isConnected && !bootEl.classList.contains('done'); // src/ui/boot.ts sets 'done'
  const bootFailed = (stalled: boolean) => {
    if (failed || !booting()) return;
    failed = true;
    track('boot_failed', { stalled, error: firstError, stage: currentStage(), waited_ms: Math.round(performance.now()) });
  };
  let errors = 0;
  const noteError = (reason: unknown) => {
    const message = String(reason instanceof Error ? reason.message : reason).slice(0, 200);
    if (!booting()) {
      // Where in our files. Null: not known, often a script the in-app browser put into the page.
      const at = reason instanceof Error ? /[\w.-]+\.[jt]s[^\s:]*:\d+:\d+/.exec(reason.stack ?? '')?.[0].slice(0, 80) ?? null : null;
      if (errors++ < ERRORS_MAX) track('js_error', { message, at, stage: currentStage() });
    } else if (firstError === null) firstError = message;
  };
  addEventListener('error', (e) => noteError(e.error ?? e.message));
  addEventListener('unhandledrejection', (e) => noteError(e.reason));
  setTimeout(() => bootFailed(true), STALL_MS);
  // The game's own canvas; the event doesn't bubble.
  addEventListener('webglcontextlost', (e) => {
    if ((e.target as Element).classList.contains('game-canvas')) track('graphics_lost', { stage: currentStage(), hidden: document.hidden });
  }, true);

  addEventListener('appinstalled', () => track('app_installed'));
  // Links out of the game: the trailer, the about page, Instagram, privacy.
  addEventListener('click', (e) => {
    const link = e.target instanceof Element ? e.target.closest<HTMLAnchorElement>('a[href]') : null;
    if (link?.protocol.startsWith('http')) track('link_opened', { to: link.origin === location.origin ? link.pathname : link.hostname });
  }, true);

  // Play time, while the page is in front.
  let lastInput = performance.now();
  for (const type of ['pointerdown', 'pointermove', 'keydown']) {
    addEventListener(type, () => (lastInput = performance.now()), { passive: true, capture: true });
  }
  setInterval(() => {
    if (!document.hidden && !booting()) played(TICK_S, currentStage(), performance.now() - lastInput < IDLE_MS);
  }, TICK_S * 1000);

  addEventListener('pagehide', (e) => {
    reportPlay();
    if (!e.persisted) bootFailed(false); // persisted: into the back/forward cache, it may come back and go on loading
    pageClosing();
    sender?.flush(true);
  });
  addEventListener('pageshow', (e) => e.persisted && pageBack());
  document.addEventListener('visibilitychange', () => {
    pageInFront(!document.hidden);
    if (!document.hidden) return;
    reportPlay(); // phones rarely say more than this before they close a page
    sender?.flush(true);
  });
}
