# Istanbul visual pass · 18 December 2026

Based on 6b5a1f7. Reference image is assets/raw/lookdev/style_bible.webp. The shared street kit drives both districts. Road layout, colliders, streaming, mission anchors and the underlying map .blend files are unchanged.

## Rebuilding

Use Blender 5.2 in background mode from the repository root. The raw kit, its original external textures, the HD Tripo files and the sedan and rider donors must be available locally. They are not all tracked by Git. Use a staging directory outside public. For vehicle builds, install the project dev dependencies with `npm ci` and make sure Blender can run `node` from PATH.

~~~powershell
$blender = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
$stage = Join-Path $env:TEMP 'mfh-visual-review'
New-Item -ItemType Directory -Force -Path $stage
& $blender -b assets/raw/map/kit/kit.blend --python-exit-code 1 -P tools/map/finish_streets.py -- "$stage\kit.glb"
foreach ($id in 'sedan','taxi','hatch','esuv','minivan','van','muscle','moto') {
    & $blender -b --factory-startup --python-exit-code 1 -P tools/vehicles/street_car.py -- $id $stage
    if ($LASTEXITCODE) { throw $id }
}
~~~

The kit pass regenerates its palette in temporary storage, rebuilds four modules, shades recesses and plinths in vertex colours and checks the complete shipping node list. Run it after a regular map export if that export overwrote public/map/kit.glb. Do not feed a previously shaded kit back as the Blender source.

### HD player vehicles

The vehicle pass reads the original Tripo positions, normals and UVs as a set from `assets/raw/vehicles/remake/<id>/<id>_h35_hd.glb`. After cutting out the tyres, `tools/vehicles/simplify_vehicle.mjs` reduces the floor first, then the broad panels, then the whole body. The protection regions are in metres and depend on the vehicle. Cars use separate revolved wheels and fixed liners. The scooter keeps its original textured wheels, with a backing inside each tyre where the mudguard was fused to it. Its rider comes from the scripted donor.

The sedan keeps its pilot texture name `coat_sedan`. The other seven use `coat_hd`. All eight use 4096 × 4096 WebP at quality 95 with 16-bit Draco positions and UVs. RGB carries albedo and alpha carries paint coverage with a 0.125 floor. The GLB stays opaque. The game and viewer both use `src/coat.ts` to retain reflections in the source glass. Each editable .blend includes a packed texture and stock colour preview graph. Archive these files separately and use the script for production export so the mask survives.

Validate a staged fleet with `python -B tools/vehicles/check_street_cars.py $stage`. The eight files contain 498,476 triangles in total including hidden parts. Each vehicle stays below 65,000. With a full mip chain, one RGBA8 texture takes about 85.3 MiB. Mobile texture variants, memory measurements and device testing are still separate work.

After reviewing the staged GLBs, update public/map/kit.glb and public/models/vehicles as appropriate. Run python -B tools/vehicles/check_street_cars.py and npm run build. Use ?viewer to inspect all eight models, then test the shop, rear sticker, mirror charm and roof fit in the garage.

## QA and limits

- Desktop Chrome at 1360 × 765. Free drive at fixed road edges via ?dev&perf&noclip&tier=high&q=0. Day 47→48, 117→118 and 123→124. Morning 27→4. Sunset 89→101. Night 47→48. Ambient agents and blocked roads may differ.
- Chrome mobile profile at 844 × 390 CSS pixels, simulated DPR 2. Medium q=0 used 1688 × 780. Low q=1 used 1055 × 487. The 1.25 step is a fallback for sustained slow frames and does not reduce the starting resolution. These are visual checks, not device FPS or thermal measurements.
- Kit 9,091,696 → 8,969,660 bytes. Fleet 608,725 → 474,345 triangles. Combined GLBs of all eight vehicles 6,922,688 → 7,535,012 bytes. One fewer 2048² RGBA texture per model saves about 21.3 MiB if fully resident with mipmaps. Download size and GPU residency are different budgets.
- A production build still reports large JS chunks. The optional sfx/kadin_surucu.mp3 is absent. The existing NPC fallback remains active.
- Before shipping, profile sustained drives on actual Android and iOS devices, including garage switching, memory pressure and traffic at night. Review thresholds with frame-time traces.

