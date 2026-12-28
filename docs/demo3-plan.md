# Demo 3 plan (Pedro's play-test, 2026-12-27 evening)

Pedro's words:
- "the parapet that is the starting parkour i want fully changed, you know the tony hawk games where they grind the have a balance mechanic?? i want something like that, with random gushes of wind and random rains that make the floor more slippery, and also 2 or 3 jumps that have a quick time event."
- "the dragon flying around animation before landing for the test does not look good, the wings flapping looks good but not everything else"
- "lets try fixing the sword positioning in the players hand cuz it looks off"
- "the tests are still not easy to understand, theres no time to react or even look good, i want bigger visual cues"

Base for everyone: merge `origin/feat/demo2` into your own branch first. Push your branch, never main.
The Producer merges, rebuilds the place and drives Studio (one Studio driver at a time). Do not open or edit
`WingBound_DEMO2.rbxl`: Pedro is testing in it. No ForgeGUI, no paid tools, no downloads.
New script files need a stub in the place. Planned: `Shared/ConfigParapet`, `Shared/Modules/ParapetPath`,
`Shared/Modules/BalanceGauge`, `Shared/Modules/TimingRing`, `Client/Controllers/ParapetController`,
`Client/Controllers/TrialController`. Tell the Producer if you add another.
Kids first, mobile first: works on touch, keyboard and gamepad; text big and short; `--!strict`; numbers in Config.

## T-048 Parapet balance run. Owner: Developer
Files: `ConfigParapet`, `ParapetPath`, `ParapetController`, `World/BridgeBuilder`, bridge part of `ConfigWorld`, `WorldService`,
small hooks in `CameraController`, `InputController`, `TestController`, the Warden's lines in `ConfigGuide`.
- The old platforms go. Four curved stone parapets (about 2.4 studs wide, on ruined arches) join StartTerrace, Checkpoint1, 2, 3 and
  GatehousePlaza. Those piers, their markers and the server's checkpoint order and travel time checks stay. Falling respawns at the last pier, as now.
- Step on a parapet: you are locked to its path and walk forward by yourself (about 15 studs/s; stick forward faster, back slower).
  Left/right lean. The balance is an unstable pendulum (-1..1) that always tips further unless you correct it. At the end = topple and fall
  to that side. No input at all must fail in 3 to 5 s; a calm player with 0.25 s reaction must be able to finish.
- Chase camera behind, tilting a little with the lean. Dash, attack, normal jump and the shoulder lock are off while on the parapet.
- Wind: random gusts, random side. Warn about 1 s before (streaks across the screen from that side, arrow, sound), then push 1 to 1.6 s. Lean against it.
- Rain: random showers, at least one per crossing. Rain around the camera, wet dark shiny stone, message once. Wet = tips faster, lean answers slower and slides on.
- Three gaps with a quick-time jump, one each in parts 2, 3 and 4, no gust near them. Time slows on approach, the TimingRing closes, press jump
  (Space, A, touch Jump) in the window = leap in slow motion and land balanced. Too early = "Too early!" and a short lock, late or nothing = fall.
  The last gap needs a second press on landing.
- Part 1 teaches: balance only, weak. Difficulty rises per part. All numbers in `ConfigParapet`.
- Read lean from `humanoid.MoveDirection` against the path (one way for all devices). Set the local character attribute `Balance` (-1..1, nil when off)
  every frame for the body pose (T-053). Player attribute `Balancing` true while on a parapet.
- Leave a Studio test key: J puts the player at the last pier's parapet start.
Fallback: if the locked walk fights the Humanoid, move the root along the path in PreSimulation and only keep the walk animation.

## T-049 Trials you can read. Owner: Engineer. Numbers: Balance. Screen parts: UI Designer
Files: `TrialService`, `TrialController` (new), `ConfigQuest`, the trial input part of `CombatService`, the cue code in `QuestController` moves to `TrialController`.
- Before each kind of task: a short card of what to do (icon, max 6 words), then ONE slow practice try that costs no heart. Fresh again after a fail.
- One language for all timing: `TimingRing`. White/blue shield = Block, orange = Dash. Ring turns green when a press counts.
- Danger on the ground, big: claw = a lane from dragon to player that fills up to the hit; tail = a wide orange arc that fills; fire = a ring that fills plus a tall flame column.
- Longer windups, so the dragon's pose reads and the player can react. Start values, first hit / follow-ups / window: Brown 2.0 / 1.5-1.8 / 0.55, Green 1.9 / 1.4-1.7 / 0.5,
  Navy 1.8 / 1.3-1.6 / 0.48, Red 1.7 / 1.3-1.6 / 0.45, White 1.6 / 1.2-1.5 / 0.42, Black 1.45 / 1.05-1.35 / 0.38. Pedro also said earlier that trials were too easy:
  difficulty comes from longer chains, mixes and feints, not from less time to see. Balance checks these.
