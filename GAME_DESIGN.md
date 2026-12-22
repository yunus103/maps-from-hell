# Maps From Hell — Game Design Document

> **Status:** Living document, v0.1
> **Supersedes:** `google-maps-from-hell.md` (initial idea) and the V2 prototype design. The prototype stays as a reference only; the game will be rebuilt from scratch.
> **Pitch:** *Crazy Taxi meets a passive-aggressive AI navigator in a mashed-up Türkiye.*

---

## 0. Decision Log

| # | Decision | Status |
|---|---|---|
| D1 | YOLDAŞ is the courier company's navigation app (gig-economy satire), not a generic GPS | ✅ Decided |
| D2 | Districts are **handcrafted**; content inside them (orders, events, closures, traffic) is **procedural** | ⛔ Superseded by D15–D18 |
| D3 | Main mode is **Mesai** (roguelite shift), not an open-world career | ✅ Decided |
| D4 | Drift is a **core mechanic**: fun on its own, scores points, gives speed boost | ✅ Decided |
| D5 | Rebuild from scratch; prototype is reference only | ✅ Decided |
| D6 | Drop "Google" from the public name (trademark risk). Working title: **Maps From Hell** | ✅ Decided |
| D7 | Languages at launch: **English + Turkish**, keeping the Turkish flavor in both | ✅ Decided |
| D8 | Platform: web first, Steam later as a paid full version | ✅ Decided |
| D9 | No energy systems, no loot boxes, no pay-to-win | ✅ Decided |
| D10 | Tech stack (see §14) | 🟡 Proposed |
| D11 | Art pipeline (see §15) | 🟡 Proposed |
| D12 | Failure: soft per-order failure; shift ends early on rating < 3.0 or car destroyed; no permanent progress loss (see §4.2) | ✅ Decided |
| D13 | Continue: max 1 per shift (rewarded ad or Ad-Free Pack), unranked, not in Daily Route | ✅ Decided |
| D14 | Consumable continue packs (sold separately) | 🟡 Open — recommended against |
| D15 | Map = the **real European side of Istanbul**, built from OSM data in our own art style, in four layers (see §5) | ✅ Decided (Dec 8 2026) |
| D16 | Real street layout **inside** districts; empty land **between** districts cut and bridged by shortened, recognizable arteries (D-100, coast road, TEM) | ✅ Decided |
| D17 | Every shipped district is **open from the start** (simple open world); the map grows through updates, not unlocks | ✅ Decided |
| D18 | The player picks their **garage district** at the start ("start in your own neighbourhood") | ✅ Decided |
| D19 | Pilot district: **Beşiktaş**. Rules are tuned there, then applied to other districts by agents | ✅ Decided |
| D20 | Fast travel (ferry, metrobüs): decided after the pilot, by measured drive times; likely fun moments rather than a necessity | 🟡 Open |
| D21 | Missions: types decided early, generic jobs generated from map slots, special missions written per district, cross-district story missions later (see §5.3) | ⛔ Superseded by D27 |
| D22 | Map = a **Türkiye mashup**: curated, compressed best parts of several Turkish cities, stitched in a logical frame. Not 1:1 OSM Istanbul (see §5.0) | ✅ Decided (Dec 10 2026); supersedes D15, D16 |
| D23 | Demo cities: **İstanbul, İzmir, Ankara**. Meme-heavy cities (Karadeniz, Adana, Antep…) are kept for updates | ✅ Decided |
| D24 | One connected world: cities linked by short, compressed highways with forks; a shift is based in one city; the player picks the start city every shift | ✅ Decided (Dec 11 2026); supersedes D17, D18 |
| D25 | YOLDAŞ v2: mood, four lie types, trust pays money and relationship, readable mood-flavoured tells (see §2.7) | ✅ Direction set (Dec 10 2026) |
| D26 | Run upgrades split into cursed **YOLDAŞ updates** and empowering **courier perks**, with synergies and a build guide in the menu (see §4.1) | ✅ Direction set |
| D27 | Mission layers: procedural orders, real-life twists, regulars, special missions, intercity orders; cutscenes only for regulars and specials (see §5.3) | ✅ Direction set (Dec 11 2026) |
| D28 | Navigation UI: always-on destination pointer, city map in pause (no route line), minimap only as a perk (see §2.8) | ✅ Decided |
| D29 | Humour and tone: street Turkish, warm and absurd, no cliché/AI-polite lines, no gore (see §1.1) | ✅ Direction set |
| D30 | Map build order: **Beşiktaş pilot** first (size, density, signature spots, fake streets tuned there), then the rest of İstanbul, then İzmir and Ankara, then the highways (see §5.0) | ✅ Decided (Dec 11 2026) |
| D31 | Vehicles: **8 in the demo**, 10+ through updates, each clearly different; Tripo models finished in Blender; no real brand names, logos or exact designs (see §10) | ✅ Direction set |
| D32 | Persistent progression: stars → courier rank; rank unlocks cards into the run pool, vehicles for purchase, some cosmetics; collections (see §9) | ✅ Direction set |
| D33 | FTUE opens with a short, voiced, code-driven intro cinematic (YOLDAŞ narrates), then the learn-by-doing first shift (see §8) | ✅ Direction set |
| D34 | Drift stays an extra: bonus points, penalised on fragile packages, tied into builds through cards. Softens D4 | ✅ Decided |
| D35 | Language: Turkish fully voiced; English keeps text translation + TTS as today, no English voice-over. Refines D7 | ✅ Decided |
| D36 | Story (§6) comes after the demo | ✅ Decided |
| D37 | Demo vehicle set: sedan, moto, minivan, panel van, taxi, hot hatch, electric SUV, muscle. Taxi replaces pat-pat. Handling is easy and fun on every vehicle, with ESP holding the road. Vehicle-specific jobs give a reason to buy (see §10) | ✅ Decided (Dec 15–16 2026); refines D31 |
| D38 | Economy stays **generous**: money should flow, never feel strict | ✅ Decided (Dec 16 2026) |
| D39 | NPCs in moderation: few, placed crowds, never running into the road. "We're not making GTA" (see §5.4) | ✅ Decided (Dec 16 2026) |
| D40 | **Ship the demo first, measure, and shelve the game if it doesn't land.** Cosmetic flaws are listed, not polished. The demo goes live by pushing `main` (Cloudflare since Dec 20, D51) | ✅ Decided (Dec 16 2026) |
| D41 | After the demo: a Forza-style free-look mouse camera around the car, a final UI pass (garage with live 3D cars, cosmetics previewed on the car before buying), smarter YOLDAŞ nav lines | 🟡 Partly superseded by D42–D43 |
| D42 | The drift boost has **no force**: a long drift ends in flames and exhaust pops only (the shove felt like a crash). Drift cards pay in drift cash or a longer drift-chain window instead of boost strength. Free-look camera shipped | ✅ Decided (Dec 16 2026) |
| D43 | **Before the demo:** a voiced intro cinematic, the final UI pass with a live 3D garage (cosmetics previewed before buying), one more İstanbul district, analytics. Then a devlog video; the trailer last | ✅ Decided (Dec 16 2026) |
| D44 | **Second demo district: Karaköy–Galata.** Linked to Beşiktaş by a shortened, wide Kabataş–Fındıklı coastal boulevard (no fake streets on it). Drivable Galata Bridge with anglers, ending in a U-turn (Eminönü closed). Galata Tower hand-modelled in Blender from photos (not Tripo). Fun before accuracy: no undrivable streets. About a third of order boards carry a cross-district job (see §5.0) | ✅ Decided and built (Dec 17 2026) |
| D45 | **NPCs: fewer and better.** No jaywalking: pedestrians cross only on painted zebras; no crowds on drivable road; no dive or jump animations. Barks are a priority system of their own: independent of YOLDAŞ, preloaded, never cut, clearly heard on a near pass. Every hit traffic car speaks. A rare "kadın sürücü" traffic car plays an owner-supplied clip (see §5.4) | ✅ Decided and built (Dec 17 2026) |
| D46 | **Delivery markers stay small and local:** a small pin and a thin ring, visible only within ~50 m, no light beam, so YOLDAŞ's near-delivery lies still work. YOLDAŞ says two close turns (under ~45 m apart) as one line (see §2.8) | ✅ Decided and built (Dec 17 2026) |
| D47 | **UI pass:** responsive on PC, Android and iOS with no per-frame cost; an NFS-style 3D garage where every cosmetic can be tried on the car before buying; an interactive pause map (zoom, pan, street names, landmarks revealed by driving past them); icon touch controls with a size setting (see §2.8, §12) | ✅ Decided and built (Dec 17 2026) |
| D48 | **Audio:** the radio plays per-station playlists, with a fourth station, Kurye FM (ElevenLabs tracks); per-district city ambience (gulls, ferry horns, street vendors, harbour, workshops) that follows where the car is. Nothing religious without a separate decision | ✅ Decided and built (Dec 17 2026) |
| D49 | **Analytics:** PostHog (EU), cookieless with no consent banner, so the first screen is the game. Returning players are measured from the save data (shifts played, days since first play), not from a personal id | ✅ Decided (Dec 17 2026), waiting for the project key |
| D50 | **Pre-demo order:** district and garage first, then the intro cinematic, then the YOLDAŞ line rewrite (owner rewrites the list: more absurd, funnier, ruder), then release prep and a mobile perf pass. **After the demo:** small absurd random events, story. **Not needed now:** a traffic jam system, fast travel (the map is not big enough). **Dropped:** fishing pier railings, moto courier behaviour | ✅ Decided (Dec 17 2026) |
| D51 | **Hosting:** the web build is served by Cloudflare Workers Static Assets (free plan: static requests and transfer cost nothing), built from `main` on push. Vercel Hobby is retired: it was hitting its request limits in testing, pauses the site when they are exceeded, and forbids commercial use. The owner buys a domain for it. `npm run build` packs voice clips (3 packs by tier) and tile JSON, and cache rules live in `public/_headers` | ✅ Decided (Dec 20 2026) |
| D52 | **Shift pace after the Dec 20 playtest:** a shift is **10 minutes** (13 → 9 on Dec 20 felt too short, 10 on Dec 21) with ~5 deliveries. Orders are a little longer, never forced: short cards drop off 500–950 m away and pickups come from the nearer half of the shops, so a delivery has more junctions for lies (lie chance per delivery back up to 35 % → 60 % over the shift). Vehicle prices +15 %; the first vehicle stays ~2 shifts away. YOLDAŞ can reach Küplere binmiş in two deliberately defiant deliveries (heat cap per delivery 55, slower cooling). **Eased slightly the same evening** (she got angry a bit too easily): heat cap per delivery 45, ignoring her call +10 (+13 from the second time in a delivery), dodging a lie +5, cooling 1/25 per s on her route. Scripted run of defiant deliveries from a calm start: ignoring every call still reaches Küplere binmiş in 2, ignoring two calls in three in 2–3 (median 3), half in ~3; a player who ignores ~15 % of calls ends a 5-delivery shift there 4 % of the time (was 17 %) | ✅ Decided (Dec 21 2026) |
| D53 | **Visual language: the pilot street, everywhere.** The hand-painted look of the Yanıkkapı pilot (style bible) is final for the whole map: warm painted facades, brick pavements, cobbled side streets, avenues stay asphalt. Houses come from a painted kit, not one by one. Every trade has its own window, goods and interior; no trade twice side by side, few tea houses (see §15) | ✅ Decided and built (Dec 23 2026) |
| D54 | **Title menu fits one screen:** start shift, daily route, free drive, garage and "More"; everything else (card guide, how it works, settings, language, install) sits behind "More". No scrolling at any size | ✅ Decided and built (Dec 23 2026) |