## Street geometry pass (after 65bff68)

The kit export above now runs street_detail.py on the shared Beşiktaş and Karaköy modules. Keep using the untouched kit.blend as input. To also produce an editable copy with packed textures, choose a fresh output path and append --editable after the GLB filename. The copy uses the same stem with a .blend extension. Reusing the finished copy as input would duplicate details.

- Entrance canopies, lanterns, bay cladding, cornices, side windows, planter boxes, vines, shop awnings and produce displays use the existing material slots. The atlas adds staggered stone courses, paving and tinted window highlights. Water keeps more of its base colour at shallow angles and picks up broken daylight highlights.
- All 877 module names retained. Triangle counts changed on 160 ground floors, 288 facades, 16 corners, 25 shops, four bays and one tree. No road graph, collision, vehicle or UI edits in this pass.
- Kit size increased from 8,969,660 to 10,430,908 bytes. Counting each module once gives 826,628 to 975,143 triangles. Visible instance counts vary by street and camera.
- Compared 12 fixed views against the previous pass with ambient agents disabled. Checked six low-profile views in desktop Chrome at 844 × 390 CSS pixels and DPR 2. Real device performance and clipping across all possible module placements remain unverified.

## Street pass 3, compared with 8061e15

- Storefront canvas is now limited to selected original shop models and open ground-floor variants. The common lokanta and cayocagi use timber transoms. No added canvas on closed shutters. Doors vary between stone arches, timber hoods, lanterns and plain frames. Parapets retain their original profiles. Limestone setts are broader with softer joints.
- Matched the awn_white palette cell on projecting material-zero faces in both editable Blender snapshots, weighted by the tile placements. Of 1,657 shop and ground e/f placements, 1,657 previously had integrated striped canvas and 390 now do. Excludes mechanics, 12 independent awning placements, stalls and landmarks.
- street_trees.py replaces crown cards with shaded volumes and perimeter sprays while retaining the authored trunks and contact shadows. No new materials. The exporter still verifies 877 module names. Kit size fell from 10,430,908 to 10,012,256 bytes, unique triangles from 975,143 to 936,281.
- Repeated 12 desktop and six simulated low-quality mobile views. The browser captures exclude traffic and pedestrians. Road closures can differ. No physical-device timing data.

## Lüleci Hendek pilot (base 651181f)

Run npm run dev and use the URL printed by Vite. Append ?luleci=before or ?luleci=after to enter free drive at node 117 facing node 118 after the normal graphics and touch gates. Use ?luleci to load the variants with the ordinary menus. Plain URLs keep the original kit and do not fetch the extra GLB.

Rebuild to a staging directory with Blender 5.2, then review before copying the GLB to public/map/luleci.glb.

~~~
blender -b --factory-startup --python-exit-code 1 -P tools/map/luleci.py -- C:/staging/luleci.glb
~~~

The scripted export creates a local-coordinate module file and a separate editable street layout. Only the new 1024² plaster and timber atlas is packed by the script. The other four slots reuse game materials at runtime. For a textured Blender preview, append the matching M_kit, M_kit2, M_signs and M_shadow materials from the finished street kit and remap the placeholder slots.

- 25 building IDs, 61 replacement modules, 76,450 triangles in the asset. These replace existing geometry. The 1,905,328-byte download and one new material batch are pilot-only.
- The script samples 16 rays per unique vertex and normal to bake local occlusion. Adjacent modules do not occlude one another in the bake. The original lighting, roads, far silhouettes and vehicle files remain unchanged.
- Recheck the building IDs and prop exceptions in cityMap.ts after any layout regeneration. On the restaurant lot, the loose tables are omitted and the simit cart uses a matching post collider. Small decorative mouldings and steps have no dedicated collision.
- Six matched desktop views with traffic and pedestrians off, including two fixed close-ups. Physical-device frame time, memory, and extended driving with traffic still need measurement. Reuse facade families and atlas cells across lots before considering city-wide adoption.

