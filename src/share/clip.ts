import { audioMix } from '../audio';
import { MOBILE } from '../quality';
import { deliver } from './output';

// Rolling gameplay clip: the game canvas is composited with the subtitle and a logo watermark into a 720p (mobile 540p) canvas,
// which RUNS MediaRecorders record in staggered CYCLE-second runs. Only a whole recording is a playable file
// (later chunks lack headers), so saving stops the recorder that has run longest. With runs
// CYCLE/RUNS apart, that one always holds the last CYCLE·(RUNS-1)/RUNS .. CYCLE seconds:
// 10–20 s. Two runs, not more: each is its own hardware encode session, and consumer GPUs cap those (a third
// can fall back to a software encoder competing with the game for CPU).

const RUNS = 2;
const CYCLE = 20; // s per recorder run
const MIN_CLIP = 3; // s; right after enabling, save whatever is there once it's this long
// Height of the composite; the width follows the game's aspect, capped so ultrawide stays a sane frame.
const HEIGHT = MOBILE ? 540 : 720;
const MAX_WIDTH = MOBILE ? 960 : 1280;
const FPS = MOBILE ? 30 : 60;
const BITRATE = MOBILE ? 4_000_000 : 8_000_000;
// avc3 first: avc1 recorders error out when the canvas size changes mid-recording (Chrome).
const MIME_TYPES = ['video/mp4;codecs=avc3', 'video/mp4;codecs=avc1', 'video/mp4', 'video/webm;codecs=vp9', 'video/webm;codecs=vp8', 'video/webm'];
const FONT = '"Nunito", "Segoe UI", system-ui, sans-serif';

type Run = { rec: MediaRecorder; chunks: Blob[]; started: number; onDone: ((b: Blob) => void) | null };

export type Subtitle = { who: string; text: string } | null;