> Decisions from D22 on are **direction, not hard rules**: numbers, lists and lines get tuned while building and playing.

---

## 1. Identity

**One line:** A driving game where your navigation app is trying to help you — and slowly becomes the reason you can't get anywhere.

**Framing:** You are a courier. YOLDAŞ is your employer's navigation app, built by a startup that keeps shipping "updates." Every update brings a new malfunction.

This framing gives us, for free:
- **A reason for every mission** → orders.
- **A scoring system** → courier rating, tips, customer stars.
- **A story engine** → startup growth, updates, "AI integration," replacement.
- **Self-aware monetization satire** → "YOLDAŞ Premium," sponsored routes, ads read aloud by the GPS.

**Core design rule (kept from the original idea):**
> Build a normal system, then turn the system itself into a character.
> Normal world + small breakages = funnier than constant screaming absurdity.

### 1.1 Humour and tone (Dec 10 2026)

- **Where the comedy comes from:** systems colliding (YOLDAŞ mood and lies, package type, twists, passengers, NPC reactions, updates) rather than hand-written gags everywhere. Hand-written jokes are kept for regulars, specials and story beats.
- **Clip test:** would this moment end up in a streamer's clip?
- **Voice:** colloquial street Turkish. Address words by context (abi, dayı, amca, reis, kral…), accents, light swearing from aggressive characters. Never polite AI Turkish, never cliché city jokes.
- **Warmth:** recurring characters, a YOLDAŞ who remembers you, affectionate city humour. Mock, never demean.
- **Slapstick yes, gore no:** no blood, no death. NPCs dodge, fall, get up angry.
- **Cheap gags first:** voice and physics carry the joke; skip gags that need bespoke animation. Small kindnesses (a çay, a simit) stay verbal.
- All line lists go to the owner for review before they are voiced.

**Unfair advantage:** Turkish street and car culture (simit, dolmuş, teyze, rear-window stickers, nazar boncuğu, Şahin drift). Nobody else can make this. It must survive localization — think *Untitled Goose Game*'s English village: local flavor reads as charm to a foreign audience.

**Closest reference / competitor:** *Totally Reliable Delivery Service* (physics comedy delivery). Our difference: the navigator is the antagonist.

---

## 2. Core Loop (minute to minute)

```
Pick order → Pick up → Drive → YOLDAŞ gives a command
   → DO I TRUST IT? → Intersection → Arrive → Tip + rating
```