## Shared city architecture (base c93528a)

The normal Beşiktaş and Karaköy game now uses the common kit. Use ?luleci=city to start free drive facing downhill on Lüleci Hendek. The historical ?luleci=before alias also shows the current shared kit. ?luleci=after overlays the original 25-lot pilot on the current map. For the pre-rollout build use commit c93528a without a pilot query.

### Rebuild

Use city_kit.py for this branch instead of finish_streets.py. Start with the unmodified kit.blend. Choose a fresh staging directory. The optional editable copy includes the six packed maps and the source layout scenes.

~~~
blender -b assets/raw/map/kit/kit.blend --python-exit-code 1 -P tools/map/city_kit.py -- C:/staging/istanbul.glb --editable
python -B tools/map/check_city_kit.py C:/staging/istanbul.glb --baseline public/map/kit.glb
~~~

After inspection, copy the staged GLB to public/map/kit.glb and run npm run build. Regenerate from the original kit after any city export that overwrites the GLB.

### Scope

- Replaced 304 upper and corner modules, 185 ground-floor and retail modules, four projecting bays and three balconies. The manifest also requested four missing modules at five placements, now restored from source. All previous keys retained.
- Shared one 1024² limewash and wood atlas across the kit. Short-range occlusion is sampled offline using eight rays per vertex and normal. Existing glass, signage, cutouts, night emission and LOD stand-ins keep the previous materials. The plaster batch follows normal building culling, fading and shadow passes.
- District choices use placement district, map coordinates and building ID. Only interchangeable a/b/d window grids are eligible. Keep the narrow c windows, infill and industrial facades intact. The deep return walls generated by plan.skin are moved out to clear recessed openings. Check this placement convention, lot IDs 1781/1782 and 2204/2205 if the layout changes.
- The normal view assembles the florist and cart from reusable modules and does not request luleci.glb. No navigation graph, collision mesh, landmark, UI or vehicle assets were regenerated. Small decorative pieces share existing collision approximations.
- Updated daylight haze, sky, wave highlights and coastal distance sampling. The R8 distance field takes 256 KiB instead of 64 KiB. Only near-shore texels need segment comparisons.

### Measurements

The GLB grew from 10,012,256 to 13,703,380 bytes. Unique triangles fell from 936,281 to 700,558 and exported vertices from 1,639,087 to 1,333,945.

Fixed Chrome views with no pedestrians or traffic, arithmetic means of per-view medians, before the final doorway pot cleanup. At 1360 × 765 on high, 12 views averaged 1,360,397 → 1,272,534 triangles with 81 → 84 draw calls. At 844 × 390 CSS pixels on simulated low, 1055 × 487 render buffer, six views averaged 790,439 → 706,430 triangles with 59 → 60 calls. Road closures, streaming and shadow updates can vary. Kemankeş initially showed +15.7% triangles. Isolating that camera with the same final JS and changing only the GLB gave 1,283,746 → 1,234,129 across three samples per kit.

The comparison includes two additional storefront close-ups. A separate driving smoke check with ambient traffic and pedestrians enabled covered about 18 m from the new spawn. These checks do not establish device frame rates, memory headroom or thermal behaviour. Inspect remaining slope contacts and far LOD transitions during longer drives.

## Map quality pass · 19 December 2026

The comparison starts at `0068f0c` on `codex/istanbul-city-kit`. The playable assets and runtime for this pass end at `97db1c1` on `codex/istanbul-polish`. Keep the original dressed scene, kit libraries and texture sources with the project. Some raw inputs are local and stay outside Git.

### Map and kit

