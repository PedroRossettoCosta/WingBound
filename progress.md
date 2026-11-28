# WingBound progress log

Read this at the start of every chat about WingBound. Update it at the end of any session that changes the game, design or board.
Newest entries at the top of the log. Keep "Current state" short and true.

## Current state (updated 2026-11-28, end of session)
- **Milestone:** M2 Combat core. Combat systems work and the user likes the parry timing (window now 0.30 s, blocking costs heavy posture). Main focus right now: **animation quality**.
- **Animation setup:** R15. AI-generated clips (`Shared/Modules/AnimClips.luau`) drive the body; our IK drives the sword arms (`Poses.luau` + `ArmIK.luau`), all timed to the server clock. Angled shoulder-width idle stance, curved katana + scabbard, X sheathes/draws.
- **Next session (user said "a lot I want adjusted in these animations, tomorrow"):** ask what to adjust per move; options: tweak Poses (sword arcs), regenerate clips with better prompts, video mocap (Roblox Animation Capture / Rokoko) for weak moves, draw/sheathe flourish, maybe a real R15 armature in Blender so the user's edits import back into Studio.
- **Rule:** every animation change -> re-export with `tools/export_to_blender.luau` + rebuild `art/combat_animations_review.blend`. Claude may stop Studio Play anytime.
- **Known gaps:** no sounds; mobile buttons untested in Device Simulator; Raider/Captain in temporary `RaiderTestArea`; DataStore saving and bridge tutorial not started.
- **Open decisions:** see `docs/design.md` > Open decisions.

## Where things are
| What | Where |
| --- | --- |
| Place file | `C:\Users\USER\Documents\Roblox Games\WingBound.rbxl` (local, not published) |
| Code repo | `C:\Users\USER\Documents\GitHub\WingBound` (Script Sync into `src/`), GitHub: https://github.com/PedroRossettoCosta/WingBound (branch `main`) |
| MVP doc (living, user edits it) | https://claude.ai/artifact/9GkbokoVVhQxWPEYH1RoFM |
| Code-facing design summary | `docs/design.md` |
| Full vision | `docs/Wingbound_GDD_v0.1.pdf` |
| Task board | https://trello.com/b/SXe9yBqj/wingbound |

## What exists in the game
- `ReplicatedStorage.Shared.Config`: all tunable numbers (combat, dragon colors).
- `ServerScriptService.Server.Main`: loads every ModuleScript in `Server/Services` (Init, then Start).
- `StarterPlayerScripts.Client.Main`: loads every ModuleScript in `Client/Controllers` (Init, then Start).
- `Shared.Modules.Net`: remotes `Action` (client -> server button presses) and `CombatFX` (server -> clients effects).
- `Server.Services.CombatService`: all fighter state (posture, stamina, defend/parry, attacks, stun, i-frames, sprint, WalkSpeed). Mirrors state as character attributes.
- `Server.Services.NPCService`: models tagged `CombatNPC` fight; `Behavior` attribute = Dummy / Sparring / Raider / Captain; respawn on death.
- `Shared.Modules.Poses` + `Client.Controllers.AnimController`: procedural upper-body combat animation (layers Ready -> Block -> Broken -> Action), written to joint Transforms in PreSimulation after the Animator. Attacks timed by server time from the Windup event. Debug: set attribute `DebugPose` ("Block", "Light1.strike") on a fighter to freeze a pose. Works with Motor6D and AnimationConstraint joints.
- NPCs: their `Animate` was converted to a server Script (place file only, not synced) with the LocalPlayer chat hook disabled, so they walk/idle.
- CombatService welds a placeholder sword (`WB_Sword`, attribute `HasSword`) to every non-Dummy fighter.
- `Client.Controllers`: InputController (keys + touch buttons, client-side dash), CameraController (shift-lock), HUDController (bars + PARRY! text), FXController (telegraph flashes, sparks, NPC bars).
- Workspace: baseplate, spawn, `TrainingYard` (Training Dummy, Sparring Partner), `RaiderTestArea` (Raider, Raider Captain at z ~ -135).
- Verified by automated playtest 2026-11-28: parry, block, missed tap = hit, no press = hit, light combo + finisher, heavy, posture break = 2x damage, sprint speed/stamina, dash dodges unparryable sweep, block can't stop the sweep. No console errors.