The prototype had no real decision: the player followed the GPS or didn't, with no cost either way. The mechanics below put a **decision at every intersection**.

### 2.1 Compliance Multiplier
- Following a correct YOLDAŞ command raises the tip multiplier (x1 → x2 → x3 …).
- Ignoring a command resets it.
- **But YOLDAŞ sometimes lies.** Following a lie means a wall, a dead end, stairs, a lake.
- Every intersection is a small bet.

### 2.2 YOLDAŞ Tells (the skill ceiling)
YOLDAŞ gives itself away when lying, like a poker tell:
- Hesitation in the voice ("Uhh… turn left.")
- A one-frame glitch on the app icon
- Suspiciously precise distances ("in 237.4 meters")
- Phrasing shifts ("I would *suggest* turning left")

Early districts: obvious tells. Later districts: subtle ones. **Learning to read YOLDAŞ is the core skill.**

### 2.3 Learning the City
Each district hides **real shortcuts** YOLDAŞ doesn't know: through a parking garage, a passage, a bazaar alley. The player gradually knows the city better than the GPS. This mastery is the Crazy Taxi hook.

### 2.4 Competing Navigator: the Passenger
Passenger orders bring a second voice with their own directions.
- Teyze: "Turn right here, son." / YOLDAŞ: "Continue straight."
- The player chooses whom to trust.
- Sometimes teyze knows a shortcut. Sometimes she's describing the city as it was in 1987.

### 2.5 Package Condition
Package types change how the same route plays:
- **Fragile** (eggs, cake, aquarium fish, wedding cake) → punishes speed, collisions, drifting.
- **Urgent** (ice cream, medicine, hot food) → punishes slowness.
- **Heavy** → affects handling.

### 2.6 Reporting Fake Roads
When the player discovers a fake road, they can report it (Waze-style satire). Reports raise the district's **Map Accuracy %** and earn rewards. Weekly YOLDAŞ updates partially re-break the map.

### 2.7 YOLDAŞ v2 (Dec 10 2026 rework, D25)

**Why:** the code review on Dec 10 found one lie type only (an undiscovered fake street), noisy tells (a tell meant a lie only ~68% of the time at level 0), a hidden stress value never voiced, and polite AI-sounding lines. YOLDAŞ stays rule-based (no LLM) but should feel smart and reactive.

**Mood** — Sakin → Alıngan → Sinirli → Küplere binmiş.
- Ignoring her when she was right makes her angrier, gradually (never a full blow-up inside one delivery): from "sana sağa dön dedim" to "lan, dön dedim!".
- Catching her lie makes her defensive: excuses, denial.
- Following her calms her down.
- Soft carry between shifts: a shift starts near calm, shifted one step by how the last shift ended, never at the angriest level.

**Lie types (demo)** — few mechanics, many presentations.

| Lie | Cost | Presentation variety |
|---|---|---|
| Fake street | Dead end, reverse | Blocker kinds (construction, wedding tent, market stall, double-parked van) and her excuses |
| Self-serving detour | Longer route | App-logic excuses: an update downloading, a "highly rated" street. She is an app, no relatives |
| Spite lie | Wrong turn on purpose | Only when angry |
| Wrong door | Wrong end of the right street, or a similar-named address | A "ha Dikilitaş, ha Beşiktaş" style nod |

Traffic trap ("shortcut" into a jam) comes later, once traffic jams exist.

**Fake street rework:** the blocker sits further back from the junction, depending on context, so the car gets up to speed and actually crashes. It must read as the real continuation of the road (a convincing painted wall) or a natural obstacle, never "placed there for the game". YOLDAŞ Insurance keeps capping the package damage from that crash.

**Balance target:** about 1–2 lies per delivery; at most one on a short leg; none on the final approach. A followed lie costs roughly 10–15 s and the order's time budget includes that slack. Hard, never impossible.

**Trust pays twice:**
1. Money: the compliance multiplier (§2.1) stays.
2. Relationship: a happy YOLDAŞ gives her lies away more and now and then shares a real shortcut. An angry one is sneakier and spite-lies.

So blind trust feeds the multiplier and the relationship but walks into lies; constant suspicion dodges lies but turns her into an enemy.

**Tells** stay, because without them every junction is a coin flip and a followed lie feels like the game cheated. Early on they are reliable (aim ~90%); later subtler but not random. Noise comes from mood instead of a hidden dice roll (an angry YOLDAŞ also stammers when honest), so players can learn it.

**Memory:** junction memory stays and grows into light cross-shift memory ("yine mi sen?").

### 2.8 Navigation UI (D28)

A full route minimap would kill YOLDAŞ, so:
1. **Always:** a destination pointer as the crow flies plus distance. No route. A sanity check against her calls, not a solution (streets wind).
2. **In pause:** the full city map with the destination pin, no route line. Players learn the city and find their own street.
3. **As a perk:** a driving minimap only through a courier perk card. A cursed update may hide the pointer.

> **As built (Dec 17 2026, D46–D47):** the pause map is full screen with zoom (1–6×), pan and a "find me" button; it shows avenue and street names, districts and the sea. Landmarks stay a "?" pin until the player drives past them, then a toast fires and the pin opens a card. Delivery markers are a small pin and a thin ring, shown only within ~50 m. YOLDAŞ chains two turns under ~45 m apart into one line ("Sağa dön. Oradan da hemen sağa."); the second half may be a lie too, but if that junction carries a tell, the lines stay separate so the tell is heard.

---

## 3. Drift

Drift must be fun even for a player who ignores every order. "Toy first."

### 3.1 Physics
- **Arcade tire model**, not simulation. Rapier handles collisions and the body; lateral grip is custom code with separate front/rear values.
- Handbrake drops rear grip; counter-steer holds the angle.
- **Adjustable drift assist** (auto counter-steer amount): on for beginners, off for experts.
- **Drift boost** (Mario Kart mini-turbo logic): a long drift grants a short speed burst. Drift is useful for delivery, not only for score. *(Dec 16 2026, D42: the burst is now flames and exhaust pops only, no force.)*
- Starter car is a RWD Şahin/Doğan-style sedan — "Şahin drift" is an existing Turkish meme.

### 3.2 Scoring
- Score = angle × speed × duration; chaining drifts raises the multiplier.
- **Near-miss bonus:** passing close to traffic, pedestrians, walls.
- **Banking (Tony Hawk logic):** points are only banked when the drift ends cleanly. Crash → the chain is lost.
- **Drift park:** entering the delivery zone with a drift gives a style bonus.
- **Route Style bonus:** drifting through the exact turn YOLDAŞ just called.

### 3.3 Theme Tie-ins
- Fragile package + drift = ruined cake. Drift score vs. tip is a real trade-off.
- Customer types: some passengers pay extra for drifting ("one more, abi!"), teyze screams and cuts the tip.
- YOLDAŞ reactions escalate with chain length: "Please stay in your lane." → long silence → a reluctant "…impressive."

### 3.4 Content
- Per-district drift leaderboards; separate drift score in Daily Route.
- **Night Shift / Free Drive** mode: no goals, just driving.
- Cosmetics: tire smoke color, tire marks, drift sound.