- Sneak: green GO, yellow "it stirs..." 0.6 s before it wakes, red FREEZE with a red screen edge. Stones: tall light beams, numbers while they show the order.
- Say why it went wrong: "Too early", "Too late", "Orange means dash!". Hearts and progress as a big row at the top, not in the text line.
- The server still decides everything.

## T-050 Sword in the hand. Owner: Kestrel. Judge: Lead Animator
Files: `MocapPlayer`, sword parts of `AnimController`, `giveSword` in `CombatService`, `Config.Sword`.
Cause found: the clips hold the handle slanted about 25 degrees through the flat block hand, so it came out of the hand's underside. A first fix is in the base
commit (`straighten`, `clipGrip`, `GUARD_GAP`), not tested. Check the maths, all four styles, idle, walk, block, draw and sheathe, NPC swords, small and large hands. Send poses to look at.

## T-051 Wild dragon in the air. Owner: Rook. Judge: Lead Animator
Files: `LandingPath`, `DragonRig` (air part), `ConfigDragon.Air` and `.Landing`.
Pedro likes the wing beat. The rest looks bad: straight up like a lift, flat ring at one speed, stiff sitting body, upright neck. A first version is in the base commit
(`flightTurns`, new `skyPoint`), not tested. Finish it: take-off with a crouch and leap, climbing turn, sails between beats, neck and head lead, tail trails, dive with
wings pulled in, wide flare with hard beats and legs reaching before the touch-down. Keep the flight free of trees and cliffs (the Producer rescans).

## T-052 Sounds. Owner: Sound
Pick from the free Roblox store (Pro Sound Effects), write to `docs/sound-demo3.md` on your branch: rain loop, gust warning, strong gust, foot slip, wobble, ring tick,
good press, bad press, leap whoosh, ground warning. Cue name, id, why, volume, what plays it. The Producer wires them.

## T-053 Balance body. Owner: Animator
Files: new block in `AnimController` and `Poses`. When the character attribute `Balance` is a number: arms out like on a tightrope, body and hips lean with it, arms windmill above 0.65,
knees soft, small steps. Over the default walk, no sword drawn. Smooth in and out. Only this block: Kestrel works in the sword part of the same file.

## T-054 Screen parts. Owner: UI Designer
Files: `Shared/Modules/BalanceGauge`, `Shared/Modules/TimingRing`; layout values in `ConfigUI`.
- `BalanceGauge.new(parent: Instance)`: `:show(on: boolean)`, `:set(balance: number, gust: number, wet: boolean)`. Curved meter over the character's head like in skating games:
  green middle, yellow, red ends, big needle; arrow and wind text on the gust's side; drop icon when wet; shakes in the red.
- `TimingRing.new(parent: Instance)`: `:show({at: number, lead: number, window: number, kind: "Jump"|"Block"|"Dash", key: string?})` (`at` = server time of the hit, `lead` = seconds the ring takes
  to close, `window` = the last seconds in which a press counts), `:result("Good"|"Early"|"Late"|"Wrong", text: string?)`, `:hide()`. Draws itself every frame. The key or the button name in the middle,
  by `UserInputService.PreferredInput`. Readable on 667x375.
- Also layout for the trial's top row (hearts, progress) and task card, as a function the Engineer can call: `TimingRing` stays separate, put these in `UISkin` or name one new module.

## T-055 Look of the parapet. Owner: Art Director
`docs/art/parapet-look.md`: one page for the Developer: stone, wet stone, arches, broken gaps, lamps, colours from `ConfigWorld.Palette`, rain and wind streak look, budget (at most 250 parts in total). First, because T-048 waits for it.
Later: judge the Producer's pictures of parapet, trials and flight.

## T-056 Rules check. Owner: Director
Read this plan as Game Director. Within the plan's limits, send at most five changes to the Producer. Pedro decided the direction, so no new direction.

## T-057 Play-test. Owner: QA. After the merge, when the Producer hands over the Studio turn.
