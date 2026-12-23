// Voice clip loading shared by YOLDAŞ (game/voice.ts) and the NPCs (world/npcVoice.ts): one manifest fetch for
// both, and clip bytes served from the packs tools/audio/pack-voice.mjs writes into a build (a few big files
// instead of ~1000 small ones). Without packs (dev server, or a clip newer than the build) a clip is its own file.
import { audioUrl } from './audio';
import type { Lang } from './game/types';

export interface VoiceManifest {
  labels: Record<string, string>; // speaker label (en) -> speaker key
  clips: Partial<Record<Lang, Record<string, Record<string, number>>>>;
}

export type VoicePack = 'core' | 'reactions' | 'npc';
interface PackIndex {
  packs: Record<VoicePack, { file: string; clips: Record<string, [offset: number, length: number]> }>;
}

const MANIFEST_SHARE_MS = 5000; // callers asking within this of each other share one fetch

let manifestP: Promise<VoiceManifest | null> | null = null;
let manifestAt = -Infinity;
let index: PackIndex | null = null;
const packOf = new Map<string, VoicePack>(); // "tr/yoldas/<hash>" -> pack
const packBytes = new Map<VoicePack, Promise<ArrayBuffer | null>>();

// The build's pack index; null on the dev server (Vite answers a missing file with index.html).
const indexP: Promise<PackIndex | null> = fetch(audioUrl('voice/packs.json'))
  .then((r) => (r.ok && (r.headers.get('content-type') ?? '').includes('json') ? (r.json() as Promise<PackIndex>) : null))
  .catch(() => null)
  .then((ix) => {
    index = ix;
    if (ix) for (const [name, p] of Object.entries(ix.packs)) for (const k of Object.keys(p.clips)) packOf.set(k, name as VoicePack);
    return ix;
  });

// Re-read on request (a clip miss may mean clips were generated after the page loaded); resolves once the pack
// index is known too, so voicePacksReady() is settled when a caller acts on the manifest.
export function fetchVoiceManifest(): Promise<VoiceManifest | null> {
  const now = performance.now();
  if (!manifestP || now - manifestAt > MANIFEST_SHARE_MS) {
    manifestAt = now;
    manifestP = Promise.all([
      fetch(audioUrl('voice/manifest.json'), { cache: 'no-cache' }).then((r) => (r.ok ? (r.json() as Promise<VoiceManifest>) : null)),
      indexP,
    ]).then(([m]) => m);
  }
  return manifestP;
}

export const voicePacksReady = () => index !== null;

function loadPack(name: VoicePack): Promise<ArrayBuffer | null> {
  let p = packBytes.get(name);
  if (!p) {
    const file = index?.packs[name]?.file;
    p = file
      ? fetch(audioUrl(`voice/packs/${file}`), { priority: 'low' }) // the map's tiles come first
          .then((r) => (r.ok ? r.arrayBuffer() : null))
          .catch(() => null)
      : Promise.resolve(null);
    packBytes.set(name, p);
  }
  return p;
}

// Fetches the packs one after another (the first is needed soonest), across callers too: YOLDAŞ asks first, at the
// gesture that unlocks audio, the NPCs a frame later.
let queue: Promise<unknown> = Promise.resolve();
export function loadVoicePacks(names: VoicePack[]): Promise<unknown> {
  for (const n of names) queue = queue.then(() => loadPack(n));
  return queue;
}

// A clip's compressed bytes (a fresh copy: decodeAudioData detaches what it gets). A clip in a pack waits for
// that pack; any other is fetched on its own.
export async function clipBytes(url: string): Promise<ArrayBuffer | null> {
  await indexP;
  const key = url.slice(url.indexOf('audio/voice/') + 'audio/voice/'.length, -'.mp3'.length);
  const name = packOf.get(key);
  if (name) {
    const buf = await loadPack(name);
    const at = index!.packs[name].clips[key];
    if (buf) return buf.slice(at[0], at[0] + at[1]);
  }
  return fetch(url)
    .then((r) => (r.ok ? r.arrayBuffer() : null))
    .catch(() => null);
}
