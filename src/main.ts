import * as THREE from 'three';
import { setupTextures } from './bootAssets';
import { chunk, joinLater, lateArrivals, onArrival, prefetch, within } from './net/files'; // first: modules below start loading as they are imported
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import RAPIER from '@dimforge/rapier3d-compat';
import { createDebugOverlay, createFrameMeter, installPerf, PERF } from './debug';
import { readInput, usingPad, type DriveInput } from './input';
import { Car, carParams } from './car';
import { DEFAULT_MODEL, carModelReady, loadVehicleModel, setLivery, setPassengerSeated, vehicleModelLoaded, type Livery } from './carModel';
import { PASSENGERS } from './game/passengers';
import { addCameraCutout, cameraParams, createChaseCamera, useCameraPreset } from './chaseCamera';
import { createTrack, type Track } from './track';
import { CAMERA_QUERY_GROUPS, createBlock } from './block';
import { createTuning } from './tuning';
import { openAudioDevice, playMusic, playSting, setAudioPaused, setSceneDuck, startRadio, stopMusic, updateAudio } from './audio';
import { createAmbience } from './ambience';
import { PRESETS, createLighting } from './lighting';
import { createPost } from './post';
import { CANVAS_AA, MOBILE, QUALITY, TIER, createAdaptiveQuality, qualityLadder, type QualityLevel } from './quality';
import { onSettingsChange, settings } from './settings';
import type { ActiveOrder, CarSample, CityEvent, GamePhase, Place, ScreenActions, ShiftState, Traps } from './game/types';
import { getLang, onLangChange, setLang, tx } from './game/lang';
import { S } from './ui/strings';
import { createVoice } from './game/voice';
import { deferStreetVoices } from './voiceClips';
import { crashLine } from './game/lines';
import { finaleDue } from './game/week';
import { createNavigator } from './game/navigator';
import { createShift, needsFtue } from './game/shift';
import { createGuide } from './ui/guide';
import { createDamage } from './game/damage';
import { createMarkers } from './fx/markers';
import { createFlipPrompt, createHud } from './ui/hud';
import { createScreens } from './ui/screens';
import { dayName } from './ui/dailyRoute';
import { createStartScreen, startScreenOpen } from './ui/startScreen';
import { createPauseMap } from './ui/pauseMap';
import { LANDMARK_QUIPS, PM } from './ui/pauseMapText';
import { createDiscovery } from './game/discovery';
import { createTouchControls, holdForRotate, isTouch } from './ui/touch';
import { createFullscreenButton } from './ui/fullscreen';
import { createCity } from './world/city';
import { createNpcVoice } from './world/npcVoice';
import type { MapData } from './world/mapData';
import { LEGACY, loadMap, type WorldGraph } from './world/roadGraph';
import { cityStream, createCityMap } from './world/cityMap';
import { CityBatch, skipEmptyDraws } from './world/tiles/batchPool';
import { MAP_ID } from './world/mapSelect';
import { createDriftScore } from './game/drift';
import { createMechanic } from './game/mechanic';
import { createPackageFx } from './game/packageFx';
import { createPassengers } from './game/passengers';
import { createPassengerFigure } from './game/passengerFigure';
import { createLoad } from './game/load';
import { createSmallTalk } from './game/smallTalk';
import { soleCity } from './game/cities';
import { showRewardedAd } from './game/ads';
import { createDriftMeter } from './ui/driftMeter';
import { createPassengerCard } from './ui/passengerCard';
import { createIntroGate } from './ui/introGate';
import type { Intro } from './ui/intro';
import { chapterSeen } from './game/guide';
import { introSeen, markIntroSeen } from './game/intro/seen';
import { createMechanicPrompt } from './ui/mechanicPrompt';
import { createJuice } from './fx/juice';
import { AGENT_GROUPS, batchedDepth, trafficModelsReady } from './world/agentMesh';
import { pendingPedMeshes } from './world/pedRig';
import { hornDown, hornUp, playSfx, preloadSfx } from './sfx';
import { prepareShareCard, shareCard, type ShareData } from './share/card';
import { dailyLinkQuery, takeDailyLink } from './share/dailyLink';
import { createCrashCamera } from './share/crashPhoto';
import { createGarageLook } from './game/garageLook';
import { createGarageStop } from './game/garageStop';
import { createGarage } from './ui/garage';
import { buildSceneOpen, onBuildScene, playBuildScene } from './ui/buildScene';
import { VEHICLES, activeVehicle } from './game/vehicles';
import { dailyNumber, dailyTheme } from './game/dailyProgramme';
import { BUILDS, BUILD_STEPS } from './game/builds';
import { devTrack } from './game/rewards';
import { activeHorn, ramming } from './game/cosmetics';
import { createClipRecorder } from './share/clip';
import { createClipUi } from './share/clipUi';
import { bootDone, bootFailed, bootProgress, breathe, onBootProgress } from './ui/boot';
import { watchGraphics } from './ui/graphicsRecovery';
import { createCutscenePlayer, type StageProbe } from './ui/cutscene';
import { BALCONIES } from './world/kitNames';
import { propSolids, type PropSolid } from './world/pedCast';
import { coverUp, later, startLater } from './world/tiles/pause';
import { loadTileSet, mapPlacements, tileUrl } from './world/tiles/tileData';
import { createDoorFigure } from './fx/doorFigure';
import { installS6Debug } from './debug';
import './ui/safeDebug';
import { createSpeechBubbles } from './ui/speechBubbles';
import { initAnalytics } from './net/analytics';
import { installTrueTime } from './net/trueTime';
import { watchCrashes } from './net/crashMark';
import { dailyShared, droveFrame, introEnded, sessionStarted, shared } from './game/telemetry';
import { careerShifts } from './game/progression';
import { hourAt } from './game/dayHours';
import { totals } from './game/totals';
import { finalePlace } from './game/missions/finale';

if (!new URLSearchParams(location.search).has('dev')) installTrueTime(); // with ?dev the device's clock can be moved about
initAnalytics(); // before the first await, so a boot that fails is counted too
takeDailyLink();
const atStage = watchCrashes(TIER);

const PHYSICS_DT = 1 / 60;
// Caps catch-up steps after a stall (tab switch, breakpoint) so physics doesn't spiral.
const MAX_STEPS_PER_FRAME = 5;
const DISCOVERY_EVERY = 0.5; // s between landmark proximity checks
let discoveryClock = 0;
const SPOT_TOAST_MS = 4200; // a name and a line to read
const RAD_TO_DEG = 180 / Math.PI;
const params = new URLSearchParams(location.search);
const startScreen = params.has('track') ? null : createStartScreen(document.getElementById('ui')!);
onBootProgress((pct) => {
  atStage(`boot ${pct}%`);
  startScreen?.progress(pct);
});
const DEV = params.has('dev');
// ?dev&build=<0..7>: the daily track as after so many days, today still to earn. Once: a reload goes on from there.
// ?dev&nextday: every load is another day for the track.
if (DEV && (params.has('build') || params.has('nextday'))) {
  devTrack(params.has('build') ? Number(params.get('build')) : undefined);
  const url = new URL(location.href);
  url.searchParams.delete('build');
  history.replaceState(history.state, '', url);
}
const DRIVE_PHASES: GamePhase[] = ['ftue', 'driving', 'free'];
// Phases whose lighting follows the shift clock; the others keep the lil-gui preset.
const PARKED: DriveInput = { steer: 0, throttle: 0, brake: 0, handbrake: true, reset: false };
const SETTLE_STEPS = 90;
const CLOCK_PHASES: GamePhase[] = ['ftue', 'city', 'board', 'driving', 'update', 'cards', 'continue', 'finale'];
const NO_CITY_EVENTS: CityEvent[] = [];
const MIDDAY = 14; // h: free drive's traffic, and the Night Shift's (its update thins it out already)
const CONVOY_LINE_TTL = 4; // s
const CRASH_LINE_COOLDOWN = 8; // s; also starts on a fake-road hit, which has its own line
const CRASH_LINE_TTL = 4; // s a crash line may wait out nav lines
const CONTINUE_GRACE = 3; // s without damage after a continue puts the car back on the road
const FAKE_HIT_DAMAGE_MUL = 0.5;
const FAKE_HIT_DAMAGE_MAX = 8; // hp
const TRAFFIC_HIT_DAMAGE_MUL = 0.5; // rear-ending a car shouldn't hurt like a wall
const RAM_HIT_DAMAGE_MUL = 0.4; // × that with the battering ram won
// Fake-road reveal: freeze a beat, punch the camera in, then let YOLDAŞ's line land.
const FAKE_HIT_STOP = 0.1; // s
const FAKE_HIT_PUNCH = 0.9;
const FAKE_HIT_KICK = 0.45; // m of camera shake
const HARD_HIT_STOP = 0.05; // s, plain crashes at or above HARD_HIT
const HARD_HIT = 16; // m/s
const SPARK_IMPACT = 5; // m/s; softer taps and scrapes get no sparks
// The boost has no force (sound and flames only), so the camera only gives a small nudge; a punch read as a rear hit.
const BOOST_KICK = 0.05; // m
const CRUNCH_LIGHT = 7; // m/s
const CRUNCH_HEAVY = 14; // m/s
const CRUNCH_GAP = 0.25; // s, so a scrape along a wall doesn't machine-gun crunches
const INTRO_MIDDLE = 42; // the junction in the middle of the streets the intro drives
const INTRO_FADE_MS = 250;
const PAYOUT_JINGLE_DELAY = 1500; // ms after the shift-end sting, once the slip has printed
// The camera's clearance cast normally ignores traffic and parked cars; when backing up it includes them.
const CAMERA_AGENT_GROUPS = (CAMERA_QUERY_GROUPS | (AGENT_GROUPS >>> 16)) >>> 0;

// Dev vehicle viewer: the game never boots on this page (the pending await parks the rest of this module).
if (params.has('viewer')) {
  await chunk(() => import('./viewer/vehicleViewer'));
  await new Promise(() => {});
}

bootProgress(0.05);
// Without this the game can't start. The other downloads may still be moving the bar, so index.html has to be told.
const needed = <T>(p: Promise<T>) =>
  p.catch((err): never => {
    bootFailed('load');
    throw err;
  });
// Side by side: the physics' wasm and the map data are both on their way since index.html's preloads.
const physicsReady = needed(RAPIER.init()).then(() => {
  // The first step compiles the engine (0.6 s on a slow phone): better now, while the city downloads, than after it.
  const warm = new RAPIER.World({ x: 0, y: -9.81, z: 0 });
  const box = RAPIER.ColliderDesc.cuboid(1, 1, 1);
  warm.createCollider(box);
  warm.createCollider(box, warm.createRigidBody(RAPIER.RigidBodyDesc.dynamic().setTranslation(0, 1.9, 0)));
  warm.step();
  warm.free();
});
const mapReady = params.has('track') ? null : needed(loadMap());
if (mapReady && !LEGACY) void mapReady.then(preloadCity);

