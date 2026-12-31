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
| D33 | FTUE opens with a short, voiced, code-driven intro cinematic (YOLDAŞ narrates), then the learn-by-doing first shift (see §8) | ✅ Built; the five-beat version is live since Dec 29 2026 |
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
| D49 | **Analytics:** PostHog (EU), cookieless with no consent banner, so the first screen is the game. A lasting random number in the browser's storage ties one player's visits together; no name, no IP. Accepted without asking for consent because this is a demo: revisit before the store version | ✅ Live since Dec 29 2026 |
| D50 | **Pre-demo order:** district and garage first, then the intro cinematic, then the YOLDAŞ line rewrite (owner rewrites the list: more absurd, funnier, ruder), then release prep and a mobile perf pass. **After the demo:** small absurd random events, story. **Not needed now:** a traffic jam system, fast travel (the map is not big enough). **Dropped:** fishing pier railings, moto courier behaviour | ✅ Decided (Dec 17 2026) |
| D51 | **Hosting:** the web build is served by Cloudflare Workers Static Assets (free plan: static requests and transfer cost nothing), built from `main` on push. Vercel Hobby is retired: it was hitting its request limits in testing, pauses the site when they are exceeded, and forbids commercial use. The owner buys a domain for it. `npm run build` packs voice clips (3 packs by tier) and tile JSON, and cache rules live in `public/_headers` | ✅ Decided (Dec 20 2026) |
| D52 | **Shift pace after the Dec 20 playtest:** a shift is **10 minutes** (13 → 9 on Dec 20 felt too short, 10 on Dec 21) with ~5 deliveries. Orders are a little longer, never forced: short cards drop off 500–950 m away and pickups come from the nearer half of the shops, so a delivery has more junctions for lies (lie chance per delivery back up to 35 % → 60 % over the shift). Vehicle prices +15 %; the first vehicle stays ~2 shifts away. YOLDAŞ can reach Küplere binmiş in two deliberately defiant deliveries (heat cap per delivery 55, slower cooling). **Eased slightly the same evening** (she got angry a bit too easily): heat cap per delivery 45, ignoring her call +10 (+13 from the second time in a delivery), dodging a lie +5, cooling 1/25 per s on her route. Scripted run of defiant deliveries from a calm start: ignoring every call still reaches Küplere binmiş in 2, ignoring two calls in three in 2–3 (median 3), half in ~3; a player who ignores ~15 % of calls ends a 5-delivery shift there 4 % of the time (was 17 %) | ✅ Decided (Dec 21 2026) |
| D53 | **Visual language: the pilot street, everywhere.** The hand-painted look of the Yanıkkapı pilot (style bible) is final for the whole map: warm painted facades, brick pavements, cobbled side streets, avenues stay asphalt. Houses come from a painted kit, not one by one. Every trade has its own window, goods and interior; no trade twice side by side, few tea houses (see §15) | ✅ Decided and built (Dec 23 2026) |
| D54 | **Title menu fits one screen:** start shift, daily route, free drive, garage and "More"; everything else (card guide, how it works, settings, language, install) sits behind "More". No scrolling at any size | ✅ Decided and built (Dec 23 2026) |
| D55 | **Core design v3.** One goal: from an intern who depends on YOLDAŞ to a courier who does not need her. A week of 3-5 shifts with an income target; reaching it brings a promotion, a raise and a real power (see §2.0). Replaces the star-based ranks of D32 | ✅ Decided and built (Dec 28 2026) |
| D56 | **Lies are about money and pure chance.** The tip is shown in lira, a believed lie puts half of it into YOLDAŞ's safe, a lie seen through brings some back. No lie quota, no certain clue, no on-screen lie hint, no extra button while driving. Replaces the trust multiplier and the lie budget of D25 | ✅ Decided and built (Dec 28 2026) |
| D57 | **YOLDAŞ updates and courier cards are split.** She gets a new update every shift (30 listed, up to 3 stacked in a week, one per group); the player picks cards at the start of a shift, keeps them for the week and unlocks new ones by rank (17 listed). Replaces the mixed card pick of D26 | ✅ Decided and built (Dec 28 2026) |
| D58 | **Money buys vehicles and visible parts**, no rank lock. Prices go up; the exact numbers are tuned by playing | ✅ Decided and built (Dec 28 2026) |
| D59 | **Every job has something of its own** (eggs break, the cake slides, a parrot repeats her directions), sweet and never harsh, shown with one small drawing next to the tip | ✅ Decided and built (Dec 28 2026) |
| D60 | **Demo on the web, store version in Unity.** The demo has every system of §2.0 and 19 YOLDAŞ updates; the voice-heavy updates, ramps, the sea scene and two jobs wait for the full game. Play's closed test may run on the web build while the Unity version is made | ✅ Decided and built (Dec 28 2026) |
| D60 | **Scope.** The demo is today's game with all of §2.0: 19 shifts from intern to the final cutscene, not a cut-down trial. The full game adds more İstanbul districts, districts of İzmir and Ankara, more cards, updates, jobs and voices, and purchases | ✅ Decided (Dec 28 2026) |
| D61 | **Fun wave (§2.0.11).** Opening lie into a painted wall, no honest stretch over a minute, overtime, resume, a navigation that can turn round, paid drifting, the shift told as a story, a daily streak. Core mechanics unchanged | ✅ Decided and built (Dec 29 2026) |
| D62 | **Replay wave (§2.0.12).** Rematch, a dare a shift, rare encounters, orders that remember, a daily track, a Daily Route per weekday. Core mechanics and weekly targets unchanged | 🟡 Built (Dec 30 2026), waits for the owner's test |
| D63 | **The daily track builds a car (§2.0.12).** Seven days turn a scrapyard wreck into a supercar that no money buys. Replaces the first track (small cash, a free repair, a vehicle for one shift), which was not worth coming back for and never went live | 🟡 Game logic built (Dec 30 2026), waits for the owner's test |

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

