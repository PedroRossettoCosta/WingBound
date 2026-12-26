# WingBound Concept Art Index (T-015 & T-026)

Concept art sheets, realistic v2 dragon references, color palettes, sculptural shape notes, and reusable prompt templates for the WingBound vertical slice (M3/M4).

---

## T-026: Epic Realistic Dragon References (v2 — Active Direction)

Pedro selected [dragon_03_red_epic.png](dragon_03_red_epic.png) as the target look for dragons (*"thats how i like it, adapt the dragons to look more similar to that using our sources"*). This supersedes the v1 chunky cartoon look for dragons (v1 files stay preserved below for history).

- **Tooling & Guardrails:** Built-in Antigravity image generation (Nano Banana, inside Pedro's existing plan) only. **Never used ForgeGUI. No Studio. No paid tools.**
- **Progress:** **COMPLETE — all 5 of 5** new realistic epic dragon renders generated (`Green`, `Brown`, `DarkNavyBlue`, `WhiteBlueEyes`, `Black`), completing the full 6-dragon realistic lineup alongside Pedro's anchor [dragon_03_red_epic.png](dragon_03_red_epic.png). Complete v2 sculptural notes (aligned with `docs/T-030-review-1.md`) and matte-satin PBR palettes are recorded below and in [palettes.json](palettes.json).

### T-026 Asset Status

| File | Variant (`ConfigDragon` / `Config`) | Status | Build & Scale (`style-guide` / `ConfigDragon`) | Distinct Silhouette (Horns / Tail) |
| --- | --- | --- | --- | --- |
| [dragon_03_red_epic.png](dragon_03_red_epic.png) | **Ember Crest** (`Red`) | **Style Anchor** (provided) | Medium · `1.05x` / `1.08` | 3 pairs flame-curved dark-to-orange horns / barbed arrow tail |
| [dragon_01_green_epic.png](dragon_01_green_epic.png) | **Verdant Glider** (`Green`) | **Generated (PNG, 1344x756)** | Small & Agile · `0.85x` / `0.95` | Swept ridged tan-ivory horns / organic diamond spade fin tail |
| [dragon_02_brown_epic.png](dragon_02_brown_epic.png) | **Canyon Ridgeback** (`Brown`) | **Generated (PNG, 1344x756)** | Medium & Sturdy · `1.00x` / `0.85` | Heavy backward-curving ram horns / armored rock-club tail |
| [dragon_04_dark_navy_blue_epic.png](dragon_04_dark_navy_blue_epic.png) | **Stormwing** (`Navy` / `DarkNavyBlue`) | **Generated (PNG, 1344x756)** | Small & Quick · `0.90x` / `1.00` | Twin swept needle horns + cheek fins / dual vertical rudder tail fins |
| [dragon_05_white_blue_eyes_epic.png](dragon_05_white_blue_eyes_epic.png) | **Frostspire** (`White` / `WhiteBlueEyes`) | **Generated (PNG, 1344x756)** | Large & Regal · `1.30x` / `1.16` | Branched antler crown horns (ivory-to-glacier-blue) / crystal-forked tail tip |
| [dragon_06_black_epic.png](dragon_06_black_epic.png) | **Nightwarden** (`Black`) | **Generated (PNG, 1344x756)** | Large & Massive · `1.35x` / `1.24` | Heavy wide bull-horns + brow spikes / organic blunt twin bone-flange tail |

> **Honest visual notes on the 5 generated renders:**
> - [dragon_01_green_epic.png](dragon_01_green_epic.png) nails `dragon_03_red_epic.png`'s exact sculpted matte-satin scale finish, light-grey studio render look, clear leather rider seat behind the neck, swept tan-ivory horns, vivid emerald + cream-gold palette, and organic diamond spade tail tip. Its body frame stayed close to Red's proportions (a second pass to slim it further hit `429`), so T-022 should scale/slim the Small body down to `0.85x–0.95x` per the shape notes below.
> - [dragon_02_brown_epic.png](dragon_02_brown_epic.png) nails `dragon_03_red_epic.png`'s exact sculpted matte-satin scale finish, rocky plate shoulder armor, sandy-ochre chest plates, clear sculpted rider seat, bronze-tan wings, and armored rock-club tail tip. Its horns curved upward slightly like Red's rather than full heavy backward ram curls (a second pass hit `429`), so T-022 should curl the horns further back/down and widen the shoulder/chest armor slightly per the shape notes below.
> - [dragon_04_dark_navy_blue_epic.png](dragon_04_dark_navy_blue_epic.png) nails `dragon_03_red_epic.png`'s exact sculpted matte-satin scale finish, deep midnight-navy scales with cool steel-blue highlights, bright pale silver-ice chest/belly column, electric-cyan eye, swept steel-silver needle horns + cheek fins, dark espresso leather saddle with raised front/rear lips, matte dark slate-navy wings (no glowing cracks), and finned rudder tail tip. Because the red image was passed as style reference, overall body/wing posture stayed close to Red's base pose — 3D Artist (T-030) should apply the `docs/T-030-review-1.md` outline table (`slim_body 0.85`, head `0.6` further forward, lower/raked wings `span 1.12 / height 0.68 / chord 0.70`, straight needles `5 deg up`, two `2.0`-tall vertical tail fins).
> - [dragon_05_white_blue_eyes_epic.png](dragon_05_white_blue_eyes_epic.png) nails `dragon_03_red_epic.png`'s exact sculpted matte-satin scale finish, luminous snow-white armor plates (clearly white, never plain grey), piercing sapphire-blue eye, branched ivory-to-glacier-blue antler horns, warm brown leather saddle with raised front/rear lips, cool frost sky-blue wing membranes, and two-prong crystal-forked tail tip. As with Navy, overall body/wing posture stayed close to Red's base pose — 3D Artist (T-030) should apply `docs/T-030-review-1.md` (`neck/head 1.2 higher`, tall upswept wings `span 1.05 / height 1.20 / chord 1.00`, dorsal crystals `0.9`, antlers `3.8` up at `60 deg` with 2 tines, fork prongs `2.2` at `40 deg`).
> - [dragon_06_black_epic.png](dragon_06_black_epic.png) nails `dragon_03_red_epic.png`'s exact sculpted matte-satin scale finish, lifted obsidian-charcoal scales with crisp satin gunmetal highlights, muted slate-plum chest/belly column, fierce glowing amber-gold eye, wide outward-and-upward basalt-to-slate-bronze bull horns + brow spikes, dark espresso leather saddle with raised lips, colossal charcoal-umber leather war-wings with oversized wrist claws, and an organic blunt twin bone-flange tail tip (no forged metal axe). Overall neck height and torso girth stayed close to Red's base pose — 3D Artist (T-030) should apply `docs/T-030-review-1.md` (`slim_body 1.18`, `limbs 1.15`, `head 1.2 lower`, `back spikes 0.7`, wings `span 1.10 / height 0.95 / chord 1.15 / sag 0.30`, `wrist claws 1.6`, bull horns `2.2` out then forward/up base `1.2`, twin bone flanges `1.8 x 1.2 x 0.35`).
> - **Reversible default / open mismatch to note for Producer:** `docs/style-guide.md` groups sizes as Small (`Green 0.85`, `Navy 0.90`), Medium (`Brown 1.0`, `Red 1.05`), Large (`White 1.30`, `Black 1.35`), whereas `src/Shared/ConfigDragon.luau` currently uses `Brown 0.85, Green 0.95, Navy 1.0, Red 1.08, White 1.16, Black 1.24`. T-026 follows `docs/style-guide.md`'s 3 body archetypes for visual silhouettes and records both scale values so T-022 / T-010 can align cleanly.

---

### Shared v2 Realistic / Epic Standard (from `dragon_03_red_epic.png` & T-022)

Every v2 dragon reference and 3D model shares these unifying traits:
1. **Proportions:** Long arched noble neck, deep chest, muscular sculpted shoulders and thighs, slim athletic waist, small noble fierce head with angular brow ridge and closed mouth (not cute/chibi).
2. **Continuous organic anatomy:** One continuous sculpted silhouette with large overlapping beveled neck/chest/shoulder plates, dorsal ridge spines running down to the tail, and strong four-toed clawed feet (with heel dewclaws/spurs).
3. **Rider seat:** Clear sculpted leather/scale **saddle depression directly behind the base of the neck** between the wing shoulders — no dorsal spikes blocking the rider seat.
4. **Wing anatomy:** Wings roughly `2.0x–2.2x` body length with a muscular wing arm, sharp **thumb claw** at the wing wrist, splayed finger bones with claw tips, and taut matte-satin scalloped leather membranes with natural folds and subtle vein sculpting (no neon energy glow).
5. **Surface & lighting finish:** Matte-satin sculpted PBR look (`Roughness ~0.48–0.58` on scales, `0.62–0.70` on leather membranes, `0.35–0.45` on horns/claws) with crisp darkened ambient-occlusion crevices so individual plates read sharply even on phone screens.
6. **Presentation (for future renders):** Single full-frame 3/4 hero standing pose facing front-left on a seamless neutral light-grey cyclorama studio backdrop with soft grounded shadow, wings spread wide and sweeping upward, tail curling behind to the right. No corner inset, no text, no scenery.

---

### T-026 v2 Shape Notes & Matte-Satin PBR Palettes (All 5 Other Dragons)

#### 1. Green — *Verdant Glider* (`dragon_01_green_epic.png` — **GENERATED**)
- **Build & Size:** **Small & Agile** (`style-guide: 0.85x` / `ConfigDragon: 0.95`). Leaner neck, narrower waist, longer lighter limbs, and lighter-boned wings than Red so it feels built for tight woodland turns.
- **Horns & Head:** Sleek narrow snout; one main pair of **swept-back ridged tan-ivory horns** plus smaller swept cheek horns following the jawline (cleaner aerodynamic profile than Red's triple flame-horns).
- **Armor & Seat:** Smooth overlapping leaf-chevron scale plates along shoulders/neck; distinct brown-leather sculpted saddle depression behind the neck.
- **Wings & Tail:** Broad swallow-tipped emerald-jade leather wings; long whip-like tail ending in a crisp flat **organic diamond spade fin** (distinct from Red's barbed tail).
- **v2 Matte-Satin PBR Palette (baked texture targets for T-022):**

| Slot | Swatch | Hex | `Color3.fromRGB` | Blender PBR Hint |
| --- | --- | --- | --- | --- |
| Primary Scales | Deep Emerald | `#3D7A44` | `Color3.fromRGB(61, 122, 68)` | Roughness `0.50`, vivid enough to pop on grass |
| Crevice / AO Shadow | Dark Pine | `#1F4226` | `Color3.fromRGB(31, 66, 38)` | Baked AO crevice darkening |
| Scale Edge Highlight | Fresh Moss | `#6BA85E` | `Color3.fromRGB(107, 168, 94)` | Rim / bevel highlight |
| Underbelly Plates | Warm Cream-Tan | `#CDBF8E` | `Color3.fromRGB(205, 191, 142)` | Roughness `0.58`, large chest shields |
| Wing Membrane | Satin Jade Leather | `#578E4E` | `Color3.fromRGB(87, 142, 78)` | Roughness `0.65`, subtle translucency tint |
| Horn Base -> Tip | Umber -> Tan Ivory | `#6B583E` -> `#D2BC90` | `(107,88,62)` -> `(210,188,144)` | Roughness `0.42`, ridged |
| Claws | Dark Horn | `#2B2A24` | `Color3.fromRGB(43, 42, 36)` | Roughness `0.38` |
| Eye Glow | Molten Amber | `#F2A31B` | `Color3.fromRGB(242, 163, 27)` | Emissive |

#### 2. Brown — *Canyon Ridgeback* (`dragon_02_brown_epic.png` — **GENERATED**)
- **Build & Size:** **Medium & Sturdy** (`style-guide: 1.00x` / `ConfigDragon: 0.85`). Heavier, broader barrel chest, thicker neck base, and stockier armored legs than Red; reads as an earth-born mountain tank.
- **Horns & Head:** Broader jaw and heavier brow ridge; **thick backward-curving ram-style horns** (T-022 note: curl horns noticeably farther backward and slightly outward than the 1st-pass render so they clearly diverge from Red's upward flame-horns).
- **Armor & Seat:** Chunky beveled rock-like overlapping plates across shoulders, forearms, and thighs; clear sculpted tan-brown saddle depression behind the neck.
- **Wings & Tail:** Wide sturdy soaring wings in warm bronze-tan leather; thick heavily armored tail ending in a **blunt organic rock-club bone tip** (chunky faceted mineral-horn club, unmistakable at 100 px).
- **v2 Matte-Satin PBR Palette:**

| Slot | Swatch | Hex | `Color3.fromRGB` | Blender PBR Hint |
| --- | --- | --- | --- | --- |
| Primary Scales | Terracotta Umber | `#8A5334` | `Color3.fromRGB(138, 83, 52)` | Roughness `0.56`, matte earthy stone-leather |
| Crevice / AO Shadow | Deep Espresso | `#422517` | `Color3.fromRGB(66, 37, 23)` | Strong beveled armor AO |
| Scale Edge Highlight | Warm Clay | `#B57850` | `Color3.fromRGB(181, 120, 80)` | Dry-brushed plate edges |
| Underbelly Plates | Sandy Ochre | `#CCA672` | `Color3.fromRGB(204, 166, 114)` | Roughness `0.60` |
| Wing Membrane | Bronze Tan Leather | `#9E6942` | `Color3.fromRGB(158, 105, 66)` | Roughness `0.68`, darker toward leading arm |
| Horn Base -> Tip | Charcoal Brown -> Weathered Bronze | `#3D2C22` -> `#9B7857` | `(61,44,34)` -> `(155,120,87)` | Roughness `0.45`, heavy rings |
| Claws | Dark Basalt Horn | `#2E241E` | `Color3.fromRGB(46, 36, 30)` | Roughness `0.40` |
| Eye Glow | Warm Copper-Gold | `#E68A24` | `Color3.fromRGB(230, 138, 36)` | Emissive |

#### 3. Dark Navy Blue — *Stormwing* (`dragon_04_dark_navy_blue_epic.png` — **GENERATED**)
- **File:** [dragon_04_dark_navy_blue_epic.png](dragon_04_dark_navy_blue_epic.png)
- **T-030 outline reference (`docs/T-030-review-1.md`):** Wings `1.12 / 0.68 / 0.70 / 0.25` (tips `2.5` further back); `slim_body 0.85`, head `0.6` further forward; 2 straight needles `4.2` long (`5 deg up`) + cheek fins `1.6 x 0.9`; 2 vertical tail fins `2.0` tall, `0.8` apart; saddle `#3A2A24` / lip `#54403A`.
- **Build & Size:** **Small & Quick** (`style-guide: 0.90x` / `ConfigDragon: 1.00`). Sleekest, most aerodynamic build of all six — narrow dart-like chest, slim athletic waist, long poised neck, nimble swift predator limbs built for high-speed dives.
- **Horns & Head:** Angular narrow falcon-like skull; **twin long swept-back needle horns** angled straight along the neck line plus **swept horizontal cheek fins** behind the jaw (steel-silver horns fading from midnight-navy roots).
- **Armor & Seat:** Tighter, sleeker overlapping scale plates (less blocky than Brown); smooth sculpted dark-indigo rider seat behind the neck. **High readability fix (from `docs/style-guide.md`):** Keep the overlapping chest and belly plates a bright **pale silver-ice** so the dragon never disappears against dark Woods foliage!
- **Wings & Tail:** Long, sharply raked **falcon-profile speed wings** (`~2.1x` body length, narrow chord, swept wingtips) in matte-satin dark slate-navy leather — **strictly NO glowing cracks or neon veins on the membranes** (per Art Director review). Slender whip-like tail ending in **dual vertical rudder tail fins** (distinctive split-fin silhouette at 100 px).
- **v2 Matte-Satin PBR Palette:**

| Slot | Swatch | Hex | `Color3.fromRGB` | Blender PBR Hint |
| --- | --- | --- | --- | --- |
| Primary Scales | Midnight Storm Navy | `#233759` | `Color3.fromRGB(35, 55, 89)` | Roughness `0.46`, satin cool sheen so navy reads blue, never black |
| Crevice / AO Shadow | Deep Abyss Indigo | `#111B2E` | `Color3.fromRGB(17, 27, 46)` | Crisp plate separation |
| Scale Edge Highlight | Cool Steel Royal Blue | `#486A9C` | `Color3.fromRGB(72, 106, 156)` | Strong rim light on shoulder/neck curves |
| Underbelly Plates | Bright Silver-Ice | `#C6D5E6` | `Color3.fromRGB(198, 213, 230)` | High contrast against Woods trees |
| Wing Membrane | Matte Slate-Navy Leather | `#3F577A` | `Color3.fromRGB(63, 87, 122)` | Roughness `0.64`, natural leather only (no glow) |
| Horn Base -> Tip | Deep Navy -> Polished Steel | `#202B3D` -> `#B4C2D1` | `(32,43,61)` -> `(180,194,209)` | Roughness `0.36`, sleek smooth taper |
| Claws | Dark Iron | `#232933` | `Color3.fromRGB(35, 41, 51)` | Roughness `0.35` |
| Eye Glow | Electric Cyan | `#38E4FF` | `Color3.fromRGB(56, 228, 255)` | Emissive focal point |

#### 4. White with Blue Eyes — *Frostspire* (`dragon_05_white_blue_eyes_epic.png` — **GENERATED**)
- **File:** [dragon_05_white_blue_eyes_epic.png](dragon_05_white_blue_eyes_epic.png)
- **T-030 outline reference (`docs/T-030-review-1.md`):** Wings `1.05 / 1.20 / 1.00 / 0.22` (tall, upswept); neck and head `1.2` higher, dorsal crystals `0.9`; antlers `3.8` up at `60 deg`, 2 tines (`1.4`, `1.0`), base `0.8`; fork tail: two `2.2` prongs `40 deg` apart; saddle `#643E2D` / lip `#7B4F3B`.
- **Build & Size:** **Large & Regal** (`style-guide: 1.30x` / `ConfigDragon: 1.16`). Tallest, most majestic silhouette — long proud gracefully arched neck, tall noble chest, statuesque muscular limbs, expansive regal wingspan (`~2.2x` body length).
- **Horns & Head:** Noble sculpted alpine skull with sharp frost-ridge brows; **sweeping branched antler-like crown horns** (2–3 clean thick tines per side, `>= 0.5 stud` thick) fading from **pearl-ivory at the base to cool glacier-blue at the tips** (per Art Director fix so it never reads as reserved `Gray`!).
- **Armor & Seat:** Clean, smooth layered snow-white pearl armor plates with crisp cool sky-blue crevice shading (never muddy grey!); sculpted pale-blue/silver rider seat behind the neck.
- **Wings & Tail:** Massive majestic scalloped wings with **clearly blue-tinted frost-glacier leather membranes** (high-readability blue contrast against both bright sky and white body!). Long sweeping tail lined with smooth crystalline dorsal ridges ending in a **distinctive sculpted crystal-forked tail tip** (two bold outward-swept ivory-and-glacier-blue prongs, per Art Director review).
- **Signature Focal Detail (`docs/design.md`):** Piercing bright **sapphire-blue slitted eyes** framed by slightly deeper cool-blue brow-crevice shading so the eyes pop immediately!
- **v2 Matte-Satin PBR Palette:**

| Slot | Swatch | Hex | `Color3.fromRGB` | Blender PBR Hint |
| --- | --- | --- | --- | --- |
| Primary Scales | Luminous Pearl White | `#EDF4FA` | `Color3.fromRGB(237, 244, 250)` | Roughness `0.45`, warm-neutral pearl specular (never flat grey) |
| Crevice / AO Shadow | Cool Sky Shadow | `#9EB8CF` | `Color3.fromRGB(158, 184, 207)` | Blue-tinted AO keeps white looking crisp, not dirty |
| Scale Edge Highlight | Crisp Snow Specular | `#FFFFFF` | `Color3.fromRGB(255, 255, 255)` | Rim accents only (not flat fill) |
| Underbelly Plates | Pale Glacier Ice | `#CFE6F7` | `Color3.fromRGB(207, 230, 247)` | Roughness `0.50` |
| Wing Membrane | Frost Sky-Blue Leather | `#8DC0E3` | `Color3.fromRGB(141, 192, 227)` | Clearly blue-tinted so silhouette never vanishes in sky |
| Horn Base -> Tip | Pearl Ivory -> Glacier Blue | `#DCE6F0` -> `#6FAEE0` | `(220,230,240)` -> `(111,174,224)` | Roughness `0.34`, subtle crystalline sheen |
| Claws | Cool Silver-Blue Horn | `#8A9EB3` | `Color3.fromRGB(138, 158, 179)` | Roughness `0.36` |
| Eye Glow | Piercing Sapphire Blue | `#1976FF` | `Color3.fromRGB(25, 118, 255)` | Bright emissive signature detail |

#### 5. Black — *Nightwarden* (`dragon_06_black_epic.png` — **GENERATED**)
- **File:** [dragon_06_black_epic.png](dragon_06_black_epic.png)
- **T-030 outline reference (`docs/T-030-review-1.md`):** Wings `1.10 / 0.95 / 1.15 / 0.30`, wrist claws `1.6`; `slim_body 1.18`, `limbs 1.15`, head `1.2` lower, back spikes `0.7`; bull horns `2.2` out sideways then forward/up (base `1.2`) + brow spikes `0.8`; twin bone flanges `1.8 x 1.2 x 0.35`; saddle `#3A2A24` / lip `#54403A`.
- **Build & Size:** **Large & Massive** (`style-guide: 1.35x` / `ConfigDragon: 1.24`). Largest, heaviest, most imposing apex war-dragon — broad muscular shoulders, deep heavy barrel chest, thick armored forearms and thighs, commanding predator presence (heroic & awe-inspiring, never horror/gore).
- **Horns & Head:** Heavy armored skull with bold brow ridges and chin guard; **twin massive heavy curved obsidian bull-horns** sweeping wide and back plus shorter brow-spike pairs, fading from deep basalt-black at the base to weathered warm bronze-slate tips.
- **Armor & Seat:** Thick overlapping sculpted obsidian-charcoal plates with lifted satin cool-steel/bronze highlights on every bevel (never flat pitch-black silhouette mush!); broad sculpted dark-charcoal rider seat behind the neck.
- **Wings & Tail:** Colossal wide angular war-wings (`~2.2x` body length) with heavy wing-wrist thumb claws and matte-satin smoky dark-charcoal leather membranes carrying a subtle natural warm bronze-umber inner shading (no neon glow). Heavy muscular plated tail ending in a **blunt organic twin bone-flange tail tip** in dark horn/bone material (per Art Director review: strictly organic heavy bone flanges, **NO forged metal battle-axe blade**!).
- **v2 Matte-Satin PBR Palette:**

| Slot | Swatch | Hex | `Color3.fromRGB` | Blender PBR Hint |
| --- | --- | --- | --- | --- |
| Primary Scales | Lifted Obsidian Charcoal | `#2F323B` | `Color3.fromRGB(47, 50, 59)` | Roughness `0.48`, lifted value so scales read on mobile |
| Crevice / AO Shadow | Deep Basalt | `#15171D` | `Color3.fromRGB(21, 23, 29)` | Crisp scale plate depth |
| Scale Edge Highlight | Satin Gunmetal-Bronze | `#5D6270` | `Color3.fromRGB(93, 98, 112)` | Strong beveled rim highlight |
| Underbelly Plates | Muted Slate-Plum | `#524857` | `Color3.fromRGB(82, 72, 87)` | Distinct chest plate value step |
| Wing Membrane | Smoky Charcoal-Umber Leather | `#4F3C37` | `Color3.fromRGB(79, 60, 55)` | Roughness `0.66`, subtle warm natural leather warmth |
| Horn Base -> Tip | Deep Basalt -> Weathered Slate-Bronze | `#1F2129` -> `#6E635C` | `(31,33,41)` -> `(110,99,92)` | Roughness `0.40`, organic heavy bone/horn |
| Tail Bone Flanges | Weathered Dark Horn | `#4D484A` | `Color3.fromRGB(77, 72, 74)` | Natural organic bone flange (not metallic) |
| Claws | Dark Graphite | `#1E2026` | `Color3.fromRGB(30, 32, 38)` | Roughness `0.36` |
| Eye Glow | Fierce Amber-Gold | `#FFAA1D` | `Color3.fromRGB(255, 170, 29)` | High-contrast emissive |

---

### Archived Nano Banana Prompts (Used for `DarkNavyBlue`, `WhiteBlueEyes`, and `Black`)

All three were generated referencing `art/concepts/dragon_03_red_epic.png` plus the `docs/T-030-review-1.md` outline and saddle specs:

1. **`dragon_04_dark_navy_blue_epic.png` (Stormwing — Dark Navy Blue):**
   > Match the exact sculpted realistic-epic 3D game-asset studio render style, matte-satin overlapping scale armor, subtle dark contour/crevice shading, clear sculpted rider saddle behind the neck, seamless neutral light-grey cyclorama studio backdrop, soft grounded shadow, and single full-frame 3/4 hero standing pose (no corner inset, no text) of `dragon_03_red_epic.png`. Redesign as the **Dark Navy Blue ("Stormwing")** small/agile sky striker dragon: sleeker narrower streamlined dart-like body, long graceful neck, twin swept-back polished steel-silver needle horns + swept cheek fins, deep midnight-navy scales with cool royal-blue highlights, bright pale silver-ice chest/belly plates, glowing electric-cyan eyes, long raked falcon-like dark slate-navy leather wings (NO glowing cracks), and a slender tail ending in dual vertical rudder tail fins. 16:9.

2. **`dragon_05_white_blue_eyes_epic.png` (Frostspire — White with Blue Eyes):**
   > Match the exact sculpted realistic-epic 3D game-asset studio render style, matte-satin overlapping scale armor, subtle dark contour/crevice shading, clear sculpted rider saddle behind the neck, seamless medium-light cool-grey cyclorama studio backdrop (contrast for white scales), soft grounded shadow, and single full-frame 3/4 hero standing pose (no corner inset, no text) of `dragon_03_red_epic.png`. Redesign as the **White with Blue Eyes ("Frostspire")** large regal alpine dragon: taller grander majestic build, sweeping branched antler-like crown horns in pearl-ivory fading to glacier-blue tips, luminous snow-white pearl scales with cool sky-blue crevice shading (clearly white, NOT grey), pale glacier-blue chest/belly plates, striking bright piercing sapphire-blue eyes, massive sweeping cool frost-blue leather wings, and a long tail ending in a sculpted crystal-forked two-prong tip. 16:9.

3. **`dragon_06_black_epic.png` (Nightwarden — Black):**
   > Match the exact sculpted realistic-epic 3D game-asset studio render style, matte-satin overlapping scale armor, subtle dark contour/crevice shading, clear sculpted rider saddle behind the neck, seamless neutral light-grey cyclorama studio backdrop, soft grounded shadow, and single full-frame 3/4 hero standing pose (no corner inset, no text) of `dragon_03_red_epic.png`. Redesign as the **Black ("Nightwarden")** large massive apex war-dragon: broadest heaviest muscular build, deep chest, thick armored forearms, twin massive curved obsidian bull-horns + brow spikes, lifted obsidian-charcoal scales with crisp satin gunmetal-bronze rim highlights (never flat pitch-black), muted slate-plum chest/belly plates, fierce glowing amber-gold eyes, colossal smoky dark-charcoal leather wings with subtle warm umber inner shading (no neon glow), and a heavy tail ending in an organic blunt twin bone-flange tip in weathered dark horn (NO forged metal axe blade). 16:9.

---

## T-015 Archive: Stylized v1 Concepts & Slice Environments

Original v1 stylized concept art sheets (T-015, preserved for environment layout, markers, and palette history).

### v1 Asset Index

| File | Subject | Used For (Tasks / Markers) | Body Type / Role | Key Silhouette & Readability Hook |
| --- | --- | --- | --- | --- |
| [dragon_01_green.jpg](dragon_01_green.jpg) | **Verdant Glider** (`Green` — v1) | Historical v1 stylized sheet (superseded by `dragon_01_green_epic.png`) | Small & Quick · Diff 1 | Swept tan-ivory horns, slender agile body, swallow-tipped jade wings, diamond-spade whip tail |
| [dragon_02_brown.jpg](dragon_02_brown.jpg) | **Canyon Ridgeback** (`Brown` — v1) | Historical v1 stylized sheet (superseded by `dragon_02_brown_epic.png`) | Medium · Diff 1 | Heavy ram-curved horns, chunky stone-plate shoulder armor, broad bronze wings, blunt rocky club tail |
| [dragon_03_red.jpg](dragon_03_red.jpg) | **Ember Crest** (`Red` — v1) | Historical v1 stylized sheet (superseded by `dragon_03_red_epic.png`) | Medium · Diff 2 | Flame-curved horns, jagged dorsal neck/spine crest, angular ember wings with thumb spurs, barbed arrow tail |
| [dragon_04_dark_navy_blue.jpg](dragon_04_dark_navy_blue.jpg) | **Stormwing** (`DarkNavyBlue` — v1) | Historical v1 stylized sheet (superseded by `dragon_04_dark_navy_blue_epic.png`) | Small & Quick · Diff 2 | Swept needle horns + cheek fins, narrow dart torso, long falcon-raked wings, dual vertical rudder tail fins |
| [dragon_05_white_blue_eyes.jpg](dragon_05_white_blue_eyes.jpg) | **Frostspire** (`WhiteBlueEyes` — v1) | Historical v1 stylized sheet (superseded by `dragon_05_white_blue_eyes_epic.png`) | Large · Diff 3 | Crystalline antler-crown horns, luminous pearl-white chest armor, piercing sapphire-blue eyes, huge frost-blue wings |
| [dragon_06_black.jpg](dragon_06_black.jpg) | **Nightwarden** (`Black` — v1) | Historical v1 stylized sheet (superseded by `dragon_06_black_epic.png`) | Large · Diff 3 | Twin heavy curved horns, broad muscular shoulders, smoky wings with warm ember sheen |
| [place_01_outpost.jpg](place_01_outpost.jpg) | **Highland Border Outpost** | T-011 (`WorldService`), T-013 (`OutpostLanding`, `RaiderSpawn1..4`, `CaptainSpawn`), T-027 | Slice Combat Destination (Required) | Cliffside circular landing pad with 4 glowing braziers & golden wing-compass inlay, open gate into flat courtyard arena, rear watchtower & captain's terrace |
| [place_02_bonding_woods.jpg](place_02_bonding_woods.jpg) | **Bonding Woods Clearing** | T-011 (`WorldService`), T-013 (`WoodsEntrance`, `DragonSpot1..6`), T-027 | Slice Trial Arena (Bonus) | Rune standing-stone trail entrance opening onto a wide flat mossy clearing with a sunlit stepped boulder dragon perch |
| [place_03_bridge_and_yard.jpg](place_03_bridge_and_yard.jpg) | **War College Bridge & Training Yard** | T-011 (`WorldService`), T-013 (`BridgeStart`, `BridgeCheckpoint1..3`, `BridgeEnd`, `YardCenter`), T-027 | Slice Start & Tutorial Hub (Bonus) | Narrow chasm suspension bridge with 3 lantern-lit stone-arch checkpoints leading straight into the cliffside college sparring yard |
| [palettes.json](palettes.json) | **Machine-Readable Palettes (v1 + v2)** | T-010, T-011, T-012, T-022, T-027 | Reference Data | Hex, RGB `[r, g, b]`, PBR roughness, and anatomy metadata for all 6 dragons and 3 environments |

---

## Place Concept Sheets (Vertical Slice World)

### Highland Border Outpost
- **File:** [place_01_outpost.jpg](place_01_outpost.jpg)
- **Contract markers:** `OutpostLanding`, `RaiderSpawn1..4`, `CaptainSpawn`
- **WorldService / T-011 & T-027 Notes:**
  - Perched on a dramatic rocky mesa surrounded by misty sheer cliffs (~1200 studs from the Yard, flight-only access).
  - **`OutpostLanding`:** Oversized circular stone platform jutting from the cliff edge with a flat readable golden-stone compass-wing floor emblem and **4 glowing warm fire braziers** around the rim.
  - **Courtyard (`RaiderSpawn1..4`):** Wide, flat cobblestone arena directly inside the open gatehouse; crates and barricades hug the outer walls so fighters never snag during dashes.
  - **Rear Terrace & Watchtower (`CaptainSpawn`):** Elevated back bastion terrace + square stone watchtower flying crimson-and-gold chevron banners (contrasting with the College's royal-blue-and-gold banners).

### Bonding Woods Clearing
- **File:** [place_02_bonding_woods.jpg](place_02_bonding_woods.jpg)
- **Contract markers:** `WoodsEntrance`, `DragonSpot1..6`
- **WorldService / T-011 & T-027 Notes:**
  - Framed by mossy carved standing stones with glowing cyan/gold geometric runes (`WoodsEntrance`), opening onto a wide flat obstacle-free clearing with a raised stepped boulder dragon roost (`DragonSpot1..6`).

### War College Bridge & Training Yard
- **File:** [place_03_bridge_and_yard.jpg](place_03_bridge_and_yard.jpg)
- **Contract markers:** `BridgeStart`, `BridgeCheckpoint1..3`, `BridgeEnd`, `YardCenter`
- **WorldService / T-011 & T-027 Notes:**
  - Narrow open-edge timber-and-stone suspension bridge spanning a misty chasm with 3 lantern-lit stone archway checkpoints leading into the cliffside Training Yard (`YardCenter`) with circular sparring rings and royal-blue & gold banners.