---

## 4. Session Structure: Mesai (Shift)

A shift is a roguelite run of **5–10 minutes**, sized for a browser session.

> **Dec 21 2026:** 10-minute shifts with ~5 slightly longer deliveries (D52).

> **Dec 11 2026:** leaning toward longer, fuller shifts, roughly **12–15 minutes with 5–6 deliveries**, so each delivery has room for 1–2 lies and a twist. Tuned by playing. A shift is based in the start city the player picks; an intercity order can move it to another city, and it ends wherever it ends.

```
Shift starts (morning)
 ├─ Order board: 3 orders, pick 1
 │    (far + big tip / fragile / passenger / urgent)
 ├─ Delivery
 ├─ YOLDAŞ Update: pick 1 of 3
 ├─ … 6–10 deliveries …
 └─ Shift ends: evening falls, car is wrecked, or rating drops below threshold
      → Payout: money + courier XP
```

### 4.1 YOLDAŞ Updates (run modifiers)
Stackable modifiers, mostly cursed, some with upside. Examples:

| Update | Effect |
|---|---|
| Reverse Left-Right v2 | Left and right are swapped. x2 tips |
| Sponsored Route | Every route passes a kebab shop. Earns ad money |
| Silent Mode | YOLDAŞ speaks only in emoji |
| Honesty Patch | YOLDAŞ never lies, but is extremely rude |
| Rhyme Engine | All instructions rhyme. Timing gets worse |
| Scenic Mode | Routes prefer "beautiful views" |
| Beta Voice | New TTS voice, occasionally wrong language |

Combinations generate **systemic comedy**, so not every joke has to be hand-written. Hand-written jokes are reserved for story moments. This is the fix for joke fatigue.

#### 4.1.1 Courier perks and builds (Dec 10 2026, D26)

**Problem:** almost every current update is "+tip % plus an annoyance" and stacking only sums the tip bonuses. Nothing makes the player stronger and nothing combines, so a shift has no sense of growth.

- **Two card families:**
  - **YOLDAŞ updates:** the cursed risk/reward cards above, kept.
  - **Courier perks (new):** cards that make you stronger. Examples: *Mahalle Bilgisi* (one fake street shown on the map, or the minimap), *Yalan Avcısı* (cash per dodged lie), *Teyze Ağı* (passengers tell real shortcuts).
- **Synergies:** cards carry tags that combine, e.g. *AI Integration v2* (twice the lies) + *Yalan Avcısı* = a risky, high-paying lie-hunter build. Each shift can go a different way.
- **Build guide:** a menu screen listing cards and good combinations. Needs a solid card list first.
- Persistent progression (vehicles, cosmetics) stays separate from run builds.
- The full card list is designed in its own session.

### 4.2 Failure & Damage

**Core tension:** the main joke is YOLDAŞ driving you into a building. If crashing is punished hard, players learn to never trust YOLDAŞ and the trust mechanic dies. Crashes must cost something, must not end the run on their own, and sometimes give something back.

All numbers below are starting values, to be tuned in playtests.

#### Order level — soft failure
There is no "mission failed" screen for a single order.
- **Time:** the tip decays over time. Past ~2× the expected time, the customer cancels.
- **Package condition:** fragile packages have their own health, reduced by impacts and hard drifting. At 0 the package is ruined; it can still be delivered, but pays nothing ("Your cake… has been delivered.").
- **Result:** cancelled or ruined order = no pay + **courier rating drops**. The shift continues.

#### Shift level — two "lives"
Time is not a failure condition; it is the shift's natural end. The day runs from morning to evening (~8–10 real minutes). The goal is to earn as much as possible in that window. Two things end a shift **early**:

| Life | Reduced by | At zero |
|---|---|---|
| **Courier Rating** (starts at 5.0 ★) | Cancellations, ruined packages, late deliveries, hitting pedestrians | Below 3.0: "Your account has been suspended." Fired, shift ends |
| **Vehicle Condition** (health bar) | Collisions | Car is towed, shift ends |

Either way, money earned so far is kept. A roguelite loss ends the run early; it never erases progress.

#### Career level — no permanent loss
Progress is never lost. Story deliveries have their own conditions and can be retried instantly.

#### Damage model
- **Speed-scaled:** low-speed scrapes deal no damage, only scratches. Damage ramps above a speed threshold. A light wall tap while drifting is nearly free; hitting a building at 80 km/h is expensive.
- **Visual damage:** bent bumpers, popped hood, falling parts, smoke. Comedy and clip material.
- **Mechanic stop:** during a shift, the player can visit a mechanic (sanayi) to repair for money. A decision: spend time and money, or keep the risk.
- **Between shifts:** damage does not persist. Every shift starts with a repaired car; the repair bill is deducted from the payout, so careful driving pays more. Persistent wear/maintenance is a chore and is out for v1.
- **Fuel:** none in v1 (chore). Exception: the EV's charge, as a vehicle trait.
- **Cosmetic idea:** a "Battered Look" cosmetic that keeps dents and a mismatched door color permanently.

#### Crashing because of YOLDAŞ
- **First crash into a given fake road counts as a discovery:** it is added to the Malfunction Collection and grants a map-report bonus that partially offsets the damage.
- **Compliance multiplier resets:** you lost the bet.
- **"File a Complaint" at shift end:** part of the damage taken while following YOLDAŞ is refunded. YOLDAŞ takes offense and is more passive-aggressive next shift.

#### Continue (second chance)
- When a shift ends early, the player may **continue once per shift**: the car is restored to 50% or the rating to 3.5, and the shift resumes.
- Source: **rewarded ad**, or free with the **Ad-Free Pack** (§13).
- Hard cap: **1 continue per shift**, regardless of source.
- Continued shifts are **not ranked** on leaderboards. Continue is not available in Daily Route.

#### By mode

| Mode | Failure |
|---|---|
| Mesai / Career | The system above |
| Daily Route | One attempt. If car or rating hits zero, the run ends with the current score. No continue |
| Free Roam | No failure. Damage is visual only, one button fixes it |

#### Out of scope for v1
- **Police and fines:** a separate system, later.
- **Pedestrians:** no gore. They dodge or ragdoll comically; rating drops.

---

## 5. Districts

> **Dec 10–11 2026 rework (D22–D24, D27).** The map becomes a Türkiye mashup instead of the 1:1 European side of Istanbul (D15–D21). §5.0 is current. §5.1–5.2 (OSM layers and generation rules) stay as reference for building street texture inside a district where they still fit; per-city scope is still open. The district character / YOLDAŞ weakness idea in §5.5 stays.

### 5.0 Türkiye mashup (current)

**Why:** Instagram filled up with Istanbul driving and courier games, and *Mesai İstanbul* already owns "the whole of Istanbul, 1:1". A mashup keeps the recognition hook nationwide ("senin şehrin oyunda"), reuses most of the kit across Turkish cities (signs, shops, cables, balconies, dolmuş), offers endless regional humour, and fits the name *Maps From Hell*.