### 2.0 Core design v3 (Dec 26-28 2026, CURRENT)

> Settled with the owner in one long talk. **Built and live since Dec 28 2026**, except what D60 leaves to the full game. The new intro and the screen guide followed on Dec 29 (§8). Where this section and an older one disagree, this one wins.
> Direction, not hard rules: it changes when a better idea comes up, and all numbers get tuned by playing.
> Marks: [ok] agreed, [for now] agreed until something better.

#### The whole in one breath

You start as an intern who depends on YOLDAŞ and work your way up to a courier who does not need her.
"Your navigation lies to you and steals your money, and you try to become good enough not to need it."

Why the change: the old game had no goal. Every shift restarted from zero, cards ran out before they mattered, rank was a silent counter.

#### Scope: what the demo is

- [ok] **The demo is today's game with everything in §2.0**: five weeks, at most 19 shifts if no week is missed, from intern to the final cutscene. It is not a cut-down trial.
- [ok] **The full game** adds: several more İstanbul districts, some districts of İzmir and Ankara, more cards, updates, jobs and voice lines, and purchases.
- [ok] **Moved from the demo to the full game (Dec 28):** the 11 updates that need a lot of voicing (influencer, horoscope, documentary, overly polite, arabesk, bleep, gossip, dolmuş, early bird, clock directions, compass), ramps, the sea scene, the drummer and rooster jobs. The demo ships 19 updates: the 14 that exist plus confessor, scenic, wedding convoys, battery 5 % and night shift. Every system in §2.0 is in the demo.
- [ok] Playing must never feel repetitive: updates, jobs, cards and lines are chosen so that shift 10 does not feel like shift 3.
- [ok] The player must always feel what each thing is for (rank, money, vehicles, parts, cards). Our social media videos explain it too.

#### 2.0.1 Lies and money

- [ok] No extra button while driving. The steering wheel is the answer: take her road or take another.
- [ok] Lying is the heart of the game and is felt from the very first shift. No kind of lie waits for a rank.
- [ok] Lies must cost something. The tip is shown in lira and grows with every right turn. It replaces the x1-x4 trust multiplier.
- [for now] Fall for a lie: half of the tip goes into YOLDAŞ's safe ("Komisyonumu aldım canım", angry: "Enayi parası, cebe!").
  - Why she does it: the app is a startup's product and this is how it earns. A background idea, it does not have to be said in the game.
- [for now] See through it: the tip grows and about 20 lira comes back from the safe, if it holds any.
- [for now] Ignore her when she was right: the tip drops a little and she gets angrier.
- [ok] Bends with only one way change neither tip nor mood.
- [ok] Seeing through any kind of lie is always a win, never a loss (today dodging a self-serving detour lowers trust: that must go).
- [ok] The on-screen hint "Bu bir yalan olabilir" goes away completely.
- [ok] No lie quota, only chance, never right before the door. About 1 call in 6 is a lie, 3.5 per delivery on average, sometimes 0, sometimes 7 (raised by the owner on Dec 28, it was 1 in 8).
- [ok] Catching a lie must not be easy: no clue is ever certain.
  - The target arrow: honest calls also go against it (streets wind).
  - The shaking voice: about 1 in 3 lies and 1 in 10 honest calls. May be dropped if it does not work.
  - Measured odds: no clue 9 % a lie, one clue 40-49 %, both together about 75 %.
  - Goal: a careful player catches about half of the lies, a new one about a third.
