# Vertical slice contract (night of 2026-12-26)

How the parts of the playable slice fit together, so several agents can build at once. Scope is the MVP in `docs/design.md`, nothing more.
The Producer owns this file. Need a change? Ask the Producer, and use the most reversible default meanwhile.

## Rules for the night
- Everything lands on `night/2026-12-26` after review. Nothing goes to `main`. Pedro merges in the morning.
- World and gameplay objects are **built by code**, not placed by hand in the .rbxl, so they travel through git.
- Progress is **session only**. No DataStore code and no monetisation code: both are Pedro's.
- No publishing, no uploads to Roblox, no spending. Placeholder shapes and Roblox built-in materials are fine.
- `--!strict`, `task.*`, server decides everything, every remote argument validated.
- Several people build at once, so new numbers go in one config module per system: `src/Shared/ConfigWorld.luau`, `ConfigDragon.luau`, `ConfigQuest.luau`. Combat stays in `Config.luau`.
- Original names only.

## The loop
Cross the bridge -> train in the yard -> bonding trial -> fly to the outpost -> beat the raiders -> beat the Raider Captain -> done screen, with replay.

## WorldService (`src/Server/Services/WorldService.luau`, parts in `src/Server/World/`) : T-011
- `Init` builds `Workspace.Slice` once. Keeps the existing `TrainingYard` where it is (near the origin).
- Places: Bridge (obby, ends at the yard), Woods (6 dragon clearings), Outpost (about 1200 studs from the yard, only reachable by flying).
- `WorldService.getMarker(name: string): CFrame?`, `WorldService.whenReady()`.
- Marker names: `BridgeStart`, `BridgeCheckpoint1..3`, `BridgeEnd`, `YardCenter`, `WoodsEntrance`, `DragonSpot1..6`, `OutpostLanding`, `RaiderSpawn1..4`, `CaptainSpawn`.

## DragonService (`src/Server/Services/DragonService.luau`, `src/Client/Controllers/FlightController.luau`) : T-010
- `ConfigDragon.Dragons`: 6 entries with id, model size, color (from design.md, no gray), difficulty 1 to 3, hidden power id. The power is never sent to a client before the bond.
- `DragonService.spawnWild(id, cframe): Model`, `giveDragon(player, id)`, `getDragon(player): string?`, `mount(player): boolean`, `dismount(player)`.
- Player attributes set by the server: `DragonId`, `Mounted`, `BreathReadyAt`.

## QuestService and TrialService (`src/Server/Services/`), QuestController (`src/Client/Controllers/`) : T-013
- Player attribute `QuestStep`: `Bridge`, `Yard`, `Trial`, `Fly`, `Raiders`, `Captain`, `Done`.
- `QuestService.getStep(player)`, `QuestService.advance(player, fromStep)` (ignored if the player is not on `fromStep`).
- Objective text, a compass at the top of the screen and a world marker for the current step.
- Trial default (Pedro has not decided the tasks): pick a dragon, reach its clearing, stand your ground (parry or dodge its telegraphed swipes: 2, 3 or 4 by difficulty), then hold to bond.
- Failing the trial (decided by Pedro, 2026-12-26): the player starts their first year again from the start, so back to `BridgeStart` with `QuestStep = Bridge` and all slice progress reset. Tell the player clearly before the trial starts, and show a "your first year begins again" screen after a fail.
- Add public functions to CombatService only through the Developer.

## Details from the MVP doc (linked from Trello "Documentation", read 2026-12-26)
Look in the Trello Documentation list before choosing a default. These come from there:
- Flight: speed-limited, cannot leave the zone. On phones the thumbstick steers and **two buttons handle up and down**, plus mount/dismount and breath.
- Fire breath **staggers every enemy in a cone**, about 20 s cooldown, usable **during a ground fight**, not only while mounted.
- Quest help: arrow, task list, compass at the top, and a **mini map**.
- Sparring partner: one slow attack, then a 3-hit combo. It **never kills the player**.
- Raiders attack in **groups of 2 to 3**. Captain: combo, heavy, one unparryable sweep, **posture 200**. End screen: "to be continued".
- Bridge: narrow, with checkpoints. Bonding clearing: in the forest behind a ridge, open only during the trial.
- Bonding: the player picks which dragon to try, and harder dragons have harder tasks. Gray belongs to corrupted players only. Small chance of a rare baby dragon (not tonight: needs its growth design).
- Powers are fixed per dragon, and need training after the bond. Mana base and ceiling depend on size and color (numbers undecided, so not tonight).
- The player names their dragon. Saving waits for Pedro.
- Targets: whole slice under 25 minutes, boss beaten within 3 tries, 30+ FPS on a mid-range phone, map about 1 km across.
