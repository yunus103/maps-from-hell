import './speechBubbles.css';
import * as THREE from 'three';
import type { City, SpeakerRef } from '../game/types';
import { onNpcLine, type NpcLine } from '../world/npcVoice';

// Comic speech bubbles over the pedestrian or driver saying an NPC line (world/npcVoice.ts announces each line as
// it starts), so a shout reads even when it isn't heard. View only: the text is set once per line, then each frame
// only moves (transform) and fades (opacity) at most MAX pooled nodes; the layer size comes from a ResizeObserver,
// never from a layout read in the frame.
const MAX = 2;
const LINGER = 1.2; // s the bubble stays after the line ends
const FADE_IN = 0.12;
const FADE_OUT = 0.35;
const NEAR_M = 22; // full opacity up to here (camera distance)
const FAR_M = 60; // gone from here
const SCALE_NEAR = 1;
const SCALE_FAR = 0.72;
const EDGE_PX = 12; // a bubble's anchor stays this far inside the screen edges
const TAIL_MIN = 12; // % along the balloon where the tail sits at the screen's left edge (100 - this at the right)
const MIN_DEPTH = 0.5; // m in front of the camera

type Bubble = { node: HTMLDivElement; text: HTMLSpanElement; who: SpeakerRef | null; age: number; life: number; seen: boolean; last: THREE.Vector3; bx: number };

export function createSpeechBubbles(parent: HTMLElement, camera: THREE.Camera, city: Pick<City, 'speakerAt' | 'bystander'>) {
  const layer = document.createElement('div');
  layer.className = 'npc-bubbles';
  parent.prepend(layer); // under every other UI layer
  let w = 1;
  let h = 1;
  new ResizeObserver(([e]) => {
    w = e.contentRect.width || 1;
    h = e.contentRect.height || 1;
  }).observe(layer);

  const pool: Bubble[] = Array.from({ length: MAX }, () => {
    const node = document.createElement('div');
    node.className = 'npc-bubble';
    const body = document.createElement('div');
    body.className = 'nb-body';
    const text = document.createElement('span');
    body.append(text);
    node.append(body);
    layer.append(node);
    return { node, text, who: null, age: 0, life: 0, seen: false, last: new THREE.Vector3(), bx: 50 };
  });

  const at = { x: 0, y: 0, z: 0 };
  const v = new THREE.Vector3();
  const camPos = new THREE.Vector3();
  let shown = true;

  function say(l: NpcLine) {
    // A crowd shout goes over one person for the whole line; nobody close by: no bubble (the line is still heard).
    const who = l.who.kind === 'near' ? city.bystander(l.who.x, l.who.z) : l.who;
    if (!who) return;
    // A free node, else the one closest to its end.
    const b = pool.find((p) => !p.who) ?? pool.reduce((a, c) => (c.life - c.age < a.life - a.age ? c : a));
    b.who = who;
    b.text.textContent = l.text;
    b.age = 0;
    b.life = l.seconds + LINGER;
    b.seen = false;
    b.node.style.opacity = '0';
  }
  onNpcLine(say);

  function hide(b: Bubble) {
    b.who = null;
    b.node.style.opacity = '0';
  }

  return {
    // show: driving with nothing over the street (no menu, pause or cutscene). Call after the camera moved.
    update(dt: number, show: boolean) {
      if (show !== shown) {
        shown = show;
        layer.style.visibility = show ? '' : 'hidden';
      }
      if (!show) return;
      camera.updateMatrixWorld();
      camPos.setFromMatrixPosition(camera.matrixWorld);
      for (const b of pool) {
        if (!b.who) continue;
        b.age += dt;
        if (b.age >= b.life) {
          hide(b);
          continue;
        }
        if (city.speakerAt(b.who, at)) {
          b.last.set(at.x, at.y, at.z);
          b.seen = true;
        } else if (!b.seen) {
          hide(b); // gone before the line started: nobody to point at
          continue;
        } // else: gone mid-line (despawned out of view), the bubble stays where they were
        const dist = b.last.distanceTo(camPos);
        v.copy(b.last).applyMatrix4(camera.matrixWorldInverse);
        if (-v.z < MIN_DEPTH || dist >= FAR_M) {
          b.node.style.opacity = '0';
          continue;
        }
        v.applyMatrix4((camera as THREE.PerspectiveCamera).projectionMatrix);
        if (Math.abs(v.x) > 1 || Math.abs(v.y) > 1) {
          b.node.style.opacity = '0'; // off-screen
          continue;
        }
        const x = Math.min(Math.max(((v.x + 1) / 2) * w, EDGE_PX), w - EDGE_PX);
        const y = Math.max(((1 - v.y) / 2) * h, EDGE_PX);
        const near = Math.min(Math.max((dist - NEAR_M) / (FAR_M - NEAR_M), 0), 1);
        const scale = SCALE_NEAR + (SCALE_FAR - SCALE_NEAR) * near;
        const time = Math.min(b.age / FADE_IN, (b.life - b.age) / FADE_OUT, 1);
        const bx = Math.round(TAIL_MIN + ((100 - 2 * TAIL_MIN) * x) / w);
        if (bx !== b.bx) {
          b.bx = bx;
          b.node.style.setProperty('--bx', String(bx));
        }
        b.node.style.transform = `translate3d(${x.toFixed(1)}px, ${y.toFixed(1)}px, 0) scale(${scale.toFixed(3)})`;
        b.node.style.opacity = (time * (1 - near)).toFixed(3);
      }
    },
  };
}