- Dropped: the "Yalancı!" button, the "Yemin et!" power, a different lying habit each week.

- [ok] One tip number, moved by two things: YOLDAŞ (right turns add about 5 lira, a believed lie takes half into the safe) and the load (a few lira per damage, at most 20 in total, this money does not go into the safe).
- [ok] Never two losses for one event: when YOLDAŞ's closed road also damages the load, only her cut is taken; the damage still shows and the customer still comments.
- [ok] The tip must not be farmed by driving around: it has a maximum, and circling must earn nothing.
  - [ok] A turn only pays when it brings the player closer to the door than ever before in this job. The tip tops out at 120 lira. Being late still lowers it, as today.
- [ok] The safe stays visible in a corner while driving. The tip takes the place of today's trust multiplier, no new box. One explanation at a time, gone after two seconds.
- [ok] How a lie ended is shown beside the tip, never over the road: "Yalanı yuttun!" / "Yalanı yakaladın!", a coin flies between tip and safe, the safe's figure runs up or down with a small coin sound. A phone shows only the short words.

Example (eggs, job 150, tip starts at 40): 4 right turns 60; own crash into a taxi, 3 eggs gone, 54; fooled into a wall, 2 more eggs gone, 27 (27 in the safe); 4 right turns 47; lie seen through 72 (7 left in the safe). Total 222, 25 of 30 eggs.

#### 2.0.2 Mood

- [ok] Voice and lines stay as they are: flirty when calm, slang when angry, swearing when furious. This is a big part of the fun.
- [ok] Mood has only a small effect on play. It is separate from the updates.
- [ok] It changes the kind of lie, not the number or the money: calm means longer ways and now and then a real shortcut, angry means closed roads more often.
  - Angry and no closed road ahead: she may pull the player one street aside first and send them into one from there.
- [ok] Not listening when she was right makes her angrier; listening and delivering on time calm her down.
  - An honest call ignored +8 (another within 8 s does not count), a call followed -2, only -1 while furious, on time -8, cancelled +10. Levels at 25 / 50 / 75.
  - Catching a lie never angers her, and one doubt within 12 s after her own lie is free.
  - So: five or six wrong turns in a shift leave her calm, never listening makes her furious in about 2.5 minutes, and calming down from there takes about 3 minutes of listening. One good turn must not end it.
- [for now] The put-on voices (auntie, rhyming) drop when she is angry: she shouts in her own voice and goes back to the act once calm. Full voice packs per mood are for the store version.
- [for now] Some mornings she starts angry over her own trouble and says why ("Biri bana tek yıldız vermiş, sen misin lan?"). Today a player who obeys never sees her angry.
- [ok] Many more lines for falling for a lie and seeing through one, per mood. The owner edits the list before voicing.

#### 2.0.3 The week

- [ok] A week is at most 3-5 shifts with one target: money earned that week. Spending does not lower it, money in YOLDAŞ's safe does not count.

| Week | Shifts | Target (lira) |
|---|---|---|
| 1 | 3 | 2,000 |
| 2 | 3 | 2,700 |
| 3 | 4 | 3,700 |
| 4 | 4 | 4,400 |
| 5 | 5 | 6,000 |

- [ok] Target reached: the week ends with that shift, however early. Promotion, a raise on every job (about +15 % per rank), and everything in the safe is yours. Story visits left over come first in the next week.
- [for now] Week 5 always runs its five shifts: Eleni's visits and finale have to come before the final scene. Whoever reaches its target with shifts left gets a bet from YOLDAŞ: keep the pace of the shifts so far to the week's end and she pays 500 out of her own pocket, with a title on the last card. Losing it costs nothing.
- [ok] Target missed: you keep your money and play the week again, with the target 15 % lower until it is reached (the cut does not add up).
- [for now] The safe carries over when the target is missed.
- [ok] The car is towed: the shift ends early, which can cost the week's target. One continue per shift stays, free today, for an ad in the final version.
- [ok] Each week belongs to one regular: three visits, then the finale. Order: Nermin, Rıza, Sinan, Kemal, Eleni (all exist and are voiced).
- [for now] The finale is not a choice on the board: it is the fixed first job of the next week.
- The balance of pay per shift against the target matters most; the owner stressed it.

- [ok] The first shift: her first lie, one easy update, the first card, the first visit to Nermin Teyze, and enough money at the end for the first vehicle part.

