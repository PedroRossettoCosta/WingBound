# WingBound progress log

Read this at the start of every chat about WingBound. Update it at the end of any session that changes the game, design or board.
Newest entries at the top of the log. Keep "Current state" short and true.

## Current state (updated 2026-11-27)
- **Milestone:** M2 Combat core (gate: parry feels fair). Systems built + auto-tested 2026-11-28; needs the user's hands-on playtest.
- **Review/Test:** project setup; combat (parry/block, posture, light/heavy, NPCs); movement (sprint, stamina, dash, shift-lock camera).
- **Known gaps:** no animations or sounds yet (placeholder neon slashes + highlight flashes); mobile buttons not yet tested in Device Simulator; Raider/Captain sit in a temporary `RaiderTestArea`.
- **Next:** user playtests and tunes feel (numbers in Config) -> animations (Studio `generate_animation` or Blender) + sounds -> DataStore saving -> bridge tutorial. Dragon modeling in Blender can run alongside.
- **Next up (To do):** combat one-button parry/block, posture system, test NPC with telegraphed attacks, mobile button, DataStore saving, bridge tutorial.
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
- `Client.Controllers`: InputController (keys + touch buttons, client-side dash), CameraController (shift-lock), HUDController (bars + PARRY! text), FXController (telegraph flashes, sparks, NPC bars).
- Workspace: baseplate, spawn, `TrainingYard` (Training Dummy, Sparring Partner), `RaiderTestArea` (Raider, Raider Captain at z ~ -135).
- Verified by automated playtest 2026-11-28: parry, block, missed tap = hit, no press = hit, light combo + finisher, heavy, posture break = 2x damage, sprint speed/stamina, dash dodges unparryable sweep, block can't stop the sweep. No console errors.

## Log
### 2026-11-28
- Built movement + combat foundation (user chose: hold-sprint + stamina, dash with i-frames, shift-lock camera, light combo + heavy). Controls table in `docs/design.md`.
- Decided: each Bonding Trial dragon has one pre-defined ability, hidden until you bond it; bonding links the player to that ability and reveals it (no separate power roll). In `docs/design.md`.
- Script Sync running: `src/Shared`, `src/Server`, `src/Client` (empty subfolders kept with .gitkeep). Repo on GitHub, branch `main`.
- Blender MCP connected (server `blender`, user scope, telemetry off). Blender 5.3. Setup + usage notes in `~/.claude/tool-library.md`.

### 2026-11-27
- Wrote GDD v0.2 MVP doc (Claude Doc) and put it on Trello (Documentation card "GDD v0.2: MVP scope (Claude Doc)").
- User reworked the dragon section of the MVP doc (multiple sizes, 7 colors, mana, rare baby dragon, task-based Bonding Trial). Copied into `docs/design.md`; some of it is still undecided.
- Combat spec decided: one button, tap = parry (~380 ms), hold = block, missed tap = full hit + 0.5 s cooldown.
- Project setup started: Studio folders, Config, server/client entry scripts, repo with CLAUDE.md + docs. Git initialized, no commits yet.
