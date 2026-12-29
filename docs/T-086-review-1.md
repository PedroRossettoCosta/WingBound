# T-086 review 1: new dragon motion (T-084, T-085, T-089)

2026-12-29, Engineer. Read: `agent/lead-animator` 62a47ed and `agent/developer` a55e614 against `feat/demo2`, and both merged together.
**Verdict: NOT YET.** Faults 1 to 4 first. The take-off is not reviewed, Kestrel still changes it.

The two branches merge without conflicts, with each other and each with `feat/demo2`. `check_names.py`: 0 undeclared names on both.
Everything below was read or run offline (`mini.py`, 48-bone stand-in of Red). Nothing was run in Roblox, so times in milliseconds are estimates.

## Faults, most serious first
| # | Fault | Where | Owner |
| --- | --- | --- | --- |
| 1 | **The dive starts with one very heavy frame.** The path search tries 240 flights, about 5 million interpreter steps: as much as 330 poses of a flying dragon. The camera search adds 0.2 million in the same frame. My estimate: 25 to 50 ms on a PC, 100 to 300 ms on a weak phone. Every client does it for every landing, also far away or without the scene. Wanted: at most about a tenth. For example few samples for all 240 and the full check for the best ten, the camera search a frame later, and a cheap path for a dragon that is far away. | `LandingPath.luau:153-203`, `LandingShots.luau:33-62`, `LandingController.luau:166, 303-313` | Rook (path), Lead Animator (camera, controller) |
| 2 | **Two early dives at once run the search again every frame.** Plans are remembered by `began` only, and a dive asked for in the first 1.5 s always gets `began` = 1.5. Two such dragons throw each other's plan away: measured 4.7 and 7.9 million steps on every call, so the game stands still for seconds. Rare (two players drop their trial right after picking), but bad. Remember the plan per clearing as well (`home`). | `LandingPath.luau:53, 154-155, 201, 235-236` | Rook |
| 3 | **No fewer updates far away.** Every dragon within 240 studs is posed on every frame, also behind the camera. A flying 48-bone dragon costs 9 times the old one (15,100 steps against 1,600), a standing one 7 times (8,900 against 1,200), a blend of both 23,200. Six flying: about 91,000 steps and 288 bones a frame, my estimate 3 to 5 ms on a weak phone. Wanted: full rate near or ridden by this player, about half rate in the middle, 10 to 15 a second far away, less off screen, and not all on the same frame. Slower than 10 a second needs the limit of 0.1 s in `DragonRig.luau:566` changed, else the motion runs slow. | `FlightController.luau:89, 396-404`, `DragonRig.luau:561-575` | Developer (who is posed when), Lead Animator (rig) |
| 4 | **Ridden landing: the wings beat into the ground.** The motion test fails for other sizes than Red: lowest wing Black -3.5 studs, Navy -1.4, Brown -0.5, White -0.2, Green -0.1 (Black and Brown from the test at 30 and 60 fps, the others sampled more coarsely). The wings are lifted from 0.9 s before the touch-down, but a ridden dragon sinks slowly at the end and is then already 3 to 4 studs low. Red passes because of where its beat happens to be. Use the height (`riddenHeight(left)`) instead of the time. | `DragonFlight.luau:363` | Rook |
| 5 | **Breaking off a landing throws the legs in one frame.** Press Fly or Up just before the touch-down: `left` goes from a number to "unknown" at once, and leg reach, tail guard and low wings follow without easing. Measured in one frame at 60 fps: hind legs 93 degrees, front legs 53, tail root 81 (the team's own limit is 25 at 30 fps). Ease these three like the other values. | `DragonFlight.luau:321, 363, 408` | Rook |
| 6 | **The same, smaller, at the normal end of a landing.** On the ground the server sends no landing height any more. That message can come before `Airborne` = false: one frame with 47 degrees at the hind legs. Keep sending the height on the ground, or keep the last one on the client until `Airborne` is false. | `DragonService.luau:120-124`, `FlightController.luau:164` | Developer |
| 7 | **Streaming out and in freezes the dragon.** `boneRig` keeps the old bones for ever; after the parts come back 0 of the new bones move. Old fault, the same before this work, but all six dragons go through it. Look again when a bone has no parent, as `partRig` does. I do not know whether streaming is on in the place: Producer, please look. | `DragonRig.luau:301-305` | Lead Animator |
| 8 | **Wing sound does not fit a ridden 48-bone dragon.** It still counts a fixed clock, so it also flaps while the dragon sails. Ask `Rig.beats` first, for wild and ridden, and use the clock only if it gives nothing for the old models. | `SoundController.luau:288-290` | Developer |
| 9 | **Player gone in the middle of a dive: other players see a big jump.** The server turns the landing round, and each client flies a different path from that frame on: 58 studs and 91 degrees at 2.5 s before the touch-down (before this work 18 studs), plus the search of fault 1 again. Leave `LandCF` alone once the dive has begun. | `TrialService.luau:121-123` | Engineer (my file, tell me when) |

## Small
- After a playback jump (long lag) `drive.velocity` is 0 for one frame, which starts a short false braking. Keep the last speed: `FlightController.luau:63-65`. Developer.
- The high camera place is chosen without looking at trees or cliffs; `clearView` then pulls the lens towards the player. Test it from all six clearings: `LandingShots.luau:33`. Lead Animator, QA.
- `FLAT` and `smooth` are not used any more: `LandingController.luau:26, 32`. Lead Animator.
- A knee that is straight at rest has no bending direction (`DragonGround.luau:194`): Red V3 must keep the slight bend of the contract. 3D Artist.

## What is right
- **Landing place:** server and all clients use `LandCF`, `LandAt` and `SkyAt`, so they agree on place and time. In a near tie two devices could choose a different way through the air; the feet still land at the same place and time.
- **Old 16-bone models:** ridden, idle and seven acts give exactly the same joints as before (difference 0). What changes for them is the new path, the new camera and the longer scene, and so also fault 1. Faults 3 to 6 and 8 only show on 48 bones.
- **Rider:** seat and camera order are right; the camera follows the calm seat, `CameraController` leaves a rider alone, and the seat is only used while mounted. Respawn, dismount and skip leave nothing behind that I could find by reading.
- **Remote:** the extra number comes from the server only, and late messages are dropped.
- **Tests on the merged code:** Red passes land, scene, climb, bank, dive and hover; the landing camera test passes; a good player passes all six trials. 12 flights of the largest dragon in its real pose touch no pine (`test_landing_path.py` without `--real` reports 5 of 32, because it holds the wings stiff).

## Strict typing
Read by eye only, I found no certain error. Look at these first in Studio's Script Analysis: `DragonGround.luau:69-83` and `282` (fixed tables passed as `Pose`), `DragonGround.luau:200` (`there` has no type), `LandingShots.luau:92` (four locals without a type).

## Not tested
Studio, a real phone, real frame times, real streaming, two real players, the take-off, the real V3 models, and how it looks.