#### 2.0.4 Ranks

| Rank | Besides the raise | Status |
|---|---|---|
| Çaylak | Minimap while driving: streets only, no route. It never lies and never gives a lie away | [ok] |
| Kurye | Carry one card into the next week | [ok] |
| Kıdemli Kurye | Two orders at once | [ok] |
| Sokakların Kurdu | One "big job" on the board every shift: hard, pays about three times | [for now] |
| YOLDAŞ'a Muhtaç Değil | Final cutscene, the demo ends | [for now] |

- [ok] After the finale, weeks go on with a rising target, +12 % a week up to 8,400 (week 8) and flat from there: the raise stops at the last rank, and in careerSim the average player still reaches it in about nine tries out of ten.
- [ok] Vehicles have no rank lock.

#### 2.0.5 YOLDAŞ updates (the best idea so far, says the owner)

- [ok] Every shift opens with a new update that the player does not choose. The player's own cards are only the player's powers.
- [ok] The update is random, but it must not repeat: one that was already seen comes back only after the others had their turn. The demo has 19 shifts and the list has 30, so a player can finish it without seeing one twice.
- [ok] They stack inside the week: 1, 2, then at most 3. Reset with the new week.
  - [for now] From the fourth shift of a week the oldest one leaves when the new one comes, and the update screen names it.
- [ok] They must fit together: at most one per group, plus a list of forbidden pairs. The assistant writes the rules once the list is set.
  - Speech: silent, rhyming, teyze voice
  - Direction: left and right swapped
  - Lies: how she lies (never "no lies at all")
  - Road and business: heavy traffic, ads, sponsor
- [ok] Each one must be felt. Test: not noticed within 30 seconds means it is out. The shift opens with an update screen on the phone and her first line in the new state.
- Dropped for now: updates raising the pay.
- [ok] The agreed list, 30 for now, more later (14 exist today, marked *):
  - Speech: rhyming*, silent*, beta voice*, teyze voice*, crowdsourced*; new: influencer ("Arkadaşlar selam, sağa dönüyoruz."), horoscope ("Başaklar bugün sola dönmesin."), documentary ("Genç kurye, doğal ortamında sağa yöneliyor."), overly polite, arabesk (old-fashioned, sorrowful; the voicing must be right), bleep (harmless words bleeped like swearing), gossip, dolmuş ("Sağdan kaptan, inecek var.")
  - Directions: left-right swapped*, 1987 map*, confidence meter*, premium trial*; new: early bird ("Sağ, sol, yine sol. Aklında tut."), clock directions, compass
  - Lies: AI, twice the lies*, merge, two voices*; new: confessor ("Yalandı o bu arada."), scenic (her lies are always the long way)
  - Road and screen: sponsored route* (a different shop every shift), fullscreen ad*, live traffic*; new: wedding convoys, battery 5 % (the target arrow flickers), night shift
- [for now] Premium trial (one perfect minute) and merge (one of the two voices is honest) keep a short or partial honesty; no update may make her fully honest.
- [ok] The new ones need a lot of voicing: every speech update needs its own recordings of the directions. The owner edits the lines first.
- [ok] Gossip: written stories told through a shift. They must not repeat and must not clash with stacked updates.
- Dropped: honesty patch (a YOLDAŞ who never lies breaks the game), door number, leaked build, speedrun, drift analytics, passenger rating, emotion engine; and the ideas battery-saving speech, uncle, pilot, soap opera, sleepy, corporate, rating, paranoid.

#### 2.0.6 Courier cards

- [ok] Few, strong, kept for the whole week. Cards nobody notices go.
- [ok] Picked at the start of a shift, after the day's update is shown: one of three. Nothing interrupts the driving.
- [ok] One in each shift, the first of the week too (3-5 per week): two picks in a row felt odd in play (Dec 28).
- [ok] Ranks unlock new cards, so a promotion is felt. The final game gets more cards.
- [ok] The list (17):
  - Mahalle Bilgisi: 2 closed roads shown in advance. Its stronger form Ezbere Bilirim: 5.
  - Yalan Avcısı: twice the money back from the safe when a lie is seen through.
  - Güven Kredisi: no cut for the first believed lie of each delivery.
  - Enayi Sigortası (new): the safe pays back double when the week's target is reached.
  - Duvar Koleksiyoncusu (new): every newly hit closed road pays.
  - Gönlünü Yap: calm YOLDAŞ gives real shortcuts more often.
  - Gözü Doymaz (new): the tip tops out at 200 instead of 120.
  - Son Sipariş (new): the last delivery of a shift pays double.
  - Pazarlıkçı: late tips melt half as fast. Tatlı Dil: more passengers, bigger tips.
  - Sağlam Koli, Kasko, Sanayi Tanıdığı: load safer, car safer, repairs half price.
  - Şahin Ruhu: drifts pay more. Its stronger form Dede Yadigârı Şahin: double.
  - Makasçı (new): passing traffic closely without touching pays.
