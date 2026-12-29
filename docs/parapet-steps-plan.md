# Parapet, step by step (T-075 to T-081)

Pedro, 2026-12-28: "The walking animation in the parapet looks silly, i want it to look cinematic so of like tomb raider
walking across a branch and balancing herself. You can make the parapet smaller to make the animation slower and more
realistic. Also so that you can make it more challenging, it like the balancing is for each step to happen. Emphasis on the
cinematic aspect"

**Why it looks silly today:** the server slides the root at up to 19 studs/s and the legs chase it.
**The change:** the step drives the body. No step, no movement. Reference is for feel only, never copy.
When a choice is open, pick what looks best on camera, as long as the player can still read it on a phone.

## One step
1. **Set**: both feet down, weight settles (about 0.2 s).
2. **Reach**: the back foot lifts, passes close to the other and feels for the stone. The body tips to one side (a different
   amount each step, more on later stretches). The player steers against it.
3. **Hover**: the foot stays in the air until the balance is back in the safe middle. **It cannot land while off balance.**
   If already centred at the end of Reach there is no wait.
4. **Plant**: toe, then heel, then weight moves over it. The root travels in Reach (a little) and Plant (most).

- Too far over = near-fall, then a fall as today. Steps start by themselves; the only controls are left/right and Jump.
- Clean steps in a row make the walk slightly quicker and calmer. A step that hovered long starts the next one shakier.
- Gusts land on a chosen step, always with the 1 s warning. Rain: more tip and a chance the planted foot slides a little.
- Three jumps with the timing ring stay: she stops at the edge, crouches, looks across, leaps, lands low, arms out, rises.
- Keep: server decides everything, easing after falls, checkpoints 1 to 3, the Studio "Test" shortcut, no parapet pose with a sword.

## Starting numbers (Balance tunes them)
| | Now | New |
| --- | --- | --- |
| Stretches | 4, about 215 studs | 4, about 30 studs |
| Checkpoint stands | 18 x 16 | about 9 x 8 |
| Walking width | 2.4 | 1.2 |
| Bend | up to 18 | at most 1.5 |
| Step length (foot to foot) | none | 1.6 |
| Well-played step | none | about 1.1 s |
| Gap | 8 | 6 |
| Whole crossing, no falls | 85 s | 70 to 90 s |

The gatehouse end stays where it is; the start and the checkpoints move towards it.

## Shared contract (do not change without telling the Producer)
`ParapetController` sets these on the local character every frame, `nil` when off the parapet:
| Attribute | Meaning |
| --- | --- |
| `Balance` | -1 to 1, as today |
| `ParapetStep` | whole number, up by one per step. Odd = right foot moves, even = left |
| `ParapetPose` | "Set", "Reach", "Hover", "Plant", "Edge", "Leap", "Land" |
| `ParapetPhase` | 0 to 1 inside that pose (Hover: 0 to 1 over the first second, then stays 1) |

New modules, all in `src/Shared/Modules`:
- `ParapetStep.luau` (Developer): the pure step rules, used by server and client prediction.
- `ParapetPoses.luau` (Lead Animator): `new(model)` and `:pose(attributes, rootCFrame, dt)` returning joint targets. `AnimController` only calls it.
- `ParapetCamera.luau` (Engineer): `new(camera)`, `:update(dt, pose, state)`, `:stop()`. `ParapetController` only calls it.

**Steering:** the camera is no longer straight behind, so `MoveDirection:Dot(RightVector)` is wrong. Read left/right relative
to the screen, send one number from -1 to 1, and check type, range and rate on the server.

## Who does what
| Task | Owner | May write |
| --- | --- | --- |
| T-075 step rules, server, prediction, steering | Developer | `WorldService` (parapet part), `ParapetController`, `ParapetStep`, `ParapetPath`, `ConfigParapet` |
| T-076 the walk, wobble, edge, leap, landing | Lead Animator (with Kestrel, Rook) | `ParapetPoses`, the parapet part of `AnimController`, `Poses.balance` |
| T-077 cinematic camera | Engineer | `ParapetCamera`, new `ConfigParapetCamera` in `src/Shared` |
| T-078 look of the small beam, then build it | Art Director (look), 3D Artist (build) | `docs/art/parapet-look.md`; `BridgeBuilder`, Bridge part of `ConfigWorld` |
| T-079 quiet on-screen meter | UI Designer | `BalanceGauge`, parapet part of `ConfigUI` |
| T-080 numbers | Balance | `docs/balance/parapet-steps.md` (values go to the Developer) |
| T-081 Studio check with video | QA | `docs/qa/` |

Everyone: merge `origin/feat/demo2` first, work on your own branch, commit, push, report. No Studio (QA only). No ForgeGUI.
