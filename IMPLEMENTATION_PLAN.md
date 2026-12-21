# Implementation Plan (from Dec 11 2026)

Source of truth for design: `GAME_DESIGN.md` (D22–D36). This file tracks how the build is run.

## Process

- An orchestrator session splits the work into sub-sessions, one per big job. Each sub-session runs its own subagents with `/multi-agent`.
- Each sub-session first presents its end-to-end plan **plus every list that affects the game** (lines, cards, vehicles, orders, numbers, names) in one go. The owner reviews once, then the sub-session runs with `/multi-agent --go` and does not ask again.
- Every finished step is one commit, and its message says what changed, why, and how it was verified.
- When a sub-session finishes, the orchestrator checks the diff and the verification proof, then merges into `main` (no push).
- **Waves are gated.** A wave starts only after the previous wave is finished, verified, merged and reported to the owner, and the owner gives the go. Nothing in wave 2 or 3 starts automatically.

## Wave 1 (parallel, one worktree each)

| # | Session | Does | Done when | Owns |
|---|---|---|---|---|
| S1 | Shift & economy core | Storage module, economy harshness fix, 12–15 min / 5–6 delivery shift, stars → rank (D32), collections skeleton, vehicle → rank unlock table | A new player earns money in the first 3 shifts, rank screen works, verified by driving a real shift | `shift`, `economy`, `storage` (new), `progression` (new), end screen |
| S2 | YOLDAŞ v2 & navigation | Mood, 4 lie types, trust, tells, fake-street blocker rework, memory, voice director (approved Dec 3), destination pointer + pause city map (D28); voices its approved lines | 4 lie types and mood shifts seen and heard in one shift | `navigator`, `traps`, `blockers`, `voice`, `lines`, `ui/destPointer` (new), `ui/pauseMap` (new) |
| S3 | Beşiktaş pilot & scalable routing | Hand-placed Blender layout, tiles, on-demand routing in `roadGraph` (same API), far-layer culling, anchor schema (shop, door, balcony, crowd zone, cutscene spot, fake-street candidate) | Beşiktaş drivable, perf tiers hold; anchor schema committed early and separately | `world/cityMap`, `roadGraph`, `tiles/*`, `tools/map`, `assets/raw/map`, `public/map` |

**Map look checkpoint (S3):** screenshots go to the owner, who reviews when back; the orchestrator also reviews them. The session keeps working on routing and anchors meanwhile.

## Wave 2 (after wave 1 is merged and the owner says go)

| # | Session | Needs | Does |
|---|---|---|---|
| S4 | Vehicles (8) | S1 | Final list (name, character, handling, sound, price), check Tripo's current features, Blender finishing (wheels, paint, sockets, LOD, collider), handling tuning, garage hookup |
| S5 | Cards & builds | S1, S2 | Card list (updates + perks), tags/synergies, rank-unlocked pool, build guide menu, drift tie-in (D34), minimap perk |
| S6 | Missions | S1, S3 anchors | Procedural order generator, twists, voiced door micro-moments, regular and special mission frameworks, cutscene templates (~5), 2–3 regulars + 3–4 specials for Beşiktaş |
| S7 | NPCs | S3 anchors | Crowd zones, behaviours, archetypes, voiced barks, Tripo bases + animation |

S5 and S6 share `shift.ts`: only small hooks there; one merges first, the other rebases.

## Wave 3 (after wave 2 is merged and the owner says go)

- S8 FTUE: intro cinematic + learn-by-doing first shift (needs S1, S2, S6 cutscene templates).
- S9 → S10 → S11: rest of İstanbul → İzmir → Ankara, each with its city content (regulars, specials, city NPCs). Sequential (shared map files).
- S12: highways, intercity orders, highway traffic.
- Audio & ambience: radio songs (the owner connects a music CLI when it is time) and city ambience.

## Shared rules for every sub-session brief

- Design source: `GAME_DESIGN.md` D22–D36 and the related sections. Decisions are direction, not hard rules.
- The single plan approval replaces the global "approve every change" rule. Stop only when: the approved approach fails (report to the orchestrator; it escalates to the owner if the game is affected), spending beyond the approved budget is needed, or an action is destructive or irreversible.
- Own worktree and branch, one commit per finished step with a descriptive message, never add unrelated files (e.g. the untracked `assets/raw` pile), no push.
- Shared files (`main.ts`, `types.ts`, `hud.ts`, `screens.ts`, `shift.ts`) get small additive hooks only; new features go into new files.
- Portable architecture rules in `CLAUDE.md`. Use the storage module once S1 is merged.
- Verify on the session's own dev-server port by driving a real shift, no console errors; tsc alone is not proof. Check perf on the Mobile tier too.
- All texts in natural spoken street Turkish, no AI clichés. Approved lines are voiced with ElevenLabs, as natural as today's YOLDAŞ voice; report when credits run out.
- Tripo: check its current features, never assume from memory. The credit budget is fixed in the plan approval; after that, no per-generation asks.
- Plans, approval requests and reports to the owner are written in Turkish (code, comments and commits stay English).
- Final report: commit list, screenshots, what is left open.