- [for now] Unlocked by rank: Stajyer = Mahalle Bilgisi, Yalan Avcısı, Sağlam Koli, Kasko, Şahin Ruhu, Tatlı Dil, Pazarlıkçı. Çaylak = Güven Kredisi, Duvar Koleksiyoncusu, Sanayi Tanıdığı. Kurye = Enayi Sigortası, Makasçı, Gönlünü Yap. Kıdemli Kurye = Gözü Doymaz, Dede Yadigârı Şahin. Sokakların Kurdu = Son Sipariş, Ezbere Bilirim.
- [ok] The player must feel it: a rank screen shows what the next rank opens, perhaps partly hidden to stay mysterious. After a promotion the new cards are shown and the first pick of the week holds at least one of them.
- A stronger form is only offered while its base card is held and the rank allows it, and replaces it.
- Dropped: Vurdumduymaz, Korsan Harita (now a rank reward), Gaza Gelen, Egzoz Patlatma, Ödül Avcısı, Sesinden Tanırım, Esnaf Selamı, Teyze Ağı.

#### 2.0.7 Money, vehicles, parts

- [ok] Money buys vehicles, vehicles open better-paid jobs, those make the target easier. The game must show what everything is for.
- [ok] Vehicle parts for money (Earn to Die feeling): engine = speed, tyres = grip, body = toughness. 3 levels each, the first about 400 lira, affordable after the first shift.
- [ok] Each level adds about 2 % pay, a full vehicle 18 %.
- [ok] Parts must be visible: tyres and rims change, the exhaust gets louder and flames stronger. Bumpers later.
- [ok] Prices go up. Starting point, tuned by playing: moto 2,000, minivan 4,500, van 6,000, taxi 7,500, hatch 9,000, electric SUV 12,000, muscle 16,000.
- Rough pace: 19 shifts to the finale, about 29,000 lira, so 3-4 vehicles and a good part of the upgrades. Owning everything comes after the finale.
- [ok] The 17 vehicle jobs stay; they are the reason to buy a vehicle.

#### 2.0.8 Closed roads

- [ok] The layout stays the same for a whole week (today it changes every shift).
- [ok] A closed road you found stays on the map for that week, for everyone, without a card. The card "Mahalle Bilgisi" shows two more in advance.
- [ok] Obstacles must look natural and be a good crash. Painted fake walls are the best trick: from 4 spots to about 10, only the week's ones are up. Not every obstacle is a wall.
- [ok] Ramps: the car flies a little and lands on the road. The new map has none yet.
- [for now] The sea: at one or two spots on the shore, a 2-3 second scene, fishermen pull you out, no damage. It must not be visible beforehand. Can come later.

#### 2.0.9 Loads and jobs

- [ok] The same lie hurts in a different place depending on the load. Every job should feel like its own little story, so nothing repeats.
- [ok] Keep it sweet, never harsh or forced: no job ends with zero pay, one hit never destroys everything.
- [ok] The job's fare is always paid; the load only moves the tip. Losses have a floor and a limit per hit.

| Load | What it asks for | On screen |
|---|---|---|
| Eggs | Avoid hits: one hit breaks 2-5 of 30, at least 15 always survive | "24 of 30 eggs left" |
| Cake | Smooth turns: slides in sharp ones, settles when driven straight | The cake leans |
| Ice cream | Speed: keeps melting, never fully | The cone shrinks |
| Heavy load | Early braking: stops late, swings in turns | The load sways |
| Passenger | Patience (see "Passengers") | The face changes |

- [ok] The customer at the door reacts to what arrived (all fine / a bit battered / a mess), and YOLDAŞ comments on the load on the way.
- [ok] The vehicle bonuses (taxi: passengers, moto: food and urgent, van: heavy, ...) and the 17 vehicle jobs stay as they are. A few small moments may be added while building, shown to the owner first.

##### The soul of each job (agreed so far)

