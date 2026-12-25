import { pageClosing, played, reportPlay, setTelemetrySink, track, type EventProps } from '../game/telemetry';
import { getLang } from '../game/lang';
import { TIER } from '../quality';
import { BUILD } from './build';
import { currentStage } from './crashMark';
import { deviceClass } from './device';

// Sends src/game/telemetry.ts events to PostHog EU with its plain capture API (no posthog-js): batched every few
// seconds and flushed when the page hides. No cookie and nothing stored: distinct_id is random per page load and no
// person profiles are made (public/privacy.html says so). Off without VITE_POSTHOG_KEY (set in Workers Builds), in
// dev builds, and when the browser asks not to be tracked (Do Not Track / Global Privacy Control).

const KEY = import.meta.env.VITE_POSTHOG_KEY as string | undefined;
const ENDPOINT = 'https://eu.i.posthog.com/batch/';
const FLUSH_MS = 4000;
const QUEUE_MAX = 100; // keeps a keepalive body far under the browser's 64 KB cap
const STALL_MS = 90_000; // index.html shows its retry button at the same point
const TICK_S = 5; // how often play time is counted
const IDLE_MS = 60_000; // without input
const ERRORS_MAX = 3; // js_error events per page load

type Captured = { event: string; timestamp: string; properties: EventProps };

const optedOut = (): boolean => {
  const nav = navigator as Navigator & { globalPrivacyControl?: boolean };
  return nav.globalPrivacyControl === true || nav.doNotTrack === '1';
};

const randomId = (): string =>
  typeof crypto.randomUUID === 'function' ? crypto.randomUUID() : `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;

// Where the player came from, as a word: ?utm_source, else the app or site the link was opened in. Never the address.
const APPS: [RegExp, string][] = [[/instagram/i, 'instagram'], [/tiktok|musical_ly|bytedance/i, 'tiktok'], [/FBAN|FBAV|facebook/i, 'facebook']];
const SITES: [RegExp, string][] = [...APPS, [/youtu/, 'youtube'], [/google\./, 'google'], [/(^|\.)(t\.co|x\.com|twitter\.com)$/, 'x'], [/reddit/, 'reddit'], [/whatsapp/, 'whatsapp']];
function source(): string {
  const utm = new URLSearchParams(location.search).get('utm_source')?.toLowerCase();
  if (utm && /^[a-z0-9_-]{1,24}$/.test(utm)) return utm;
  const app = APPS.find(([re]) => re.test(navigator.userAgent));
  if (app) return app[1];
  let host = '';
  try {
    host = new URL(document.referrer).hostname;
  } catch {
    // no referrer
  }
  if (!host || host === location.hostname) return 'direct';
  return SITES.find(([re]) => re.test(host))?.[1] ?? 'other';
}
const inApp = () => APPS.some(([re]) => re.test(navigator.userAgent));

function createSender(key: string) {
  const distinctId = randomId();
  const common: EventProps = {
    distinct_id: distinctId, $process_person_profile: false, $geoip_disable: true,
    build: BUILD, device: deviceClass(), source: source(), in_app: inApp(),
  };
  let queue: Captured[] = [];
  let timer = 0;

  function flush(keepalive = false) {
    clearTimeout(timer);
    timer = 0;
    if (!queue.length) return;
    const body = JSON.stringify({ api_key: key, batch: queue });
    queue = [];
    // text/plain is a CORS-simple type: no preflight, so a keepalive send on page hide goes out.
    void fetch(ENDPOINT, { method: 'POST', body, keepalive, credentials: 'omit', headers: { 'content-type': 'text/plain' } }).catch(() => {});
  }

  function send(event: string, props: EventProps) {
    if (queue.length >= QUEUE_MAX) return;
    queue.push({
      event,
      timestamp: new Date().toISOString(),
      properties: { ...common, lang: getLang(), graphics: TIER, ...props },
    });
    if (!timer) timer = window.setTimeout(flush, FLUSH_MS);
  }

  return { send, flush };
}

// Called once, first thing in main.ts, so boot failures are seen too.
export function initAnalytics() {
  const devLog: [string, EventProps][] | null = import.meta.env.DEV ? [] : null;
  if (devLog) Object.assign(window, { __mfhEvents: devLog }); // dev: inspect what would be sent
  const sender = import.meta.env.PROD && KEY && !optedOut() ? createSender(KEY) : null;
  setTelemetrySink((event, props) => {
    devLog?.push([event, props]);
    sender?.send(event, props);
  });

  // A boot that never reaches the first frame: the first error, if any, goes with it.
  let firstError: string | null = null;
  let failed = false;
  const bootEl = document.getElementById('boot');
  const booting = () => !!bootEl?.isConnected && !bootEl.classList.contains('done'); // src/ui/boot.ts sets 'done'
  const bootFailed = (stalled: boolean) => {
    if (failed || !booting()) return;
    failed = true;
    track('boot_failed', { stalled, error: firstError, waited_ms: Math.round(performance.now()) });
  };
  let errors = 0;
  const noteError = (reason: unknown) => {
    const message = String(reason instanceof Error ? reason.message : reason).slice(0, 200);
    if (!booting()) {
      if (errors++ < ERRORS_MAX) track('js_error', { message, stage: currentStage() });
    } else if (firstError === null) firstError = message;
  };
  addEventListener('error', (e) => noteError(e.error ?? e.message));
  addEventListener('unhandledrejection', (e) => noteError(e.reason));
  setTimeout(() => bootFailed(true), STALL_MS);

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
    if (e.persisted) return sender?.flush(true); // into the back/forward cache: the page and its shift may come back
    bootFailed(false);
    pageClosing();
    sender?.flush(true);
  });
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState !== 'hidden') return;
    reportPlay(); // phones rarely say more than this before they close a page
    sender?.flush(true);
  });
}
