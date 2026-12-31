# Task queue

The Producer fills this from the Trello board (the backlog: https://trello.com/b/SXe9yBqj/wingbound). Vertical slice first: M1 to M5 cards.
Before a night run it holds at least 3x one night's capacity, highest value first. Only the Producer edits this file.
Neon's tasks go in `docs/queue/neon.md` (Antigravity, relayed by Pedro).

Status: `ready` -> `doing` -> `review` -> `done`, or `parked` (needs Pedro).

## Task format

```
### T-001: <title>  [M?]
- Status: ready
- Owner: Opus | Astra | Neon | Sol | Jules
- Trello: <card name or link>
- Owned directory: <the only paths this task may change>
- Spec: <what to build, with Config numbers and links to docs/RESEARCH.md>
- Acceptance criteria:
  - [ ] <something a playtest, screenshot or test can prove>
- Needs Studio: yes | no   (one Studio driver at a time)
- Fallback task: T-0xx     (switch to it after 15 min blocked)
- Log: <blockers, defaults chosen, result, commit>
```

## Queue

Pedro said go on 2026-12-26: work overnight, autonomously, so there is a lot to test in the morning. Read `docs/slice-contract.md` first.
Studio turn order: QA (T-001), Developer (T-003), Animator (T-010), Developer (T-013), QA (T-020). Without the turn, write code and check it offline.

### T-001: Playtest the 2026-12-03 combat tuning  [M2]
- Status: ready (waiting for Pedro to open WingBound_dev.rbxl)
- Owner: QA
- Owned directory: none (check only, change nothing)
- Spec: commit 1f860ad on `feat/combat-tuning-1203`. Playtest it in `WingBound_dev.rbxl`, whose code must first match the branch.
- Acceptance criteria:
  - [ ] No console errors on server or client
  - [ ] Attack timings match `Config.Attacks`, and NPC attacks run at player speed
  - [ ] A combo with gaps under `PRESSURE_CHAIN` (0.6 s) keeps the lock, and it ends if the defender attacks, blocks or dashes in the gap
  - [ ] Dashing in that gap counts as an escape: the 10 s cooldown starts and a second one is refused on client and server
  - [ ] In combat lasts 33 s
  - [ ] Sword walk at 11.25 studs/s jogs in all directions without foot sliding or leg twisting (screenshots)
  - [ ] Captain's sweep with the escape on cooldown: can it still be avoided? (T-002 finding 2)
  - [ ] Hit an NPC once, step beyond 6 studs, keep swinging at air: does it stay locked? (T-002 finding 3)
  - [ ] Watch for leg flicker when strafing diagonally backwards, and check sideways sprint (T-002 suspicions)
- Note: T-002 expects the third criterion to fail for block-then-release. Report it, do not fix it here.
- Needs Studio: yes
- Fallback task: none
- Log: 2026-12-26 Producer: all 40 scripts open in Studio matched the files on disk before the commit. Not playtested.
  - 2026-12-26 QA **FAIL overall**. WingBound_dev.rbxl solo Play, stopped and verified Edit. All 36 tracked Luau files matched 1f860ad and Studio (LF-normalized rolling checksums). Studio also contained TCSwordCombo/Idle/Run/Walk absent from Git. Used temporary positioning and health resets, client inputs, Action requests, replicated attributes and CombatFX. Times below are client observations in separate trials. No Script Sync, save, publish or script edits.
  1. **PASS** Console showed 3 services and 6 controllers started. Final LogService histories showed zero MessageError entries on both sides. A separate MCP probe of an uninitialized controller copy errored outside gameplay (see 4).
  2. **PASS for sampled timings** Windup to Swing in seconds, measured vs Config. Sword light 0.250 vs 0.25 and heavy 0.632 vs 0.63. NPC light 0.250-0.267 and heavy 0.632-0.650 matched player speed within frame jitter. Sweep 0.668-0.685 vs 0.67. Fists 0.290/0.867 vs 0.29/0.86. Repeated sword light starts 0.584/0.583 apart vs 0.57 nominal. Individual recovery boundaries and every cancel window unverified.
  3. **FAIL** Sparring Partner light. Lock cleared at 6.580 s, Defending true 6.630, false 6.663, next windup re-locked at 6.697 before hit at 6.963. Reproduced twice. Holding through windup prevented re-lock. In another trial player attacked 49 ms after unlock and staggered partner. Dash cleared pressure. Idle gaps can briefly unlock before the next attack restores lock within 0.6 s.
  4. **PASS server, partial client** Captain light unlocked at 1.197 s. Gap Dash request at 1.199 produced Escape(10), Dash and pressure clear at 1.248-1.249. Replicated cooldown remaining 9.966 s. Second gap at 7.766 with 100 stamina produced no client LinearVelocity and direct retry no server Dash or Escape. Separate client module probe returned early during cooldown but lacked an initialized remote outside cooldown. Live Q binding refusal unverified.
  5. **PASS** InCombatUntil showed 32.97 s remaining on receipt. Client observed clearance 0.050 s after the replicated deadline after leaving combat.
  6. **PASS speed, partial visuals** Sword WalkSpeed 11.25 in eight directions, sampled velocity 11.25-11.27. Reviewed Studio captures JogW/A/S/D, JogWA/WD/SA/SD. No obvious twisted legs. Some frames caught other poses. Stills cannot exclude sliding throughout a stride. Captures reviewed in session only.
  7. **FAIL tested evasions** With pressure and 7.27 s of escape cooldown left, sprint input directly away at sweep windup increased separation from 2.91 to 8.81 studs by Swing. Hit. Sideways attempt with 6.97 s left went from 3.13 to 6.89 and also hit. No conclusion for other starting ranges or earlier movement.
  8. **FAIL** Dummy hit at 0.715 s. Moved from 5 to 16 studs away. Lock ended at 1.248 then returned at 1.482 on windup. Four light Swings without Hit kept it locked until 3.864 and Pressured until 4.447.
  9. **PASS sampled checks** No clear flicker in backward diagonal captures. With sword drawn, 1.2 s per diagonal at 11.25 showed peak left foot rotation per frame of 12.5/12.8 degrees. Left sprint reached 26 (JogALeftShift), peak 34.2 degrees and minimum sampled foot speed 7.39 studs/s. Possible sprint sliding warrants slow-motion review.

### T-002: Review the 2026-12-03 combat tuning diff  [M2]
- Status: done (2026-12-26)
- Owner: Opus
- Owned directory: none (review only)
- Spec: read the diff of commit 1f860ad. Look for logic errors and exploits in the pressure chain and escape, client/server mismatch in `Pressured`, and conflicts with `docs/design.md`. `MIN_WINDUP` was removed and `NpcLight` winds up in 0.25 s, but design.md still says windup >= 0.5 s: say which one should change.
- Acceptance criteria:
  - [ ] Findings with file and line, ranked by severity, or a clear "no problems found"
- Needs Studio: no
- Fallback task: none
- Log: 2026-12-26 Opus: read-only review, nothing playtested. No crash or remote-trust hole found. The server still decides everything.
  1. HIGH: NpcLight windup 0.25 s cannot be parried on reaction and breaks design.md (>= 0.5 s). Call: `Config.luau` NpcLight windup 0.25 -> 0.50, keep recovery 0.32. Needs Pedro's OK.
  2. HIGH: an unparryable sweep extends the pressure lock, so dashing it can need the escape on cooldown (`CombatService.startAttack`, `onAction`).
  3. HIGH: whiffed attacks keep the lock at any distance (`CombatService.startAttack` has no range or hit check).
  4. MEDIUM: attacking or blocking in the gap does not end the chain (`pressuredBy` is never cleared).
  5. MEDIUM: the 0.6 s tail applies even if the presser stopped, left or died, and the HUD never shows Pressured.
  6. LOW: client dashes locally before it sees the lock. No exploit.
  7. LOW: stale comments and design.md text (0.6 s chain missing, fists are slower than the sword).

### T-003: Fix the pressure and escape flaws  [M2]
- Status: ready, after T-001 (Pedro approved 2026-12-26)
- Owner: Developer, diff reviewed by Engineer
- Owned directory: `src/Server/`, `src/Client/`, `src/Shared/`
- Spec: T-002 findings 2 to 5. An unparryable attack does not extend the lock, and a dash during its windup is a normal dash. Renew the lock only if the target is within reach plus a margin, and not after a whiff. Clear `pressuredBy` when, after the lock ran out, the fighter attacks or raises guard. Require a living presser in reach for the tail, and show the pressured state on the HUD. Also finding 1, approved by Pedro: `NpcLight` windup 0.25 -> 0.50 in `Config`, keep recovery 0.32, and reword design.md to "NPC windup >= 0.5 s" (lend that line to the Developer for this task).
- Acceptance criteria:
  - [ ] Each of findings 2 to 5 no longer reproduces in a playtest, with no console errors
- Needs Studio: yes
- Fallback task: none
- Log:

### T-009: Load code from disk into the dev place  [M1]
- Status: ready
- Owner: Developer
- Owned directory: `tools/dev_sync/`
- Spec: a small tool that puts every script of a chosen checkout's `src/` into the open `WingBound_dev.rbxl` through the Studio MCP, creating missing ModuleScripts. Suggested: a local server on 127.0.0.1 only, read by `execute_luau` with HttpService. It must refuse to run if the open place is not `WingBound_dev.rbxl`. Follow the file-name rules in CLAUDE.md.
- Acceptance criteria:
  - [ ] After a run, a checksum of every script matches disk
- Needs Studio: yes, briefly
- Fallback task: T-013 code

### T-010: Dragon mount and flight  [M3]
- Status: ready
- Owner: Animator
- Owned directory: DragonService, FlightController, `src/Shared/ConfigDragon.luau`, `src/Shared/Modules/DragonRig.luau`
- Spec: see the contract. A dragon built from parts with flapping wings, neck and tail motion, in 6 color and size variants. Mount, take off, fly, land, dismount on PC, gamepad and touch. Fire breath with about a 20 s cooldown, damage decided by the server. Flight must feel good on a phone: few buttons, forgiving landing, camera pulled back.
- Acceptance criteria:
  - [ ] Yard to outpost takes 25 to 45 s, no console errors
  - [ ] Falling off, dying or leaving while mounted cleans everything up
  - [ ] The server rejects impossible speeds and positions
- Needs Studio: yes, after T-003
- Fallback task: wing, tail and landing animation polish

### T-011: Slice world greybox, built by code  [M4]
- Status: ready
- Owner: 3D Artist
- Owned directory: WorldService, `src/Server/World/`, `src/Shared/ConfigWorld.luau`
- Spec: see the contract. Readable shapes and lighting, not flat grey boxes. Bridge obby for beginners: 60 to 90 s, 3 checkpoints, respawn on fall. Keep it under about 3000 parts, all anchored, for phones.
- Acceptance criteria:
  - [ ] Every marker exists and stands on solid ground
  - [ ] The bridge can be finished with normal jumps (jump height 7.2, walk speed 16)
- Needs Studio: no (QA checks it)
- Fallback task: T-012

### T-012: Dragon models in Blender  [M3]
- Status: ready, after T-011
- Owner: 3D Artist, variants by 3D Intern
- Owned directory: `art/models/dragons/`
- Spec: original designs, 3 body types (small and quick, medium, large). Blender can run headless: `"C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" --background --python <script>`. Under 10k triangles each. Save the .blend, a .glb and rendered PNGs so Pedro can judge them. Do not import into Roblox.
- Acceptance criteria:
  - [ ] 3 models with front, side and flying renders
- Needs Studio: no
- Fallback task: outpost props

### T-013: Quest flow, bonding trial, raider and captain encounter  [M4]
- Status: ready, after T-003
- Owner: Developer
- Owned directory: QuestService, TrialService, QuestController, `src/Shared/ConfigQuest.luau`, and the combat files
- Spec: see the contract. Raiders and the Captain spawn at the outpost markers with the `CombatNPC` tag. The captain fight ends with a done screen and a replay button.
- Acceptance criteria:
  - [ ] One player can go from `Bridge` to `Done` in 15 to 20 minutes with no console errors
  - [ ] Dying, leaving or resetting at any step does not break the flow
- Needs Studio: yes
- Fallback task: unit tests for QuestService

### T-014: Sound effect drafts  [M4]
- Status: ready
- Owner: Sound
- Owned directory: `art/audio/`
- Spec: original short drafts made by script (synthesis, no samples, no downloads): parry, block, hit, heavy hit, dash, posture break, wing flap, fire breath, bond success, quest step. WAV, plus a list with where each one plays.
- Acceptance criteria:
  - [ ] 10 files, no clipping, each under 3 s
- Needs Studio: no
- Fallback task: 2 variants of the parry sound

### T-015: Dragon and place concepts  [M3]
- Status: ready
- Owner: Concept Artist
- Owned directory: `art/concepts/`
- Spec: original concept images for the 6 dragon variants and the outpost, kid friendly, readable shapes. Only image generation included in Pedro's plan. If none is available in the CLI, write the prompts and shape notes instead.
- Acceptance criteria:
  - [ ] An index file with each image or prompt and what it is for
- Needs Studio: no
- Fallback task: color palettes per dragon

### T-020: Full playtest of the slice  [M5]
- Status: ready, after T-013
- Owner: QA
- Owned directory: `docs/qa/`
- Spec: play the whole loop on the night branch in the dev place, also with phone sizes in the Device Simulator. Log bugs with steps, screenshot and suspected file. The Producer sends them to the owner, then QA retests.
- Acceptance criteria:
  - [ ] Report in `docs/qa/2026-12-26.md` with pass or fail per step
- Needs Studio: yes
- Fallback task: check the other branches offline

### T-021: Retest phone buttons and trial timing  [M5]
- Status: done, results in docs/qa/2026-12-26.md; retests of the fixes listed in T-034, T-035, T-036
- Owner: QA
- Owned directory: `docs/qa/`
- Spec: sync the latest night branch into the dev place, then:
  0. New since T-020: compact buttons around Jump and new art. Press every button (combat, and dragon on foot and mounted) and confirm that it does its action.
     Combat presses already seen on iPhone 16. Still open: dragon buttons, and rotating while mounted. Studio MCP mouse input on a notch phone: x = AbsolutePosition + left inset (59 on iPhone 16), y = AbsolutePosition with nothing added, and hold for about 120 ms.
  1. Block fully visible and pressable on 667x375 and 844x390: gamepad to touch switch, fresh start, after switching preset. No overlap with Jump, also after bonding.
  2. Trial: a defense on the signal passes, at the shown zero passes, none fails and restarts the year. Also try a player who taps parry many times: an early tap starts the 0.5 s parry cooldown.
  3. New world look: fly the whole route to the outpost and past the four rock spires (solid now), land, walk the bridge and every clearing. Fly low from DragonSpot1 to the outpost (a climb pause of about 2 s at the second spire is expected), fly out over the woods rim (dragons should pass the invisible walls), and watch for floors loading before the rock. Report anything that blocks, and the white and red attack flashes in the new light. FPS with a phone preset.
  3. If quota allows, a run without helpers: the bridge on foot with its time, and one raider fight without changing health.
- Acceptance criteria:
  - [ ] Results added to `docs/qa/2026-12-26.md`
- Needs Studio: yes
- HUD checks (T-031): distance text at the start of the flight, the quest panel while the swipe countdown runs, one real fight, and one tablet (small bars there are known).
- Fallback task: none

### T-022: Dragons v2, realistic and epic  [M3]
- Status: in progress
- Owner: 3D Artist
- Owned directory: `art/models/dragons/`
- Reference: `art/concepts/dragon_03_red_epic.png`. Pedro, 2026-12-26: "thats how i like it, adapt the dragons to look more similar to that using our sources". This replaces the chunky look and the flat-color, no-texture rule in `docs/style-guide.md` for dragons.
- Spec: Blender only, our own work. No ForgeGUI, no paid tools, no downloaded models.
  1. Red first. Match the picture: long arched neck, deep chest, muscular shoulders and thighs, slim waist, small noble head with brow ridge and closed mouth, three pairs of flame-curved horns fading from dark to orange, large overlapping belly and shoulder scales, back spikes down to a barbed tail, clawed toes, wings about twice the body length with an arm, a thumb claw, finger bones and scalloped membrane. Clear seat behind the neck.
  2. One continuous organic body (for example skin modifier or metaballs, remesh, sculpted detail), not stacked balls and cylinders. Bake scale detail, shading and color to textures (1024 px at most) on a low version.
  3. Game mesh: at most 20,000 triangles for the whole dragon. Bones named like the current pivots (Root, Body, Neck, Head, Jaw, Tail1..3, WingL/R_Shoulder, WingL/R_Outer, LegFL/FR/BL/BR). Smooth wing membranes, closed joints.
  4. Render from the same angle as the picture, put both side by side, list the differences and fix the biggest ones. At least three rounds.
  5. Stop after Red and report. The Art Director compares it with the picture. Only after a PASS make the other five, each keeping its own horns, tail, size and colors.
- Acceptance criteria:
  - [ ] Side by side render against the picture, plus front, side, flying and 100 px views
  - [ ] Triangle count, texture sizes and what was not tested, in `REPORT.md`
  - [ ] New files named `WB_DragonV2_*`; the v1 files stay
- Needs Studio: no
- Fallback task: improve the wing membranes and horns

### T-023: Polish walking, punching and sword swings  [M2]
- Status: first pass done offline (0b74af9), in review by the Engineer and Lead Animator; Studio captures after QA. No credits spent
- Owner: Animator, reviewed by the Lead Animator
- Owned directory: animation modules in `src/Shared/Mocap`, `src/Shared/Modules` (Poses, AnimClips, FootLock, ArmIK, MocapPlayer) and `AnimController`
- Spec: Pedro, 2026-12-26: "not change them but polish them to look cool and satisfying". Same moves and same combat timings: the hit moments, windups and lengths in Config stay. Improve anticipation, easing, follow-through, hip and shoulder weight, foot planting, blends between moves, and a short hold on impact.
- ForgeGUI: allowed for this task only. Read the balance on forgegui.com/plans before and after every paid call. It must never go below 80,000 (134,842 at 03:59 on 2026-12-26). First check with free calls whether it can really help: its animation tool makes new clips for its own skeleton from a fixed list, and nothing seen so far edits our clips. If it cannot polish ours, do not spend.
- Acceptance criteria:
  - [ ] Before and after captures of walk, punches and sword swings
  - [ ] Combat timings unchanged, console clean
  - [ ] Credits before and after, in the report
- Needs Studio: yes, after QA finishes T-021
- Fallback task: none

### T-024: Polish brief for walk, punches and sword swings  [M2]
- Status: done
- Owner: Lead Animator
- Owned directory: `docs/animation/`
- Spec: read the current animation code and write the brief the Animator follows in T-023: per move, what looks weak and which exact values to change (anticipation, easing, follow-through, hips and shoulders, foot plant, blend, impact hold). Same moves, same combat timings. Read only for code. Not judged in motion, so mark what must be checked in Studio.
- Fallback task: none

### T-025: Security review of the slice  [M5]
- Status: done
- Owner: Security
- Owned directory: `docs/security/`
- Spec: read only. Every remote and its checks (type, range, rate, state), what a cheater could skip (bridge, trial, bond, waves, Captain), and per finding the file, line, how to abuse it and the smallest fix. No DataStore or monetisation edits.
- Fallback task: none

### T-026: Realistic references for the other five dragons  [M3]
- Status: done: all six realistic pictures in art/concepts, checked by the Art Director (use them for colour, head, horns and tail, not for the outline)
- Owner: Concept Artist
- Owned directory: `art/concepts/`
- Spec: same style and quality as `dragon_03_red_epic.png` (Pedro: "thats how i like it"), one picture each for Green, Dark Navy Blue, Brown, White with blue eyes, Black. Each keeps its own horns, tail, size and colors. Only image generation included in the plan, never ForgeGUI.
- Fallback task: written shape notes and palettes

### T-027: World look brief  [M4]
- Status: done
- Owner: Art Director
- Owned directory: `docs/style-guide.md`
- Spec: Pedro wants the game to look better, realistic and epic. From the QA screenshots and `src/Server/World`, list the ten changes that improve the bridge, woods, yard and outpost most (lighting, sky, materials, colors, shapes), with exact values, by code only, phone friendly. Align the dragon section with the picture Pedro chose.
- Fallback task: none

### T-028: Small security fixes  [M5]
- Status: merged, Engineer and Security PASS, in WingBound_dev.rbxl; Producer saw the normal bridge and yard work; waiting for QA (flight 20 s, hits through walls, attack speed, two players)
- Owner: Developer
- Owned directory: `src/Server/Services/`, `src/Shared/Config*.luau`
- Spec: `docs/security/2026-12-26-slice-review.md`, findings 2, 3, 8, 9 and the two small parts of 1 (minimum time between checkpoints, flight counted only near the pad). Then 5. Leave 4, 6 and 10: design choices. Numbers go in Config. Honest players must notice no difference. Reviewed by the Engineer, then Security, then QA in Studio.
- Fallback task: 7

### T-029: World look, second half  [M4]
- Status: built and seen in Studio, waiting for QA (T-021 step 3)
- Owner: 3D Intern
- Owned directory: `src/Server/World/`
- Spec: `docs/style-guide.md`, world brief items 6 (bridge braces, posts, rubble), 8 (tower roofs, merlons, window slits), 9 (boulders, fallen logs, rim pines) and 10 (palisade, tower roofs, smoke). Items 1 to 5, the fires, blue banners and pines are done by the Producer (`WorldTerrain`, `WorldParts`). Code only, no Studio: the Producer runs it. Keep under 3,000 parts (1,278 now), decor without collision, never block a path, jump, marker or fight floor.
- Fallback task: one item at a time, in that order

### T-030: The other five realistic dragons  [M3]
- Status: Red and Green PASS; Brown in its second round since 08:31 (docs/T-030-review-2.md); then Navy, White, Black
- Owner: 3D Artist
- Owned directory: `art/models/dragons/`
- Spec: Red v2 is approved. First put `docs/T-022-review-3.md` items 3, 4 and 5 into the shared build script and rebuild Red with them. Then Green, stop for one review by the Art Director, then Brown, Dark Navy Blue, White with blue eyes, Black. Bodies, sizes, horns and tails from `docs/style-guide.md`; look from `art/concepts/dragon_0X_*_epic.png`, or the shape notes in `art/concepts/INDEX.md` where a picture is missing. Under 20,000 triangles, 17 bones with the same names, 1024 maps. Each must be recognizable by outline alone.
- Fallback task: none

### T-031: Smaller, clearer HUD  [M5]
- Status: merged, Engineer PASS, waiting for QA (checks added to T-021)
- Owner: UI Designer
- Owned directory: `src/Client/Controllers/HUDController.luau`, `src/Client/Controllers/QuestController.luau`, `src/Shared/ConfigUI.luau`
- Spec: Pedro on the buttons: "covering too much of the screen, compact them more". Do the same for the rest: quest panel (says "Cross the bridge" twice), compass, minimap, health bars. See `docs/qa/world-look/after_*.jpg`. Measure the share of a 667x375 screen covered now and after; aim for half. Readable for kids: text at least 12 px on a phone, bars still clear in a fight. Do not touch the touch buttons or any quest logic. Code on your branch, no Studio: the Producer tests it.
- Fallback task: none

### T-032: Slice pacing check  [M5]
- Status: done; decisions in `docs/T-032-decisions.md`, built in T-034
- Owner: Balance
- Owned directory: `docs/balance/`
- Spec: read only for code. With the numbers in `src/Shared/Config*.luau`, calculate for a new kid and for a good player: minutes per step from bridge to Captain, hits to die and to win in every fight, flight time, trial fail chance. Flag anything outside a 15 to 25 minute first run, too hard for a kid, or boring. At most 6 changes with exact values.
- Fallback task: none

### T-033: Area ambience and parry variants  [M4]
- Status: drafts done, waiting for Pedro to listen (files in `art/audio/`)
- Owner: Sound
- Owned directory: `audio/`
- Spec: same local method as T-014, no downloads, no paid tools. Two more parry variants, plus loopable quiet ambience: canyon wind (bridge), birds and leaves (woods), low wind and distant fire (outpost). Each loop 20 to 30 s, no audible seam, under 1 MB. Drafts only, no uploads.
- Fallback task: none

### T-034: Kinder fights, sword kept, clearer yard  [M5]
- Status: merged, in WingBound_dev.rbxl; Producer played it 08:00 on PC: yard asks for the sword first, a held Block counts once, three fresh presses finish; trial presses at the displayed zero 3/3, 0.10 and 0.15 s later 2/2; sword back after 4 of 4 deaths; year restart takes the sword. QA still: lag, 10+ zero presses, phone, raiders and Captain with the new numbers
- Owner: Developer
- Owned directory: `src/Server/Services/`, `src/Shared/Config*.luau`
- Spec: `docs/T-032-decisions.md`, in its order: numbers (a), sword back after a death (b), take the sword first (c), three fresh presses in the yard (d). Not (e): Pedro decides. All switches and numbers in Config. No saving. Reviewed by the Engineer, then QA with the list under "Build and check".
- Also from QA (T-021): a press on the first frame that shows "Swipe in 0.0" can fail. The number is server text, sent about every 80 ms plus network time; it appeared 68 ms late (passed) and 119 ms late (failed), with only 150 ms of grace. `SwipeDelay` 0.3 from the decisions gives more room. Also let the client draw the countdown itself every frame from `SwipeAt` and the server time, so the shown zero is the real zero; the server keeps deciding. The numbers in (a) that touch the trial come first. QuestController is allowed for this. QA repeats the zero press at least 10 times, also with simulated lag.
- Fallback task: none

### T-035: Dragon buttons freeze when touch turns on mid-game  [M3]
- Status: merged; Producer tried it in Studio 07:52: switch PC to iPhone 7, then Fire, Mount, Fly, Land, Off all right, countdown runs out. QA still checks the combat buttons after dismount, mounted death and respawn on a normal phone start
- Owner: Animator
- Owned directory: `src/Client/Controllers/FlightController.luau`
- Spec: found by QA in T-021. Play started as desktop, then became a phone. After mounting, the button still said Mount, Fly and Off never appeared, and the Fire countdown stuck at 1; no console error. Likely cause, not proven: in `refresh()` the loop with `CAS:GetButton("WB_...")` runs before the dragon buttons are updated and waits forever when the combat buttons were never created. Fix so it cannot matter: update the dragon buttons first, then hide the combat buttons in a separate thread, at most one waiting per button, and check again that the player is still mounted before hiding. On dismount every hidden button must come back. Also have the Engineer check `applyTouchLayout` in InputController, which calls GetButton too. This may also hit a PC with a touch screen.
- Not a bug, for T-034: seven rapid taps starting early failed the trial and restarted the year. The wider window does NOT fix this: every release restarts the cooldown, so steady fast tapping never counts (Engineer's simulation). Director decides, see T-037.
- Fallback task: T-023

### T-036: Dragons stuck at the invisible woods walls  [M4]
- Status: merged; Producer tried it in Studio 07:52: longest pause on the way 0.1 s, players on foot stopped at all five walls. QA repeats the flight with real keys and times it, and lands on the ridge
- Owner: Producer (own mistake from T-029)
- Owned directory: `WoodsBuilder.luau`, one line in `DragonService.luau`
- Spec: QA flies from DragonSpot1 to the outpost holding only the direction (a pause of about 1 s at the cliff is possible, 5 s is not), walks into all five walls on foot (must stop), and lands on the ridge, dismounts and mounts again.
- Also seen by QA, low: LandingRingCrossA appears before the outpost rock under it while flying in.
- Fallback task: none

### T-037: Fast tapping in the trial and yard  [M5]
- Status: decided, waiting for the ChatGPT reset, stays with the Developer
- Owner: Developer, after the ChatGPT reset
- Owned directory: `CombatService.luau`, `TrialService.luau`, `QuestService.luau`
- Spec: section T-037 of `docs/T-032-decisions.md`: a Block press counts in the trial and yard lesson even during the cooldown, fights unchanged. Background: taps every 0.55 s or faster pass 0% of swipes, because each release restarts the 0.5 s parry cooldown. Also the Engineer's note 2: move the YardReleaseHint line above the early return in DefendUp.
- Fallback task: none

### T-038: Nicer story cards  [M5]
- Status: merged (1b1b37b), Engineer PASS; three small notes with the UI Designer; not in Studio yet, waits until Pedro is done testing there
- Owner: UI Designer; code review by the Engineer
- Owned directory: card code in `src/Client/Controllers/QuestController.luau`, card values in `src/Shared/ConfigUI.luau`
- Spec: the cards "Your first year begins again", "Name your dragon", the trial warning and choice, and "To be continued" look plain: text floating in a big empty box. Same style as the HUD, clear for children, thumb-size buttons on a 667x375 phone, short appear animation. No new pictures, no ForgeGUI. Names, texts and what the buttons send stay the same. Do not touch the swipe countdown (T-037).
- Fallback task: none

### T-091: Leaving a fire circle must never end the trial
- Status: doing. Owner: Developer. From Pedro playing Demo 4 (2026-12-29): "on the black dragon test but when i left the circle before it filled it still counted as a death and lost all my hearts".
- Likely cause (read in the code, not reproduced): `TrialService` returns "Fail" the moment the player is more than `Leash` (33 studs) from the clearing's centre, with no warning. Fire circles land where the player stands, up to 10 waves, so escaping them drives the player over that line.
- Wanted: stepping out never fails at once. Clear words ("Come back to the dragon!") and a visible edge, a few seconds to return, at most one heart lost per timeout, never all. Fire circles and their escape room stay inside the clearing. Leaving for good still ends the trial. Fire judged fairly for a player who was out when the circle filled on their screen (ping), the same size drawn as judged.
- Done when: an offline test reproduces the old instant fail, then shows running straight out of every wave of Black's trial costs no heart; all six dragons and the Bond phase checked.

Pedro, 2026-12-29: "For the dragon test that we have to block with the circle timing, we can vary the speeds so it doesnt seems so monotonous, for the unblockable attacks i want to have a red flash like there is in sekiro like a big letter above the enemies head to indicate you cant block it, also i want to change completely the dragon models, they look like children toys and way too small, i want the smallest to be bigger than the biggest one we have rn, thus leaeding the other ones to be huge"

### T-092: Block rhythm with varied speeds
- Status: doing. Numbers: Balance. Code: Developer. Files: `TrialService`, `ConfigQuest`; ring drawing in `TimingRing` (UI Designer) only if needed.
- Within one chain the ring must close at clearly different speeds: slow heavy, normal, quick, a held one that waits before it falls, quick doubles. Named patterns per dragon, never the same one twice in a row. Brown gentle, Black wildest.
- The dragon's wind-up, ring, ground mark and sound always tell the same time. Every hit stays fair for a child on a phone: Balance sets the shortest allowed time and checks success rates.

### T-093: Red danger sign for attacks you cannot block
- Status: doing. Sign: UI Designer. Code: Developer. Used for the Captain's sweep (`NpcSweep`) and every dash-only dragon attack.
- A short red flash and one big red symbol above the attacker's head, with its own sound, the moment the attack starts; readable at phone size and at any camera angle, also for colour-blind players (shape and sound, not colour alone).
- Our own WingBound rune, not the sign or sound of another game. Red now means "cannot block, dash" everywhere: the orange dash cues change to it; fire circles and the Sneak trial must stay easy to tell apart.

### T-094: New dragon models, realistic and huge
- Status: waiting for Pedro's reference photos and choice of tool. Replaces the look of T-083 and T-088 (Red V3 round 1 stops); the 48-bone skeleton and the motion stay.
- Sizes: the smallest new dragon stands taller than today's Black (1.24). **Pedro decided 2026-12-29, replaces every earlier number:** "MASSIVELY bigger than us not just 3 times bigger, the smallest should be 5x bigger, medium 8x bigger, and the biggest be 10x bigger". Measured at the back, standing, against a player of 5.2 studs: Brown 5x (26 studs), Green 6x (31), Navy 7x (36), Red 8x (42), White 9x (47), Black 10x (52). Art Director confirms with a size sheet beside a player; Lead Animator lists what must grow.
- Reference photos guide mood, build and skin. Do not copy a design from a film or game; the photos stay out of git.
- Photos so far: Black and Red (Pedro's computer only: `Documents/Roblox Games/WingBound-dev/dragon-photos`). Black: tall, lean, long upright neck, spine crest from head to tail, long swept horns, glossy overlapping scales, heavy wing arm with thin glowing skin. Red: massive chest and arms, torn wing edges, warm orange-red with a pale gold throat and belly, bony brow and beard. Green: long, low and graceful, long curved neck, leafy frill and thin horns, sunlit see-through wings. Brown: grey-brown stony hide, orange spikes along the neck and tail, glowing amber wings, long whip tail. White: heavy pale body with visible muscle, crocodile jaws, bony plates and chin spikes, wings washed with blue and sand. Navy: upright and proud, layered chest plates shining like steel, feathery blue spikes on neck and arms, tall ridged horns, deep blue wing folds, strong bent hind legs. Build sheets for Black and Red: `docs/art/dragon-v4-black-red.md` (agent/art-director cdc2a35).

### T-095: A world and a test that fit giants
- Status: doing. Plan: Director, with numbers from the Lead Animator and Art Director; the Producer approves before anything is built.
- Today's clearings (34 studs), pines, valley walls (about 400 studs apart), landing scene, trial arena, camera, ride height and saddle were made for a dragon three times a player at most. Wings of the big ones may be 150 studs or more.
- Default to work from: the dragons are seen far off and in the sky; the chosen one lands on one big open field, one dragon at a time. The player fights what is in reach (claws, tail, head coming down, fire). Six trials keep their own tasks.
- **Measured by the Lead Animator (Red's stand-in shape, plus or minus 20%), Brown / Red / Black in studs:** wingspan 156 / 251 / 310, length 92 / 149 / 185, standing height 55 / 88 / 109. Tree-free landing radius 90 / 140 / 170 plus one open side: **one field of radius 170 fits all six.** Circling needs about 380, so above the hills. Beats 3 / 4 / 4.5 s with more gliding, quicker at take-off. Speed about 85 / 110 / 120 studs a second (36 looks parked). Camera 100 to 250 studs away. Rider: small saddle at the neck base with its own pose and a way up. Trial: one claw, tail tip, lowered head and fire, with longer wind-ups; whole-body lunges no longer fit. Clearances, ceiling, wall checks, outpost pad and draw distances must grow.
- **Knees (Pedro 2026-12-29):** "notice allso how dragons alsohave knees that can bend, that way the animation will look way better, make sure to remind the animator of that". Hind leg: thigh forward, knee, shin back, raised ankle, long foot on its toes; front leg: elbow and wrist. They bend and stretch in the crouch, leap, landing, steps, weight shifts and trailing in flight.
- **Producer decisions 2026-12-29:** saddle of the giants sits at the neck base and is weighted to `Chest`, not `Body`; Black's block window is 0.50 s (was 0.42); block rhythm table: `docs/balance/block-rhythm.md` (agent/balance 25779f1). Build sheets for all six: agent/art-director 89cdca0. 3D work starts after Pedro chooses the tool and the 3D Artist checks Roblox's mesh and texture limits.
- **Pedro 2026-12-29, changes the approved plan:** the area where the dragons are met must be "way bigger asweel to fit all". So the valley grows until all six giants have their own landing ground at the same time, instead of one shared field with turns. (In anything players see it is called the Bonding Woods or valley, never by a name from a book.)
- **Reach and room (Lead Animator, Red / Black, ring radius 30, inner 19; from the chest joint to the ring centre):** stand 52 / 58 away, body turned 40 degrees, neck bent back to the ring. Paw reaches the centre with a new low pose, all of the inner 19 only with one heavy step of 15 / 18 in the wind-up. Tail reaches all of it if the body turns about 45 degrees more. Lowered head reaches about the centre. Worked out, no new pose built.
- **All six at once (Brown / Red / Black):** standing with folded wings 38x93 / 62x150 / 77x186; smallest distance middle to middle while one lands or takes off beside one of its own size 140 / 210 / 260, Black beside Brown about 215. Six resting in fixed places with only one flying at a time saves most ground.
- **Pedro 2026-12-29:** yes, in the demo all six dragons are always there; rarity (Black 5%, White 20%) can come back later.

### Demo 5 (2026-12-29)
- Merged and reviewed (Engineer PASS): T-091 fire circle fix, T-092 block rhythm with held claw, T-093 red danger sign, phone ring fix. Building waits until Studio is free (Pedro is in Play in Demo 4); `DangerSign` needs an empty stub in BASE.
- After Demo 5: red sign shows for another player's Captain (Developer, FXController Windup: skip when QuestOwner is set and not me); claw should stand still for the whole WAIT (Lead Animator); a player can leave during practice between tasks and pick the dragon again with full hearts (Developer, TrialService practice branch).
- T-094 Black: first ForgeGUI picture made (`WingBound-dev/dragon-models/black/black_concept_1.png`); hind legs too straight, a second try needs Pedro's OK for the cost.
- **Demo 5 built 2026-12-29 01:16** from 8924406 (93 scripts match), QA tests it as T-096. BASE has the `DangerSign` stub; backup `WingBound_BASE_before_demo5.rbxl`.
- **T-094:** Pedro allows about 20,000 ForgeGUI credits for Black, then judges it before any other dragon. Three pictures made, `black_concept_3.png` chosen (bent legs, free tail); one model job started from it (request wb-black-v4-model-1).
- **T-094 Black model 1 made** (`dragon-models/black/black_v4_model.glb`, 15,542 triangles, one mesh, 2048 textures, no bones). Shape good: bent hind legs, clear wings, long tail (curves to one side). Weak: skin too smooth and shiny, snout and teeth rough up close, scales nearly gone. Waits for Pedro; no more credits until then.

### New dragon sizes (Pedro, 2026-12-29, replaces 5x/8x/10x)
Pedro: "maybe that is too big hahaahah, do the smallest 3x bigger than us, the medium 5x, and the biggest 7x". Height at the back, player 5.2 studs: Brown 3x (16), Green 4x (21), Navy 5x (26), Red 5.5x (29), White 6x (31), Black 7x (36).
- **Black V4 look approved by Pedro 2026-12-29:** "but the appearance is perfect". Only repairs and bones from here, nothing that changes the look. The other five follow this quality; their ForgeGUI cost still needs his OK.
- **T-095 Balance check of revision 4 (on paper): fine, no numbers change.** Tail from 1.5 s: only Navy Q 1.2 and Black N 1.4 become sideways paws; turning back after a tail must fit 0.6 s. Brown ring 17 fair (look on a phone). Fire waves: 0 of 9,000 burnt. **Developer:** leash per dragon = ring radius + 3 (today 33).
- **T-094:** Black cost about 9,500 credits; Pedro allows up to 19,000 for Red and Brown, and sees each picture before its model.
- **T-094 Red and Brown models made** (`dragon-models/red/red_v4_model.glb`, `brown/brown_v4_model.glb`, about 15,600 triangles each, no bones; Red 1 picture, Brown 2, one model each). Pedro approved both pictures. Better skin than Black. To repair: tail end bends to one side, pale wing edge spots, Brown has loose-looking bits by the horns. Next: Green, Navy, White when Pedro says so about credits.
- **Goal tonight (Pedro, 2026-12-29):** "work until the three are in the gme then stop": Black, Red and Brown V4 in the game, then everybody stops. He tests tomorrow.
- **Goal changed (Pedro, same night):** "not just standing, i want the working": the three fly in, land, fight their trial, bond, are mounted, fly and land. One dragon complete first, then the other two; then everybody stops.
- **T-084/T-085/T-086 merged 2026-12-29 (Engineer PASS, round 2).** Not in Demo 5 (built before). The next build needs stubs in BASE: `DragonFlight`, `DragonGround`, `LandingShots`. Later: a landing asked for 1.5 studs above ground puts Black 4.3 studs in for a moment (Rook). Not covered yet: sizes 36/29/16, the V4 rigs, Studio, phone.
- **Usage limit (Pedro):** Claude weekly was at 88% at 01:50; everybody stops at 95%. Kestrel and Rook stay paused; Codex and Gemini do most of the work. **Developer at 4:00:** start agent/developer-giants from this feat/demo2, Black first.
- **Merged 2026-12-29 (Engineer PASS):** T-095 giants e534cb8, Demo 5 follow-ups b30a1b6. Next build = Demo 6: BASE stubs `DragonFlight`, `DragonGround`, `LandingShots` (Shared.Modules), `GiantModels` (Server.World). Black upload waits for Pedro: folder access in Studio.
- **T-096 Demo 5: QA PASS on all five** (report agent/qa d0e157a). Open for the UI Designer: on a phone Black's red sign covers hearts, progress bar and practice card; Captain's PRESSURED dash hint is still orange.
- **Demo 6 built 2026-12-29** from 9357dd8 (97 scripts match, starts without errors), giants with the old models scaled up until Black V4 is uploaded. QA tests it as T-097.
- **Demo 7 built 2026-12-30:** Demo 6 + the real Black V4 (asset 109585476685944, uploaded from the 3D Artist repair of Dec 29 12:56, which still needs a commit on agent/artist-3d). Loads as V4 at full size, trial and ride not played yet. In the golden game light the glossy skin looks brown: less shine or a cooler tint if Pedro dislikes it. Uploads go through the published place 93779471850028, which holds the permission. Waiting: camera fix 08dfc47 (review), Red and Brown.
- **T-098 (Pedro, 2026-12-30):** "the animation looks like complete ass for the black dragon, get the animator to re do it". Lead Animator redoes Black, judged on the real rig in Studio: first idle + landing with a clip for Pedro, then attacks (with the missing tail, breath, bite, sideways paw), then flight. Red and Brown animation waits for his yes.
- **T-099 look upgrade (Pedro, 2026-12-30):** "also use these images to better the appearance", 15 reference frames in `WingBound-dev/look-refs/` (out of git, techniques only). Art Director writes `docs/art/look-upgrade.md` with the first five to build, then the Developer builds, then QA checks frame rate on a phone.
- **2026-12-30: Claude weekly at 93%, limit 95%.** Claude agents stopped. QA (Codex) records and finds the faults of T-098 in Studio; Developer (Codex) builds the first five of T-099 (agent/art-director 150f658) with camera fix 08dfc47 on agent/developer-look; 3D Artist (Gemini) does Red, then Brown. After the weekly reset: Lead Animator redoes Black from the QA report, Engineer reviews, then the next build.
