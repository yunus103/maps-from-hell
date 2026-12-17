// Order target marker rules (the drawing is fx/markers.ts). The marker is for the last few metres, not a beacon:
// a target that shows from across the district would give away YOLDAŞ's wrong-door lie (GDD §2.7), whose decoy
// is at least DOOR_MIN (yoldas/lies.ts, 60 m) from the real door. Finding the street is the pointer's and her job.
const SHOW_NEAR = 35; // m: fully shown within this
const SHOW_FAR = 50; // m: gone beyond this

// 0..1 visibility of a marker seen from `dist` metres.
export function markerFade(dist: number): number {
  return Math.min(1, Math.max(0, (SHOW_FAR - dist) / (SHOW_FAR - SHOW_NEAR)));
}