// The city asks for its tiles only once the kit is in, and for the people last: their downloads start here instead.
const PRELOAD_RING = 1; // m around where the car stands first; what cityMap builds before the title, so nothing extra is fetched
// Where the car stands first (start(), below).
const startsWithIntro = () => params.has('intro') || (needsFtue() && !introSeen() && !params.has('ftue'));
const firstSpot = (map: MapData) =>
  startsWithIntro() ? map.nodes[INTRO_MIDDLE] : needsFtue() ? map.ftue.spawn : map.spawn;
async function preloadCity(map: MapData) {
  const set = await loadTileSet();
  if (!set) return;
  const { x, z } = firstSpot(map);
  const near = set.manifest.tiles.filter(({ bounds: b }) => Math.hypot(Math.max(b[0] - x, 0, x - b[3]), Math.max(b[2] - z, 0, z - b[5])) < PRELOAD_RING);
  const people = ['m', 'f'].map((k) => `${import.meta.env.BASE_URL}models/people/people_${k}.glb`);
  prefetch([...near.flatMap((t) => [...(t.hasGlb ? [tileUrl(t.key, '.glb')] : []), ...(t.hasCol ? [tileUrl(t.key, '_col.glb')] : [])]), ...people]);
}

// Post renders into its own MSAA target and applies SMAA; a multisampled canvas only mattered with post off (a dev
// toggle) and cost a 4x buffer plus a resolve every frame at full resolution.
// No depth buffer either: every scene render goes into post's targets, the canvas only gets full-screen passes.
// Low phones are the exception: they draw the scene straight to the canvas (QUALITY.direct).
function createRenderer() {
  try {
    return new THREE.WebGLRenderer({ antialias: CANVAS_AA, depth: QUALITY.direct });
  } catch (err) {
    bootFailed('webgl');
    throw err;
  }
}
const renderer = createRenderer();
// WebGL gives a `flat` varying the value of a triangle's last corner, Metal that of its first. To bridge that, Safari 27.2
// copies the index buffer for every sub-draw and keeps the copies: iPhones killed the page at 2 GB. Our `flat`
// varyings (the city's ground layer and asphalt test) come out the same from any corner, so the first one will do.
function useFirstCorner() {
  const ext = renderer.getContext().getExtension('WEBGL_provoking_vertex');
  ext?.provokingVertexWEBGL(ext.FIRST_VERTEX_CONVENTION_WEBGL);
}
useFirstCorner();
renderer.domElement.addEventListener('webglcontextrestored', useFirstCorner);
setupTextures(renderer);
let density = window.devicePixelRatio;
let ladder = qualityLadder(density);
// ?q=<level> pins a ladder level, ?pr=<ratio> renders at exactly that pixel ratio (whatever the tier and the screen's
// DPR): both turn the adaptation off.
const pinnedLevel = params.has('q') ? Math.min(Math.max(Number(params.get('q')) || 0, 0), ladder.length - 1) : null;
const pinnedPr = Number(params.get('pr')) || null;
const ADAPTIVE = pinnedLevel === null && pinnedPr === null;
let qualityLevel = ladder[pinnedLevel ?? 0];
renderer.setPixelRatio(pinnedPr ?? qualityLevel.pixelRatio);
// CSS (.game-canvas in index.html) makes the canvas fill the viewport; only the drawing buffer is sized from here.
// viewW, viewH: the size the buffer, the camera and post's targets really have. Only fitCanvas changes them, together.
let viewW = window.innerWidth || 1;
let viewH = window.innerHeight || 1;
renderer.setSize(viewW, viewH, false);
renderer.domElement.classList.add('game-canvas');
// Post runs several passes per frame; the debug overlay should count all of them.
renderer.info.autoReset = false;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = QUALITY.softShadows ? THREE.PCFShadowMap : THREE.BasicShadowMap;
document.body.appendChild(renderer.domElement);
let booted = false; // the first frame is on screen
// Context loss can happen while the modules below are still being initialised. Only touch a running
// game after the first frame. Drives stay paused after recovery, just as on return from another app.
const graphicsLost = watchGraphics(renderer.domElement, () => {
  if (!booted) return;
  intro?.setPaused(true);
  game?.shift.setPaused(true);
  game?.voice.setPaused(true);
  touchUi.setVisible(false);
  hornUp();
  setAudioPaused(true);
  frameMeter?.tick(0, false);
}, () => {
  if (!booted) return;
  lastTime = null;
  lastPacedFrame = 0;
  quality.hold(QUALITY_HOLD);
  if (intro) intro.setPaused(preparingIntro || document.hidden || touchUi.isPortrait());
  else game?.voice.setPaused(game.shift.state.phase === 'paused');
  setAudioPaused(!intro && !!game && !DRIVE_PHASES.includes(game.shift.state.phase));
  redraw();
});
{
  // Hybrid laptops often run the browser on the integrated GPU; bug reports need to show which one it was.
  // Chrome masks RENDERER and needs the debug extension; Firefox returns the real (sanitised) string directly.
  const gl = renderer.getContext();
  let gpu = String(gl.getParameter(gl.RENDERER));
  if (/webkit|mozilla/i.test(gpu)) {
    const ext = gl.getExtension('WEBGL_debug_renderer_info');
    if (ext) gpu = String(gl.getParameter(ext.UNMASKED_RENDERER_WEBGL));
  }
  console.info(`[gpu] ${gpu}`);
}

const scene = new THREE.Scene();
renderer.domElement.addEventListener('webglcontextlost', () => CityBatch.releaseGpu(scene));
// Every frame, so without what is hidden (it catches up when shown) and the scene's own identity matrix.
scene.updateMatrixWorld = (force) => {
  for (const o of scene.children) if (o.visible) o.updateMatrixWorld(force);
};

// Far enough for the Bosphorus skyline.
const camera = new THREE.PerspectiveCamera(60, viewW / viewH, 0.1, 2400);
camera.position.set(12, 8, 12);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.enabled = false;

const post = createPost(renderer, scene, camera);
post.setAo(qualityLevel.ao);
post.setMsaa(qualityLevel.msaa);

const [mapData] = await Promise.all([mapReady, physicsReady]);
bootProgress(0.1);
openAudioDevice();
const world = new RAPIER.World({ x: 0, y: -9.81, z: 0 });
world.timestep = PHYSICS_DT;
// rapier 0.21's World.step re-syncs its JS handle maps with every body and collider after each step: a JS callback
// per collider plus arrays of all of them, ~330 KB of garbage per step with the city's colliders (the biggest
// allocator in a frame). Nothing here adds or removes bodies inside a step, and createCollider/removeCollider and
// createRigidBody keep those maps in sync themselves, so only the pipeline step runs. (A future removeRigidBody
// must be followed by world.bodies.unmapRemovedBodies() and world.colliders.unmapRemovedColliders().)
world.step = (eventQueue?: RAPIER.EventQueue, hooks?: RAPIER.PhysicsHooks) =>
  world.physicsPipeline.step(
    world.gravity, world.integrationParameters, world.islands, world.broadPhase, world.narrowPhase, world.bodies,
    world.colliders, world.softBodies, world.impulseJoints, world.multibodyJoints, world.ccdSolver, eventQueue, hooks,
  );

const level: Track & { graph?: WorldGraph; traps?: Traps } = !mapData
  ? createTrack(scene, world)
  : LEGACY
    ? createBlock(scene, world, mapData)
    : await needed(createCityMap(scene, world, mapData, firstSpot(mapData)));
const ambience = mapData ? createAmbience(mapData) : null;
// The ?track test loop has no road graph: free drive only, no game layer.
const graph = level.graph ?? null;
bootProgress(0.6);
// The one hole in the map the game can't start with; any other tile that didn't arrive is asked for again as it streams.
const ground = ({ x, z }: { x: number; z: number }) => {
  cityStream.placeNow(x, z);
  return world.castRay(new RAPIER.Ray({ x, y: 200, z }, { x: 0, y: -1, z: 0 }), 400, true) !== null;
};
if (mapData && cityStream.stats() && !ground(firstSpot(mapData))) {
  bootFailed('load');
  throw new Error('no ground at the spawn');
}
// The hero GLB swaps in place if it loads late, but waiting avoids a visible swap; a failure keeps the box car.
const LATE_MS = 5000; // how long the boot waits for what it can do without, once the rest is in
await within(Promise.allSettled([carModelReady, trafficModelsReady]), LATE_MS);
const car = new Car(world, scene);
const SEAT_DEFAULT_COLOR = 0x8a5f3c;
const lighting = createLighting(scene, level.lamps, car.model.group);
const juice = createJuice(scene, camera, renderer, car);
const cameraBall = new RAPIER.Ball(1);
const chase = createChaseCamera(camera, (from, to, radius, agents) => {
  cameraBall.radius = radius;
  const vel = { x: to.x - from.x, y: to.y - from.y, z: to.z - from.z };
  // Dynamic bodies (the car, knock-over props) don't block the view.
  const hit = world.castShape(
    from,
    { x: 0, y: 0, z: 0, w: 1 },
    vel,
    cameraBall,
    0,
    1,
    true,
    RAPIER.QueryFilterFlags.EXCLUDE_DYNAMIC,
    agents ? CAMERA_AGENT_GROUPS : CAMERA_QUERY_GROUPS,
  );
  return hit ? hit.time_of_impact : 1;
});
// The city's own materials (not the car's) get the camera's see-through cone for crowns and arcades.
const CUTOUT_TYPES = new Set(['MeshStandardMaterial', 'MeshPhysicalMaterial', 'MeshLambertMaterial', 'MeshPhongMaterial', 'MeshToonMaterial', 'MeshBasicMaterial', 'MeshMatcapMaterial']);
{
  const carMats = new Set<THREE.Material>();
  car.model.group.traverse((o) => {
    const mat = (o as THREE.Mesh).material;
    for (const m of Array.isArray(mat) ? mat : mat ? [mat] : []) carMats.add(m);
  });
  const cityMats = new Set<THREE.Material>();
  scene.traverse((o) => {
    if (o.name === 'trap-warm') return; // stands in for the murals, which come after this
    const mat = (o as THREE.Mesh).material;
    for (const m of Array.isArray(mat) ? mat : mat ? [mat] : []) {
      const builtIn = CUTOUT_TYPES.has(m.type); // every built-in mesh material; custom shaders (sky, sea) excluded
      if (builtIn && !carMats.has(m)) cityMats.add(m);
    }
  });
  cityMats.forEach(addCameraCutout);
}
function applyTuning() {
  car.applyParams();
  lighting.apply();
  post.apply();
}
const gui = createTuning(applyTuning);
// createTuning loads the saved values; push them into the car, lights and post once.
applyTuning();
// After the saved tuning, which would otherwise put the default framing back.
useCameraPreset(params.get('cam') ?? '');
// The garage loadout goes on after the saved tuning, which carries a paint of its own.
const look = createGarageLook(car);
// ?livery=taxi|yoldas|courier, for screenshots.
const livery = params.get('livery');
if (livery === 'taxi' || livery === 'yoldas' || livery === 'courier') {
  setLivery(car.model, livery satisfies Livery);
  car.applyParams();
}
gui.addFolder('Render').close().add(renderer, 'toneMappingExposure', 0, 3, 0.01).name('exposure');