- **Demo cities:** İstanbul, İzmir, Ankara. Three cities so the comments ask "X ne zaman?". Each is full (orders, NPCs, shops everywhere), neither tiny nor huge. Rough estimate per city: 15–25 drop-off doors, 8–12 pickup shops, a drivable area ~1.2–1.8 km across (İstanbul a bit larger). Fixed once mission content is sized.
- **Curated, not 1:1:** the recognisable, fun parts of each city, compressed. OSM may still supply street texture inside a district.
- **Proposed districts:** İstanbul: Beşiktaş, Karaköy–Galata, Eminönü (Bosphorus as backdrop). İzmir: Kordon–Alsancak, Konak (Saat Kulesi, Kemeraltı). Ankara: Kızılay, Ulus, Tunalı.
- **Size (Dec 11 estimate):** today's map is ~450 × 460 m with 60 junctions. A 12–15 min shift needs legs of ~0.8–1.2 km, so a district is ~500–700 m (1.5–2.5× today's map) and İstanbul's three districts ~6–10× today's area, roughly 300–500 junctions.
- **Signature spots:** whatever the district really has (Beşiktaş: stadium without logos, kartal statue; Karaköy: Galata…), no fixed count.
- **Build order (D30):** Beşiktaş pilot → rest of İstanbul → İzmir → Ankara → highways. Hand-placed in Blender with our kit; no automatic OSM generation.
- **One connected world (D24):** cities linked by short, compressed highways with a few forks, signs ("İzmir →") and stops (toll, rest area), so they never feel empty.
- **Shifts:** the player picks the start city every shift. The order board draws from the city the car is in. Buying vehicles stays a menu action.
- **Tech notes:** tile streaming already loads only the area around the car. A bigger world needs scalable routing (the all-pairs Floyd–Warshall per layout only works up to ~200 nodes) and a distance-culled far layer.
- **Later:** per-city garages, more cities as updates, a world-city expansion only as a far-future idea.
- **As built (Dec 17 2026, D44):** Karaköy–Galata extends the Beşiktaş map (same map folder and coordinate system; district bounds and landmarks live in `src/world/districtMap.ts`). About 62 streets, 24 shops and homes, 11 fake-street spots. The Galata hill rises ~21 m from the quay (grades up to ~11%), and the tower square is a roundabout. Landmarks: Galata Tower, Galata Bridge with anglers and the historic peninsula skyline beyond, Karaköy and Kabataş piers with ferries, Nusretiye and Kılıç Ali Paşa mosques, the Tophane fountain, Galataport; the Yüksek Kaldırım and Kamondo stairs are scenery. District content: two regulars (Kemal, Eleni) and three specials (olta, vapur, duvak) with cutscenes. Cross-district orders show on ~29% of boards (1.4–2.2 km legs). Beşiktaş → Karaköy square is about 1.25 km.

### 5.1 Four map layers

| Layer | Contents | Source | Decided by |
|---|---|---|---|
| 1. Ground | Drivable roads, sidewalks, coast, green areas | OSM, automatic | Rules, set once on the pilot |
| 2. Buildings & shops | Every building, ground-floor shops, signs | OSM footprints + our kit, automatic | Rules, set once on the pilot |
| 3. Signature spots | 3–6 things per district that make people say "that's Beşiktaş" | Made one by one | A short list per district |
| 4. Gameplay | Delivery points, missions, NPCs, cutscenes | Designed by us | Game design |

### 5.2 Generation rules (tuned on the pilot)

- **Included:** every road a car can really drive on, from avenues to narrow streets.
- **Excluded:** footpaths, park interiors, stairs, parking lots, private/garden roads. Parks read as tree-lined areas from outside.
- **Cleanup:** remove tiny dead-end stubs (~20–30 m), soften awkward junctions, widen streets too narrow for a car. Some can stay moto/patpat-only.
- **Buildings:** only the street-facing facade is detailed; backs and courtyards stay cheap.
- **Shops:** use the OSM shop type where it exists; otherwise distribute by rule (ground floors of main streets, occasional shops on side streets).
- **Content density** (shops, NPCs, missions) concentrates on main and fun streets. Quiet streets stay simple but exist, so nobody's street is missing.
- **Empty land:** forests and fields without roads are dropped (horizon silhouette only). Some become short scenic drives (Belgrad forest, Bosphorus shore). Empty industrial zones become small, dense gameplay areas (oto sanayi, heavy-load jobs).
- **Fun tweaks** are allowed on top of reality: steeper hills, stair-street shortcuts for motos, tighter alleys.

**Pilot flow:** Beşiktaş generated (layers 1–2) → user drives and reviews screenshots → rules fixed and regenerated → signature list built (e.g. kartal statue and square, çarşı, iskele and ferry, Dolmabahçe silhouette, stadium without logos, Barbaros hill) → gameplay layer. Then a second neighbouring district to prove the seam between districts.

### 5.3 Missions (Dec 11 2026, D27)

| Layer | Share | What |
|---|---|---|
| Normal orders | ~70% | Procedural: shop type × package type × customer type × optional twist. Pay rises with risk (distance, fragile, urgent, passenger) |
| Twists | Some orders | Cheap and real: address change, customer not home (leave it with the kapıcı or a neighbour), "ekmek de alır mısın" extra stop, a basket lowered from a balcony, honk to call the customer down (too much honking and the neighbours shout) |
| Regulars | Now and then | 2–3 per city, with a home or shop, a voice set and a 3–5 visit arc shown on the order board with name and portrait ("aa, gene mi sen?"). The last visit opens a special mission |
| Special missions | 3–4 per city | Hand-made, with a cutscene. Sources: YOLDAŞ sulking and sabotaging, passenger vs YOLDAŞ, a regular's finale, real city life (no clichés) |
| Intercity orders | Rare | At most one per shift, never the first or last order, one of the three board choices, pays well. Three legs: city streets to the highway entrance (lies possible), the highway (forks, exit choices), the destination city. The first one appears in shift 2–3 as a small special |

**Every delivery** gets a small voiced moment (the customer at the door, one line). **Full cutscenes** only for regulars and specials: code-driven (no video), 3–6 s, skippable, built on ~5 shared templates (door, balcony and basket, shop front, inside the car, ...) with each scene as data.

**Map anchors** carry the content so the map is never regenerated for it: pickup shop fronts (main streets and tucked-away spots), drop-off doors (some with balconies or a kapıcı), cutscene spots (camera + character mark), regulars' homes and shops, crowd zones, fake-street candidates.

All mission content is data, so the partner can add it without code. Full lists (orders, twists, regulars, specials) are written in their own session.

> **As built (S6, Dec 15 2026):** the order generator, twists, voiced door moments, cutscene templates and regular and special frameworks are in for Beşiktaş, along with vehicle-specific jobs. Not yet seen live: the basket and kapıcı twists. Known issue: the door figure is hidden behind the delivery card.

### 5.4 NPCs (Dec 10 2026)