## Status

- Dec 11 2026: plan approved in outline; S4 moved to wave 2; wave 1 not started yet.
- Dec 11 2026: **wave 1 merged into main** (S1 ad9a697, S2 b95c3ec, S3 935549c; not pushed). Beşiktaş loads with `?map=besiktas`; DEFAULT_MAP is still the old map. Wave 2 waits for the owner's go, to be started from a fresh orchestrator session.
- Open after wave 1 (owner plays first, then decides): economy too generous (~₺824 first shift, `MULT_STEP`), S1 time slack and S2 lie slack overlap, Beşiktaş single-leg distance ~336 m vs GDD 0.8–1.2 km, order/mission list to be redone. Map polish: Akaretler stepped roofs, bare side walls on the shore corner, wide Barbaros plaza, plain stadium up close. UI: mobile order board subtitle hides fare row, emoji-only arrow subtitles, HUD fade near arrival unverified. Beşiktaş crest trademark check before release. Tripo: 600/650 credits used.
- Dec 11 2026 (owner playtest): **Beşiktaş pilot is NOT accepted; wave 2 is blocked until a second map pass.** The owner's findings: the kartal looks hollow/see-through; some streets are too narrow; it does not read as Beşiktaş at all (feels like the old map re-skinned); the owner never ran into the stadium area; street signs are missing (real Beşiktaş avenues have signs). The visual language itself is good. Next step: the owner replays, then one more map pass together; the pilot sets the method for every later district, so time spent here is worth it.
- Dec 15 2026: **S3b (Beşiktaş second pass) merged and accepted by the owner as good enough to move on** ("don't overdo it, I want to finish the game"). Beşiktaş is now the default map (`?map=old` loads the original city). S3b delivered: OSM-traced layout (124 streets, 120 named), a map-wide street sign system (`src/world/streetSigns.ts`, reusable for later districts), a min-width rule enforced in the export, landmarks at their real spots, a solid kartal, and the stadium and mosque from Tripo with real photos (120 credits). Known rough spots, left open on purpose: the stadium looks grey and lumpy from the road (photos show a white membrane roof), a large empty plaza around the stadium and clock tower, the YOLDAŞ arrow box was blank in one screenshot, bare shore-corner walls, flat Akaretler roofs. **Wave 2 is next, but only on the owner's go, from a fresh orchestrator session, split into sub-sessions the same way.** The order and mission list gets redone in S6 on top of the Beşiktaş anchors.
- Dec 15–16 2026: **Wave 2 merged** (S5 cards 6c92026, S4 vehicles 89ac340, S6 missions 84479f1, S7 NPCs 8e322a8). Wave 2.5 fixes merged: NPCs never dart into the road and crowds are halved (d294b97), ESP holds the road (eb7a930), S7 barks and S5 lines voiced on the new ElevenLabs account (9c9a003). Vehicles were redone twice: the scripted v2 (b2d827b) was rejected, and **v3** (6551b38) rebuilt all eight from Flow multiview concept sheets plus Tripo H3.5 HD with minimal Blender processing (`assets/raw/vehicles/remake/finish_min.py`). The owner is lukewarm on v3 but vehicles are **closed for the demo**. A dev vehicle viewer is at `?viewer` (d9fef85).
- Owner calls (Dec 16): **goal is ship a demo, measure, shelve if it doesn't land**; tips/economy stay generous; cosmetic flaws are dropped. Vercel deploys `main` on push (dashboard git integration). **Main is not pushed yet** (16 commits ahead as of 6551b38).
- **Demo blockers before push (8):**
  1. The sea-edge railings have no collision.
  2. The slope in front of the stadium is hollow.
  3. YOLDAŞ keeps talking through cutscenes and reads stale nav lines afterwards.
  4. The exhaust pop shoves the car forward.
  5. The chase camera pulls too far back at speed.
  6. The EV engine sound shifts gears.
  7. NPC barks are too quiet.
  8. **Mobile is unplayable (friend's report on a phone, Dec 15):** the game fills only half the screen, and in fullscreen the image breaks. This is likely canvas resize/DPR on fullscreen or orientation change. It was reported after the last push, so it is still live. Check on a real phone or with mobile emulation (resize + fullscreen + rotate).

  Also pending: the owner revises some YOLDAŞ lines in `assets/raw/voice/revision/yoldas_lines.md`, then only the changed lines are voiced. ~10 `{param}` lines still fall back to browser TTS.
- Later (after the demo): smarter YOLDAŞ nav lines (merge close turns), a Forza-style free-look camera, a final UI pass (3D garage, live cosmetic preview), and v3 vehicle known flaws (wheel radius 2–5 cm larger, van taller than its physics box, headlights not self-lit). Wave 3 (S8 FTUE onward) is decided after the demo metrics.
- Dec 16 2026: **all 8 demo blockers fixed and `main` pushed** (15fd6b6..588a01a, Vercel deploys). Extras in the same run: free-look camera (mouse drag / right stick), EV launch surge and soft whine, the drift boost has no force any more (flames and exhaust pops only; drift cards rebalanced, Egzoz Patlatma stretches the drift-chain window), a "press R" flip prompt instead of an auto reset, YOLDAŞ drops "düz git" filler and rate-limits nav lines, a cutscene polish pass (dev helper `__cs.list()` / `__cs.play(id)`), 20 voiced traffic-driver barks, louder pedestrian barks, iOS canvas sizing / context-loss / notch fixes. Leftovers: a real-iPhone test (owner), the fishing pier deck has no side railings, the stadium overhang fix is a patch on tile -3_0 (`tools/map/patch_besiktas_gore.py`; a blend re-export drops it), the YOLDAŞ line revision and the ~10 `{param}` TTS lines (owner).
- **Next (owner's pre-demo scope, Dec 16; overrides "wave 3 after metrics" for these):** one session each, parallel where files allow, no mid-run questions once the owner says go.
  1. **Voiced intro cinematic** (part of S8): welcome, who YOLDAŞ is, what the goal is; enough for a new player to get the game, not every detail.
  2. **Final UI pass + NFS-style live 3D garage**, done once: cosmetics and accessories previewed on the car before buying. Build on the `?viewer` code. Includes phone responsiveness: HUD chips, texts and panels are too big on an iPhone in landscape (owner's screenshots Dec 17), and a wide black strip sits on the notch side in the browser (`html` background is `#000`; the page is likely kept out of the safe area there, and the HUD also adds `--safe-l` on top). First check on the device what `env(safe-area-inset-*)`, `innerWidth` and the canvas rect report (a tiny `?safe` debug readout), in Safari and in home-screen mode, then fix: at minimum a background that blends with the game instead of black.
  3. **One more İstanbul district** next to Beşiktaş (only one for the demo).
  4. **Analytics** before the demo goes out.
  5. After these: an intro/devlog video ("we're building a game set in İstanbul") for the new social account; the trailer comes last, once the build is frozen. Then the demo release and measuring.
  Vehicles stay closed for the demo; after it, redo the processing of the raw Tripo HD models (they were crisp, our processing melted the detail).
- **Dec 17 2026, pre-demo wave (owner's 1-minute playtest + full review of the open list).** Garage and the new district both ship before the demo; the cinematic comes after them, still before the demo. Wave 1 runs in parallel, one worktree session each (dev ports 5174–5179):
  - **A. NPCs and voiced reactions:** no free jaywalking (zebra crossings only), no crowds on roads, no jump/dodge animations, fewer but better NPCs; a reworked bark system that is reliably heard (near passes, no cut-offs, no overlaps, no late or missing clips); every hit traffic car speaks from a pool. New lines only after the owner revises them; a slot for the owner's "kadın sürücü" clip.
  - **B. Karaköy–Galata:** the district, a Galata Tower modelled in Blender from reference photos (not Tripo), a Kabataş–Dolmabahçe link (or a simpler one), a drivable Galata Bridge, the green protrusion fix in Beşiktaş; then district missions (orders across both districts, district regulars/specials, a few cinematic missions). Keep the stadium overhang patch alive.
  - **C. UI/UX and garage:** a responsive pass on every screen (PC, Android, iOS with special care) with no per-frame cost, mobile controls redesigned, an NFS-style 3D garage with live accessory preview, an interactive pause map (zoom/pan, landmarks, street names).
  - **D. YOLDAŞ nav and delivery markers:** merge close turns into one line; smaller, subtler markers that don't give away near-delivery lies. The owner's big line rewrite comes at the very end.
  - **E. Radio and city ambience:** 3–5 radio songs and per-district ambience with ElevenLabs.
  - **F. Analytics:** PostHog (EU), every useful metric; the owner opens the account and gives the project key.
  - **Dec 17 result:** A, C, D, E merged into `main` (d00074e, 0c820de, 6229ef0, 08de2f5; not pushed; voice `manifest.json` conflicts resolved by a union of both manifests, `audio.ts` ducks ambience under NPC lines too). B (11 commits) merged too (f04165d, manifest union again); the owner now drives everything together and reports findings for a fix session. First finding from B's screenshots: on the Galata Bridge the sea shows between the walkway and the railing, so the railing seems to float on the water (bridge deck/sidewalk edge does not reach the railing). F has an approved plan (cookieless) and waits for the owner's PostHog key. Untested by anyone: real phones, the `?safe` notch readout, radio/ambience by ear, the kadın sürücü clip (owner supplies `public/audio/sfx/kadin_surucu.mp3`). E made 9 instrumental tracks; the 3 lyric songs in its plan were not made.
  - **Housekeeping (Dec 17):** GDD D44–D50 and as-built notes (§2.8, §5.0, §5.4, §12) record this wave. B's untracked assets (Galata Tower `.blend`, Karaköy refs/OSM, the re-exported `besiktas*.blend` and `skyline_besiktas.blend`) were copied into the main checkout; the older blends are kept as `*_preB.blend`. The October `HANDOFF-*.md` files were deleted. `assets/raw` (2.3 GB) is mostly untracked and has no backup.
  - **Later wave (not started now):** intro cinematic; release prep (mobile perf pass, OG card, feedback channel, crest check, bundle size, final name); YOLDAŞ line rewrite and voicing; the owner's full test; push; devlog video; trailer. **After the demo:** absurd random events, traffic jams, fast travel, story, vehicle reprocessing. **Dropped:** fishing pier railings, moto courier behaviour.
- **Dec 20 2026, hosting and requests:** a play session made ~1200 requests (every YOLDAŞ and NPC clip preloaded one by one, ~135 tile JSON files, no cache headers) and Vercel Hobby was nearing its limits in testing. Pushed to `main` (c0ee420, 4264140, b62e42a, 3febd2b): voice packs built from the manifest after `vite build` (`tools/audio/pack-voice.mjs`; new clips are packed by the next build, YOLDAŞ chatter/ads and customer lines load per line), one tile JSON pack (`tools/map/pack-tiles.mjs`), cache headers (`vercel.json`, `public/_headers`). Measured: cold first load + 3 min shift 1205 → 196 requests (~61 → ~50 MB), repeat visit ~1200 → 157 (all 304). The game now also runs on Cloudflare (Workers Static Assets, `wrangler.jsonc`, Workers Builds from `main`) at the free `workers.dev` address; Vercel still deploys too. Open: the owner buys a domain and it gets attached to the Worker, then the Vercel project is shut down; bump Vite to ≥ 8.3.7 (dev-server advisory). The remaining ~50 MB is mostly kit.glb, skyline_mid and the vehicles (texture/mesh compression later).
- **Dec 20 2026, playtest wave (pushed, 854f4d2, live on Cloudflare):** economy (6442f7b: 540 s shift, easier pay, vehicle pace, rank thresholds 30/100/220/400/650, always-visible trust multiplier bar), cutscenes (75f862e: FTUE and first-day scenes, 25 street/landmark moments, 2–3 beat regulars, staging clear of geometry), lines v3 (ba15b83: YOLDAŞ 433 → ~990 texts with mood takes, bigger pedestrian/driver pools, two new driver voices, Küfür filtresi off by default, 177 bleeped copies). Overnight audit fixes: boot guard in `index.html` (reload once, then a retry button, if boot stalls after an error), tile pack checked against the manifest, cutscene resume lines no longer dropped, first-day scene not tied to order 1, stale door moments, missed rank gifts on old saves, English swears masked, traffic hidden from cutscene shots, framing against the car's rest point, FTUE welcome/lie line fixes. Open for the owner: arrival variants with package words ("Hadi ver paketi", "Müşteri…") also play at pickups and for passengers; ride orders still use package wording (pre-existing); `shift_evening` default "Puanın da" plays at any rating; some shop scenes have two speakers partly overlapping; Galata Bridge rod over a cap; settings switch below 44 px on phones (pre-existing).
- **Dec 21 2026, pace retune (D52):** shift 540 → 600 s; short cards drop off 500–950 m (was 400–800), pickups from the nearer half of the shops (was third); measured on 900 sampled offers: median route 1037 → 1254 m, mean time budget 240 → 267 s, mean pay 167 → 187 ₺. Vehicle prices +15 %. Lie chance per delivery min(0.6, 0.35 + 0.07 × deliveries) (was min(0.45, 0.25 + 0.05 ×)). Mood: heat cap per delivery 35 → 55, cooling 1/20 → 1/30 per s, on-time calm 8 → 6.
- **Next (Dec 21):** fix the parked line issues (package words at pickups/rides, `shift_evening`) and the cutscene leftovers (overlapping speakers, car hiding legs, roof box, selfie/stairs framing, bridge rod, `kadin` figure, traffic in in-car scenes). Then an **iPhone UI pass** on a real iPhone (settings switches < 44 px, uneven settings columns, general phone layout). Release prep and the later wave go to a new session.
