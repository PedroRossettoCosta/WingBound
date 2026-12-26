# WingBound

Roblox open-world dragon war-college game (parry combat, dragon bonding). Mobile-first, kids first.
**Start every session by reading `progress.md`** (current state, what exists, log) and update it before you finish.
Design: `docs/design.md` (MVP scope + combat spec). Full vision: `docs/Wingbound_GDD_v0.1.pdf`.
Living MVP doc: https://claude.ai/artifact/9GkbokoVVhQxWPEYH1RoFM
Task board: Trello "WingBound" https://trello.com/b/SXe9yBqj/wingbound (move cards as work progresses).

## How code gets into the game
- Place file: `WingBound.rbxl` (open in Studio). Code is synced with Studio **Script Sync** into `src/`.
  Edit either side; Studio and disk stay in sync while Studio has the place open.
- Edit through the Roblox Studio MCP (`Roblox_Studio`) or the files in `src/`. Never both at once on the same script.
- Script Sync only syncs Scripts, LocalScripts, ModuleScripts and Folders. Models, parts, UI live only in the .rbxl.

## Layout
| Studio | Disk | What |
| --- | --- | --- |
| ReplicatedStorage.Shared | src/Shared | Config + modules used by server and client |
| ServerScriptService.Server | src/Server | `Main` loads every ModuleScript in `Services/` (Init, then Start) |
| StarterPlayer.StarterPlayerScripts.Client | src/Client | `Main` loads every ModuleScript in `Controllers/` (Init, then Start) |

File names: `name.luau` = ModuleScript, `name.server.luau` = Script, `name.client.luau` / `name.local.luau` = client script.

## Rules
- `main` is protected on GitHub (2026-12-26): never push to main. Work on a branch (`agent/<name>` or `feat/<topic>`), push it, and Pedro merges through a pull request.
- `--!strict` at the top of every script.
- Server-authoritative: the client only sends inputs ("button pressed/released"). The server decides hits, parries, damage, saves. Validate every remote argument (type, range, rate).
- All tunable numbers go in `Shared/Config` (never hard-code combat numbers).
- Use `task.*` (not wait/spawn/delay). Disconnect connections and clean up on player leave.
- Original names only in anything players see. No Fourth Wing / Empyrean names (Navarre, Basgiath, Threshing, venin, signet...).
- Workflow: explore, plan, edit, then playtest through MCP and read the console before saying it works.
- Skills: use `luau-best-practices`, and call `list_roblox_skills` first in Roblox tasks.
