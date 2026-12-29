# T-089: the scene before the trial, staged again

2026-12-28, Lead Animator. Pedro on the old one: "it is not good enough". Red first, 48-bone stand-in, offline.

**Idea:** the dragon decides to come. It sees you, takes a look from close by, and only then lands and tells you who it is.

## Before the scene
The player picks a dragon at the woods entrance: it takes off and circles until the player reaches the clearing. Crouch 0.55 s, hind legs throw it up, three heavy first beats with the whole trunk working, then the climbing turn. The circle must not look like a rail: sinks and gains, climbs and slows, beats in groups, sails between, looks around.

## The scene, 10.8 s (was 7.8, limit 10.8)
**Camera since 2026-12-29 (after the Art Director's review; wins over the camera column below).** Three held shots, cut only between two moves:
1. **High** (left 7.1 to 1.2): at the edge of the clearing, 36 to 60 studs up, chosen for each flight from its path. Trees or ground in every picture; the dragon sweeps past the small player, climbs and dives.
2. **Land** (1.2 to 1 s after the touch): about 40 studs from the landing at eye height, behind the whole player and to one side, narrow lens: both at their true size, the player a bit over a quarter of the height. Takes the first place of `Shots.LandPlaces` without a pine around the lens and with a free view (`LandingController.roomFor`; `tools/luau/test_landing_camera.py`). Wings stay wide until 0.55 s after the touch.
3. **Roar** (from 1 s after it): just above the ground in front of the dragon, head above the tree tops. The player is behind the lens.
`left` = seconds until the feet touch, as in the code. `Dive` 4.6 becomes 7.1, `Settle` 3.2 becomes 3.7. The server only reads these numbers and is not edited.
| Time | Dragon | Camera |
| --- | --- | --- |
| left 6.8 to 5.6 | **Notices.** Head turns to the player first, one beat stops short, then neck, chest and wings follow into the turn. | **Shot 1**, low behind the player's shoulder, looking up. The eye stands still, it only pans. |
| 5.6 to 4.0 | **Pass.** Swoops into the clearing, banked, head on the player all the way. Closest at **left 4.6**: 13 to 17 studs from the player, body about 13 up. Wind and dust. | Same shot, the pan is a little late: the dragon almost leaves the picture. |
| 4.0 to 2.9 | Three deep beats, climbs out over the trees and round. **Top at left 2.9:** nearly still for a moment. | The eye leaves the shoulder at left 3.7 and moves slowly, low behind the player, to the landing side (there at 1.5). No cut: a cut at the top looked like a jump, the two views were too alike. |
| 2.9 to 1.35 | **Dive**, wings tucked, neck long, straight at us. | End of the move, low beside the landing place, player small in the front of the picture. Held. |
| 1.35 to 0 | **Brake.** Chest up, wings cupped, two short hard beats, legs reach. | Held, the whole wingspan fits. |
| after 0 to 0.9 | **Weight.** Hind feet, then front feet, knees and trunk give, neck and tail late. Wings fold. | Held, shake. |
| 0.9 to 1.8 | **Looks** at the player: head low, tilts, one breath. | Slow move in, no cut. |
| 1.8 to 3.7 | **Roar** at 1.9: chest fills, neck rises, jaw opens, wings spread half. Title. | Close, whole head, neck and chest in the picture. |

## Who
| Owner | Work | Files |
| --- | --- | --- |
| Rook, right after the core beat passes | Path: circle, notice, pass, climb, dive, brake. `LandingPath.sky` and `.dive` keep their arguments and the same result on every client. New numbers `PassAt` 4.6 and `TopAt` 2.9 (seconds left) must be true in the path: the camera uses them. The player stands in front of the goal, up to 19 studs away. | `LandingPath`, path numbers in `ConfigDragon.Landing` |
| Kestrel, after the film script | Crouch and leap, weight of the landing, folding, look, roar. Whole-scene film from the scene camera. | `DragonGround`, `DragonActs` (`LandingPath` goes to Rook) |
| Lead Animator | Camera as its own module, so that it can be filmed; gaze; controller. | `LandingShots`, `LandingController`, `DragonRig`, camera numbers |

**Gaze:** `air.gaze` and `ground.gaze` hold the point to look at, measured from the root (or nil). Neck and head share the turn, at most about 70 degrees to the side, and it eases in and out inside your module. It never replaces the counter-movement that keeps the head level.

**Path checks (Rook):** no wing through trees, cliffs or ground from all six clearings, on the largest dragon; no jump in speed or turn between circle, pass, dive and brake; at least 24 starting points on the circle and all directions the player can come from. The old skeleton flies the same path.
