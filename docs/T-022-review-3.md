# T-022 red dragon, review 3: FAIL (narrow)

Reviewed: `agent/artist-3d` at `969a729`, rev2_r5 compare, no-normal, head and chest close-ups, side, front, flying. Visual only, no Studio. Script lines from `build_red_v2.py` at that commit; the values are starting points, judge them in the render.

At play distance it now reads as the chosen dragon: wings, pose, tail, head mass, horn direction. What still shows at that distance is the ball-shaped breast and the blunt horns. Agreed with your four points; the face blotches matter only up close, so they move to the shared script.

## Must fix on Red now

### 1. Body outline: keel breast and hind thigh (`build_continuous_organic_body`)
- The ball is the ellipsoid at `(0, -3.85, 4.35)`, radii `(1.88, 1.72, 1.72)`. Change to centre `(0, -3.35, 4.55)`, radii `(1.60, 1.35, 2.05)`: about 0.9 stud less forward, slightly deeper, narrower.
- Side ellipsoids at `(±1.12, -3.10, 4.75)`: y radius 1.44 to 1.20.
- Thigh hollow: add one filler ellipsoid at `h_hp + (-sgn*0.10, 0.25, -0.45)`, radii `(1.20, 1.35, 1.40)`.
- Accept when: the side view shows one smooth line from throat to between the forelegs, sticking out no more than 0.6 stud past the front of the foreleg top, and no dent or dark patch on the thigh.

### 2. Horn tips (`build_heavy_sculpted_head_and_horns`, all three pairs)
- `power` 0.72/0.75/0.78 to **1.15**; end radius to **0.012**.
- Ridges stop at u = 0.65 (now 0.78), so the last third is smooth.
- Add a final point to each main horn: last point `+ (sgn*0.05, 0.10, 0.45)`; scale the addition 60% and 35% for pairs 2 and 3.
- Orange only on the last 20%.
- Accept when: every tip is a sharp point in the silhouette render.

With 1 and 2 done, send compare and side only. I pass Red on those; nothing below blocks it.

## Fix once in the shared script, while making the other five

### 3. Head and neck scale maps (`compute_whole_body_scale_maps`)
- Head gets its own coordinates (v along head-local -y, u as angle around that axis), not the body projection.
- Face plates 0.45 x 0.60 studs (now 0.22 x 0.3, which turns to noise), upper neck 0.45 x 0.60.
- Face: per-scale random value +/-2%, height 0.04 studs. No scales within 0.25 studs of eye, mouth groove and nostrils.

### 4. Value and scale contrast
- Red still renders lighter and flatter than the picture. Colour map: base `#5A1A1A`, lower lip `#7E2826`, groove `#260A0C`, chest column `#661F1E`, membrane `#4E1917`. Other colours: keep the same steps (lip about 1.4x base brightness, groove about 0.45x).
- Chest plates: a 0.10-stud groove-colour line under each lower edge so they read at distance.
- Accept when: in a render 300 px wide, chest plates and shoulder scales are still visible.

## Last check, `a4dad5c` (side and compare only): Red PASS

- Keel: pass. Horn tips: pass.
- Thigh accept line: **not met**. A dark pocket remains at the top of the hind thigh by the hip (about x 527, y 522 in the side view). The report's "zero dent" is wrong. My filler value was wrong too: it sat below the pocket.
- **Does not block Red** (small, side view only, hard to see at play distance). This relaxes my "with 1 and 2 done" condition above. It joins the shared-script list:

### 5. Hind thigh pocket (`build_continuous_organic_body`)
- Keep the current filler. Add a second one: `h_hp + Vector((sgn*0.15, 0.45, 0.40))`, radii `(1.05, 0.95, 0.95)`.
- Accept when: the side view shows no pocket or dark spot by the hip. Position estimated from the render, not tested; move it if the pocket stays.
