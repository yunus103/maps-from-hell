// Which map folder the game loads. `?map=besiktas` loads public/map/besiktas/ (the Beşiktaş pilot); anything else,
// or no parameter, loads the original city in public/map/. Shared files (kit.glb, mural.webp) stay in public/map/.
// Every per-map file (city.json, city.glb, city_col.glb, city_layout.json, tiles/, skyline*.glb) lives in MAP_DIR.
const DEFAULT_MAP: string = 'old';
const MAPS: Record<string, string> = { old: 'map/', besiktas: 'map/besiktas/' };

const asked = typeof location === 'undefined' ? null : new URLSearchParams(location.search).get('map');
export const MAP_ID: string = asked && asked in MAPS ? asked : DEFAULT_MAP;
export const MAP_DIR: string = MAPS[MAP_ID];