// Time of day: picking a preset overwrites the Lighting values (T cycles through them).
const presetNames = Object.keys(PRESETS);
const timeOfDay = gui
  .add({ preset: 'day' }, 'preset', presetNames)
  .name('time of day')
  .onChange((name: string) => {
    lighting.setPreset(name);
    for (const c of gui.controllersRecursive()) c.updateDisplay();
  });
addEventListener('keydown', (e) => {
  // During a shift the clock owns the lighting.
  if (e.code !== 'KeyT' || e.repeat || (game && game.shift.state.phase !== 'free')) return;
  const next = presetNames[(presetNames.indexOf(timeOfDay.getValue()) + 1) % presetNames.length];
  timeOfDay.setValue(next);
});

const debug = createDebugOverlay(renderer);
const frameMeter = params.has('fps') ? createFrameMeter(renderer, params.get('fps') === 'detail') : null;
if (PERF) installPerf({ renderer, scene, camera, world, car, post, graph });
let devVisible = DEV;
function showDev(v: boolean) {
  devVisible = v;
  debug.setVisible(v);
  gui.show(v);
}
showDev(DEV);
addEventListener('keydown', (e) => {
  if (!DEV || e.code !== 'F3' || e.repeat) return;
  e.preventDefault();
  showDev(!devVisible);
});

let freeCam = false;
addEventListener('keydown', (e) => {
  if (!DEV || e.code !== 'KeyC' || e.repeat) return;
  freeCam = !freeCam;
  controls.enabled = freeCam;
  if (freeCam) controls.target.copy(car.model.group.position);
});

document.documentElement.lang = getLang();
onLangChange((l) => (document.documentElement.lang = l));

// The canvas keeps its last picture for as long as nothing draws. Behind a menu a Low phone only draws while the
// picture has something new: the camera moves, tiles are still arriving (the stream runs with the render), or
// something changed within the last REDRAW_MS.
const REDRAW_MS = 1000;
const STILL_POS = 0.002; // m
const STILL_ROT = 1e-7; // 1 - |cos(half angle)|
let redrawUntil = 0;
let filling = false; // the city behind the title is being built, which asks for a frame per tile
let drawnPhase: GamePhase | undefined;
const drawnPos = new THREE.Vector3();
const drawnRot = new THREE.Quaternion();
function redraw(ms = REDRAW_MS) {
  redrawUntil = Math.max(redrawUntil, performance.now() + ms);
}
document.addEventListener('visibilitychange', () => redraw());
function menuNeedsDraw(phase: GamePhase | undefined) {
  if (!QUALITY.direct && phase !== 'title') return true; // the title's art covers the scene on every tier
  if (phase !== drawnPhase) redraw();
  drawnPhase = phase;
  const stream = cityStream.stats();
  const still =
    performance.now() > redrawUntil && (filling || (!stream?.pending && !stream?.fetching)) &&
    drawnPos.distanceTo(camera.position) < STILL_POS && 1 - Math.abs(drawnRot.dot(camera.quaternion)) < STILL_ROT;
  if (still) return false;
  drawnPos.copy(camera.position);
  drawnRot.copy(camera.quaternion);
  return true;
}

// The drawing buffer follows the canvas's laid-out size, not window.innerWidth/innerHeight: iOS fires resize and
// orientationchange with the old size (a rotation left the game in half the screen), and toolbar and fullscreen
// changes can land without a usable event. So every hint re-measures now, next frame and once more after the
// browser settles, and so do the end of the boot and the start of a drive; never every frame. Unchanged sizes are
// skipped, since a resize reallocates every post target.
function fitCanvas() {
  const w = renderer.domElement.clientWidth;
  const h = renderer.domElement.clientHeight;
  // A hidden or collapsed pane reports 0×0; zero-size render targets flood the console with GL errors.
  if (w === 0 || h === 0) return;
  if (w !== viewW || h !== viewH) {
    viewW = w;
    viewH = h;
    applySize();
  }
  if (window.devicePixelRatio !== density) followDensity();
}
function applySize() {
  camera.aspect = viewW / viewH;
  camera.updateProjectionMatrix();
  renderer.setSize(viewW, viewH, false);
  post.setSize(viewW, viewH);
  redraw(); // a resized canvas is blank
}
// The window moved to another screen or the browser zoomed: the tier's ratios are capped by the density.
function followDensity() {
  density = window.devicePixelRatio;
  ladder = qualityLadder(density);
  const level = Math.min(quality.level, ladder.length - 1);
  quality = createAdaptiveQuality(ladder, level, settings.fpsCap, applyQuality);
  if (!pinnedPr) applyQuality(ladder[level], level);
  redraw();
}
const SETTLE_MS = 300;
let settleTimer = 0;
function refit() {
  fitCanvas();
  requestAnimationFrame(fitCanvas);
  clearTimeout(settleTimer);
  settleTimer = window.setTimeout(fitCanvas, SETTLE_MS);
}
addEventListener('resize', refit);
addEventListener('orientationchange', refit);
window.visualViewport?.addEventListener('resize', refit);
addEventListener('pageshow', refit); // also back from the back/forward cache
document.addEventListener('visibilitychange', refit);
document.addEventListener('fullscreenchange', refit);
document.addEventListener('webkitfullscreenchange', refit);
new ResizeObserver(refit).observe(renderer.domElement);

renderer.domElement.addEventListener('webglcontextrestored', () => {
  applySize(); // a resize while it was lost reached no GPU
  refit();
});

function applyQuality(l: QualityLevel, index: number) {
  if (l.pixelRatio !== qualityLevel.pixelRatio) {
    renderer.setPixelRatio(l.pixelRatio);
    post.setSize(viewW, viewH);
  }
  post.setAo(l.ao);
  post.setMsaa(l.msaa);
  qualityLevel = l;
  if (PERF) console.log(`[perf] quality -> ${index} ${JSON.stringify(l)} at ${Math.round(performance.now())} ms`);
}
let quality = createAdaptiveQuality(ladder, pinnedLevel ?? 0, settings.fpsCap, applyQuality);
// Every settings save (volume, radio...) lands here; only a new cap may reset what the picker has learned.
let fpsCap = settings.fpsCap;
onSettingsChange(() => {
  redraw();
  if (settings.fpsCap !== fpsCap) quality.setCap((fpsCap = settings.fpsCap));
});
// Background, refocus and resize frames are throttled or stalled: they must never count as a slow GPU.
const QUALITY_HOLD = 1.5; // s
const STANDING = 1; // m/s
for (const ev of ['blur', 'focus', 'resize'] as const) addEventListener(ev, () => quality.hold(QUALITY_HOLD));
document.addEventListener('visibilitychange', () => quality.hold(QUALITY_HOLD));

function shareData(): ShareData {
  const st = game!.shift.state;
  if (st.phase === 'finale') return { career: totals() };
  const sum = st.summary!;
  const { daily } = sum;
  return { summary: sum, daily: daily === undefined ? undefined : { title: tx(S.daily_header, { n: daily }), sub: dayName(daily), query: dailyLinkQuery(daily, sum.total) } };
}
function shareShift() {
  const data = shareData();
  const sent = shareCard(data);
  sent.then((result) => {
    shared('career' in data ? 'finale' : 'card', result);
    if (!('career' in data) && data.summary.daily && result !== 'cancelled') dailyShared(data.summary.daily, result);
  }, () => {});
  return sent;
}
const crashCamera = createCrashCamera(renderer.domElement, (edge) => !!game && !game.cutscene.active() && game.shift.state.phase === 'driving' && game.shift.tellsOfCrash(edge));

// The cutscene player's view of the physics world: is a figure's spot free, where is the ground, can the camera see.
// A standing person is a capsule from 0.25 m above the feet (curbs and steps don't count) to 1.75 m.
const STAND_R = 0.25;
const STAND_HALF = 0.5;
const standShape = new RAPIER.Capsule(STAND_HALF, STAND_R);
const NO_ROT = { x: 0, y: 0, z: 0, w: 1 };
const probeRay = new RAPIER.Ray({ x: 0, y: 0, z: 0 }, { x: 0, y: -1, z: 0 });
let propSolidList: PropSolid[] = [];
let balconyList: { x: number; y: number; z: number; sx: number; sz: number }[] = [];
const BALCONY_NEAR = 6; // m along the facade from the door
const ROAD_STEP = 1; // m between the points of the streets around a stage
const BALCONY_PLANE = 1.5; // m off the facade plane
later(() => mapPlacements()
  .then((l) => {
    propSolidList = propSolids(l);
    balconyList = l.instances.flatMap((i) => (BALCONIES[l.modules[i.m]] ?? []).map(([along, up]) => {
      const [qx, qy, qz, qw] = i.r ?? [0, 0, 0, 1];
      const a = along * (i.s?.[0] ?? 1);
      // local +X rotated by the quaternion (as in propSolids)
      const x = i.p[0] + (1 - 2 * (qy * qy + qz * qz)) * a;
      const z = i.p[2] + 2 * (qx * qz - qw * qy) * a;
      return { x, y: i.p[1] + up * (i.s?.[1] ?? 1), z, sx: x, sz: z };
    }));
  })
  .catch(() => undefined));
const inProp = (x: number, y: number, z: number) =>
  propSolidList.some((s) => {
    if (Math.abs(s.y - y) > 1.2) return false;
    const dx = x - s.x, dz = z - s.z;
    const t = Math.max(-s.hl, Math.min(s.hl, dx * s.ax + dz * s.az));
    return Math.hypot(dx - s.ax * t, dz - s.az * t) < s.r + STAND_R;
  });