- [ok] Every job has one thing of its own: some about the tip, some funny, some about driving. Not everything is a problem or about money. Rework the existing jobs, add a few new ones.
- [ok] Eggs: hits break some, a counter falls, the tip shrinks.
- [ok] Tea glasses, vase: they clink all the way, the sound changes with each hit.
- [ok] Goldfish: YOLDAŞ names it and cannot let go at the door ("Güle güle Nurettin.").
- [ok] Watermelon: rolls from side to side with a thump; the player must feel it comes from the turns.
- [ok] Washing machine: starts its spin cycle and the car shakes; it must be clear that the machine does it.
- [ok] Döner, lahmacun: YOLDAŞ gets hungry ("Bir ısırık alsak anlamaz.").
- [ok] Parrot (new): repeats YOLDAŞ's directions and shouts wrong ones at the wrong moment ("Sustur şu tavuğu!").
- [ok] Night passenger: sleeps, YOLDAŞ whispers the way, a hit wakes him ("Geldik mi?").
- [for now] Angry cat growls or purrs with the driving. TV switches on and a match commentator describes the driving. Printer prints YOLDAŞ's secret notes on each hit.
- [ok] Cake: slides in sharp turns, settles when driven straight; if it slides too far, letters fall off the writing ("İyi ki doğ") and the customer reads it at the door. Wedding cake: the top tier falls.
- [ok] Ice cream: the cone shrinks as it melts and the tip slowly drops with it, never to zero.
- [ok] Bouquet: calm YOLDAŞ "Bana mı?", angry "Kim alır ki senden".
- [ok] Passengers: Kerem is in an online meeting and it hears YOLDAŞ swear; Nuri Dede gets younger with every drift; Steve shouts to stop and takes photos.
- [ok] New jobs besides the parrot: a drummer whose rhythm follows the speed, a rooster that answers the horn.
- Dropped for vehicle jobs: houses telling each other (Çarşı Turu), the owner riding on the sofa (Orta Boy Eşya).
- Dropped: the phone charger idea, the Maraş ice cream prank (needs its own animation).
- Dropped: YOLDAŞ never lying on medicine jobs. No job and no vehicle may change how often she lies: today the electric SUV and Sinan's proposal job do, both go. [for now] The electric SUV gets a "cousin discount" instead: she takes only half of her cut.

##### Passengers

- [ok] Patience: first a warning, then anger (the tip starts to drop), at the very end the passenger gets out: short scene, voiced. The ride up to there is paid, the shift goes on.
- [ok] Getting out must be rare and depend on the character; most only complain. Jobs must not keep ending halfway.
- [ok] Happy passengers: a slightly bigger tip and voiced happy reactions. They do not help against YOLDAŞ.

##### How a load is shown

- [ok] One small drawing of the load in a corner; whatever happens to the load is seen there. The tip stands next to it, with a short reason when it changes, plus a sound and a line from YOLDAŞ. No extra 3D models.
- [ok] The cause must always be clear (watermelon rolls against the turn; the washing machine announces its spin cycle).
- [ok] The screen must not look crowded: careful UI work.

#### 2.0.10 Not important now

- Daily Route. Old players' saves need no migration.

#### 2.0.11 Fun wave (Dec 29 2026)

> After a whole-game review: the look and the writing are strong, repetition and the first shift were the weak side. Where it disagrees with the sections above, this wins.

