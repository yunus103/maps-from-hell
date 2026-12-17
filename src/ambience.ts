import { ambienceOut, audioUrl, fetchBuffer } from './audio';
import { SHORE_SPOTS, createAmbienceZones, createSpotClock, type AmbMap, type AmbSpot } from './game/ambience';
import { MOBILE } from './quality';

// Plays the city soundscape src/game/ambience.ts picks: at most two district beds (only while crossfading), the shore
// bed, and MAX_SPOTS street calls at once. Everything runs through the ambience bus under the sfx master, so the
// world-sound slider, mute and pause apply, and it dips under YOLDAŞ (audio.ts).

const LEVEL = 0.14; // whole soundscape: measured ~9 dB under the radio at the pier (the busiest spot), under the engine on the move
const SHORE_GAIN = 0.85;
const SPEED_DIP = 0.4; // fraction lost at SPEED_FULL m/s: wind and engine mask it anyway
const SPEED_FULL = 20;
const BED_FADE = 2.5; // s
const TICK = 0.25; // s between zone lookups (the shore search walks every water edge)
const MAX_SPOTS = MOBILE ? 1 : 2;
const BED_CACHE = 4; // decoded beds kept (~6 MB each)

type Slot = { name: string; src: AudioBufferSourceNode; gain: GainNode };

export function createAmbience(map: AmbMap) {
  const zones = createAmbienceZones(map);
  const clock = createSpotClock();
  const beds = new Map<string, Promise<AudioBuffer | null>>();
  const clips = new Map<string, Promise<AudioBuffer | null>>();
  let level: GainNode | null = null;
  let bed: Slot | null = null;
  let bedWanted = '';
  let shore: Slot | null = null;
  let shoreWanted = false;
  let spots = 0;
  let acc = TICK;
  let zoneKey = '';
  let shoreW = 0;

  const url = (name: string) => audioUrl(`ambience/${name}.mp3`);

  function bedBuffer(name: string) {
    let p = beds.get(name);
    if (p) beds.delete(name);
    else p = fetchBuffer(url(name));
    beds.set(name, p);
    while (beds.size > BED_CACHE) beds.delete(beds.keys().next().value!);
    return p;
  }

  function clipBuffer(name: string) {
    let p = clips.get(name);
    if (!p) clips.set(name, (p = fetchBuffer(url(name))));
    return p;
  }

  // The mp3 frames at either end carry encoder padding: loop inside them so the seam doesn't click.
  function startLoop(c: AudioContext, buf: AudioBuffer, name: string, target: number): Slot {
    const src = c.createBufferSource();
    src.buffer = buf;
    src.loop = true;
    src.loopStart = 0.05;
    src.loopEnd = buf.duration - 0.05;
    const gain = c.createGain();
    gain.gain.value = 0;
    gain.gain.setTargetAtTime(target, c.currentTime, BED_FADE / 3);
    src.connect(gain).connect(level!);
    src.start(0, Math.random() * buf.duration * 0.9); // not every visit starts on the same gull
    return { name, src, gain };
  }

  function stopLoop(s: Slot | null, c: AudioContext) {
    if (!s) return;
    s.gain.gain.setTargetAtTime(0, c.currentTime, BED_FADE / 3);
    s.src.stop(c.currentTime + BED_FADE * 1.5);
  }

  function setBed(c: AudioContext, name: string, gain: number) {
    if (name === bedWanted) {
      bed?.gain.gain.setTargetAtTime(gain, c.currentTime, 0.5);
      return;
    }
    bedWanted = name;
    stopLoop(bed, c);
    bed = null;
    bedBuffer(name).then((buf) => {
      if (buf && bedWanted === name && level) bed = startLoop(c, buf, name, gain);
    });
  }

  function setShore(c: AudioContext, w: number) {
    const want = w > 0.01;
    if (want && shoreWanted) shore?.gain.gain.setTargetAtTime(w * SHORE_GAIN, c.currentTime, 0.5);
    if (want === shoreWanted) return;
    shoreWanted = want;
    if (!want) {
      stopLoop(shore, c);
      shore = null;
      return;
    }
    bedBuffer('amb_shore').then((buf) => {
      if (buf && shoreWanted && !shore && level) shore = startLoop(c, buf, 'amb_shore', w * SHORE_GAIN);
    });
  }

  function playSpot(c: AudioContext, spot: AmbSpot, clip: string, gain: number, x: number, z: number, seaX: number, seaZ: number, hasSea: boolean) {
    if (spots >= MAX_SPOTS) return;
    spots++;
    clipBuffer(clip).then((buf) => {
      if (!buf || !level) {
        spots--;
        return;
      }
      let px: number;
      let pz: number;
      let ref: number;
      if (spot.where === 'sea' && hasSea) {
        // Out past the nearest shore point, away from the listener: a ferry in the strait, not in the street.
        const dx = seaX - x;
        const dz = seaZ - z;
        const d = Math.hypot(dx, dz) || 1;
        px = seaX + (dx / d) * 120;
        pz = seaZ + (dz / d) * 120;
        ref = 80;
      } else {
        const a = Math.random() * Math.PI * 2;
        const r = 10 + Math.random() * 18;
        px = x + Math.cos(a) * r;
        pz = z + Math.sin(a) * r;
        ref = 10;
      }
      const p = new PannerNode(c, {
        panningModel: 'equalpower', distanceModel: 'inverse', refDistance: ref, rolloffFactor: 1,
        positionX: px, positionY: 1.6, positionZ: pz,
      });
      const g = c.createGain();
      g.gain.value = gain;
      const src = c.createBufferSource();
      src.buffer = buf;
      src.connect(g).connect(p).connect(level);
      src.onended = () => {
        spots--;
        src.disconnect();
        p.disconnect();
      };
      src.start();
    });
  }

  // active: false outside driving (menus, cutscenes): the soundscape fades out but keeps its place.
  function update(dt: number, x: number, z: number, speed: number, active: boolean) {
    const out = ambienceOut();
    if (!out) return;
    const c = out.ac;
    if (!level) {
      level = c.createGain();
      level.gain.value = 0;
      level.connect(out.out);
    }
    acc += dt;
    if (acc < TICK) return;
    const step = acc;
    acc = 0;
    const dip = 1 - SPEED_DIP * Math.min(speed / SPEED_FULL, 1);
    level.gain.setTargetAtTime(active ? LEVEL * dip : 0, c.currentTime, active ? 0.6 : 0.3);
    if (!active) return;

    const zone = zones.at(x, z);
    zoneKey = zone.key;
    shoreW = zone.shore;
    // The district bed gives way a little to the sea when both are there.
    setBed(c, zone.profile.bed, zone.profile.bedGain * (1 - 0.4 * zone.shore));
    setShore(c, zone.shore);
    const fire = clock.tick(step, [[zone.profile.spots, 1], [SHORE_SPOTS, zone.shore]]);
    if (fire) playSpot(c, fire.spot, fire.clip, fire.gain, x, z, zone.seaX, zone.seaZ, map.water.length > 0);
  }

  // Debug/inspection: what is playing right now.
  const state = () => ({ zone: zoneKey, shore: +shoreW.toFixed(2), bed: bed?.name ?? null, shoreBed: !!shore, spots, level: level?.gain.value ?? 0 });

  return { update, state };
}
