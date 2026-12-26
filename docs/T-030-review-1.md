# T-030 review 1: rebuilt Red and new Green

Reviewed `agent/artist-3d` at `c92f39d`: compare, side and silhouette for both. Visual only, no Studio. All numbers are estimated starting values; H = 6 studs.

## Verdict
- **Red: PASS.** The small hip crease stays a non-blocking flaw.
- **Green: PASS.** It reads as its picture: scales, cream chest, tan horns, leaf tail.

Agreed with all your points. The drips, narrow chest, buried saddle and shared outline are all in the shared script, so items 1 to 4 go in **before** Brown, Navy, White and Black are built. Red and Green pick them up in one final rebuild.

## Shared script changes (`build_dragon_v2.py`)

### 1. Melted scales on breast and shoulder (`compute_whole_body_scale_maps`)
- Likely cause: `u = angle * r / w` uses each texel's own distance `r` from the polyline, so scales smear where the radius changes fast. Use a nominal radius per polyline point, interpolated along `v`: breast 2.2, shoulder/thigh 1.3, lower leg 0.65, neck 0.9 to 0.7, arm 0.5.
- Never average `u`/`v` between two projections. Pick one per texel, and put the switch on a groove line.
- Accept: in a breast and shoulder close-up every scale is a closed rounded V, with no groove running longer than 1.5 scales.

### 2. Chest column (`build_sunk_chest_v_column`)
- Wrapped width 1.0 at the jaw (now 0.6) to **2.9** at the breast (now 1.9), narrowing to 1.6 between the forelegs.
- Edge groove line 0.10 to **0.06** stud, on the middle 80% of each plate only (now it reads as black dashes).
- Accept: in the front view the column covers 45 to 55% of the breast width.

### 3. Saddle (`build_sculpted_smooth_saddle`)
- Stop using the fixed `z_seat = 6.72`. At each station cast a ray down onto the body: seat = hit + 0.30, front and rear lips = hit + 0.90, skirt edges 0.08 proud of the flank.
- Leather `#643E2D` / lip `#7B4F3B` on Green, Brown, White; `#3A2A24` / `#54403A` on Navy and Black. Red keeps its red saddle (as in its picture), lip `#7E2826`.
- Accept: seat and both lips show in side and hero views.

### 4. Outlines: per-variant wings, neck, horns and tail
Multipliers are on the current wing points: span = x of wrist and finger points, height = z above the wing root, chord = y depth of finger tips. Bones follow the same points. Keep bone names.

| Dragon | Wings (span / height / chord / sag) | Body and neck | Horns | Tail tip |
| --- | --- | --- | --- | --- |
| Red (keep) | 1.00 / 1.00 / 1.00 / 0.18 | as now | 3 flame pairs | barbed spear |
| Green | 0.95 / 1.00 / 0.90 / 0.25, finger 1 tip 1.2 further out (swallow point) | as now | as now | leaf |
| Brown | 0.90 / 0.82 / 1.20 / 0.10 (broad, blunt) | slim_body 1.12; neck and head 0.9 lower | thick ram curl: back, down, then forward beside the jaw, base 1.1 | rock club 1.8 across |
| Navy | 1.12 / 0.68 / 0.70 / 0.25, tips 2.5 further back | slim_body 0.85; head 0.6 further forward | 2 straight needles 4.2 long, 5 deg up; cheek fins 1.6 x 0.9 | 2 vertical fins, 2.0 tall, 0.8 apart |
| White | 1.05 / 1.20 / 1.00 / 0.22 (tall, upswept) | neck and head 1.2 higher; dorsal crystals 0.9 | antlers 3.8 up at 60 deg, 2 tines (1.4, 1.0), base 0.8 | fork: two 2.2 prongs, 40 deg apart |
| Black | 1.10 / 0.95 / 1.15 / 0.30, wrist claws 1.6 | slim_body 1.18, limbs 1.15; head 1.2 lower; back spikes 0.7 | bull: 2.2 out sideways, then forward and up, base 1.2; brow spikes 0.8 | twin bone flanges 1.8 x 1.2 x 0.35 |

- Accept: all six as black side silhouettes, each 100 px wide, on one sheet; any two can be told apart without the tail tip.
- Stay under 20,000 triangles.

### 5. Hip crease (not blocking)
- Stop tuning filler ellipsoids. After the voxel remesh, smooth only the vertices within 1.0 stud of `h_hp + (sgn*0.15, 0.45, 0.40)`: factor 0.8, 20 passes. Replaces item 5 of T-022 review 3.

## Next review
Brown first, with the silhouette sheet (Red, Green, Brown) and a breast close-up. If items 1 and 4 hold there, build Navy, White and Black.