- **Fewer, smarter:** crowds follow places (çarşı, iskele, durak, meydan); side streets stay sparse. Crowd zones are map anchors, not random scatter. Also a perf win.
- **Simple behaviours:** walk to a goal, idle groups (çay, tavla, phone call), cross the road (sometimes jaywalking), react to the car (dodge, fall, get up angry, film you with a phone).
- **Archetypes:** model + bark set + behaviour. Shared ones (teyze, amca, genç, çocuk, esnaf) plus a few city-specific ones.
- **Barks:** 3–5 hit shouts per archetype and gender, rare pass-by lines with a cooldown, reactions to the horn and near misses. Roughly 8–10 lines per archetype.
- **Animation** is a separate asset task done in the NPC session (Tripo bases are an option).
- **As built (Dec 16 2026, D39):**
  - **Archetypes:** teyze, amca, esnaf, taraftar, oltacı. All come from Tripo bases sharing one retargeted walk/run/idle/fall set.
  - **Crowds:** about half the earlier count, only at the crowd zones and kept modest.
  - **Reactions:** never carry a pedestrian into the road in front of the car.
  - **Barks:** voiced with ElevenLabs; they are too quiet and will get louder.
- **As built (Dec 17 2026, D45), replacing the jaywalking and dodge ideas above:**
  - **Crossing:** only on painted zebras; cobbled streets without zebras have no crossings. Spots in crowd zones that fall on drivable road are removed at load.
  - **Reactions:** a pedestrian on the pavement flinches back toward the wall; one on a zebra runs to the nearest kerb. The fall-and-get-up on a hit stays.
  - **Count:** about 39 on desktop, 14 on mobile, 11 on mobile-low.
  - **Barks:** their own priority system, independent of YOLDAŞ (YOLDAŞ dips to 75% and the radio to 50% under an NPC line). One NPC speaks at a time; a line is never cut. Clips are preloaded. Full volume to ~12 m, half at ~35 m, silent at ~65 m. A near pass (≥20 km/h, ≤1.8 m) triggers a line as the car comes level.
  - **Traffic drivers:** every hit car speaks (about 40% of the shouts are one word). A rare pink "kadın sürücü" car, the first car of a shift, plays an owner-supplied clip (`public/audio/sfx/kadin_surucu.mp3`).

### 5.5 District character (original idea, kept)

Each district has its own **driving character** and its own **YOLDAŞ weakness**. Real candidates: historic peninsula → Fatih/Eminönü, coast → Beşiktaş/Sarıyer, plaza → Levent/Maslak, industrial → İkitelli/Hadımköy.

| # | District | Driving character | YOLDAŞ weakness |
|---|---|---|---|
| 1 | **Mahalle** (start) | Flat, grid-ish, calm | Classic: routes through buildings |
| 2 | **Historic Peninsula** | Hills, stairs, one-ways, narrow alleys | Thinks stairs are roads. Moto courier shines |
| 3 | **Coast / Bosphorus** | Bridges, car ferries, fog | Unbuilt bridges, "continue by ferry" |
| 4 | **Plaza & Gated Sites** | Multi-story car parks, ramps, rooftops | Vertical routes: "turn right on floor 3" |
| 5 | **Industrial / Construction** | Roads change during the shift, cranes | Map is always outdated |
| 6 | **Mountain & Village Road** | Dirt roads, goats, no signal | Loses signal and improvises |
| 7 | **YOLDAŞ HQ** (finale) | Delivery into the server room | Story finale |

**Procedural layer inside each district:** order locations, road works, closures, traffic density, events, time of day, weather.

---

## 6. Story

A thin thread, not a heavy script. Career = shifts + **3–4 hand-written story deliveries per district** (like the 8 prototype missions), mixed into shifts.

- **Chapter 1:** YOLDAŞ is new, eager, incompetent.
- **Middle:** The startup grows. Updates, ads, "AI integration." YOLDAŞ starts remembering the player's habits.
- **Late:** The company wants to replace YOLDAŞ with a "more efficient" model. The new model is flawless and soulless. For the first time the player misses the old, lying YOLDAŞ.
- **Finale:** Final delivery to HQ. "Fix the GPS" flips: do you fix it, or save it as it is?

Goal: a small emotional beat under the comedy. "I felt bad for a GPS" spreads further than "funny game."

### 6.1 YOLDAŞ Personality & Memory
Kept from the original idea: YOLDAŞ tracks a few player metrics and reacts.

```ts
type PlayerNavigationStats = {
  ignoredDirections: number;
  wrongTurns: number;
  collisions: number;
  recalculations: number;
  shortcutsTaken: number;
  driftChains: number;
  gpsTrust: number;
};
```

Moods: `neutral`, `confused`, `annoyed`, `sarcastic`, `passive_aggressive`, `helpful`, `deceptive`. Mood affects lines and lie probability.

---

## 7. Modes

| Mode | Description | Launch |
|---|---|---|
| **Career** | Shifts + story deliveries, district unlocks | v1 |
| **Mesai (quick shift)** | Standalone shift in any unlocked district | v1 |
| **Daily Route** | Same seed for everyone, one attempt, share card, daily leaderboard | v1 |
| **Free Drive / Night Shift** | No goals, drift and explore | v1 |
| **Navigator (2P online)** | See §11 | v1.5 |
| **Courier Race (4–8P)** | See §11 | Later |

### 7.1 Daily Route Share Card
```
Maps From Hell #142 🚗
Trusted YOLDAŞ: 11 times
Hit a building: 4
Drift: 18,450
Time: 2:31
🟩🟥🟥🟩🟨🟥
```

---

## 8. First 60 Seconds (FTUE)

- **No menu.** The game opens with the player already in the car, engine running.
- YOLDAŞ: "Hello! Your first delivery: the kebab shop. Continue straight."
- Around second 40, the player drives into a building. "Recalculating…"
- The idea is understood before the first minute ends.
- Name entry, menus, and garage appear **after** the first delivery.

> **Dec 11 2026 (D33):** before the first shift, a short (~30–45 s), skippable, code-driven intro cinematic narrated in YOLDAŞ's voice: who YOLDAŞ is, the company, who you are. Doubles as reel material. The first shift then teaches by doing, no text walls: a lie with a loud tell (already in code), her mood shifting the first time the player ignores her, a one-line explanation at the first card pick.

---

## 9. Retention (why come back)

1. **Daily Route** — shareable, one shot per day.
2. **Shift variety** — update combos, orders, events.
3. **Unlock chain** — districts, vehicles, YOLDAŞ versions.
4. **Malfunction Collection** — every malfunction type and rare line is logged ("47/120 malfunctions discovered"). Finding new jokes becomes a goal instead of jokes wearing out.
5. **Weekly Update** — one global YOLDAŞ modifier for everyone each week ("v4.2: now speaks in rhyme"). Live-game feel with minimal content cost.
6. **Courier Rank** — Intern → Courier → Senior → "Knows the city without GPS."
7. **Drift leaderboards** per district.

> **Dec 11 2026 (D32), demo focus:** every finished shift adds rank points by its stars. Rank unlocks new perk and update cards into the run pool (run builds and persistent progress feed each other), makes new vehicles purchasable, and sometimes gives a cosmetic. Money buys vehicles, cosmetics and repairs. Collections: malfunctions and regulars' stories ("3/9 hikâye"). No extra currency. Daily Route and Weekly Update come after the demo. Replay drive comes mostly from earning money and buying vehicles, so the economy must make that feel reachable (see §18.1 B).

