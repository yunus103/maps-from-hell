# Istanbul visual pass · 18 December 2026

Based on 6b5a1f7. Reference image is assets/raw/lookdev/style_bible.webp. The shared street kit drives both districts. Road layout, colliders, streaming, mission anchors and the underlying map .blend files are unchanged.

## Rebuilding

Use Blender 5.2 in background mode from the repository root. The raw kit, its original external textures, the HD Tripo files and the sedan and rider donors must be available locally. They are not all tracked by Git. Use a staging directory outside public.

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

The car pass starts from each remake/*/*_h35_hd.glb. The 2K coat_v4 map uses RGB for albedo and alpha for paint coverage, with a 0.125 floor. The GLB is opaque. The game and viewer share src/coat.ts. The editable .blend includes a stock colour preview graph. Use the script for production export so that the packed mask survives. Cars have revolved wheels and fixed liners. The motorcycle retains its original wheel geometry after simplification. Window tint and rear lights are approximations based on texture and local position. Inspect dark paints, window edges and the taxi stripe close up before release.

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