function stageProbe(graph: WorldGraph, city: { setKeepOut: StageProbe['keepOut']; setCarKeepOut: StageProbe['keepCarsOut'] }): StageProbe {
  return {
    near: (x, z) => void cityStream.placeNow(x, z),
    blocked: (x, y, z) =>
      inProp(x, y, z) ||
      !!world.intersectionWithShape({ x, y: y + 0.25 + STAND_R + STAND_HALF, z }, NO_ROT, standShape, RAPIER.QueryFilterFlags.EXCLUDE_SENSORS),
    ground(x, y, z) {
      probeRay.origin = { x, y: y + 1, z };
      probeRay.dir = { x: 0, y: -1, z: 0 };
      const hit = world.castRay(probeRay, 2, true, RAPIER.QueryFilterFlags.EXCLUDE_DYNAMIC | RAPIER.QueryFilterFlags.EXCLUDE_SENSORS);
      return hit ? y + 1 - hit.timeOfImpact : null;
    },
    clear(a, b) {
      const len = a.distanceTo(b);
      if (len < 0.01) return true;
      probeRay.origin = { x: a.x, y: a.y, z: a.z };
      probeRay.dir = { x: (b.x - a.x) / len, y: (b.y - a.y) / len, z: (b.z - a.z) / len };
      return !world.castRay(probeRay, Math.max(len - 0.3, 0), true, RAPIER.QueryFilterFlags.EXCLUDE_SENSORS);
    },
    road(x, z, r) {
      const out: ReturnType<StageProbe['road']> = [];
      for (const e of graph.edges) {
        const mid = graph.sample(e.id, 0.5);
        if (Math.hypot(mid.x - x, mid.z - z) > e.length / 2 + r) continue;
        const n = Math.max(1, Math.ceil(e.length / ROAD_STEP));
        for (let i = 0; i <= n; i++) {
          const p = graph.sample(e.id, i / n);
          if (Math.hypot(p.x - x, p.z - z) <= r) out.push({ ...p, half: e.width / 2 });
        }
      }
      return out;
    },
    keepOut: (spots) => city.setKeepOut(spots),
    keepCarsOut: (shot) => city.setCarKeepOut(shot),
    balcony(x, z, ox, oz, minY) {
      let best: (typeof balconyList)[number] | null = null;
      let bestScore = Infinity;
      for (const b of balconyList) {
        if (b.y < minY) continue;
        const dx = b.x - x, dz = b.z - z;
        const off = dx * ox + dz * oz;
        const along = Math.hypot(dx - ox * off, dz - oz * off);
        if (Math.abs(off) > BALCONY_PLANE || along > BALCONY_NEAR) continue;
        const score = along + (b.y - minY) * 0.3; // a low balcony reads better from the street
        if (score < bestScore) [best, bestScore] = [b, score];
      }
      return best;
    },
  };
}

function createGame(graph: WorldGraph) {
  const uiRoot = document.getElementById('ui')!;
  const voice = createVoice();
  onBuildScene(() => voice.stop());
  const nav = createNavigator(graph, voice);
  const shift = createShift(graph, voice);
  const damage = createDamage(scene, car.model);
  const markers = createMarkers(scene, camera);
  const city = createCity(scene, world, graph, camera, () => (shift.state.phase === 'free' || shift.state.mods.night ? MIDDAY : hourAt(shift.state.hours, shift.state.clock01)));
  const drift = createDriftScore(graph, voice);
  const mechanic = createMechanic(scene, graph, voice, shift);
  const pkgFx = createPackageFx(voice);
  shift.keepWith(nav.save);
  const passengers = createPassengers(createPassengerFigure(scene), graph, voice, shift);
  const load = createLoad(car.model);
  const smallTalk = createSmallTalk(voice, (l) => voice.beatSeconds(l, {}));
  const garageStop = createGarageStop(scene, graph);
  const playFinale = () => onceBuilt(finalePlace(graph.spawn).spawn, () => shift.startFinale());
  // A shift left halfway goes on where the car stood.
  const goOn = (slot: 'career' | 'daily') => {
    const run = shift.savedRun(slot);
    if (!run) return actions.startShift();
    onceBuilt(run.at, () => {
      voice.stop();
      nav.reset();
      if (!shift.resumeRun(slot)) actions.startShift();
    });
  };
  const actions: ScreenActions = {
    startShift: () => {
      if (shift.state.phase === 'title' && finaleDue()) return playFinale(); // the page was closed before it played
      const begin = () => {
        voice.stop();
        nav.reset();
        shift.startShift();
      };
      const only = soleCity();
      if (!only) return begin();
      withVehicle(activeVehicle().model, () => onceBuilt(shift.startsAt(), () => {
        begin();
        shift.pickCity(only);
      }));
    },
    // Only reachable from the title, where the one line that can still be playing is ftue_hired: let it finish.
    freeDrive: () => withVehicle(activeVehicle().model, () => onceBuilt(graph.spawn, () => shift.startFree())),
    pickOffer: (i) => shift.pickOffer(i),
    pickPair: () => shift.pickPair(),
    closeUpdate: () => shift.closeUpdate(),
    pickCard: (i) => shift.pickCard(i),
    continueShift: () => void showRewardedAd().then((ok) => ok && shift.acceptContinue()),
    declineContinue: () => shift.declineContinue(),
    closeWeek: () => shift.closeWeek(),
    playFinale,
    resume: () => shift.setPaused(false),
    quitToTitle: () => {
      voice.stop();
      shift.toTitle();
    },
    setLang,
  };
  // The HUD goes in first so the screens layer sits on top of it.
  const hud = createHud(uiRoot, () => shift.skipResult());
  // Landmarks reveal themselves on the pause map once driven past.
  const discovery = createDiscovery(graph.map.landmarks ?? []);
  discovery.onDiscover((l, pays) => {
    const n = pays ? shift.paySpot() : 0;
    hud.event({ type: 'toast', text: n ? PM.paid_spot : PM.new_spot, params: { name: tx(l.name), n }, sub: LANDMARK_QUIPS[l.id], icon: 'ui/items/spot.webp', tone: 'good', ms: SPOT_TOAST_MS });
    if (n) playSfx('coin', 0.6);
  });
  hud.setMinimapSource(graph, () => nav.mapInfo());
  const driftMeter = createDriftMeter(uiRoot);
  const passengerCard = createPassengerCard(uiRoot);
  const mechPrompt = createMechanicPrompt(uiRoot);
  const screens = createScreens(uiRoot, actions, {
    share: shareShift,
    prepareShare: () => void prepareShareCard(shareData()),
    dailyStatus: () => shift.dailyStatus(),
    savedRun: (slot) => shift.savedRun(slot),
    resumeRun: () => goOn('career'),
    endKeptRun: () => shift.endKeptRun(),
    receiptUntil: () => hud.receiptUntil(),
    pauseMap: createPauseMap(graph, () => ({ view: nav.view(), info: nav.mapInfo() }), discovery),
    openGarage: (tab, at) => garage.open(tab, { at }),
    hush: () => voice.stop(),
    pickCity: (id) => onceBuilt(shift.startsAt(), () => shift.pickCity(id)),
    replayIntro: () => void playIntro(false),
    startDaily: () => {
      const { played, running } = shift.dailyStatus();
      if (played && !running) return shift.startDaily(); // only shows its result
      withVehicle(VEHICLES[dailyTheme(dailyNumber()).vehicle].model, () => {
        if (running) return goOn('daily');
        onceBuilt(graph.spawn, () => {
          voice.stop();
          nav.reset();
          shift.startDaily();
        });
      });
    },
  });
  const garage = createGarage(uiRoot);
  const cutscene = createCutscenePlayer(scene, camera, voice, uiRoot, stageProbe(graph, city));
  const doorFigure = createDoorFigure(scene, voice);
  nav.reset();
  return {
    voice, nav, shift, damage, markers, city, drift, mechanic, pkgFx, passengers, load, smallTalk, garageStop,
    npcVoice: createNpcVoice({ fallbackSfx: true }), // pedestrian lines; the "hey" sfx while they are unvoiced
    hud, driftMeter, passengerCard, mechPrompt, screens, garage, cutscene, doorFigure, discovery,
  };
}
// The title can receive a gesture well before playIntro starts. Keep its audio unlock from also
// downloading the reaction and street packs while the opening district is being assembled.
const resumeStreetVoices = graph && QUALITY.direct && needsFtue() && !introSeen() &&
  !params.has('ftue') && !params.has('pilot') ? deferStreetVoices() : undefined;
const game = graph ? createGame(graph) : null;
let pedMeshes = 0;
function trackPedMeshes() {
  while (pedMeshes < pendingPedMeshes.length) joinLater(pendingPedMeshes[pedMeshes++], 'the pedestrians');
}
trackPedMeshes();

