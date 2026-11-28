# WingBound progress log

Read this at the start of every chat about WingBound. Update it at the end of any session that changes the game, design or board.
Newest entries at the top of the log. Keep "Current state" short and true.

## Current state (updated 2026-11-27)
- **Milestone:** M1 Foundation (see `docs/design.md` > Milestones)
- **Done, in Review/Test:** Trello card "Project setup: Script Sync, folder structure, CLAUDE.md, design doc". Script Sync is live (Shared, Server, Client synced to `src/`), pushed to GitHub.
- **Next:** pick the next M1/M2 card (DataStore saving, or start combat). Dragon modeling in Blender can run alongside.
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
- Workspace: only the default baseplate and spawn.
- Verified: playtest prints "Server started" and "Client started" with no errors.

## Log
### 2026-11-28
- Decided: each Bonding Trial dragon has one pre-defined ability, hidden until you bond it; bonding links the player to that ability and reveals it (no separate power roll). In `docs/design.md`.
- Script Sync running: `src/Shared`, `src/Server`, `src/Client` (empty subfolders kept with .gitkeep). Repo on GitHub, branch `main`.
- Blender MCP connected (server `blender`, user scope, telemetry off). Blender 5.3. Setup + usage notes in `~/.claude/tool-library.md`.

### 2026-11-27
- Wrote GDD v0.2 MVP doc (Claude Doc) and put it on Trello (Documentation card "GDD v0.2: MVP scope (Claude Doc)").
- User reworked the dragon section of the MVP doc (multiple sizes, 7 colors, mana, rare baby dragon, task-based Bonding Trial). Copied into `docs/design.md`; some of it is still undecided.
- Combat spec decided: one button, tap = parry (~380 ms), hold = block, missed tap = full hit + 0.5 s cooldown.
- Project setup started: Studio folders, Config, server/client entry scripts, repo with CLAUDE.md + docs. Git initialized, no commits yet.
