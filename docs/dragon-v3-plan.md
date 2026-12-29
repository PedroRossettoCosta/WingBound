# Dragons V3: more realistic bodies, whole-body flight (T-082 to T-088)

Pedro, 2026-12-28: "the animation and models of the dragons need work and need to be more realistic, the full body movement that comes with flying is not there".
How Pedro wants them to look: `art/concepts/dragon_03_red_epic.png` ("thats how i like it"), and the five other `*_epic.png` files.

## What is wrong now
- **Skeleton:** one stiff trunk bone, one neck bone, two bones per wing, one per leg. Chest, spine, elbows, wing fingers, knees and feet cannot move at all. No animation can fix that.
- **Ridden flight:** `DragonRig.poseBones` gives a dragon with a rider only a wing sine, a small bob and a tail sway. The better flight (`flightTurns`: bank, glide, dive, brake) runs for the wild landing scene only.
- **Model against the concept:** thin straight wing arm with a ball at the wrist, flat one-colour wing skin, one red all over, tube-like neck, blank face, small shoulders for such wings.

## Rules
- **Red first, end to end.** When the Art Director (look) and Lead Animator (motion) both pass it in the game, the other five follow without waiting.
- Our own tools only (Blender, scripts). **No paid ForgeGUI calls**, no downloaded models.
- Mobile first. Look up Roblox's current limits (triangles per mesh, influences per vertex, texture size) before building; write them in the report.
- Standing size, feet, saddle place and old joint positions stay, so seats, landing and trial attacks keep working.

## Skeleton contract (48 bones; the same names on all six)
`Body` stays the root of the trunk; old names keep their rest positions. New ones in **bold**.
| Part | Chain |
| --- | --- |
| Trunk | `Body` -> **`Chest`** (forward) and `Body` -> **`Hips`** (back). The saddle is weighted to `Body`. |
| Neck, on Chest | `Neck` -> **`Neck2`** -> **`Neck3`** -> `Head` -> `Jaw` |
| Tail, on Hips | `Tail1` ... `Tail4` -> **`Tail5`** -> **`Tail6`** |
| Wing, on Chest, L and R | `WingL_Shoulder` -> **`WingL_Forearm`** (elbow) -> `WingL_Outer` (wrist) -> **`WingL_Finger1..4`** -> **`WingL_Finger1..4_Tip`**. Finger1 is the leading edge. |
| Front legs, on Chest | `LegFL` -> **`LegFL_Shin`** -> **`LegFL_Foot`**, same for `LegFR` |
| Hind legs, on Hips | `LegBL` -> **`LegBL_Shin`** -> **`LegBL_Foot`**, same for `LegBR` |

The wing skin between two fingers is weighted to both, and the inner skin to arm, `Chest` and `Hips`, so it stretches and folds without tearing. Code must also still run on the old skeleton (missing bones are skipped) until all six are replaced.

## Motion we want
Study film of large bats, eagles, swans and albatrosses first; write what you took from it in `docs/animation/dragon-flight.md`. Do not copy another game's animation.
1. **Downstroke is work:** wings spread wide, reach forward and press down; the chest is lifted, the shoulders drive it, the hips and tail answer later. The body rises on the downstroke and sinks on the upstroke.
2. **Upstroke folds:** elbow and wrist bend, fingers close, wings come up narrower. Down is slower and heavier than up. The skin billows under load; tips lag.
3. **One wave through the body:** chest, then hips, then tail to its tip; neck counters it, so **the head stays almost level**.
4. **Turning:** head looks first, then neck, then the trunk banks and bends; inner wing drops, outer reaches; the tail swings as a rudder.
5. **Glide, climb, dive, brake, hover** each look different: small trims in a glide, deep beats climbing, wings tucked in a dive, chest up and wings cupped to brake.
6. **Legs** trail with bent knees and loose feet, and swing a little late. They unfold for landing and take the weight through knees and trunk.
7. **Weight by size:** Black beats slowest and deepest, Brown quickest.
8. **The same motion with a rider**, driven by how the dragon really moves. On the ground: breathing in the chest, weight shifts, neck and tail alive.

## Tasks
| Task | Who | What | Files |
| --- | --- | --- | --- |
| T-082 | Art Director | Look sheet: at most ten differences between the current Red and the concept, most visible first, each with how to check it. Then a short list per other dragon. Judges all model pictures. | `docs/art/dragon-v3-look.md` |
| T-083 | 3D Artist | Red V3: body, wings, face, skin and wing colours per the look sheet, plus the skeleton above. Deform test: wing fully up, down, folded; neck, trunk, tail and knees bent. | `art/models/dragons/`, `tools/blender/` build scripts |
| T-084 | Lead Animator, with Rook (flight) and Kestrel (stand-in skeleton, ground, landing, tests) | The motion above. Starts now on a stand-in: the current Red with the new bones added by script. | `DragonRig`, `DragonPoses`, `DragonActs`, `LandingPath`, new motion modules, `ConfigDragon.Air`, `docs/animation/dragon-flight.md` |
| T-085 | Developer | The rider sits on the moving saddle (`DragonRig.seat(model)`: saddle against root, by the animators); ridden flight passes speed, climb and turn to the pose; camera must not shake with the body. Server flight rules unchanged. | `FlightController`, `DragonService`, `CameraController` |
| T-086 | Engineer | Review of T-084 and T-085, and cost on a phone: six dragons in view, fewer updates far away. | `docs/` review file |
| T-087 | QA | Studio: ride, turn, climb, dive, land, landing scene, all trial attacks, on Red; then on all six. | `docs/qa/` |
| T-088 | 3D Artist | The other five on the same skeleton. | as T-083 |