- Reworked the street-facing elevations of the Fındıklı campus and three Galataport pavilions. Rebuilt the timber fishing pier and Karaköy quay edge. The public exports retain the independent stadium repair.
- Replaced exposed block walls with 658 planted sections, trimmed them around 185 entrances and hid 8,252 buried faces. Added 140 stair flights with room on sloping pavements and rebuilt the folded pavement at the Ihlamurdere corner.
- Reworked the simit stand, tea tables, planters and cable joints. Spaced the pots around doorways and fitted the street furniture, parked props, fishing gear and moorings. Of 56,224 placements, 4,979 changed position or rotation. A second pass changed zero placements. The 118 pieces of deep courtyard greenery and one elevated planter are intentionally exempt from snapping.
- Ground checks against the decoded visual surfaces found all 1,480 bench feet, 192 angler positions and 630 parked scooter tyre samples within 5 cm of support. Quay posts straddling a seam were checked across the foot. This is a sampled check. It does not prove every point of every mesh touches the pavement.
- All 133 cells match the single-file layout, including the far placements. The road graph, anchors and exported collision files match the baseline. Runtime prop colliders can follow their new placement. The decorative stairs and mouldings have no separate physics shapes. No player vehicles, UI or game rules changed during this pass.

### Rebuild from the matching city export

Use Blender 5.2 from the project root. Start from a complete copy of the pre-pass `public/map` at `C:/baseline/map`, including the stadium patch. The dressed scene, active layout and kit must match this city revision. Use a fresh staging folder. Both Blender patch scripts only emit changed files. Overlay them onto a separate copy of the **complete** baseline directory. Keep the original files until validation finishes.