// The intro (ui/intro.ts) runs before the first shift exists: the shift stays on the title while the intro feeds the
// HUD and the screens itself. trial: a new player's run, ending where the FTUE starts; else back to the title.
const introGate = game ? createIntroGate(document.getElementById('ui')!) : null;
let intro: Intro | null = null;
let preparingIntro = false;
const INTRO_LOAD_MS = 20000; // the black cover is up meanwhile
// Behind the title only the car's own block of the city stands, the rest is being built (cityStream.fill): a drive
// starts once all it can meet does.
let building = false;
let covered: 'draw' | 'drawn' | null = null; // meanwhile, up to the first frame of the drive, no frame is but some that upload the new tiles
let coverDrawn = 0;
let undrawn = false; // the drive's first frame has enough to do without drawing
const COVER_FRAME_MS = 400;
// A drive in another vehicle than the one on the title begins once its model is here. A slow line is not waited for: it
// joins on the road.
function withVehicle(model: string | null, go: () => void) {
  const file = model ?? DEFAULT_MODEL;
  if (vehicleModelLoaded(file)) return go();
  introGate!.keys(() => undefined);
  introGate!.cover(true);
  void within(loadVehicleModel(file), LATE_MS).then(() => {
    introGate!.keys(null);
    introGate!.cover(false);
    go();
  });
}
function onceBuilt({ x, z, heading }: WorldGraph['spawn'], go: () => void) {
  if (building) return;
  // The first frame of a drive steps the car before the shift has placed it: left where it was, the city would stream
  // around that spot for a frame.
  const start = () => {
    car.place(x, z, heading);
    go();
  };
  if (cityStream.stands(x, z)) {
    cityStream.settle();
    return start();
  }
  building = true;
  let left = false;
  const back = () => {
    left = true;
    cityStream.leave();
  };
  introGate!.keys((code) => code === 'Escape' && back());
  introGate!.cover(true, back);
  covered = 'drawn';
  coverUp(true);
  const progress = (done: number) => {
    introGate!.progress(done);
    covered = 'draw';
  };
  void cityStream.placeAt(x, z, progress).finally(async () => {
    covered = null;
    coverUp(false);
    if (left) {
      building = false;
      introGate!.keys(null);
      introGate!.cover(false);
      return void game!.shift.toTitle();
    }
    const whole = cityStream.stands(x, z);
    // Without ground there is nothing to drive on: back to the menu, where another try asks for it again.
    if (ground({ x, z })) start();
    else game!.shift.toTitle();
    undrawn = true;
    introGate!.keys(null);
    await calmFrames(START_CALM_MS);
    building = false;
    introGate!.cover(false);
    if (!whole) game!.hud.event({ type: 'toast', text: S.slow_start, icon: 'ui/items/no_signal.webp', tone: 'bad' });
  });
}
// The first frames of the opening shot build what it shows (up to 1.5 s on a weak phone): they pass under the cover,
// with the intro's clock stopped.
const CALM_FRAME_MS = 100;
const CALM_MAX_MS = 2500;
const START_CALM_MS = 500; // of a drive
async function calmFrames(max = CALM_MAX_MS, waitForDraw = false) {
  const start = performance.now();
  let calm = 0, last = start, frame = renderer.info.render.frame;
  while ((calm < 3 && performance.now() - start < max) || (level.traps?.building() && performance.now() - start < CALM_MAX_MS)) {
    await within(new Promise(requestAnimationFrame), max); // a hidden tab has no frames
    if (waitForDraw && frame === renderer.info.render.frame) continue; // the menu pacer may skip this tick
    frame = renderer.info.render.frame;
    const now = performance.now();
    calm = now - last < CALM_FRAME_MS ? calm + 1 : 0;
    last = now;
  }
}
async function playIntro(trial: boolean) {
  const { shift, voice, load } = game!;
  const cover = introGate!;
  cover.keys((code) => code === 'Escape' && cityStream.leave());
  cover.cover(true, () => cityStream.leave());
  let back: CarSample | null = null;
  let shownAt = performance.now();
  const done = (played = false) => {
    introEnded(played ? 'watched' : intro ? 'skipped' : 'failed', intro?.sceneId() ?? '', (performance.now() - shownAt) / 1000, !trial);
    cityStream.prepareCut(null);
    resumeStreetVoices?.();
    intro = null;
    markIntroSeen();
    if (played) chapterSeen('phone'); // the intro rings it
    // Watched to the end by a new player: the last shot already stands where the tutorial starts, so no cut.
    if (!played || !trial) cover.cover(true);
    if (trial) played ? shift.startFtue() : onceBuilt(graph!.map.ftue.spawn, shift.startFtue);
    else {
      if (back) placeCar(back.x, back.z, back.heading);
      stopMusic();
      shift.toTitle();
    }
    if (building) return;
    cover.keys(null);
    setTimeout(() => cover.cover(false), INTRO_FADE_MS);
  };
  try {
    // ?intro=<beat> starts partway in (dev).
    const from = params.get('intro') ?? '';
    const mid = graph!.nodes[INTRO_MIDDLE];
    // Fetch the intro code and CSS alongside the street. The player may leave
    // before we await it, so handle an early rejection on this branch too.
    const introModule = chunk(() => import('./ui/intro'));
    introModule.catch(() => {});
    level.traps?.reroll(0); // the streets the intro drives into are the FTUE layout's fakes
    // The tutorial needs these streets too, however long they take. Unless the player goes to the title instead.
    if (!(await cityStream.placeAt(mid.x, mid.z, cover.progress))) {
      resumeStreetVoices?.();
      cover.keys(null);
      cover.cover(false);
      return shift.toTitle();
    }
    cover.keys(() => undefined);
    cover.cover(true);
    cover.progress(1);
    const ready = await within(Promise.all([introModule, carModelReady]), INTRO_LOAD_MS);
    if (!ready) throw new Error('took too long to load');
    const [{ createIntro }] = ready;
    back = sampleCar(0);
    await cover.gesture();
    setAudioPaused(false);
    void playMusic('title');
    intro = createIntro({
      ...game!, root: document.getElementById('ui')!, camera, car, graph: graph!, chase, place: placeCar,
      prepareCut: MOBILE && cityStream.stats() ? cityStream.prepareCut : undefined,
      timeOfDay(hour) {
        clockLit = true;
        lighting.setTimeOfDay(hour);
      },
      setPackage: (on) => load.setLoad(on ? 'heavy' : null),
      setPassenger: (on) => setPassengerSeated(car.model, on ? PASSENGERS.teyze.color : null),
      fakeHit: fakeHitFx,
      clearFx: () => juice.clear(),
    }, { trial, from, done });
    cover.keys((code) => {
      if (code === 'Escape' || code === 'Enter' || code === 'Space') intro?.skip();
    });
    // Orientation and visibility handlers must not start the clock while the first shot is covered.
    preparingIntro = true;
    intro.setPaused(true);
    try {
      await calmFrames(CALM_MAX_MS, true);
    } finally {
      preparingIntro = false;
    }
    if (!intro) return;
    intro.setPaused(graphicsLost() || document.hidden || touchUi.isPortrait());
    cover.cover(false);
    shownAt = performance.now();
    // A full intro gives us time to fetch in the background. Skip/abort resumes immediately instead.
    if (resumeStreetVoices) setTimeout(resumeStreetVoices, 12000);
  } catch (err) {
    // Never between a player and the game: a chunk that fails to load skips the intro this once.
    console.warn('intro failed', err);
    voice.stop();
    done();
  }
}
// The car stands at a new spot with nothing left over from the old one.
function placeCar(x: number, z: number, heading: number) {
  const details = frameMeter?.details;
  const start = details ? performance.now() : 0;
  cityStream.placeNow(x, z);
  car.place(x, z, heading);
  car.syncVisual(1); // menus don't step the physics
  juice.clear();
  game!.city.reset(x, z);
  accumulator = 0;
  details?.placed(performance.now() - start);
}
// A scene outside the drive phases: the car is let down onto its wheels before the picture, not during it.
function settleCar() {
  for (let i = 0; i < SETTLE_STEPS; i++) {
    car.step(PARKED, PHYSICS_DT);
    world.step();
  }
  car.syncVisual(1);
}
// The road's answer to a fake street: a frozen beat, a push-in, debris.
function fakeHitFx() {
  hitStop = FAKE_HIT_STOP;
  chase.punch(FAKE_HIT_PUNCH);
  chase.kick(FAKE_HIT_KICK);
  juice.fakeHit();
  playSfx('crunch_heavy');
  crunchCooldown = CRUNCH_GAP;
}
const speechBubbles = game ? createSpeechBubbles(document.getElementById('ui')!, camera, game.city) : null; // NPC lines over the speaker
bootProgress(0.75);
// Horn (H / touch button): sounds from press to release; flavour only, gated to driving.
function honk(down: boolean) {
  if (!down) hornUp();
  else if (!game || DRIVE_PHASES.includes(game.shift.state.phase)) {
    hornDown(activeHorn().sfx ?? 'horn_tr');
    if (game) {
      const s = sampleCar(0);
      game.city.honk(s.x, s.z, s.heading); // pedestrians ahead glare / step back
    }
  }
  if (down) game?.shift.honk();
}
addEventListener('keydown', (e) => {
  if (e.code === 'KeyH' && !e.repeat) honk(true);
});
addEventListener('keyup', (e) => {
  if (e.code === 'KeyH') honk(false);
});
addEventListener('blur', () => honk(false));
const touchUi = createTouchControls(document.getElementById('ui')!, () => game?.shift.setPaused(true), honk);
const guide = game && createGuide(document.getElementById('ui')!, (on) => {
  const { phase } = game!.shift.state;
  game!.voice.setPaused(on || phase === 'paused');
  setAudioPaused(on || !DRIVE_PHASES.includes(phase));
});
const roadNow = () => ({
  nav: game!.nav.view(), speed: car.stats.speed, yawRate: car.body.angvel().y,
  talking: game!.voice.current() !== null || game!.npcVoice.isBusy(),
});
const flipPrompt = createFlipPrompt(document.getElementById('ui')!);
createFullscreenButton(touchUi.corner);
if (game) touchUi.corner.prepend(game.hud.radio); // the HUD radio joins the corner's small buttons
// Rolling clip buffer: records while driving (or paused mid-drive), never on menus.
// ?noclip turns it off (perf A/B reference).
const clipWanted = !params.has('noclip');
// The EN logo is the transparent one; the TR file has an opaque box.
const clip = createClipRecorder(renderer.domElement, () => 'ui/brand/logo_en.png');
const CLIP_PHASES: GamePhase[] = [...DRIVE_PHASES, 'paused'];
const clipUi = createClipUi(touchUi.corner, clip, () => !game || CLIP_PHASES.includes(game.shift.state.phase));
if (game) {
  const start = async () => {
    if (MAP_ID === 'besiktas' && params.has('pilot')) {
      // The top of the pilot street (pilotStreet.ts); ?pilot=before starts at the same place in today's street.
      const spawn = { x: -1157.7, z: 627.6, heading: Math.atan2(-8, 5.7) };
      await cityStream.placeAt(spawn.x, spawn.z);
      game.shift.startFree(spawn);
    } else if (startsWithIntro()) await playIntro(needsFtue());
    else if (needsFtue()) onceBuilt(graph!.map.ftue.spawn, game.shift.startFtue);
    else game.shift.toTitle();
  };
  if (startScreen) void startScreen.done.then(start);
  else void start();
}

// Samples load once the first gesture has created the audio context (audio.ts registers its listener first).
const preload = () => preloadSfx();
addEventListener('keydown', preload, { once: true });
addEventListener('pointerdown', preload, { once: true });

// Esc/P toggle pause; Enter/Q on the pause screen and every menu key belong to the screens module.
addEventListener('keydown', (e) => {
  if (!game || e.repeat || (e.code !== 'Escape' && e.code !== 'KeyP')) return;
  const phase = game.shift.state.phase;
  if (phase === 'paused') game.shift.setPaused(false);
  else if (DRIVE_PHASES.includes(phase)) game.shift.setPaused(true);
});
addEventListener('pagehide', () => game?.shift.save());
document.addEventListener('visibilitychange', () => {
  if (document.hidden && game) game.shift.setPaused(true);
  if (!touchUi.isPortrait()) intro?.setPaused(graphicsLost() || preparingIntro || document.hidden);
});

if (DEV) Object.assign(window, { __mfh: { game, car, clip, renderer, graph, lighting, post, scene, camera, controls, ambience } });
if (import.meta.env.DEV && game) {
  installS6Debug(game, car, graph!, world, (x, z) => {
    const s = level.nearest(x, z);
    cityStream.placeNow(s.x, s.z);
    car.place(s.x, s.z, s.heading);
    car.syncVisual(1);
    accumulator = 0;
  });
}

const fwd = new THREE.Vector3();
function sampleCar(impact: number): CarSample {
  const g = car.model.group;
  const v = car.body.linvel();
  const s = car.stats;
  fwd.set(0, 0, 1).applyQuaternion(g.quaternion);
  return {
    x: g.position.x,
    y: g.position.y,
    z: g.position.z,
    vx: v.x,
    vz: v.z,
    heading: Math.atan2(fwd.x, fwd.z),
    speed: s.speed,
    impact,
    drifting: s.drifting,
    beta: s.beta,
    driftTime: s.driftTime,
    ram: ramming(),
  };
}

let lastTime: number | null = null;
// The clip's subtitle, rebuilt only when the voice line changes (not a regex + object every frame).
let clipSubFor: unknown = null;
let clipSub: { who: string; text: string } | null = null;
// Menus, pause and the title render at most this often: a full scene + post at 165 Hz behind a menu only heats
// the GPU. Driving follows the player's fps cap (settings.fpsCap, 0 = uncapped).
const MENU_FRAME_MS = 1000 / 30;
let lastPacedFrame = 0;
let wasSimulating = false;
const lastSafe = new THREE.Vector3();
let accumulator = 0;
let clockLit = false; // lightParams currently come from the shift clock, not the preset
let crashLineCooldown = 0;
let damageGrace = 0;
const FALL_RESPAWN_Y = -3; // m: the car is under the world
const RESET_STEP = 3; // m between candidate reset spots along an edge
const RESET_TRIES = 40; // nearest candidates tested
const RESET_AHEAD = 6; // m of open road wanted in front of a reset car
const RESET_JUNCTION_MARGIN = 4; // m beyond a node's radius where reset spots aren't picked
let hitStop = 0; // s of frozen simulation left
let crunchCooldown = 0;
let radioOn = false;
let wasBoosting = false;