---

## 10. Vehicles

Vehicles change **play style**, not just stats. Each opens different parts of the districts.

| Vehicle | What it changes |
|---|---|
| **Classic sedan** (Şahin/Doğan-like, start) | Balanced, RWD, drift king |
| **Moto courier** | Stairs and narrow alleys, shortcut master. Flies on impact, can't carry fragile |
| **Dolmuş** | 4–5 passengers at once, all giving different directions |
| **Panel van** | Carries many packages, heavy, gets stuck in alleys |
| **Tractor** | Drives through parks and fields, slow. YOLDAŞ doesn't count it as a car |
| **Startup EV** | Silent, fast, runs out of charge, constantly updating. YOLDAŞ's cousin |
| **Ambulance** (late) | Traffic clears, but YOLDAŞ enters panic mode |

All vehicles need **accessory sockets** (spoiler, rims, mirror ornament, dashboard item, rear window) for cosmetics.

> **Dec 11 2026 (D31):** the demo ships **8 vehicles**, more through updates. Buying vehicles is a main replay driver, so each must feel clearly different (handling, sound, character), never a recolour. Draft list: moto, patpat, cheap old sedan, enişte minivan (Doblo-like), taxi, panel van, domestic electric SUV (Togg-like), hot hatch, expensive muscle car. Recognisable silhouettes with our own names: no real brand names, logos or exact designs. Models come from Tripo and are finished in Blender: separate wheels, a separate paint material, the cosmetic sockets, LOD, collider, handling tuning. Traffic cars follow the same style rules. The final list is set in the vehicle session.

> **Dec 16 2026 (D37), as built:**
> - **The 8 vehicles:** sedan (start car), moto (delivery scooter with a box), minivan (Doblo-like), panel van, taxi (Istanbul taxi, TAKSİ sign, checker stripe), hot hatch, electric SUV (no gears, no exhaust), and a classic muscle car. Pat-pat was dropped because it was boring to drive.
> - **Cargo:** `cargoTier` sets what each can carry: moto 0; sedan, taxi, hatch and muscle 1; minivan and esuv 2; van 3.
> - **Jobs:** vehicle-specific jobs on the order board (S6, 17 jobs) make buying a vehicle matter.
> - **Purchase:** vehicles are bought with money and also need a courier rank.
> - **Handling:** easy and fun across the board; ESP holds the road and handbrake drifts stay controllable.
> - **Models (v3):** from Google Flow multi-view concept sheets → Tripo H3.5 HD multiview (Ultra Mesh, high polycount, 4K) → minimal Blender processing (`assets/raw/vehicles/remake/finish_min.py`).
>   - The Blender step only scales, decimates gently to ~80k tris, keeps Tripo's texture, splits the paint into a luminance map, and separates the wheels and sockets.
>   - Each model is ~1 MB.
>   - Look: good-looking, not chunky or toy-like; each rear is distinct.
> - **Status:** the owner is lukewarm on v3, but vehicles are closed for the demo. Revisit after the demo metrics.
> - **Accessories:** must fit every vehicle, through the per-vehicle sockets `socket_roof/mirror/rear/horn`.

---

## 11. Online (phased)