## Log
### 2026-11-28
- **Angled idle + sheathe (2026-11-28):** shift lock kept the body squared to the camera; now an idle stance offset (`Poses.IdleStanceOffset`) layers on top of the idle clip while standing still: body turned ~25 deg toward the sword side, staggered feet at shoulder width. Ready guard = one-handed low guard, blade forward-right rising ~30 deg. Curved katana (3 blade segments) + curved two-part scabbard on the left hip. **X (gamepad Y, touch "Sword") sheathes/draws** (server `ToggleSheath`, 0.4 s cooldown, not mid-attack/stunned/blocking): sheathed = sword in scabbard, attack/parry/block disabled, `HasSword` false -> normal Roblox idle/walk; drawn = combat animations. Verified both directions. Blender idle updated (rule followed). No draw/sheathe animation yet (instant swap).
- **Hybrid animation (2026-11-28):** user liked the realism but: idle crouched too low, swings didn't swing the sword. Measured: in every AI swing clip the hands stay 2.5-4.6 studs apart and travel ~1-2 studs at waist height (the generator doesn't understand weapons). Now: AI clip drives the BODY, our IK drives the SWORD ARMS (real grip, blade arcs from Poses, timed to the hit; left hand grips on two-handed moves). New upright idle clip rbxassetid://76167857610056. Verified 6/6 hits, idle blade points forward.
- **Blender review is now the in-game result:** `tools/export_to_blender.luau` (run in Studio EDIT mode) rebuilds body clip + IK arms with the game's timing at half speed and POSTs to the receiver; Blender collection `InGame_HalfSpeed` (front-facing camera, hit frame labels). Raw clips kept in hidden collection `WingBound_Anims`. RULE: every animation change -> re-export + rebuild Blender + save .blend. User allows stopping Play mode anytime.
- **AI clips wired in (2026-11-28):** `Shared/Modules/AnimClips.luau` holds each clip's id + measured start/strike/finish. AnimController (`USE_CLIPS = true`) plays them as AnimationTracks and drives TimePosition from the server clock (start->strike over windup, strike->finish over recovery; hit-stop freezes it). Held clips: Block (frozen guard), Hit (posture-broken stagger), Idle (looped combat idle, weight drops while moving/acting). Procedural poses kept as fallback + for trail/glint/hit-stop/lunge timing. Verified: all 5 lights + heavy tracks play, 6/6 hits, no errors.
- **Blender review file:** `art/combat_animations_review.blend` (12 rigs in a row, one per clip, labeled with the hit frame, 30 fps). Export path: Studio POSTs KeyframeSequence data to a localhost receiver (scratchpad `anim_receiver.py`, HttpEnabled toggled on only during export) -> JSON -> Blender MCP script builds box rigs with FK keyframes + sword. Known: sword points straight up in some clips (grip orientation vs generated hand poses) - tune after user review.
- Rig decision: tried R6 briefly, user chose to stay **R15**. NPCs rebuilt as R15 (Animate server Script, chat hook patched).
- Generated 12 AI animations (all moves) with Studio's generator; ids in `docs/animations.md`. Not wired in yet.
- Research for better animation (2026-11-28): NoCapMocap MCP (text/video -> Roblox R15 animations, needs vetting), Roblox built-in Animation Capture (video -> R15 keyframes), NVIDIA Kimodo MCP + Proscenium Blender add-on (local text-to-motion, needs a strong GPU), animation-mcp (unvalidated), Rokoko/DeepMotion video mocap (free tiers, FBX). Blender MCP (connected) can key/clean animations on an R15 rig and export FBX.
- User (2026-11-28): procedural animation still "looks terrible and totally unrealistic". Conclusion: procedural posing has hit its ceiling; need mocap/hand-keyed animations. No Claude skill exists for this. Options: (1) Studio `generate_animation` (AI, mocap-style) - failed to generate twice ("Animation generation failed" / "Rig insert failed"), retry later; (2) Mixamo mocap sword packs -> import via Animation Editor FBX import (user downloads with Adobe account); (3) hire an animator / buy a pack (most packs are R6). Waiting on user's choice. Plan either way: play real AnimationTracks for attacks, retimed with AdjustSpeed so the strike frame lands on the server hit; keep procedural only for small layers (block guard, trail, hit-stop).
- User compared idle poses: ours stood straight like a default avatar vs a real fighting stance; wants leg lifts / lots of legs. Added: combat stance as the always-on base for sword holders (`Poses.Ready.body`: side-on, staggered wide feet, bent knees, low hips, guard hand up; legs mostly follow the walk cycle while moving via `stanceLowerW`), knee-lift wind-ups that stomp into lunges (KNEE_UP_L/R on Light1/2/3/5 coils), longer katana-like sword (4.2-stud blade, two-hand handle).
- User: v3 "a very little bit better, not nearly as satisfying; needs whole-body movement". Built a way to "watch" video: contact sheets (JS in Chrome seeks the YouTube <video> and tiles frames ~15 fps onto a canvas, one screenshot = 16 frames). Findings: whole body pivots 60-90 deg per hit (legs included), crouch/hop/dive height changes, combo hits chain end-pose -> next wind-up, strikes cross in ~2 frames. Animation v4: actions blend FROM the current pose (combo chaining, no snap to guard), poses rebuilt with big Root yaw/pitch/height (heavy = crouch, leap, diving slam; sweep = ~180 deg spin; Light1-5 end where the next begins). Debug: attribute `DebugAttack = "PlayerHeavy|1|0.42"` freezes an attack at a time -> filmstrips of our own moves (row of preview clones).
- Studied Dueling Grounds (Roblox) gameplay frames on YouTube as reference (not copied): proper sword grip with wrist aiming, big blade arcs, real forward lunges, low relaxed guard, two-handed big hits. Rebuilt animation v3: `Shared/Modules/ArmIK.luau` (2-bone IK, handles the R15 offset shoulder geometry); poses author the sword hand as direction + reach + blade direction in CHARACTER space (converted through hip/waist twist), keys blend by slerp so blades travel in arcs; left hand can "grip" for two-handed moves; sword now held across the fist (blade on hand -Z); physical lunges (`lunge` per attack in Config; client for you, server for NPCs; x2 on combo finisher). Verified: IK blade direction error 0 deg, lunge 7 -> 4.1 studs, parries work at 0.30 s.
- Installed skills (vetted, markdown only): `anim-game-development`, `anim-anticipation-payoff`, `anim-exaggerated-clarity`, `anim-timing-mastery` (dylantarre/animation-principles, MIT) and `roblox-game` (brockmartin) in ~/.claude/skills. Applied: attack poses x1.2 exaggeration, overlapping action (head/off-arm/torso/legs lag via springs; sword arm exact), blade-tip glint at the coil as the parry tell (red for unparryable), particle-burst hit sparks, decaying camera shake, FOV punch on your parry.
- Parry window 0.38 -> 0.30 s (user: 20% harder).
- User: "animations are horrific" + wants 5-hit combo. Researched animation skills/guides (listed in ~/.claude/tool-library.md). Rebuilt poses: 5 keys per attack (antic, coil, contact, follow, settle) with per-segment easing, full body (Root twist/dip/lunge, hips, knees, head counter-turn), ~25% exaggeration, 60 ms hit-stop, blade trail during the swing (replaces flat neon slash). Light combo is now 5 hits (Light1-5; 5 = lunging thrust finisher). Awaiting user's verdict on the new look.
- User playtested: timings feel good. Changed: blocking without parrying now does major posture damage (attack posture x3, `BLOCK_POSTURE_MULTIPLIER`).
- Combat animations: tried Studio `generate_animation` (3 s clips with several strike peaks, hard to time) -> chose procedural poses timed off the server clock instead. Verified: arm is exactly in the strike pose when the server resolves the hit.
- Built movement + combat foundation (user chose: hold-sprint + stamina, dash with i-frames, shift-lock camera, light combo + heavy). Controls table in `docs/design.md`.
- Decided: each Bonding Trial dragon has one pre-defined ability, hidden until you bond it; bonding links the player to that ability and reveals it (no separate power roll). In `docs/design.md`.
- Script Sync running: `src/Shared`, `src/Server`, `src/Client` (empty subfolders kept with .gitkeep). Repo on GitHub, branch `main`.
- Blender MCP connected (server `blender`, user scope, telemetry off). Blender 5.3. Setup + usage notes in `~/.claude/tool-library.md`.

### 2026-11-27
- Wrote GDD v0.2 MVP doc (Claude Doc) and put it on Trello (Documentation card "GDD v0.2: MVP scope (Claude Doc)").
- User reworked the dragon section of the MVP doc (multiple sizes, 7 colors, mana, rare baby dragon, task-based Bonding Trial). Copied into `docs/design.md`; some of it is still undecided.
- Combat spec decided: one button, tap = parry (~380 ms), hold = block, missed tap = full hit + 0.5 s cooldown.
- Project setup started: Studio folders, Config, server/client entry scripts, repo with CLAUDE.md + docs. Git initialized, no commits yet.
