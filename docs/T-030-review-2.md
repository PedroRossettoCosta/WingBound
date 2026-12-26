# T-030 review 2: Brown, rebuilt Red and Green, references 04 to 06

Reviewed `agent/artist-3d` at `b05d773` (`t030b_r3` renders, compared with `t030_r5`). Visual only, no Studio. All new numbers are untested starting values.

## Verdict
- **Red: PASS**, approved look kept. The black dashes on the chest are gone. The chest plates are now faint; change 3 fixes that.
- **Green: PASS**, approved look kept, and the saddle now shows.
- **Brown: not yet.** Body and scales are good. Changes 1 to 4 below.
- **dragon_04, 05, 06 `_epic.png`: OK as references** for colour, head, horns, tail and scales. **Not** for outline: all three share one body and wing shape, so outlines come from change 1.

Agreed with all the Producer's points. Two causes are my own review 1 values: Brown's `sag 0.10` (straight back edge) and the forward-pointing ram horn (reads as a tusk).

## Changes, most visible first (all go in the shared script before Navy, White, Black)

### 1. Wing outlines: each dragon gets its own finger tips
The side view only shows `y` (back) and `z` (up), so span changes and Green's `f1_extra_x` do not show. Set these **final** side-view `(y, z)` tip positions. They replace the height and chord multipliers on the finger tips, and Navy's "2.5 further back". Each mid point moves by half its tip's change. Wrist, elbow and span stay as they are.

| Dragon | f1 | f2 | f3 | f4 | sag | Shape |
| --- | --- | --- | --- | --- | --- | --- |
| Red (keep) | 1.45, 13.85 | 5.2, 10.1 | 6.45, 8.2 | 6.15, 7.45 | 0.18 | slanted triangle |
| Green (f1 only) | 4.2, 14.6 | as built | as built | as built | 0.25 | swallow point |
| Brown | 0.5, 13.4 | 6.8, 12.2 | 7.8, 9.2 | 7.2, 7.2 | **0.22** | broad squared fan |
| Navy | 8.5, 12.0 | 9.0, 9.2 | 8.0, 7.8 | 6.0, 7.0 | 0.25 | long low blade |
| White | -1.0, 19.0 | 3.5, 15.5 | 5.5, 11.5 | 6.0, 8.0 | 0.22 | tall sail |
| Black | 3.5, 16.0 | 7.5, 11.0 | 6.0, 8.8 | 7.5, 6.2 | 0.30 | ragged, deep bays |

- Accept: each bay between two claws dips at least 15% of the claw-to-claw distance, and in the silhouette sheet (at least 250 px per dragon) the wing outlines alone are different.

### 2. Brown head (offsets from `A.p_head`)
- **Muzzle:** on every upper and jaw ring with `y <= -1.18`, `rx` x1.25 and `rz` x1.35. Brow ring `rz` x1.3. Move nostrils up 0.14.
  Accept: muzzle depth at `y = -1.76` is at least 72% of head depth at the eyes (now about 62%).
- **Jaw spikes,** per side, base radius 0.16, pointing `(±0.3, 0.7, -0.65)`: `(±0.55, 0.20, -0.85)` length 0.85; `(±0.52, -0.35, -0.90)` length 0.65; `(±0.42, -0.95, -0.70)` length 0.45. One chin spike at `(0, -1.90, -0.50)`, length 0.45.
- **Ram horn:** points from `h1_p0`: `(0,0,0)`, `(0.56,0.82,0.34)`, `(1.04,1.48,-0.18)`, `(1.14,1.25,-0.95)`, `(1.20,0.70,-1.15)`, mirrored by side; delete the forward point. `horn_tip` to `#6E5440`.
  Accept: in the side view no horn reaches forward of the jaw hinge.

### 3. Chest column (all dragons)
- Real overlap: `proud_bot` 0.080 to **0.22**, `proud_mid` 0.064 to 0.11, `proud_top` 0.036 to 0.01; centre keel +0.08 at `u = 0`, gone by `|u| = 0.3`.
- Shade each plate: top vertex row at 72% brightness, bottom row 100%.
- Remove the painted groove line (it renders as jagged black teeth). Keep the groove colour on the lip faces only.
- Brown chest `#BA915C` to **`#9C7650`**.
- Accept: in the front view each plate casts a clean shadow on the next, with no sawtooth.

### 4. Brown saddle and a wing texture fault
- Brown saddle is almost the body colour: seat `#3A2A24`, lip `#54403A`. Rule for every dragon: saddle at least 30% darker or lighter than the body.
- `..._t030b_r3_front_breast.png`, top left corner: the wing shows dark blue with tan squares, like wrong texture coordinates. Render both wings from the front and fix it if it is on the model. Cause not checked.

## References against review 1's outline table
- **Navy:** follow the picture's tail (one spined vertical fin, 2.0 tall), not the two fins, which cannot be told apart from the side. Keep the long, nearly straight horns (4.2) and cheek fins.
- **White and Black:** pictures and table agree.

## Triangles
Red and Brown are at 19,446. Lower the body decimate target by about 200 to pay for the spikes; stay at or under 20,000.

## Next review
Brown again, with a side view, front breast view and the three-dragon silhouette sheet. If changes 1 and 2 hold, build Navy, White and Black.