| Phase | Content | Cost |
|---|---|---|
| **A** | Anonymous account, leaderboards, Daily Route, **ghost cars** (other players' routes as translucent cars) | Very low |
| **B — Navigator** ⭐ | 2 players via room code. One drives, the other **is YOLDAŞ**. The navigator sees only YOLDAŞ's map — **which is also wrong**, so the navigator is deceived too. Commands are sent via buttons and spoken in YOLDAŞ's voice. Optional **Traitor** variant: navigator scores when the driver crashes | Medium; 2-player netcode is manageable |
| **C — Courier Race** | 4–8 players, same order, each player's YOLDAŞ lies differently. Sabotage: send an "update" to a rival's YOLDAŞ | High; empty lobbies kill games without a player base |

Navigator mode is the viral feature (streamers, friend groups on Discord). It is the first online feature after single-player is proven.

---

## 12. Cosmetics

Built on Turkish car culture:
- **Rear window stickers** — "Kaderimde yol var" and friends; custom text (filtered).
- **Mirror ornaments** — nazar boncuğu, tespih, pine air freshener, fuzzy dice (physics-driven swing).
- **Dashboard** — bobblehead dog, dancing figure.
- **License plate** — custom text.
- **Horns** — melodic horns, wedding horn, "La Cucaracha."
- **Paint, rims, spoilers, decals.**
- **Drift** — tire smoke color, tire marks, drift sound.
- **YOLDAŞ voice packs & phone cases** — passive-aggressive teyze, motivational coach, conspiracy theorist, hungover YOLDAŞ. The most valuable cosmetic, because it is also content.

> **As built (Dec 17 2026, D47):** the garage is a full-screen 3D stage ("Usta Rıza's workshop") with orbit and zoom; any cosmetic can be tried on the car before buying. Mirror charms are hidden behind the opaque glass of the current vehicle models, so the garage shows them in a small "inside view" box.

---

## 13. Monetization

- **All gameplay free.** Most cosmetics earnable in-game.
- **No** energy systems, loot boxes, or pay-to-win.
- **Rewarded ads on portals**, in-theme: "Call a tow truck: watch an ad," "Try YOLDAŞ Premium for one shift."
- **Continue via rewarded ad** — once per shift, unranked (§4.2).
- **Ad-Free Pack** — one-time purchase: removes ads, and the once-per-shift continue becomes free. Targets exactly the player who doesn't want ads, without selling an advantage.
- **Supporter Pack** — one-time small purchase: exclusive voice pack, exclusive vehicle, name in credits.
- **Steam (later)** — paid full version; web acts as the demo. Most likely the main revenue source for this genre.

---

## 14. Tech Stack (proposed)

| Layer | Choice | Why |
|---|---|---|
| Build | Vite + TypeScript | Fast, static output |
| 3D | Three.js (current), **not** React Three Fiber | Hot game loop; React reconciliation adds complexity without benefit |
| UI | Plain DOM + TS (Preact/Svelte if needed) | Menus, garage, HUD |
| Physics | Rapier (`@dimforge/rapier3d-compat`) for bodies/collisions; custom arcade tire model | Vertical gameplay (stairs, ramps, roofs), flips, drift |
| Assets | glTF + meshopt/Draco, KTX2 textures | Lazy-load heavy content |
| Audio | Separate .ogg/.mp3 files, lazy-loaded, Web Audio | No base64 embedding |
| Backend (phase A) | Cloudflare Workers + D1, or Supabase | Leaderboards, Daily Route |
| Multiplayer (phase B+) | Colyseus or PartyKit / Durable Objects | Room-based sessions |
| Testing | Keep the prototype's autopilot approach (bot that trusts YOLDAŞ blindly + bot that drives the true shortest path) | Proven, valuable |
| Hosting | Cloudflare Workers Static Assets (D51); itch.io + web portals; Steam via Tauri/Electron later | |

---

## 15. Art Pipeline (proposed)

**Direction:** stylized low-poly, strong lighting and color. Most of the perceived quality comes from **light, palette, and post-processing**, not model detail.

1. **Lookdev first.** One street block with boxes only: lighting, palette, fog, tone mapping, AO, light bloom. Lock the look before producing assets.
2. **One palette, one material.** All models share a small gradient palette texture. Mixed-source assets look like one world; draw calls stay low.
3. **Buildings = modular kit + code assembly.** Wall, window, balcony, shopfront, awning, door modules; code composes them per building footprint.
4. **Turkish props sell the place:** AC units, satellite dishes, laundry lines, hanging signs, bakkal crates, apartment name lists, simit carts. Built in Blender (can be driven via Blender MCP).
5. **Roads generated in code** from the road graph: curves, slopes, stairs, ramps. No grid-locked road kits.
6. **District editor = Blender.** Layout is built in Blender; spawn points, fake roads, and shortcuts are named empties exported via glTF and read by the game.
7. **Vehicles are hero assets.** CC0 base + customization, or commissioned from an artist. Modular with accessory sockets. The one place worth spending money.
8. **Generic props** from CC0 kits (Kenney, KayKit, Quaternius, Poly Pizza), recolored to the palette. Check licenses of any paid pack (web builds expose files).
9. **UI and marketing visuals** (HUD, menus, garage, logo, store pages) via Claude Design.

**As built (Dec 23 2026, D53).** The city's houses, shops, name boards, street props and ground are the painted kit in `tools/map/kit3`: modules generated in Python, light baked in Blender, one atlas for buildings and one for the 27 shop trades, wall colour per house. The placer (`place.py`) turns the map's layout into it by rules: colours of neighbours differ, trades don't repeat, doors and shop fronts stay free. Landmarks stay hand-made. How to rebuild: [VISUAL_PASS.md](VISUAL_PASS.md).

---

## 16. v1 Launch Scope

- 2 districts: **Mahalle** + **Historic Peninsula**
- Career chapter 1, Mesai, Daily Route, Free Drive
- Drift system with leaderboards
- 4 vehicles, ~40 cosmetics
- Online phase A: leaderboards + ghosts
- English + Turkish

**v1.5:** Navigator mode. **After:** further districts shipped as updates ("YOLDAŞ v2.0 is out" doubles as marketing).

---

## 17. Roadmap

| Step | Goal | Exit criterion |
|---|---|---|
| 1. Tech demo | Lookdev block + drift physics | It looks good and driving is fun with no goals |
| 2. Core loop | One district, orders, YOLDAŞ lies/tells, compliance multiplier | Intersection decisions feel meaningful |
| 3. Mesai | Updates, order board, shift end, payout | A shift is fun to replay |
| 4. Playtest | 5–10 **strangers** (friends don't count) | **Do they come back the next day?** |
| 5. Juice & sharing | Clip button (last 10s + YOLDAŞ subtitle), Daily Route card, audio/visual polish | Clips are postable as-is |
| 6. v1 content | Second district, story ch.1, vehicles, cosmetics, EN+TR | v1 scope complete |
| 7. Launch | itch.io → Reddit (r/WebGames, r/playmygame, r/IndieGaming, Turkish subs) → portals | |
| 8. Data-driven | Navigator mode, Steam page, voice packs | |

**Don't list:** no multiplayer, economy balancing, or large asset work before step 4 passes. The rule is no longer "is it funny?" but **"is it played a second time?"**

---

## 18. Open Questions

### 18.1 Design agenda (next clean session, as of Dec 8 2026)

**Status Dec 11 2026:** topic A was reopened and settled as the Türkiye mashup (D22–D24, §5.0). Topic C's core is set (YOLDAŞ v2 §2.7, tone §1.1, NPCs §5.4), and so are mission layers (§5.3), run builds (§4.1.1) and navigation UI (§2.8). Later the same day: city scope and build order (D30), vehicles (D31), progression (D32), FTUE intro (D33), drift (D34), language (D35) and story timing (D36). The logic-level design talk is done. Other notes: the radio gets 3–5 new songs; city ambience and voice production happen in the audio session (ElevenLabs, voice director design already approved); traffic follows the Dec 3 decisions plus highway traffic and, later, a jam system. Economy numbers (the harshness fix below) are tuned during implementation. Detailed lists (cards, orders, regulars, lines) and asset work (vehicles, NPC models, Tripo) go to their own sessions. The bullets below are the Dec 8 agenda, kept for the items not yet covered.

Each topic below is debated, then written into this doc. Sections not updated yet still describe the older plan.

**B — Game loop and economy**
- Economy is too harsh. Timers are ~1 min for 0.4 km, and repair bills wipe out each shift. A new player earns ₺0 in 3 shifts, so the garage is out of reach. A suggested fix is on the table: double the timers for the first 3 orders, make repairs free in shift 1, pay for the tutorial, and keep one cosmetic affordable after a single shift.
- Mission types and their mix (D21): generic slot jobs, district specials and cross-district jobs.
- Delivery-point cutscenes, where the player gets out of the car: which mission types use them.
- Fast travel (D20): ferry, metrobüs, bridges.
- Progression and reasons to come back. Retention systems themselves come last.
- Overall fun review. The playtest score was 5/10.

**C — YOLDAŞ and humour**
- The lies are either too obvious, or a newcomer never notices them at all.
- The lie mechanic is not taught in the tutorial; today it is explained only in the pause menu.
- NPC interactions and funny moments.
- Clippable easter eggs.
- Small absurd random events.
- Istanbul ambience sounds. Anything religious, such as ezan-like ambience, needs a separate decision.

**E — Release and growth**
- Platforms: web, Android, iOS. The competitor is iOS-only.
- Partner reels and the "your neighbourhood is in the game" hook.
- Release prep: two Draco decoders are bundled, the JS bundle is 5.9 MB, and the map is ~17.5 MB.
- Final name (EN and TR).

**D — Visuals and feel**
- Pedestrians need a full rework: animation, look and behaviour.
- Moto courier behaviour in traffic.
- Camera preset: default or `?cam=c`.
- Vehicle model quality.

### 18.2 Performance (closed Dec 9 2026, in main since Dec 10)

The perf trade-offs once listed here were settled by the graphics tiers rather than one global choice: low/medium/high per platform with adaptive quality inside the tier (`src/quality.ts`), a first-launch graphics setup, an fps cap (30/60/unlimited, default 60), a clip recorder toggle (on by default on desktop, off on mobile), lighter tree crowns and a cached sun shadow. Perf is not reopened unless a concrete bug shows up. The tiers table, QA notes and known non-issues are in `C:\PROJECTS\_backup_maps-from-hell_2026-12-08_preperf\handoff\HANDOFF.md` (top section).

### 18.3 Older open questions

- Final public name (EN + TR).
- Visual reference board for lookdev.
- Voice production: better TTS vs. voice actors; EN voices needed.
- Currency naming and economy numbers.
- Full YOLDAŞ Update list and balancing rules for Mesai.
- New repo vs. this repo.
