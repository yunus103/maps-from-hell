// Where a career shift begins: the same first streets every evening were a good part of what had been driven before.
// Known before the shift starts, so that the page can build the city around it first (main.ts). Plain TS.
import type { RoadGraph, Spawn } from './types';
import { lastStarts, noteStart } from './jobHistory';
import { careerShifts } from './progression';
import { weekSeed } from './week';
import { dueStory } from './missions/stories';
import { districtAt } from '../world/districtMap';

interface Spot { id: string; x: number; z: number; dir: 1 | -1 } // dir: along the street from its end a to b, or back
// None on a street a week may close, nor so close to an address that the first pickup is over before it began
// (varietySim checks both).
export const SPOTS: Spot[] = [
  { id: 'hayrettin', x: 88, z: 38, dir: 1 },
  { id: 'barbaros', x: 152, z: -219, dir: 1 },
  { id: 'citlenbik', x: 237, z: -150, dir: 1 },
  { id: 'macka', x: -326, z: -128, dir: 1 },
  { id: 'stadyum', x: -306, z: 118, dir: 1 },
  { id: 'kabatas', x: -409, z: 332, dir: 1 },
  { id: 'tophane', x: -681, z: 561, dir: 1 },
  { id: 'kemeralti', x: -986, z: 783, dir: 1 },
  { id: 'rihtim', x: -990, z: 861, dir: 1 },
  { id: 'persembe', x: -1225, z: 730, dir: 1 },
  { id: 'serdar', x: -1005, z: 642, dir: 1 },
];
const HOME = 'home'; // the map's own spawn
const STAY = 2; // shifts in a row that may begin in one district

export function poseOf(graph: RoadGraph, s: Spot): Spawn | null {
  const at = graph.locate(s.x, s.z);
  if (at.kind !== 'edge') return null;
  const e = graph.edges[at.edge];
  const p = graph.sample(e.id, at.t, (-s.dir * e.width) / 4);
  return { x: p.x, z: p.z, heading: Math.atan2(p.dirX * s.dir, p.dirZ * s.dir) };
}

// The first shift has its own (firstShift.ts). After that: a spot not used lately, in the district of the story that is
// due, but not evening after evening in the same one unless a story opens the shift.
function choose(graph: RoadGraph): { id: string; pose: Spawn } {
  const spots = [{ id: HOME, pose: graph.spawn }, ...SPOTS.flatMap((s) => { const pose = poseOf(graph, s); return pose ? [{ id: s.id, pose }] : []; })];
  const district = (s: { pose: Spawn }) => districtAt(s.pose.x, s.pose.z);
  const used = lastStarts().map((s) => s.id);
  const recent = used.slice(-STAY).map((id) => spots.find((s) => s.id === id)).map((s) => (s ? district(s) : null));
  const story = dueStory(graph);
  const there = story && districtAt(story.place.x, story.place.z);
  const stayed = recent.length === STAY && recent.every((d) => d === recent[0]) ? recent[0] : null;
  const fits = spots.filter((s) => (story?.first ? district(s) === there : stayed ? district(s) !== stayed : !there || district(s) === there));
  const pool = fits.length ? fits : spots;
  const oldest = Math.min(...pool.map((s) => used.lastIndexOf(s.id)));
  const from = pool.filter((s) => used.lastIndexOf(s.id) === oldest);
  return from[(weekSeed() + careerShifts()) % from.length];
}

/** Where the next career shift begins; the same however often it is asked or the shift is started again. */
export function nextStart(graph: RoadGraph): Spawn {
  if (careerShifts() === 0) return graph.spawn;
  const last = lastStarts()[lastStarts().length - 1];
  const spot = last?.shift === careerShifts() ? SPOTS.find((s) => s.id === last.id) : undefined;
  return (last?.shift === careerShifts() ? spot ? poseOf(graph, spot) : graph.spawn : null) ?? choose(graph).pose;
}

/** As nextStart, for the shift that begins now. */
export function takeStart(graph: RoadGraph): Spawn {
  if (careerShifts() > 0 && lastStarts()[lastStarts().length - 1]?.shift !== careerShifts()) noteStart(careerShifts(), choose(graph).id);
  return nextStart(graph);
}