export function createClipRecorder(source: HTMLCanvasElement, logoSrc: () => string) {
  const mime = typeof MediaRecorder === 'undefined' ? undefined : MIME_TYPES.find((m) => MediaRecorder.isTypeSupported(m));
  const supported = !!mime && 'captureStream' in HTMLCanvasElement.prototype;
  const canvas = document.createElement('canvas');
  const g = canvas.getContext('2d')!;
  const logo = new Image();
  let logoFor = '';
  let stream: MediaStream | null = null;
  let runs: Run[] = [];
  let enabled = false;
  let lastFrame = 0;
  let audioTrack: MediaStreamTrack | null = null;

  // Returns true when the composite size changed.
  function size(): boolean {
    const aspect = source.width / Math.max(source.height, 1);
    // Never upscale a low-resolution canvas (resolution fallback): that only spends bitrate on blur.
    let h = Math.min(HEIGHT, source.height);
    let w = h * aspect;
    if (w > MAX_WIDTH) [w, h] = [MAX_WIDTH, MAX_WIDTH / aspect];
    w = Math.round(w / 2) * 2;
    h = Math.round(h / 2) * 2;
    if (canvas.width === w && canvas.height === h) return false;
    canvas.width = w;
    canvas.height = h;
    // The default 'low' smoothing aliases badly when a 1440p canvas is shrunk to 720p.
    g.imageSmoothingQuality = 'high';
    return true;
  }

  function startRun(): Run {
    const rec = new MediaRecorder(stream!, { mimeType: mime, videoBitsPerSecond: BITRATE });
    const run: Run = { rec, chunks: [], started: performance.now(), onDone: null };
    rec.ondataavailable = (e) => e.data.size > 0 && run.chunks.push(e.data);
    rec.onstop = () => {
      run.onDone?.(new Blob(run.chunks, { type: mime!.split(';')[0] }));
      // frame() starts its replacement on the stagger grid (CYCLE/RUNS after the newest run), so the runs stay
      // evenly spaced even after a save cut one short.
      const i = runs.indexOf(run);
      if (i >= 0) runs.splice(i, 1);
    };
    rec.start(1000);
    return run;
  }

  // The whole Web Audio mix (game sounds, radio, voice clips) rides along at the player's volumes once the graph
  // exists; the speechSynthesis fallback can't be captured.
  function attachAudio() {
    if (audioTrack || !stream) return;
    const a = audioMix();
    if (!a) return;
    const dest = a.ac.createMediaStreamDestination();
    a.out.connect(dest);
    audioTrack = dest.stream.getAudioTracks()[0] ?? null;
    if (audioTrack) stream.addTrack(audioTrack);
  }

  function setEnabled(on: boolean) {
    if (!supported || on === enabled) return;
    enabled = on;
    if (on) {
      size();
      stream = canvas.captureStream(FPS);
      attachAudio();
      runs = [startRun()];
      // Each further run starts CYCLE/RUNS later; frame() handles the stagger.
    } else {
      const old = runs;
      runs = [];
      for (const r of old) if (r.rec.state !== 'inactive') r.rec.stop();
      stream?.getVideoTracks().forEach((t) => t.stop());
      stream = null;
      audioTrack = null;
    }
  }

  function drawSubtitle(sub: Subtitle) {
    if (!sub) return;
    const s = canvas.height / 720;
    const size = Math.round(30 * s);
    g.font = `800 ${size}px ${FONT}`;
    const maxW = canvas.width * 0.8;
    // Two lines at most, broken on words.
    const words = `${sub.who}: ${sub.text}`.split(' ');
    const lines: string[] = [];
    let line = '';
    for (const w of words) {
      const next = line ? `${line} ${w}` : w;
      if (g.measureText(next).width > maxW && line) {
        lines.push(line);
        line = w;
      } else line = next;
    }
    lines.push(line);
    const shown = lines.slice(0, 2);
    const lh = size * 1.3;
    const boxW = Math.min(maxW, Math.max(...shown.map((l) => g.measureText(l).width))) + 40 * s;
    const boxH = lh * shown.length + 20 * s;
    const x = (canvas.width - boxW) / 2;
    const y = canvas.height - boxH - 30 * s;
    g.fillStyle = 'rgba(30, 27, 25, 0.86)';
    g.beginPath();
    g.roundRect(x, y, boxW, boxH, 18 * s);
    g.fill();
    g.fillStyle = '#e8dcc2';
    g.textBaseline = 'top';
    shown.forEach((l, i) => g.fillText(l, x + 20 * s, y + 10 * s + i * lh));
  }

  return {
    supported,
    get enabled() {
      return enabled;
    },
    setEnabled,

    // Call right after the game rendered, in the same frame (the WebGL buffer is only readable until then).
    frame(now: number, sub: Subtitle) {
      const interval = 1000 / FPS;
      if (!enabled || now - lastFrame < interval) return;
      // Advance on the FPS grid so a 165 Hz game still feeds a steady FPS, not every third frame.
      lastFrame = Math.max(lastFrame + interval, now - interval);
      attachAudio();
      // A resize (window, resolution fallback) restarts the recorders: encoders don't take a new frame size well.
      if (size()) {
        setEnabled(false);
        setEnabled(true);
      }
      g.drawImage(source, 0, 0, canvas.width, canvas.height);
      drawSubtitle(sub);
      const src = logoSrc();
      if (src !== logoFor) {
        logoFor = src;
        logo.src = src;
      }
      if (logo.complete && logo.naturalWidth > 0) {
        const h = canvas.height * 0.11;
        g.globalAlpha = 0.85;
        g.drawImage(logo, 16, 16, (logo.naturalWidth / logo.naturalHeight) * h, h);
        g.globalAlpha = 1;
      }
      const newest = runs[runs.length - 1];
      if (runs.length < RUNS && (!newest || (now - newest.started) / 1000 >= CYCLE / RUNS)) runs.push(startRun());
      for (const r of runs) if ((now - r.started) / 1000 >= CYCLE && r.rec.state === 'recording') r.rec.stop();
    },

    // Saves the longest-running recording; null when there is nothing long enough yet.
    async save(): Promise<'shared' | 'saved' | 'cancelled' | null> {
      const now = performance.now();
      const run = runs
        .filter((r) => r.rec.state === 'recording' && (now - r.started) / 1000 >= MIN_CLIP)
        .sort((a, b) => a.started - b.started)[0];
      if (!run) return null;
      const blob = await new Promise<Blob>((resolve) => {
        run.onDone = resolve;
        run.rec.stop();
      });
      const ext = mime!.startsWith('video/mp4') ? 'mp4' : 'webm';
      return deliver(blob, `maps-from-hell-clip.${ext}`);
    },
  };
}