// R reset and continue: the nearest road spot the car fits in, facing along the lane.
function resetToRoad() {
  const { x, y, z } = car.model.group.position;
  // The road surface nearest the height the car was at (not a roof over it); a car under the world gets the top one.
  const refY = y > FALL_RESPAWN_Y ? y : undefined;
  fwd.set(0, 0, 1).applyQuaternion(car.model.group.quaternion);
  // Colliders around the car must exist and be queryable before resetSpot probes the road. Tile data is always
  // loaded on today's map; a far teleport on a bigger map should await cityStream.placeAt first.
  cityStream.placeNow(x, z);
  const spot = resetSpot(x, z, refY);
  cityStream.placeNow(spot.x, spot.z);
  car.place(spot.x, spot.z, spot.heading, refY);
  game?.nav.relocate();
}

// Road samples nearest first (fake and ramp edges skipped). Each gets a heading: a one-way street's (a roundabout
// ring's) legal direction, else whichever way the car was facing, flipped if that way is blocked within RESET_AHEAD.
// The first spot the car's box fits in wins, preferring open road ahead; nothing fits → the old nearest point.
function resetSpot(x: number, z: number, refY: number | undefined): { x: number; z: number; heading: number } {
  const facing = (h: number) => fwd.x * Math.sin(h) + fwd.z * Math.cos(h) >= 0;
  const fallback = level.nearest(x, z);
  if (!graph) return { ...fallback, heading: facing(fallback.heading) ? fallback.heading : fallback.heading + Math.PI };
  // Never inside a junction disc (the roundabout's centre is a node with a kiosk on it).
  const inJunction = (px: number, pz: number) => graph.nodes.some((n) => Math.hypot(px - n.x, pz - n.z) < n.radius + RESET_JUNCTION_MARGIN);
  const cam = { back: cameraParams.distance * cameraParams.vehicleScale, up: cameraParams.height * cameraParams.vehicleScale };
  const cands: { x: number; z: number; heading: number; oneWay: boolean; d: number }[] = [];
  for (const e of graph.edges) {
    if (e.fake || e.ramp) continue;
    const n = Math.max(1, Math.round(e.length / RESET_STEP));
    for (let i = 0; i <= n; i++) {
      const p = graph.sample(e.id, i / n);
      if (inJunction(p.x, p.z)) continue;
      cands.push({ x: p.x, z: p.z, heading: Math.atan2(p.dirX, p.dirZ), oneWay: e.oneWay, d: (p.x - x) ** 2 + (p.z - z) ** 2 });
    }
  }
  cands.sort((a, b) => a.d - b.d);
  let fitting: { x: number; z: number; heading: number } | null = null;
  for (const c of cands.slice(0, RESET_TRIES)) {
    const headings = c.oneWay ? [c.heading] : facing(c.heading) ? [c.heading, c.heading + Math.PI] : [c.heading + Math.PI, c.heading];
    for (const heading of headings) {
      const check = car.spawnCheck(c.x, c.z, heading, refY, cam);
      if (!check.fits) break; // the box test doesn't depend on which way it faces
      if (!check.camClear) continue; // the chase camera would sit inside a wall or kiosk: black screen
      if (check.ahead >= RESET_AHEAD) return { x: c.x, z: c.z, heading };
      fitting ??= { x: c.x, z: c.z, heading };
    }
  }
  return fitting ?? { ...fallback, heading: facing(fallback.heading) ? fallback.heading : fallback.heading + Math.PI };
}

// Title music on the title, the car radio once driving starts (kept through the boards between orders),
// silence in the FTUE so YOLDAŞ's tutorial lands, stings on the update screen and the shift end.
function musicFor(phase: GamePhase) {
  if (phase === 'title') {
    radioOn = false;
    playMusic('title');
  } else if (phase === 'ftue') {
    radioOn = false;
    stopMusic();
  } else if ((phase === 'driving' || phase === 'free') && !radioOn) {
    radioOn = true;
    startRadio();
  } else if (phase === 'update') {
    playSting('sting_update');
  } else if (phase === 'shiftEnd') {
    radioOn = false;
    stopMusic();
    playSting('sting_shift_end');
    setTimeout(() => game?.shift.state.phase === 'shiftEnd' && playSting('jingle_payout'), PAYOUT_JINGLE_DELAY);
  } else if (phase === 'week' && game?.shift.state.summary?.week?.status === 'reached') {
    playSting('jingle_payout');
  } else if (phase === 'finale') {
    radioOn = false;
    playMusic('radio_son_teslimat');
  }
}

function onPhase(phase: GamePhase) {
  setAudioPaused(!DRIVE_PHASES.includes(phase));
  if (phase === 'title' || phase === 'shiftEnd' || phase === 'city' || phase === 'board') setPassengerSeated(car.model, null);
  musicFor(phase);
  // Voice keeps talking over menus (board/update/end lines); only the pause screen silences it.
  game!.voice.setPaused(phase === 'paused');
  if (phase !== 'finale') game!.cutscene.letGo();
  if ((phase === 'title' || phase === 'free') && clockLit) {
    clockLit = false;
    lighting.setPreset(timeOfDay.getValue());
  }
}

// FTUE teaches the route without traffic; everything else follows the shift's updates.
function syncDensity() {
  const { shift, city } = game!;
  const { trafficMul, jam, convoy } = shift.state.mods;
  city.setDensity(shift.state.phase === 'ftue' ? 0 : trafficMul, jam, convoy);
}

// The crate on the roof: the order being delivered, or the one waiting behind it.
const isHeavy = (o: ActiveOrder | null) => o?.phase === 'toDropoff' && o.offer.package === 'heavy';
const heavyAboard = (s: ShiftState) => (isHeavy(s.order) ? s.order : isHeavy(s.second) ? s.second : null);

// Everything after physics: city, damage, navigator, drift, passengers, package feedback, mechanic, shift, and
// routing of shift events to their consumers.
let lastDropoff: Place | null = null; // the door figure's spot on maps without door anchors
function updateGame(dt: number, impact: number) {
  if (!game) return;
  const { voice, nav, shift, damage, markers, city, drift, mechanic, pkgFx, passengers, load, smallTalk, npcVoice } = game;
  const { hud, driftMeter, passengerCard, mechPrompt, screens, cutscene, doorFigure } = game;
  const sample = sampleCar(impact);
  const phase = shift.state.phase;
  const live = DRIVE_PHASES.includes(phase);
  // The city keeps moving behind menus; it freezes with the pause screen and has nothing to show on the title.
  const cityEvents = phase === 'paused' || phase === 'title' ? NO_CITY_EVENTS : city.update(dt, sample, live);
  for (const e of cityEvents) if (e.type === 'ram') car.plough(e.keep, e.impact);
  sample.nearMiss = cityEvents.some((e) => e.type === 'nearMiss');
  crashLineCooldown -= dt;
  if (live) {
    let lost = damage.update(dt, impact, shift.state.health) * activeVehicle().damageMul * (game?.shift.state.mods.carDamageMul ?? 1);
    damageGrace -= dt;
    if (damageGrace > 0) lost = 0;
    if (cityEvents.some((e) => e.type === 'trafficHit')) lost *= TRAFFIC_HIT_DAMAGE_MUL * (sample.ram ? RAM_HIT_DAMAGE_MUL : 1);
    let fakeHit = false;
    for (const e of nav.update(dt, sample)) {
      if (e.type === 'fakeRoadHit') {
        fakeHit = true;
        if (graph?.edges[e.edge]?.blocker === 'teagarden') playSfx('tea_clink');
        if (e.followed) crashCamera.arm(e.edge);
      }
      shift.onNavEvent(e);
      drift.onNavEvent(e);
      passengers.onNavEvent(e);
      pkgFx.onNavEvent(e);
      smallTalk.onNavEvent(e);
      hud.event(e);
    }
    // Obeying a lie into a fake road is the joke, not a punishment.
    if (fakeHit) lost = Math.min(lost * FAKE_HIT_DAMAGE_MUL, FAKE_HIT_DAMAGE_MAX);
    shift.applyDamage(lost);
    if (fakeHit) {
      crashLineCooldown = CRASH_LINE_COOLDOWN;
      fakeHitFx();
      clipUi.offer();
    }
    else if (lost > 0 && shift.state.phase === 'driving') {
      hud.hit(lost);
      if (crashLineCooldown <= 0) {
        crashLineCooldown = CRASH_LINE_COOLDOWN;
        const c = crashLine();
        voice.say(c.id, { ttl: CRASH_LINE_TTL, params: c.params, ctx: { ride: false, traffic: cityEvents.some((e) => e.type === 'trafficHit') } });
      }
    }
  } else {
    damage.update(dt, 0, shift.state.health);
  }
  for (const e of cityEvents) {
    drift.onCityEvent(e);
    if (e.type === 'pedHit') shift.penalty('pedestrian'); // shift ignores it outside 'driving'
    if (e.type === 'nearMiss' && e.target === 'car') shift.nearMiss();
    if (e.type === 'convoy' && phase === 'driving') voice.say('convoy_near', { ttl: CONVOY_LINE_TTL });
  }
  for (const e of drift.update(dt, sample, shift.state)) {
    driftMeter.event(e);
    if (e.type === 'driftBank') shift.addDrift(e.total, e.chain, e.near);
  }
  passengers.update(dt, sample, shift.state);
  doorFigure.update(dt, sample);
  for (const fx of pkgFx.update(dt, sample, shift.state)) hud.event(fx);
  for (const fx of mechanic.update(dt, sample, shift.state)) hud.event(fx);
  const stop = game.garageStop.update(dt, sample, shift.state);
  for (const fx of stop.fx) hud.event(fx);
  if (stop.open) {
    shift.setPaused(true);
    const { order, second } = shift.state;
    game.garage.open(stop.open, { onRoad: true, orders: [order, second].flatMap((o) => (o ? [o.offer.item] : [])), onClose: () => shift.setPaused(false) });
  }
  look.update(dt);
  load.update(dt, impact, heavyAboard(shift.state)?.load);
  shift.update(dt, sample);
  for (const e of shift.drain()) {
    hud.event(e);
    drift.onShiftEvent(e);
    passengers.onShiftEvent(e);
    for (const fx of pkgFx.onShiftEvent(e, shift.state)) hud.event(fx);
    switch (e.type) {
      case 'money':
        if (e.reason === 'nearMiss') driftMeter.paid(e.amount);
        break;
      case 'target':
        nav.setTarget(e.place, e.kind, e.ride);
        markers.set(e.place, e.kind);
        if (e.kind === 'dropoff' && e.place) lastDropoff = e.place;
        break;
      case 'cutscene':
        cutscene.play(e.req, (skipped) => shift.cutsceneDone(e.req, skipped));
        break;
      case 'door':
        if (!cutscene.active()) doorFigure.show(e.moment, lastDropoff, sample);
        break;
      case 'upset':
        nav.upset();
        break;
      case 'doorClear':
        doorFigure.hide();
        break;
      case 'navScript':
        nav.setScript(e.script);
        break;
      case 'mods':
        nav.setModifiers(e.mods);
        voice.setModifiers(e.mods);
        syncDensity();
        break;
      case 'placeCar':
        placeCar(e.spawn.x, e.spawn.z, e.spawn.heading);
        if (shift.state.phase === 'finale') settleCar();
        damage.reset();
        load.setLoad(null);
        drift.reset();
        passengers.reset();
        break;
      case 'resumed':
        nav.load(e.her);
        break;
      case 'respawn':
        resetToRoad();
        city.reset(car.model.group.position.x, car.model.group.position.z); // clear the wreck's neighbours
        damageGrace = CONTINUE_GRACE;
        accumulator = 0;
        break;
      case 'pickedUp': {
        const offer = shift.state.order?.offer;
        load.setLoad(heavyAboard(shift.state) ? 'heavy' : null);
        // The waving curb figure hides on boarding (passengers.ts); the seated one takes over.
        if (offer?.package === 'passenger') {
          const id = offer.item.passenger;
          setPassengerSeated(car.model, id ? PASSENGERS[id].color : SEAT_DEFAULT_COLOR);
        }
        break;
      }
      case 'riderOut': // their scene shows them on the pavement
        setPassengerSeated(car.model, null);
        break;
      case 'load': {
        const soul = shift.state.order?.load?.soul;
        if (soul && e.beat.lost > 0) juice.loadLost(soul, e.beat.power);
        break;
      }
      case 'delivered':
        load.setLoad(heavyAboard(shift.state) ? 'heavy' : null);
        setPassengerSeated(car.model, null);
        if (e.result.late) juice.failed();
        else juice.delivered(e.result.stars);
        nav.orderResult(e.result.late ? 'late' : 'onTime');
        break;
      case 'cancelled':
        load.setLoad(heavyAboard(shift.state) ? 'heavy' : null);
        setPassengerSeated(car.model, null);
        juice.failed();
        nav.orderResult('cancelled');
        break;
      case 'shiftEnd':
        nav.endShift(e.reason);
        break;
      case 'layout':
        // Traffic and pedestrians only pick up the new fake roads on a reset; the car is about to be put at the spawn.
        level.traps?.reroll(e.seed, e.opening);
        nav.setSeed(e.daily ? e.seed : null);
        crashCamera.clear();
        city.reset(graph!.spawn.x, graph!.spawn.z, graph!.spawn.heading);
        break;
      case 'phase':
        onPhase(e.phase);
        syncDensity();
        break;
    }
  }
  smallTalk.update(dt, shift.state, { nav: nav.view(), speed: sample.speed, loud: impact > 0 || npcVoice.isBusy(), hush: passengers.view()?.asleep ?? false });
  voice.update(dt);
  // Held = a cutscene owns the voice: no pedestrian or driver lines over its beats. They don't wait for YOLDAŞ.
  npcVoice.update(dt, city.drainBarks(), sample.x, sample.z, sample.heading, voice.held());
  setSceneDuck(cutscene.active());
  markers.update(dt, cutscene.active());
  const after = shift.state.phase;
  if (CLOCK_PHASES.includes(after)) {
    clockLit = true;
    lighting.setTimeOfDay(hourAt(shift.state.hours, shift.state.clock01));
  }
  hud.update({ nav: nav.view(), subtitle: voice.current(), shift: shift.state, speedKmh: car.stats.speed * 3.6 });
  driftMeter.update(drift.view(), after);
  passengerCard.update(passengers.view(), after);
  mechPrompt.update(mechanic.view(), after);
  screens.render(shift.state);
}

