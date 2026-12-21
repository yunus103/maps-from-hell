import { getLang } from '../game/lang';
import { track } from '../game/telemetry';
import { BUILD } from './build';
import { deviceClass } from './device';

// Player feedback to the Worker at /api/feedback (worker/index.ts, stored in D1). Resolves false on any failure,
// including no backend (the Vite dev server, the Vercel mirror) and the Worker's rate limit.
export async function sendFeedback(input: { text: string; contact?: string }): Promise<boolean> {
  try {
    const res = await fetch('/api/feedback', {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({
        text: input.text,
        contact: input.contact,
        build: BUILD,
        lang: getLang(),
        device: deviceClass(),
        page: location.pathname,
      }),
    });
    if (res.ok) track('feedback_sent', { with_contact: !!input.contact?.trim() });
    return res.ok;
  } catch {
    return false;
  }
}