## The scene before the test (T-089, Pedro 2026-12-28)
Pedro: "also in the animation before the test", "it is not good enough". This is the take-off, circling, dive and landing before each trial. New body motion alone does not close it: the scene is staged again.
- **Owner:** Lead Animator (Rook flight path, Kestrel take-off and landing). Files: `LandingPath`, `LandingController`, `ConfigDragon.Landing`.
- **Beats:** the dragon notices the player; crouch and a leap driven by the hind legs; heavy first beats; a banked pass close enough to feel its size; tucked dive; chest-up braking with cupped wings; hind feet first, then front, knees and trunk take the weight; wings fold; it looks at the player, then roars with chest, neck and jaw.
- **Camera:** few, held shots that show the whole body and its size; no cut in the middle of a move. Skip still works.
- **Done when:** a film of the full scene from the game camera, on Red, reads as a heavy living animal with no sliding, popping or path that looks like a rail, passed by the Lead Animator and Art Director, then checked in the game by QA. Same length as now or up to about 3 seconds longer.

## Done when
- With the wings hidden, a side film of the body alone still reads as flying.
- In steady flight the head moves up and down less than half as much as the chest.
- No tears or see-through wing skin in any pose, no bone jumps at 30 or 60 frames a second, no wing through the ground or the rider.
- Six film clips per dragon (glide, beat, climb, bank, dive, land) passed by the Lead Animator, stills by the Art Director, then checked in the game by QA.

## Log
- **T-082:** look sheet for Red written; handed to the 3D Artist once Pedro answers the permission question in that terminal.
- **T-083:** waits for that answer.
- **T-084:** in progress on a stand-in skeleton. Bone list unchanged. New pivots on Red (game studs): Chest (0, 3.4, -0.3), Hips (0, 3.3, 0.7), Body stays (0, 3.16, 1.47).
- **T-085:** done on `agent/developer` c2764c9 (uses the animators' API at 4eab897), the Developer's offline tests pass at 30 and 60 frames a second on old and stand-in bones. Not merged, not reviewed. Still to check in Studio by QA: final motion, real camera, two players. Goes to the Engineer (T-086) together with T-084.
- **T-083 note (Lead Animator):** no haunch points on wing bones in V3; in V2 a folding wing dents the haunch.
- **T-083:** question answered, the 3D Artist started building Red V3 on 2026-12-28 at about 23:39.
- **T-084:** core wing beat passed by the Lead Animator; climb, bank, dive, brake and glide clips next.
- **T-089:** first full film passed by the Lead Animator (agent/lead-animator b988e05), the Art Director sent it back for size and framing (player not visible, dragon too small in the frame). Not merged: wings can enter a pine's space on some paths (Rook), chest and a hind foot dip 0.25 studs at the landing (Kestrel). Offline only, Red stand-in.
- **T-085 follow-up:** ridden landings must pass `drive.left` (Developer).
- **T-085 follow-up:** `drive.left` done on agent/developer a55e614, matches at 30 and 60 Hz offline. The animators' motion test still fails 5 slide/clipping checks on the stand-in; nothing merges until it passes.
- **T-090:** done and merged: `python tools/luau/check_names.py` before every push; the demo branch and both dragon branches are clean.
- **T-089 film 2 (9edc2cf):** Art Director accepts all but one point: at the touch-down the player looks bigger than the dragon (wanted: player 25-30% of the frame height, dragon's head clearly above). Pine and ground faults fixed. Take-off still open. Watch in Studio: hitch when the dive starts.
- **T-083:** round 1 of Red V3 rendered, 3D Artist still correcting (short legs, broken-looking elbow, stuck-on chest plates seen by the Producer); not yet with the Art Director.
- **T-084 / T-089 (62a47ed):** glide, climb, bank, dive, brake, hover and film 3 passed by the Lead Animator, full motion test green on the Red stand-in; with the Art Director. Open: take-off (Kestrel), rider seems to float above the back (Lead Animator).
- **T-086:** Engineer's review started on 62a47ed and agent/developer a55e614.
- **Art Director:** film 3 of T-089 PASSED; T-084 clips passed except the ridden dive (too level, wings must tuck). Wing skin in rear views to be rechecked on V3.
- **T-086 review 1: NOT YET** (`docs/T-086-review-1.md`, agent/engineer 2694d89): heavy frame at the dive start, wings into the ground on ridden landings, leg jumps, no savings far away. Sent to the owners. The old models keep their old ridden motion exactly, so ridden whole-body flight shows only on V3 models.