- [ok] **Opening lie:** the first real shift starts beside a painted wall and opens with one calm lie into it. Once per career; whoever drives on is paid as for any lie seen through.
- [ok] **Dry spell (owner's idea):** about 60 s of driving without a lie makes the next call a lie, only at a junction with a believable wrong road, never on a straight road or right before the door. The rest stays chance, about 1 call in 6.
- [for now] Where the next junction offers no believable wrong road, the dry spell ends with a longer detour, a closed road one street aside, the wrong door, or a "U dönüşü yap" for nothing (only where the car can turn; driving on sees through it).
- [ok] Caught, she answers: about 8 of 10 catches get a line, none twice within 3 minutes.
- [ok] A lying "straight on" is spoken, and so are honest ones where the junction is unclear.
- [ok] **Lines finish:** she starts nothing that cannot end before the next call; the arrow still shows at once.
- [ok] **Jokes are dosed:** in a voice update about 1 call in 3 is a joke, none twice within 3 minutes. The first shift's update is Teyze or Vicdan Beta.
- [ok] She starts angry in about a quarter of the shifts, and never listening makes her furious in about 2 minutes.
- [ok] **Navigation:** the phone draws the real junction and names the street when two exits share a word. She proposes a U-turn where the car can really turn and it clearly saves way. Ignoring it costs nothing.
- [ok] **Overtime:** a parcel aboard at the bell may still be delivered, 90 s at most, once per shift.
- [ok] **Resume:** an unfinished shift is saved and offered on the title; quitting loses nothing. Closing the page gains nothing either.
- [for now] **Style pays:** a clean corner drift about 8 lira, a near miss 2, at most 40 per order (cards raise it, delicate loads halve it). A landmark pays 25 once.
- [ok] **First minutes:** the first screen is the art and one button, graphics are set by themselves, the city picker is skipped while one city is open, guide boxes come when a thing first matters.
- [ok] **The slip tells a story:** the day's lie, what each card did, what waits tomorrow. The share card is built around one brag. A promotion is a short, skippable stage.
- [ok] **Daily streak:** one missed day a week is forgiven, a broken streak is never mentioned.
- [ok] The green medians on Barbaros are a bump, not a wall.
- [ok] **Shift hours:** a shift is always ten real minutes, but the part of the day it covers changes: long day about 10:00-24:00 (always the first shift), evening shift about 14:00-02:00, morning shift about 06:30-19:00, never the same twice in a row, each half an hour earlier or later at times. Light, traffic, crowds and her greetings follow the hour; the slip tells tomorrow's hours. The Night Shift update runs 21:00-07:00 and ends at sunrise.
- [for now] **Loan:** a week whose last shift ends at most 10 % short is reached after all if her safe covers the gap: she pays it out of the safe, grudgingly, and the player gets the rest.
- Not built on purpose: keeping part of a missed week's money (wait for real player numbers).
- [ok] The store version starts with the swear filter on. Since Dec 31 2026 the web version is always bleeped as well; a code given out in private lifts it.

#### 2.0.12 Replay wave (Dec 30 2026)

> So that every shift goes differently and tomorrow has a reason to come. Live since Dec 31 2026; numbers are first guesses from simulations, not from players.

- [for now] **Rematch:** she remembers the junctions where a dearer lie worked and has a word to say when the same trick comes up there again. Her lies and their odds do not change.
- [for now] **The day's dare (Günün iddiası):** one optional extra goal a shift out of 39, a few lira and a stamp. Three levels that follow how the player does; aims at about 6 done out of 10.
- [for now] **Encounters:** 24 rare small scenes on the road, at most one in a shift, none in about half of them.
- [for now] **Orders remember:** shops, items and customers of the last shifts step back, shifts begin at different places, every shift has two or three cutscenes, and in the second shift a new courier may try two orders at once a single time. The permanent right still comes with the rank.
- [for now] **Daily track:** a wreck from the scrapyard becomes a supercar, Aygır, in seven steps: shell, wheels, engine, paint (the player picks the colour), front bumper with the battering ram, extras, key. One step per calendar day with a finished shift or Daily Route; a missed day costs nothing. Every step also pays into the wallet (not towards the week's target), ₺1000 in all: 10-13 % of the first seven shifts. Afterwards a day brings the same money and one of the items that only come from here, then money only.
  - **Aygır** cannot be bought. The fastest and the best grip, but every hit hurts 25 % more, and no heavy parcels. The garage shows it as it stands, and any of its seven days on a click.
  - **Battering ram (Koçbaşı):** once won it stands under the garage's upgrades and can be put on and taken off; it works while it is on, on every own vehicle, not in the Daily Route: above 30 km/h a hit car flies up and out of the lane, tumbling, and the player drives on with 80-90 % of the speed (a minibus: 65-75 %); below that it is only shoved a little further. Hits on traffic cost 60 % less health. Nothing pushes the player's own car: it only loses less.
  - **Ferry horn:** a horn like the others in the garage, for every vehicle; it also stands on the roof while it is chosen.
  - The cutscenes have no music, only their sounds and voices.
- [for now] **Daily Route:** a programme per weekday, see §7.1. It leaves no trace in the career: not in the shift count, the records or her memory.
- [open] **Embarrassed YOLDAŞ** (many lies seen through in a row): proposed, not built.
- Known limit: the map has about 12 km of street, so after ten shifts nearly every road was driven before. Only a new district changes that.

#### Measured on the real map (rough simulation)

- A delivery has about 14 real junctions; at about 9 of them a wrong road exists.
- A closed road straight at a junction: about 1 per delivery, none in 37 % of deliveries. If she may first pull the player one street aside, 87 % of deliveries have at least one chance.
- Going against the target arrow: 16 % of honest calls, 50 % of closed-road lies, 77 % of wrong-open-road lies.
- Income estimate used: 1,150 lira per shift.

### 2.1 Compliance Multiplier

> Replaced by the lira tip and YOLDAŞ's safe (§2.0).

- Following a correct YOLDAŞ command raises the tip multiplier (x1 → x2 → x3 …).
- Ignoring a command resets it.
- **But YOLDAŞ sometimes lies.** Following a lie means a wall, a dead end, stairs, a lake.
- Every intersection is a small bet.

### 2.2 YOLDAŞ Tells (the skill ceiling)

> Changed in §2.0: no clue is ever certain.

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

> Lie budget, tells and the effect of mood are changed in §2.0; the mood voices stay.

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

> Changed in §2.0: updates come by themselves each morning and stack within a week; the player picks only courier cards, at the start of a shift.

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
> **Dec 30 2026, built:** every weekday has its own vehicle on loan, orders, hours, updates and cards (`src/game/dailyProgramme.ts`; a dated special week can replace days). Nothing personal counts: parts, rank, raise, wallet and YOLDAŞ's mood stay out. The shared link carries the route's number, date and result; a friend who opens it sees "geç bakalım". No server, no leaderboard. The card shows the route, the vehicle and the ₺ made, not the text below.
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

> **Dec 29 2026, as built and live. Where the list above disagrees, this wins:**
> - **Intro:** five voiced beats, skippable: who she is, a lie and what it costs, a lie caught, the top rank, off to the trial delivery. It only sets up who she is; no place names.
> - **Screen guide:** explains the screen in plain, short words, not in YOLDAŞ's voice. One part is lit at a time and it waits for a tap. Seven short chapters, each the first time its screen opens, so nothing comes all at once. It covers the HUD, settings, the clip recorder, the swear filter, the always-furious switch and where the map is. Skippable, and it can be opened again from the title menu ("Diğer → Ekran rehberi").

---

## 9. Retention (why come back)

> The main pull is now the week, its target and the promotion (§2.0). Ranks no longer come from stars.

1. **Daily Route** — shareable, one shot per day.
2. **Shift variety** — update combos, orders, events.
3. **Unlock chain** — districts, vehicles, YOLDAŞ versions.
4. **Malfunction Collection** — every malfunction type and rare line is logged ("47/120 malfunctions discovered"). Finding new jokes becomes a goal instead of jokes wearing out.
5. **Weekly Update** — one global YOLDAŞ modifier for everyone each week ("v4.2: now speaks in rhyme"). Live-game feel with minimal content cost.
6. **Courier Rank** — Intern → Courier → Senior → "Knows the city without GPS."
7. **Drift leaderboards** per district.

> **Dec 11 2026 (D32), demo focus:** every finished shift adds rank points by its stars. Rank unlocks new perk and update cards into the run pool (run builds and persistent progress feed each other), makes new vehicles purchasable, and sometimes gives a cosmetic. Money buys vehicles, cosmetics and repairs. Collections: malfunctions and regulars' stories ("3/9 hikâye"). No extra currency. Daily Route and Weekly Update come after the demo. Replay drive comes mostly from earning money and buying vehicles, so the economy must make that feel reachable (see §2.0).

---

## 10. Vehicles

> §2.0: vehicles cost only money (no rank lock), prices go up, and they get visible parts to buy.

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

> **Dec 30 2026 (D63):** a ninth vehicle, the supercar Aygır, only comes from the daily track (§2.0.12). The dealer shows it once it is won.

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

> Old. The demo and the full game are described in §2.0 "Scope" (D60).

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

### 18.1 Still open (Dec 29 2026)

The Dec 8 agenda that stood here is settled: economy, progression and lies in §2.0, missions in §5.3, NPCs in §5.4, how the lie is taught in §8. What is left:

- **After the demo:** small absurd random events, İstanbul ambience sounds (anything religious needs a separate decision), story.
- **Store version (Unity, D60):** which platforms come first, what the store build leaves out, whether swearing is sold as a pack.
- **English voices:** tourist Steve has his own recorded voice since Dec 31 2026; everybody else has no English voice-over (D35).

### 18.2 Performance (closed Dec 9 2026, in main since Dec 10)

The perf trade-offs once listed here were settled by the graphics tiers rather than one global choice: low/medium/high per platform with adaptive quality inside the tier (`src/quality.ts`), a first-launch graphics setup, an fps cap (30/60/unlimited, default 60), a clip recorder toggle (on by default on desktop, off on mobile), lighter tree crowns and a cached sun shadow. Perf is not reopened unless a concrete bug shows up. The tiers table, QA notes and known non-issues are in `C:\PROJECTS\_backup_maps-from-hell_2026-12-08_preperf\handoff\HANDOFF.md` (top section).

### 18.3 Older open questions

- Voice production for the store version: TTS or voice actors.
