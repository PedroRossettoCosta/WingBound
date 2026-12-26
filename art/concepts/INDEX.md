# WingBound Concept Art Index (T-015)

Original concept art sheets, color palettes, silhouette guides, and reusable prompt templates for the WingBound vertical slice (M3/M4).

- **Generated with:** Built-in Antigravity image generation (Nano Banana, inside Pedro's existing Google AI Pro plan — zero extra spend).
- **Target aesthetic:** Stylized, kid-friendly, mobile-first Roblox fantasy (chunky readable shapes, crisp silhouette contrast at phone scale, vibrant sunlit daylight, zero gore, original IP only).
- **Scope:** All 6 playable MVP dragon color variants from `docs/design.md` (excluding `Gray`, which is reserved for future corrupted/dark-wielder content) plus the Border Outpost and 2 bonus vertical-slice environments (`Bridge -> Yard -> Woods -> Outpost`).

> **Reversible defaults logged here (no Pedro sign-off assumed):**
> 1. Working species names (`Verdant Glider`, `Canyon Ridgeback`, `Ember Crest`, `Stormwing`, `Frostspire`, `Nightwarden`) are original placeholders — rename freely.
> 2. Six dragon colors are paired evenly across T-012's 3 body types (2 Small/Quick, 2 Medium, 2 Large) and `docs/slice-contract.md`'s difficulties 1–3 (2 each).
> 3. Exact RGB palettes and horn/wing/tail silhouettes are proposals for T-010 (`DragonRig` / `ConfigDragon`), T-011 (`WorldService`), and T-012 (Blender models) to review or adjust.

---

## Asset Index

| File | Subject | Used For (Tasks / Markers) | Body Type / Role | Key Silhouette & Readability Hook |
| --- | --- | --- | --- | --- |
| [dragon_01_green.jpg](dragon_01_green.jpg) | **Verdant Glider** (`Green`) | T-010 (`ConfigDragon`, `DragonRig`), T-012 (Small model), T-013 (`DragonSpot`) | Small & Quick · Diff 1 | Swept tan-ivory horns, slender agile body, swallow-tipped jade wings, diamond-spade whip tail |
| [dragon_02_brown.jpg](dragon_02_brown.jpg) | **Canyon Ridgeback** (`Brown`) | T-010, T-012 (Medium model), T-013 (`DragonSpot`) | Medium · Diff 1 | Heavy ram-curved horns, chunky stone-plate shoulder armor, broad bronze wings, blunt rocky club tail |
| [dragon_03_red.jpg](dragon_03_red.jpg) | **Ember Crest** (`Red`) | T-010, T-012 (Medium model), T-013 (`DragonSpot`) | Medium · Diff 2 | Flame-curved horns, jagged dorsal neck/spine crest, angular ember wings with thumb spurs, barbed arrow tail |
| [dragon_04_dark_navy_blue.jpg](dragon_04_dark_navy_blue.jpg) | **Stormwing** (`DarkNavyBlue`) | T-010, T-012 (Small model), T-013 (`DragonSpot`) | Small & Quick · Diff 2 | Swept needle horns + cheek fins, narrow dart torso, long falcon-raked wings, dual vertical rudder tail fins |
| [dragon_05_white_blue_eyes.jpg](dragon_05_white_blue_eyes.jpg) | **Frostspire** (`WhiteBlueEyes`) | T-010, T-012 (Large model), T-013 (`DragonSpot`) | Large · Diff 3 | Crystalline antler-crown horns, luminous pearl-white chest armor, piercing sapphire-blue eyes, huge frost-blue wings |
| [dragon_06_black.jpg](dragon_06_black.jpg) | **Nightwarden** (`Black`) | T-010, T-012 (Large model), T-013 (`DragonSpot`) | Large · Diff 3 | Twin heavy curved horns, broad muscular shoulders, smoky wings with warm ember sheen, twin-flanged battle-axe tail |
| [place_01_outpost.jpg](place_01_outpost.jpg) | **Highland Border Outpost** | T-011 (`WorldService`), T-013 (`OutpostLanding`, `RaiderSpawn1..4`, `CaptainSpawn`) | Slice Combat Destination (Required) | Cliffside circular landing pad with 4 glowing braziers & golden wing-compass inlay, open gate into flat courtyard arena, rear watchtower & captain's terrace |
| [place_02_bonding_woods.jpg](place_02_bonding_woods.jpg) | **Bonding Woods Clearing** | T-011 (`WorldService`), T-013 (`WoodsEntrance`, `DragonSpot1..6`) | Slice Trial Arena (Bonus) | Rune standing-stone trail entrance opening onto a wide flat mossy clearing with a sunlit stepped boulder dragon perch |
| [place_03_bridge_and_yard.jpg](place_03_bridge_and_yard.jpg) | **War College Bridge & Training Yard** | T-011 (`WorldService`), T-013 (`BridgeStart`, `BridgeCheckpoint1..3`, `BridgeEnd`, `YardCenter`) | Slice Start & Tutorial Hub (Bonus) | Narrow chasm suspension bridge with 3 lantern-lit stone-arch checkpoints leading straight into the cliffside college sparring yard |
| [palettes.json](palettes.json) | **Machine-Readable Palettes** | T-010, T-011, T-012 | Reference Data | Hex and RGB `[r, g, b]` values for all 6 dragons and 3 environments |

---

## Shared Art Direction & Style Anchor

Use these rules across all WingBound concept art, 3D blockouts, and Roblox materials so the game reads cleanly on small phone screens:

1. **Readability first (mobile scale):** Every dragon variant has a unique **horn shape**, **wing outline**, and **tail tip** so players (including colorblind players) can identify all 6 from 100+ studs away.
2. **No muddy blacks or blown-out whites:**
   - Dark dragons (`Black`, `DarkNavyBlue`) use lifted charcoal/indigo base values with crisp specular/rim highlights and glowing bright eyes (`Amber` / `Cyan`) so volume never collapses into a flat dark blob.
   - `WhiteBlueEyes` pairs cool pearl-silver shading and glacier-blue membranes with high-contrast sapphire eyes.
3. **Chunky, <10k-tri-friendly forms:** Large overlapping belly plates, clear primary wing fingers (3–4 spars), bold geometric horns/crests, and clean tail tips translate directly to both Roblox Part rigs (T-010) and low-poly Blender meshes (T-012).
4. **Daylight landmark guidance:** Environments use warm fire/lantern light (`OutpostLanding` braziers, bridge checkpoint lanterns) and golden sunbeams (`DragonSpot` perch) as diegetic wayfinding beacons alongside the HUD compass.
5. **Original IP strictly enforced:** No names, emblems, architecture, or terms from any third-party book or game. Banners use simple original geometric chevron/wing/diamond motifs.

---

## Dragon Variant Sheets & Color Palettes

> Machine-readable values are also stored in [palettes.json](palettes.json). Every `Color3` below is ready for Luau `Color3.fromRGB(r, g, b)`.

### 1. Verdant Glider — `Green`
- **File:** [dragon_01_green.jpg](dragon_01_green.jpg)
- **Config key:** `Green` · **Body Type (T-012):** Small & Quick · **Suggested Difficulty:** 1
- **Silhouette & 3D Shape Notes:**
  - Compact, lean torso and nimble limbs built for tight gliding turns.
  - Swept-back ridged tan-ivory horns + small cheek spikes.
  - Broad swallow-curved wing tips with gentle scalloped trailing edges.
  - Long whip-like tail ending in a clean flat **diamond spade fin**.
  - Recommended Roblox scale multiplier: `~0.85x` medium baseline.
- **Color Palette:**

| Slot | Swatch Name | Hex | Roblox `Color3.fromRGB` |
| --- | --- | --- | --- |
| Primary Scales | Emerald Moss | `#4E9A4E` | `Color3.fromRGB(78, 154, 78)` |
| Secondary / Ridge | Deep Pine | `#2D6636` | `Color3.fromRGB(45, 102, 54)` |
| Underbelly Plates | Warm Cream-Gold | `#DDD19E` | `Color3.fromRGB(221, 209, 158)` |
| Wing Membrane | Translucent Jade | `#8CC482` | `Color3.fromRGB(140, 196, 130)` |
| Horns & Claws | Tan Ivory | `#CBB68A` | `Color3.fromRGB(203, 182, 138)` |
| Eye Glow | Golden Amber | `#F5B731` | `Color3.fromRGB(245, 183, 49)` |

### 2. Canyon Ridgeback — `Brown`
- **File:** [dragon_02_brown.jpg](dragon_02_brown.jpg)
- **Config key:** `Brown` · **Body Type (T-012):** Medium · **Suggested Difficulty:** 1
- **Silhouette & 3D Shape Notes:**
  - Thick, sturdy barrel chest with chunky stone-like overlapping shoulder and back plates.
  - Heavy backward-curving **ram-style blunted horns**.
  - Wide, steady soaring wings with sturdy wing-wrist claws.
  - Thick armored tail ending in a heavy **blunt rock-club tip**.
  - Recommended Roblox scale multiplier: `1.0x` medium baseline (stockier torso width).
- **Color Palette:**

| Slot | Swatch Name | Hex | Roblox `Color3.fromRGB` |
| --- | --- | --- | --- |
| Primary Scales | Terracotta Chestnut | `#9A603B` | `Color3.fromRGB(154, 96, 59)` |
| Secondary / Ridge | Earthy Umber | `#633C24` | `Color3.fromRGB(99, 60, 36)` |
| Underbelly Plates | Sandy Ochre | `#E0BE86` | `Color3.fromRGB(224, 190, 134)` |
| Wing Membrane | Dusty Bronze-Tan | `#C48F5E` | `Color3.fromRGB(196, 143, 94)` |
| Horns & Claws | Dark Espresso | `#4D382B` | `Color3.fromRGB(77, 56, 43)` |
| Eye Glow | Warm Copper | `#E8922D` | `Color3.fromRGB(232, 146, 45)` |

### 3. Ember Crest — `Red`
- **File:** [dragon_03_red.jpg](dragon_03_red.jpg)
- **Config key:** `Red` · **Body Type (T-012):** Medium · **Suggested Difficulty:** 2
- **Silhouette & 3D Shape Notes:**
  - Proud, muscular athletic build with an upright aggressive head carriage.
  - Bold **flame-curved upward horns** + bright jagged dorsal fin-crest running down the neck and spine.
  - Sharp angular bat-like wings with prominent wing-thumb spurs and warm backlit ember membrane gradient.
  - Sweeping tail ending in a crisp **barbed arrow-head tip**.
  - Recommended Roblox scale multiplier: `1.05x` medium baseline.
  - *Visual note:* Upper-right flight reference rendered as a solid dark silhouette (ideal for silhouette checking alongside the full-color hero pose).
- **Color Palette:**

| Slot | Swatch Name | Hex | Roblox `Color3.fromRGB` |
| --- | --- | --- | --- |
| Primary Scales | Bright Scarlet | `#C93628` | `Color3.fromRGB(201, 54, 40)` |
| Secondary / Ridge | Deep Crimson | `#8A1E1B` | `Color3.fromRGB(138, 30, 27)` |
| Underbelly Plates | Burnished Gold-Orange | `#EAB159` | `Color3.fromRGB(234, 177, 89)` |
| Wing Membrane | Ember Orange | `#E37C3A` | `Color3.fromRGB(227, 124, 58)` |
| Horns & Claws | Charcoal Ash | `#3F3433` | `Color3.fromRGB(63, 52, 51)` |
| Eye Glow | Molten Gold | `#FFD23F` | `Color3.fromRGB(255, 210, 63)` |

### 4. Stormwing — `DarkNavyBlue`
- **File:** [dragon_04_dark_navy_blue.jpg](dragon_04_dark_navy_blue.jpg)
- **Config key:** `DarkNavyBlue` · **Body Type (T-012):** Small & Quick · **Suggested Difficulty:** 2
- **Silhouette & 3D Shape Notes:**
  - Sleek, aerodynamic dart-like body with a long graceful neck and crisp posture.
  - Sharp twin swept-back **needle horns** + finned cheek crests.
  - Long, narrow **falcon-raked wings** swept back for high-speed diving.
  - Slender tail ending in **dual vertical rudder fins** (instantly distinct from every other tail).
  - Recommended Roblox scale multiplier: `~0.90x` medium baseline (longer wingspan relative to torso).
- **Color Palette:**

| Slot | Swatch Name | Hex | Roblox `Color3.fromRGB` |
| --- | --- | --- | --- |
| Primary Scales | Midnight Navy | `#293C5C` | `Color3.fromRGB(41, 60, 92)` |
| Secondary / Ridge | Deep Storm Indigo | `#18243A` | `Color3.fromRGB(24, 36, 58)` |
| Underbelly Plates | Pale Silver-Ice | `#C8D6E5` | `Color3.fromRGB(200, 214, 229)` |
| Wing Membrane | Slate Storm Blue | `#556F94` | `Color3.fromRGB(85, 111, 148)` |
| Horns & Claws | Polished Steel | `#AEB8C4` | `Color3.fromRGB(174, 184, 196)` |
| Eye Glow | Electric Cyan | `#38E4FF` | `Color3.fromRGB(56, 228, 255)` |

### 5. Frostspire — `WhiteBlueEyes`
- **File:** [dragon_05_white_blue_eyes.jpg](dragon_05_white_blue_eyes.jpg)
- **Config key:** `WhiteBlueEyes` · **Body Type (T-012):** Large · **Suggested Difficulty:** 3
- **Silhouette & 3D Shape Notes:**
  - Tall, regal, broad-chested alpine powerhouse with layered smooth pearl armor plates.
  - Sweeping **crystalline antler-like crown horns** framing the head.
  - Signature **bright piercing sapphire-blue eyes** (directly from `docs/design.md`).
  - Massive sweeping frost-blue wings and a long tapered tail lined with clean crystal dorsal spines.
  - Recommended Roblox scale multiplier: `~1.30x` medium baseline.
- **Color Palette:**

| Slot | Swatch Name | Hex | Roblox `Color3.fromRGB` |
| --- | --- | --- | --- |
| Primary Scales | Snow Pearl White | `#EEF4F9` | `Color3.fromRGB(238, 244, 249)` |
| Secondary / Ridge | Cool Silver Mist | `#B8CBD9` | `Color3.fromRGB(184, 203, 217)` |
| Underbelly Plates | Pale Glacier Blue | `#D7ECF7` | `Color3.fromRGB(215, 236, 247)` |
| Wing Membrane | Translucent Frost Blue | `#C2E2F2` | `Color3.fromRGB(194, 226, 242)` |
| Horns & Claws | Pearl Ivory | `#DCE2E8` | `Color3.fromRGB(220, 226, 232)` |
| Eye Glow | Piercing Sapphire | `#1D7BFF` | `Color3.fromRGB(29, 123, 255)` |

### 6. Nightwarden — `Black`
- **File:** [dragon_06_black.jpg](dragon_06_black.jpg)
- **Config key:** `Black` · **Body Type (T-012):** Large · **Suggested Difficulty:** 3
- **Silhouette & 3D Shape Notes:**
  - Towering, broad-shouldered muscular apex war-dragon with heavy armored forearms.
  - Twin massive curved **obsidian bull-horns** + thick brow ridge spikes.
  - Colossal angular scalloped war-wings with smoky dark membranes and a subtle warm ember inner glow.
  - Heavy muscular tail ending in a distinctive **twin-flanged battle-axe blade tip**.
  - Recommended Roblox scale multiplier: `~1.35x` medium baseline.
- **Color Palette:**

| Slot | Swatch Name | Hex | Roblox `Color3.fromRGB` |
| --- | --- | --- | --- |
| Primary Scales | Obsidian Charcoal | `#32353D` | `Color3.fromRGB(50, 53, 61)` |
| Secondary / Ridge | Deep Basalt | `#1D1F26` | `Color3.fromRGB(29, 31, 38)` |
| Underbelly Plates | Muted Slate-Plum | `#564D59` | `Color3.fromRGB(86, 77, 89)` |
| Wing Membrane | Smoky Ember Slate | `#6B4A41` | `Color3.fromRGB(107, 74, 65)` |
| Horns & Claws | Gunmetal Graphite | `#646873` | `Color3.fromRGB(100, 104, 115)` |
| Eye Glow | Fierce Amber-Gold | `#FFAE24` | `Color3.fromRGB(255, 174, 36)` |

---

## Place Concept Sheets (Vertical Slice World)

### 7. Highland Border Outpost (Required)
- **File:** [place_01_outpost.jpg](place_01_outpost.jpg)
- **Contract markers:** `OutpostLanding`, `RaiderSpawn1..4`, `CaptainSpawn`
- **WorldService / T-011 Notes:**
  - Perched on a dramatic rocky mesa surrounded by misty sheer cliffs (~1200 studs from the Yard, flight-only access).
  - **`OutpostLanding`:** Oversized circular stone platform jutting from the cliff edge with a flat readable golden-stone compass-wing floor emblem and **4 glowing warm fire braziers** around the rim. From 1200 studs away, the glowing circular rim + tall crimson-banner watchtower form an unmistakable fly-to beacon.
  - **Courtyard (`RaiderSpawn1..4`):** Wide, flat cobblestone arena directly inside the open gatehouse — generous sightlines and uncluttered center for parry/dash combat; crates, barrels, and wooden palisades hug the outer walls so fighters never snag during dashes.
  - **Rear Terrace & Watchtower (`CaptainSpawn`):** Elevated back bastion terrace + square stone watchtower flying crimson-and-gold chevron banners (contrasting with the College's royal-blue-and-gold banners so players instantly read friend vs foe architecture).
  - **Roblox Materials:** `Cobblestone` / `Slate` floors, `Brick` / `Limestone` warm sandstone walls, `WoodPlanks` barricades, `Neon` / `Fire` braziers.

### 8. Bonding Woods Clearing (Bonus)
- **File:** [place_02_bonding_woods.jpg](place_02_bonding_woods.jpg)
- **Contract markers:** `WoodsEntrance`, `DragonSpot1..6`
- **WorldService / T-011 Notes:**
  - **Trail entrance (`WoodsEntrance`):** Framed by two tall mossy carved standing stones with glowing cyan/gold geometric runes so players immediately know they are entering a bonding clearing.
  - **Clearing floor:** Wide, flat, obstacle-free grass & mossy flagstone circle so players can stand their ground, read dragon swipe telegraphs, and parry/dodge cleanly on phones.
  - **Roost (`DragonSpot1..6`):** Raised stepped mossy rock dais on the far side catching a warm shaft of sunlight so each roaming dragon's color and silhouette stand out clearly against the shaded pines.

### 9. War College Bridge & Training Yard (Bonus)
- **File:** [place_03_bridge_and_yard.jpg](place_03_bridge_and_yard.jpg)
- **Contract markers:** `BridgeStart`, `BridgeCheckpoint1..3`, `BridgeEnd`, `YardCenter`
- **WorldService / T-011 Notes:**
  - **Bridge obby (`BridgeStart` -> `BridgeEnd`):** Narrow timber-and-stone suspension bridge spanning a misty chasm, with **3 solid stone-archway checkpoint platforms** lit by warm hanging lanterns (visually pacing the 60–90 s beginner obby).
  - **Training Yard (`YardCenter`):** Sunlit cliffside stone courtyard immediately past the gatehouse, featuring circular sparring rings on the ground, wooden dummies/weapon racks along the edges, and royal-blue & gold college banners.

---

## Reusable Prompt Templates (Art Director Reference)

Keep new variants and locations visually locked to these 9 sheets by reusing the base templates below:

### Dragon Sheet Template
```text
Stylized hand-painted 3D game concept art sheet for a kid-friendly, mobile-first Roblox fantasy action-adventure game called WingBound.
Subject: "<WORKING_NAME>" — a <SIZE: SMALL agile | MEDIUM sturdy | LARGE towering> <ARCHETYPE> dragon (four legs + two wings).
- Key silhouette & shapes: <BODY_BUILD>; <DISTINCT_HORNS>; <WING_SHAPE>; <DISTINCT_TAIL_TIP>.
- Color palette: <PRIMARY_SCALES>, <UNDERBELLY_PLATES>, <EYE_COLOR> eyes, <WING_MEMBRANE>, <HORN_CLAW_COLOR>.
- Composition: Hero 3/4 full-body standing pose in the center showing full wingspan, head, and tail clearly, plus a smaller clean flying reference view in the upper-right corner.
- Style & lighting: Appealing heroic chunky readable shapes (Breath of the Wild / modern stylized Roblox fantasy), bright crisp studio lighting with clear rim light on a clean neutral warm-grey backdrop (use medium slate-grey for white dragons) with soft ground shadow. Kid-friendly, no gore, no text, no letters, no watermark, no labels. Aspect ratio 16:9.
```

### Environment Sheet Template
```text
Stylized hand-painted 3D game environment concept art for a kid-friendly, mobile-first Roblox fantasy action-adventure game called WingBound.
Subject: "<LOCATION_NAME>" — <ONE_LINE_SETTING>.
- Key gameplay & spatial landmarks: <LANDMARK_1_WAYFINDING>, <LANDMARK_2_PLAYABLE_SPACE>, <LANDMARK_3_FOCAL_STRUCTURE>.
- Style & lighting: Chunky readable Roblox-friendly architectural shapes (Breath of the Wild / modern stylized Roblox fantasy), vibrant sunlit daylight sky with crisp clouds and clear depth mist, strong figure-ground readability for mobile screens. Kid-friendly, no gore, no text, no letters, no watermark, no UI.
- Camera: <Elevated 3/4 establishing view | Ground-level 3/4 approach view>. Aspect ratio 16:9.
```