~~~powershell
blender -b assets/raw/map/kit/kit.blend --python-exit-code 1 -P tools/map/city_kit.py -- C:/staging/kit.glb --editable
blender -b assets/raw/map/besiktas/besiktas_dressed.blend --python-exit-code 1 -P tools/map/polish_blocks.py -- C:/staging/geo --source C:/baseline/map/besiktas
blender -b assets/raw/map/besiktas/besiktas_dressed.blend --python-exit-code 1 -P tools/map/ground_contacts.py -- C:/staging/poses --source C:/baseline/map/besiktas
Copy-Item -LiteralPath C:/baseline/map/besiktas -Destination C:/staging/merged -Recurse
Copy-Item -Path C:/staging/geo/* -Destination C:/staging/merged -Recurse -Force
Copy-Item -Path C:/staging/poses/* -Destination C:/staging/merged -Recurse -Force
python -B tools/map/check_city_kit.py C:/staging/kit.glb --baseline C:/baseline/map/kit.glb
python -B tools/map/check_city_polish.py --folder C:/staging/merged --baseline C:/baseline/map/besiktas
~~~

After reviewing and installing the validated kit and merged city, run `node tools/map/check_city_batches.mjs` and `npm run build`. Recheck the bend's source face indices, individual lot exceptions and source scene names before applying to a newly generated city.

### Rendering and measurements

City batches preserve normalized 16-bit colours, share immutable geometry, reserve capacity from the kit and cull thin pieces using tighter bounds. Late tiles refresh stationary draw lists and nearby static shadows. A destination ring stays resident until its replacement is ready. Delaying three destination GLBs by 4.2 seconds each produced 12 requests on the baseline and 3 on the final build.

Fixed Chrome views used 12 identical cameras per profile, traffic and pedestrians off, after streaming settled. The values below average the per-camera median WebGL submissions. The profiler now counts rendered frames and grouped draws correctly. Earlier frame counts included skipped animation callbacks, so FPS and GPU time averages across that change are not comparable.

| Measurement | 0068f0c | 97db1c1 |
| --- | ---: | ---: |
| Allocated city batch attributes and indices | 183.2 MiB | 139.3 MiB |
| High, 1360 × 765, submitted triangles | 1,817,886 | 1,720,125 |
| Low, 844 × 390 CSS, 1055 × 487 buffer, submitted triangles | 1,180,503 | 1,106,944 |
| High / low draw calls with multi-draw | 83.2 / 59.6 | 83.2 / 59.4 |
| Kit triangles across 881 modules | 700,558 | 695,007 |
| Streamed city triangles across all tiles | 804,344 | 845,129 |

In an isolated paired run with `WEBGL_multi_draw` masked, WebGL 2 instancing reduced mobile-profile calls from 3,351.6 to 871.3 with the same assets. The final build averaged 871.9 calls on that path. The city buffer figure excludes textures and other game memory. Visual tile GLBs grew by 861,344 bytes across the entire map. The kit grew by 16,188 bytes and the separately loaded monolithic alternative by 469,280 bytes. The streamed game loads tiles by area.

### Final smoke checks

The production build passed all three map checks above. Chrome loaded both the streamed and single-file maps. The visual check used 29 fixed free-camera shots and 12 driving views per profile, including day and night. The route profiler now follows connected roads and starts from the destination elevation.

With traffic and pedestrians enabled, the two low-profile routes (Beşiktaş and Karaköy) and the dense high-profile route covered about 6 km at a scripted 24 m/s. Across 14,689 rendered frames, the black-frame check detected zero incidents, WebGL reported no errors and all three routes settled without pending tiles. There were 23 frame intervals over 50 ms. Other browser checks ran alongside part of the drive. Use physical devices to assess repeatable frame pacing, memory pressure and heat before mobile release.

The existing Vite chunk size warning remains. The optional `audio/sfx/kadin_surucu.mp3` clip is absent in both builds. The NPC voice fallback remains active.

## Painted city · 23 December 2026

The current look of the whole map. It replaces the houses, shops, signs, props and ground of the passes above; road graph, delivery points and landmarks are kept. Status, measurements and leftovers are in [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md).

### Parts

| Part | File in `public/map` | Made by |
| --- | --- | --- |
| Houses, shops, props (`P_` modules) | `kit3.glb`, `kit3.json` | `tools/map/kit3/build.py` (needs Blender 5.2 for the light bake) |
| Shop interiors, goods, name boards | `kit3_shop.webp`, `kit3_shop_glow.webp` | `tools/map/kit3/shop_art.py` |
| Cobble, brick, slab and kerb textures | `ground_layers.webp` | `tools/map/kit3/ground_layers.py` |
| Placement of it all | `besiktas/` tiles and layout | `tools/map/kit3/place.py` |
| Painted-street traps | `besiktas/murals/` | `tools/map/render_mural.py` |

In the game: `src/world/paintKit.ts` (materials), `groundLook.ts` (ground), `cityMap.ts` (batches), `pilotStreet.ts` (the hand-made street, loaded when near).

### Rebuild

`place.py` reads a map whose houses are still the old `K_` modules and refuses one that was already moved. That source is `assets/raw/map/besiktas/k_source` (59 MB, local only, not in Git: keep a copy). `homes.txt` lists the buildings that must not become shops.

~~~powershell
python tools/map/kit3/build.py
Copy-Item -Recurse assets/raw/map/besiktas/k_source C:/staging/city
python tools/map/kit3/place.py --source assets/raw/map/besiktas/k_source --dest C:/staging/city --homes=$(Get-Content tools/map/kit3/homes.txt)
python tools/map/check_streets.py C:/staging/city
python -B tools/map/check_city_polish.py --folder C:/staging/city
python tools/map/kit3/check_place.py --source C:/staging/city --before assets/raw/map/besiktas/k_source --homes=$(Get-Content tools/map/kit3/homes.txt)
Copy-Item -Recurse -Force C:/staging/city/* public/map/besiktas
python tools/map/render_mural.py
~~~

Placement takes about 3.5 minutes. The last step needs the dev server running. Fixed views for before/after images: `node tools/map/pilot/shots.mjs tools/map/kit3/views.json <out> <suffix>`.