// Every program compiled and every buffer and texture on the GPU before the first frame: a first use mid-drive cost
// 10-250 ms. All of it in small steps with a breather in between (boot.ts), or a phone's main thread stands still for
// seconds: programs per object for both light setups (lit and unlit, see lighting.ts), in parallel where the browser
// can; then the textures; then tiny frames with a few objects at a time, everything shown and unculled; and one real
// frame per setup for what those skip (post, the shadow pass's own programs).
const WARMUP_STUCK = 20; // s without a step; a stuck compile must not keep the game from starting
const WARM_BATCH = 6; // objects per tiny frame
type Compiled = { isReady(): boolean; getUniforms(): unknown }; // three's WebGLProgram; its types lack isReady
async function warmUpShaders() {
  // After a timeout the unfinished work keeps running in the background; every step checks this first, so a late
  // tail can't touch the lights, the render target or visibility once the game owns them.
  let cancelled = false;
  let watch = 0;
  const saved: [THREE.Object3D, boolean, boolean, number][] = [];
  // Scene programs are built for the target the scene is really drawn to: post's float target (no tone mapping, linear
  // output), or the canvas itself (QUALITY.direct). In the same format: Metal makes a pipeline per format and sample
  // count, here those without MSAA (for when adaptive quality drops it), the real frame at the end those with it.
  let target: THREE.WebGLRenderTarget | null = null;
  if (!QUALITY.direct) {
    const { format, internalFormat } = post.composer.inputBuffer.texture;
    target = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, format: format as THREE.PixelFormat, internalFormat });
  }
  const drawn: THREE.Object3D[] = [];
  const HIDDEN = 0; // layer mask: unlike visible, it leaves the children alone
  let step = 0;
  let idle = 0; // ticks, not clock time: a slow phone's main thread may be busy for long
  const progress = (of: number) => {
    idle = 0;
    bootProgress(0.75 + 0.2 * Math.min(++step / of, 1));
  };
  const work = async () => {
    // What still joins the scene when it arrives (skyline, pedestrians, then their simit carts).
    await lateArrivals(LATE_MS);
    trackPedMeshes();
    await lateArrivals(LATE_MS);
    // The first heavy package would otherwise compile its flat-shaded material during the opening shot.
    if (game && !game.load.preview.parent) scene.add(game.load.preview);
    // See agentMesh's batchedDepth: the city's batched casters share it too (alpha-tested ones get their own anyway).
    scene.traverse((o) => {
      const b = o as THREE.BatchedMesh;
      const m = b.material as THREE.MeshStandardMaterial;
      if (b.isBatchedMesh && b.castShadow && !b.customDepthMaterial && !(m.alphaTest > 0 && (m.map || m.alphaMap)) && !m.displacementMap) b.customDepthMaterial = batchedDepth;
    });
    const textures = new Set<THREE.Texture>();
    scene.traverse((o) => {
      if ((o as THREE.Light).isLight) return; // showing a hidden light would build every program for one light too many
      saved.push([o, o.visible, o.frustumCulled, o.layers.mask]);
      o.visible = true;
      o.frustumCulled = false;
      const mat = (o as THREE.Mesh).material;
      if (!mat) return;
      drawn.push(o);
      for (const m of Array.isArray(mat) ? mat : [mat])
        for (const v of Object.values(m)) if (v instanceof THREE.Texture && v.image) textures.add(v);
    });
    const steps = lighting.setups.length * (drawn.length + drawn.length / WARM_BATCH) + textures.size;
    const programs = () => renderer.info.programs as unknown as Compiled[];
    for (const lit of lighting.setups) {
      lighting.warmLights(lit);
      for (const o of drawn) {
        renderer.setRenderTarget(target);
        renderer.compile(o, camera, scene);
        renderer.setRenderTarget(null);
        progress(steps);
        await breathe();
        if (cancelled) return;
      }
    }
    for (const t of textures) {
      renderer.initTexture(t);
      progress(steps);
      await breathe();
      if (cancelled) return;
    }
    for (const p of [...programs()]) {
      while (!p.isReady() && !cancelled) await new Promise((r) => setTimeout(r, 10));
      idle = 0;
      p.getUniforms(); // three's first-use work (link check, uniform and attribute lists), one program at a time
      await breathe();
      if (cancelled) return;
    }
    renderer.setScissor(0, 0, 1, 1);
    for (const lit of lighting.setups) {
      lighting.warmLights(lit);
      for (const o of drawn) o.layers.mask = HIDDEN;
      for (let i = 0; i < drawn.length; i += WARM_BATCH) {
        const batch = drawn.slice(i, i + WARM_BATCH);
        for (const o of batch) o.layers.mask = 1;
        renderer.setRenderTarget(target);
        renderer.setScissorTest(true);
        renderer.render(scene, camera);
        renderer.setScissorTest(false);
        renderer.setRenderTarget(null);
        for (const o of batch) o.layers.mask = HIDDEN;
        progress(steps);
        await breathe();
        if (cancelled) return;
      }
      for (const o of drawn) o.layers.mask = 1;
      lighting.follow(car.model.group.position, camera); // or the shadow pass is skipped as already drawn, with its programs
      post.render(0);
      await breathe();
      if (cancelled) return;
    }
  };
  try {
    const stuck = new Promise<void>((r) => (watch = window.setInterval(() => ++idle > WARMUP_STUCK && r(), 1000)));
    await Promise.race([work(), stuck]);
  } catch (err) {
    console.warn('shader warm-up failed; programs will compile on first sight', err);
  } finally {
    clearInterval(watch);
    cancelled = true;
    for (const [o, visible, culled, layers] of saved) {
      o.visible = visible;
      o.frustumCulled = culled;
      o.layers.mask = layers;
    }
    target?.dispose();
    if (game) scene.remove(game.load.preview);
    lighting.apply();
    renderer.setRenderTarget(null);
    renderer.setScissorTest(false);
    renderer.clear(); // the warm-up frame showed everything at once
  }
}
const warmStart = performance.now();
if (mapData) cityStream.ahead(firstSpot(mapData).x, firstSpot(mapData).z);
await warmUpShaders();
fitCanvas();
skipEmptyDraws(renderer);
bootProgress(0.95);
if (PERF) Object.assign(window, { __quality: { quality, ladder, tier: QUALITY, warmMs: Math.round(performance.now() - warmStart), progsAfterWarm: renderer.info.programs?.length, readyAt: Math.round(performance.now()) } });
if (PERF) console.log(`[perf] warmUpShaders ${Math.round(performance.now() - warmStart)} ms, programs ${renderer.info.programs?.length}, quality level ${quality.level}/${ladder.length - 1}`);

// What arrives from now on needs the current light, and a frame to be seen.
onArrival(() => {
  lighting.apply();
  redraw();
});

renderer.setAnimationLoop((time) => {
  if (graphicsLost()) return;
  if (booted) {
    const phase = game?.shift.state.phase ?? 'drive';
    const upright = touchUi.isPortrait() && (!!intro || phase === 'paused' || DRIVE_PHASES.includes(phase as GamePhase)); // the rotate card is up
    atStage(upright ? 'rotate' : intro ? `intro ${intro.sceneId()}` : covered ? 'loading' : game?.garage.isOpen() ? 'garage' : phase);
  }
  // A phone held upright can't be driven; setPaused is a no-op outside the drive phases.
  if (game && touchUi.isPortrait()) {
    // A drive starting upright (board pick, free drive, continue) keeps the rotate card over the pause screen.
    if (DRIVE_PHASES.includes(game.shift.state.phase)) holdForRotate();
    game.shift.setPaused(true);
  }
  if (intro && !document.hidden) {
    const upright = touchUi.isPortrait();
    if (upright) holdForRotate();
    intro.setPaused(preparingIntro || upright);
  }
  // The first-time guide holds the drive while it points at the HUD.
  // Before the first delivery the title is only the backdrop the intro and the tutorial start from.
  const guided = !!game && guide!.update(game.shift.state, booted && !intro && !covered && !building && !game.cutscene.active() &&
    !game.garage.isOpen() && !buildSceneOpen() && !startScreenOpen() && !(game.shift.state.phase === 'title' && needsFtue()), roadNow);
  // Menus and pause freeze the car: no physics steps, no reset.
  const simulate = !guided && (!game || (intro ? intro.driving() : DRIVE_PHASES.includes(game.shift.state.phase)));
  // Skipped frames keep lastTime, so the next frame's dt spans them. On the FPS grid (as in clip.ts) so a 165 Hz
  // display still lands on ~30 (or ~60) fps, not every 6th frame. The 1 ms slack keeps a 60 Hz display at 60.
  const frameMs = !booted ? 0 : !simulate && !game?.cutscene.active() ? MENU_FRAME_MS : settings.fpsCap ? 1000 / settings.fpsCap : 0;
  if (frameMs) {
    if (time - lastPacedFrame < frameMs - 1) return;
    lastPacedFrame = Math.max(lastPacedFrame + frameMs, time - frameMs);
  } else lastPacedFrame = time;
  // The first frames after a menu (or the boot) carry its hitches.
  if (simulate && !wasSimulating) {
    quality.hold(QUALITY_HOLD);
    fitCanvas();
  }
  wasSimulating = simulate;
  const dt = lastTime === null ? 0 : (time - lastTime) / 1000;
  lastTime = time;
  const measuring = frameMeter && booted && simulate && !covered && !building && !game?.garage.isOpen() && !document.hidden;
  frameMeter?.tick(time, !!measuring);
  const details = measuring ? frameMeter.details : null;
  details?.begin();
  if (covered && booted) { // the city waits for the boot's first frame (`titled`)
    if (covered === 'draw' && time - coverDrawn > COVER_FRAME_MS) {
      covered = 'drawn';
      coverDrawn = time;
      post.render(0);
    }
    return;
  }

  const cutscene = game?.cutscene;
  const input = readInput(dt);
  // A cutscene holds the wheel: pedals off, brakes until the car stands, the handbrake so it does not roll down a hill.
  if (cutscene?.active()) Object.assign(input, { steer: 0, throttle: 0, brake: car.stats.vLong > 1 ? 1 : 0, handbrake: car.stats.vLong <= 1 });
  if (intro) Object.assign(input, intro.input());
  touchUi.setVisible((simulate || guided) && !intro);
  // R, or the car is beached on its body with the wheels in the air and the pedal down (car.ts needsReset).
  if (simulate && !intro && (input.reset || car.needsReset())) resetToRoad();
  const flipped = simulate && !intro && car.isFlipped();
  flipPrompt(flipped);
  touchUi.setResetHint(flipped);
  // Safety net: fell through a gap in the city mesh (quay edges, slopes) — back onto the nearest road.
  const carAt = car.body.translation();
  if (simulate && carAt.y < FALL_RESPAWN_Y) resetToRoad();
  discoveryClock += dt;
  if (simulate && !intro && discoveryClock >= DISCOVERY_EVERY) {
    discoveryClock = 0;
    const st = game?.shift.state;
    game?.discovery.update(carAt.x, carAt.z, st?.phase === 'driving' && st.week !== null);
  }
  // A NaN body (a physics blow-up) would freeze the chase camera on its last pose for good: back to the nearest
  // road from the last finite spot.
  if (!Number.isFinite(carAt.x + carAt.y + carAt.z)) {
    const s = level.nearest(lastSafe.x, lastSafe.z);
    car.place(s.x, s.z, s.heading);
    car.syncVisual(1);
    accumulator = 0;
  } else lastSafe.set(carAt.x, carAt.y, carAt.z);

  let impact = 0; // strongest hit across this frame's physics steps
  // Hit-stop holds the physics (and the effects) for a beat; the rest of the frame runs as usual.
  const frozen = hitStop > 0;
  hitStop = Math.max(hitStop - dt, 0);
  if (simulate && !frozen) {
    // Rebuilt from the base every frame (not scaled in place), so it never compounds and survives any applyParams.
    if (game) {
      const { spec } = activeVehicle();
      const m = game.shift.state.mods;
      car.params.boostDuration = carParams.boostDuration * (spec.tune.boostDuration ?? 1) * m.boostTimeMul;
    }
    accumulator = Math.min(accumulator + dt, PHYSICS_DT * MAX_STEPS_PER_FRAME);
    details?.physicsStart();
    let steps = 0;
    while (accumulator >= PHYSICS_DT) {
      car.step(input, PHYSICS_DT);
      game?.load.step(car.body, car.stats, input, PHYSICS_DT);
      impact = Math.max(impact, car.stats.impact);
      world.step();
      steps++;
      accumulator -= PHYSICS_DT;
    }
    details?.physicsEnd(steps);
    car.syncVisual(accumulator / PHYSICS_DT);
    const cp = car.body.translation(), cv = car.body.linvel();
    cityStream.focus(cp.x, cp.z, cv.x, cv.z);
    level.syncProps();
  }
  crunchCooldown -= dt;
  if (simulate && impact >= CRUNCH_LIGHT && crunchCooldown <= 0) {
    crunchCooldown = CRUNCH_GAP;
    playSfx(impact >= CRUNCH_HEAVY ? 'crunch_heavy' : 'crunch_light', Math.min(1, impact / 20));
  }
  if (simulate && impact >= SPARK_IMPACT) {
    juice.impact(impact);
    if (impact >= HARD_HIT) hitStop = Math.max(hitStop, HARD_HIT_STOP);
  }
  if (car.stats.boosting && !wasBoosting) {
    chase.kick(BOOST_KICK);
  }
  wasBoosting = car.stats.boosting;
  updateAudio(dt, car.stats, simulate ? input.throttle : 0, car.params.maxSpeed, impact);
  if (ambience) {
    const p = car.body.translation();
    ambience.update(dt, p.x, p.z, car.stats.speed, simulate);
  }
  if (intro) intro.update(dt, impact);
  else if (!guided) updateGame(dt, impact);

  // The rank pages have a fixed backdrop. Keep the voice, captions, skip input and resize handling live.
  if (intro?.still() && !freeCam && !devVisible && performance.now() > redrawUntil) return;

  lighting.setBraking(simulate && input.brake > 0 && car.stats.vLong > 1);
  juice.update(frozen ? 0 : dt, game?.drift.view().chain ?? 1, input.handbrake, simulate);
  if (freeCam) controls.update();
  else if (!intro?.camera(dt) && !cutscene?.ownsCamera()) chase.update(dt, car.model.group, car.stats, impact, car.body.linvel());
  if (!freeCam) cutscene?.update(dt, car.model.group);

  lighting.follow(car.model.group.position, camera);
  speechBubbles?.update(dt, simulate && !intro && !cutscene?.active());
  // Nothing to see while hidden or collapsed to 0×0, and zero-size targets only produce GL errors.
  if (document.hidden || window.innerWidth === 0 || window.innerHeight === 0) return;
  if (simulate && !intro && car.stats.speed > 1) droveFrame(dt, usingPad() ? 'pad' : isTouch() ? 'touch' : 'keys');
  // The garage is an opaque full-screen 3D stage with its own renderer, the cutscenes of the car from the scrapyard are
  // another, and the start screen covers everything too: the world behind them needn't draw.
  if (game?.garage.isOpen() || buildSceneOpen() || (booted && startScreenOpen())) {
    redraw(); // for the moment it closes
    return;
  }
  const phase = game?.shift.state.phase;
  if (booted && !simulate && !intro && !freeCam && !devVisible && !cutscene?.active() && !menuNeedsDraw(phase)) return;
  if (undrawn) {
    undrawn = false;
    return;
  }
  // Right before the draw: a step leaves the canvas blank until then. Only driving frames count: menus are where startup
  // shader compiles land. The intro and the cutscenes move the camera while the car stands, so they are no rest.
  if (ADAPTIVE) {
    if (simulate) quality.sample(dt, !intro && !cutscene?.active() && car.stats.speed < STANDING);
    else if (!intro) quality.rest();
  }
  renderer.info.reset();
  details?.drawStart();
  post.render(dt);
  details?.drawEnd(intro?.sceneId() ?? phase ?? 'drive');
  if (!booted) {
    booted = true;
    bootDone();
    startLater();
    // Every tile is drawn once as it comes in, so the uploads don't all fall on the first frame of the drive.
    if (mapData && cityStream.stats()) {
      filling = true;
      void cityStream.fill(firstSpot(mapData).x, firstSpot(mapData).z, () => redraw(MENU_FRAME_MS)).finally(() => (filling = false));
    }
    sessionStarted(performance.now(), careerShifts());
    startScreen?.ready();
    // ?dev&scene=<1..7>: that day's cutscene over the title.
    const day = DEV ? Number(params.get('scene')) : 0;
    const [build] = BUILDS;
    const playDay = () => {
      if (startScreenOpen()) return void setTimeout(playDay, 200); // a phone taps that away first
      playBuildScene(document.getElementById('ui')!, { vehicle: build.vehicle, step: BUILD_STEPS[day - 1], day, car: { vehicle: build.vehicle, done: day, color: build.colors[0].color }, onColor: () => {} }, () => {});
    };
    if (BUILD_STEPS[day - 1]) playDay();
  }
  clip.setEnabled(clipWanted && !intro && (simulate || guided || phase === 'paused'));
  const sub = game?.voice.current() ?? null;
  if (sub !== clipSubFor) {
    clipSubFor = sub;
    clipSub = sub ? { who: sub.speaker?.label ?? 'YOLDAŞ', text: sub.text.replace(/\*/g, '') } : null;
  }
  clip.frame(time, clipSub, guided || phase === 'paused');
  crashCamera.frame();

  if (!devVisible) return;
  const s = car.stats;
  const st = game?.shift.state;
  const dv = game?.drift.view();
  debug.update(
    dt,
    (st ? `\nphase ${st.phase}  ${st.clockText}  tip ${st.order?.tip ?? '-'}  safe ${st.safe}  hp ${Math.round(st.health)}` : '') +
      (dv ? `\ndrift x${dv.chain} ${Math.round(dv.points)}  total ${dv.shiftTotal}` : '') +
      `\nspeed ${Math.round(s.speed * 3.6)} km/h  gear ${s.gear}\n` +
      `angle ${Math.round(s.beta * RAD_TO_DEG)}°\n` +
      `slip  F ${Math.round(s.frontSlip * RAD_TO_DEG)}° R ${Math.round(s.rearSlip * RAD_TO_DEG)}°\n` +
      `drift ${s.drifting ? s.driftTime.toFixed(1) + 's' : '-'}${s.boosting ? '  BOOST' : ''}`,
  );
});
