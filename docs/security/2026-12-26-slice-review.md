# T-025: security review of the slice (2026-12-26)

Reviewed at commit c683a2b by the Security role. Read only: no game code was changed.

**Result:** no remote lets a client set damage, health, quest step, dragon or powers directly. The weak spot is movement: the server believes the player's position and facing, so a teleport cheat skips most of the slice. Nothing is saved or sold yet, so today the harm is limited to skipped content and griefing. Fix 1 to 4 before saves, rewards or leaderboards exist.

**How it was checked:** by reading the code, plus a small offline script for the timing in findings 3 and 4. Nothing was run in Studio and no exploit was tried live. Line numbers are for c683a2b; paths are under `src/Server/Services/` unless given.

| # | Severity | Finding |
| --- | --- | --- |
| 1 | HIGH | Teleporting skips the bridge, the walk to the trial and the flight |
| 2 | HIGH | Attacks use the client's facing: raiders and Captain can be killed without risk |
| 3 | MEDIUM | Tapping guard cancels attack recovery: 64% to 92% more damage |
| 4 | MEDIUM | A blind guard rhythm passes every bonding trial |
| 5 | MEDIUM | One player can stop everyone else from finishing the Yard |
| 6 | MEDIUM | Breath from the air beats raiders and Captain with no risk (no cheat needed) |
| 7 | LOW | An enemy lost to the void while its owner is dead counts as a kill |
| 8 | LOW | Mount spam builds and destroys whole dragons |
| 9 | LOW | The weapon prompt has no server distance check |
| 10 | LOW | Dying is a free full heal in every fight |

## Findings

### 1. HIGH: teleporting skips the bridge, the walk to the trial and the flight
- **Where:** `WorldService.luau:147-160` (checkpoints), `QuestService.luau:202` (bridge end), `QuestService.luau:212-216` (flight), `TrialService.luau:80` (clearing).
- **Why:** players own their character's physics, and no code compares movement with a possible speed. `WalkSpeed` is set by the server (`CombatService.luau:994`) but a client can ignore it.
- **Abuse:** set the root's CFrame to checkpoint 1, 2, 3 and the end. Order is enforced, but one checkpoint is accepted every 0.15 s, so the bridge takes about a second. For the flight, take off for one quest tick in the woods (`s.flew` becomes true), land, dismount, then teleport to `OutpostLanding`.
- **Smallest fix:**
  - Checkpoints: remember when the last one was reached and refuse the next until `distance / 45` seconds have passed (number in `ConfigWorld`; sprint is 26, the rest is room for dashes and lag).
  - Flight: set `s.flew` only while mounted, airborne and within about 60 studs horizontally of the pad. **Correction:** this is not enough, because a player can teleport there and mount next to the pad. See `2026-12-26-recheck.md`.
  - Later, before saves: one server movement check for everyone (horizontal speed over about 1 s, with allowance for dash, knockback and our own teleports) that puts the player back. Never kick on it: phones lag.

### 2. HIGH: attacks use the client's facing, so enemies can be killed without risk
- **Where:** `CombatService.luau:279-285` (hitbox), `NPCService.luau:128-131` (enemies only attack within 6 studs in 3D).
- **Abuse:** hover about 8 studs above an enemy with the root pitched straight down and use the heavy. Its box reaches 7 studs along the root's facing and touches the enemy's head. The enemy sees a distance over 6, so it only walks and never attacks. There is no wall check either, so hits also pass through walls.
- **Smallest fix:** for players, build the box from the root position and a flattened look vector (Y = 0, unit; refuse if nearly zero). That limits height to 3 studs up or down. Then raycast from attacker to target against the world only, ignoring characters, and drop blocked targets.
- **Left over:** a cheater can still teleport in for the hit and out again. Only the movement check in finding 1 covers that.

### 3. MEDIUM: tapping guard cancels attack recovery
- **Where:** `CombatService.luau:869-871` (guard) and `911-913` (dash) call `cancelAttack`, which sets `Idle`. Nothing remembers the recovery that was left.
- **Abuse:** Light, wait for the hit, DefendDown, DefendUp, Light. Three messages per attack stay well under the 25 per second limit. A macro does it, and a quick player can do part of it by hand.

| Attack | Normal damage/s | With cancel | Gain |
| --- | --- | --- | --- |
| PlayerLight (normal = buffered combo) | 24.4 | 40.0 | +64% |
| PlayerHeavy (until stamina runs out) | 14.9 | 28.6 | +92% |
| FistLight (normal = buffered combo) | 12.9 | 20.7 | +60% |
| FistHeavy (until stamina runs out) | 8.7 | 15.1 | +74% |

- **Smallest fix:** keep the defensive cancel, which feels good. Store `attackReadyAt` = when recovery would have ended (or its combo-cancel point for a light), and have `startAttack` refuse player attacks before it.

### 4. MEDIUM: a blind guard rhythm passes every bonding trial
- **Where:** `ConfigQuest.luau:15` (`DefenseWindow = 0.6`), `Config.luau:16` (`PARRY_COOLDOWN = 0.5`), `CombatService.luau:142-147` and `876-877`.
- **Abuse:** the window is longer than the guard cooldown, so a short tap every 0.52 to 0.59 s always lands one accepted press inside it. The offline script passed 4,000 of 4,000 swipes at 0.52, 0.55 and 0.59 s, and none at 0.45 s or faster, where the cooldown keeps resetting. The three difficulty levels then mean nothing.
- A script can also read `SwipeAt` and press perfectly. The client needs that value for the signal, so that part cannot be removed.
- **Smallest fix:** allow one accepted defense per swipe windup. The first accepted guard or dash after `armTrialSwipe` counts, and if it came before `opens` the swipe is failed. This keeps the generous 0.6 s for phones. It makes the trial harder for honest players who press early, so the Director should agree first.

### 5. MEDIUM: one player can stop everyone else from finishing the Yard
- **Where:** `QuestService.luau:203-205` and `CombatService.luau:227-229` need a hit from a `Sparring` partner. Partners are shared, can be killed, and respawn after 5 s (`NPCService.luau:170-177`).
- **Abuse:** keep hitting the partner. Each hit locks its attacks (`CombatService.luau:264`) and killing it removes it for 5 s. While it is locked or dead, nobody else can get the block they need. No cheat is needed: a child training normally can cause it.
- **Smallest fix:** stop Sparring partners from dying (clamp damage to leave 1 HP and heal them when idle), and ignore `lockAttacks` and stagger on them from a player whose step is not `Yard`. If several new players still queue up, give each one their own partner with `QuestOwner`, like the raiders.

### 6. MEDIUM: breath from the air beats raiders and Captain with no risk
- **Where:** `DragonService.luau:135-143` (mounting is allowed in combat), `180-216` (breath), `ConfigDragon.luau:30-33`.
- **Abuse:** mount in the Raiders or Captain step, hover out of reach and breathe every 20 s for 30 damage. Raiders (100 HP) take 4 breaths, the Captain (250 HP in the QA report) takes 9, about 160 s. No enemy can hit a flying player. Honest players will find this.
- **Smallest fix:** refuse `mount` during `Raiders` and `Captain`. Breath on foot still works, as the contract wants. This is a design choice for the Director.

### 7. LOW: an enemy lost to the void while its owner is dead counts as a kill
- **Where:** `QuestService.luau:180` stops the quest update while the player is dead, so the fall rescue at `153-159` does not run. `encounter` then treats a missing enemy as defeated (`151`, `168-173`).
- **Abuse:** lure or push a raider off the open edge by the landing pad and die at once. If the raider reaches the destroy height before the respawn, the wave advances. **Not confirmed:** it depends on `FallenPartsDestroyHeight` and on whether the baseplate reaches the outpost.
- **Smallest fix:** mark a mob defeated only from its `Humanoid.Died` while it is above the fall limit. If it vanished any other way, spawn it again.

### 8. LOW: mount spam builds and destroys whole dragons
- **Where:** `DragonService.luau:229-236`, `153`. The only limit is `ActionInterval` 0.25 s.
- **Abuse:** send `Mount` nonstop on the ground: about two new dragons per second (20 parts each), sent to every client. Several players doing it hurts phones, more so once the real dragon model replaces the placeholder.
- **Smallest fix:** 1 s cooldown on mounting after a dismount.

### 9. LOW: the weapon prompt has no server distance check
- **Where:** `WeaponService.luau:20-37`, `48-50`.
- **Abuse:** developers report that exploit tools can trigger prompts from far away and skip the hold ([DevForum](https://devforum.roblox.com/t/exploiters-and-proximity-prompts/1976916)). Roblox lists distance as something the server should check ([docs](https://create.roblox.com/docs/scripting/security/client-server-boundary)). A player who respawned at the outpost could take a sword from the college rack.
- **Smallest fix:** in `onTriggered`, return unless the player is alive, not `Mounted`, and within `MaxActivationDistance + 4` studs of the prompt.

### 10. LOW: dying is a free full heal in every fight
- **Where:** `QuestService.luau:140-146` keeps the wave across the owner's deaths; QA saw raiders stay at 70 HP after a respawn.
- **Abuse:** hit, die, respawn at full health next to the fight, repeat. Anyone beats the Captain this way.
- **Smallest fix:** none needed if this is meant to be kind to kids. Otherwise restore the Captain's health and posture when the owner dies. The Director decides.

## Every client-to-server remote

| Remote | Type | Range | Rate | State | Verdict |
| --- | --- | --- | --- | --- | --- |
| `Net.Action` (`CombatService:832`) | string only | must be a key of `Net.Actions` | 25/s per character | alive, stunned, busy, stamina, cooldowns, mounted | Good. Findings 2 and 3 are about what happens after |
| `DragonInput` `Steer` (`DragonService:221`) | Vector3 | length up to 1, NaN refused | one per 0.04 s | must be riding | Good. The server moves the dragon and caps speed and zone |
| `DragonInput` `Mount`, `Fly`, `Fire` (`:228`) | string, second argument must be nil | unknown strings do nothing | one per 0.25 s | dragon owned, alive, not busy; breath cooldown on the server | Good. Findings 6 and 8 |
| `QuestInput` `Pick` | whole number, NaN refused | 1 to 6 | 0.12 s | Trial step, within 18 studs of the gate | Good, position aside |
| `QuestInput` `Ready`, `Decline`, `BeginBond` | value must be nil | none needed | 0.12 s | right phase; `Ready` and `BeginBond` need the clearing | Good. The 2 s hold is timed on the server, but one `BeginBond` is enough without holding. Harmless |
| `QuestInput` `CancelBond` | string | none needed | own 0.12 s limit | Trial step | Good |
| `QuestInput` `Name` | whole number | must be in `C.Names` | 0.12 s | Fly step | Good. No free text, so no filtering is needed |
| `QuestInput` `Replay` | value must be nil | none needed | 0.12 s | Done step | Good |
| `QuestInput` `Dismiss` | string | none needed | none | only after a failed trial, and only once | Good |
| Weapon `ProximityPrompt` | set by the engine | **no distance check** | 0.5 s | not busy | Finding 9 |

`CombatFX` and `DragonPower` only go from server to client. A client can fire them, but nothing listens.

## What a cheater can skip

| Step | Skippable? | How |
| --- | --- | --- |
| Bridge | Yes, in about 1 s | Finding 1. All 3 checkpoints are still needed, in order |
| Yard | No | A real sparring hit must be blocked or parried. Others can hold it up (5) |
| Trial | Not skipped, but automatic | Finding 4. Swipe count, leash and failure are decided by the server. Dying or leaving the clearing after `Ready` still fails |
| Bond | No | `giveDragon` runs only after the trial's own bond phase |
| Flight | Yes | Finding 1 |
| Raider waves | No, but free of risk | Findings 2, 6 and maybe 7 |
| Captain | No, but free of risk | Findings 2, 6 and 10 |

## Checked and fine
- Players cannot hurt players, and cannot hurt or be hurt by another player's quest enemies, with weapons or breath (`CombatService:293-297`, `DragonService:204-205`).
- Attributes the server reads (`DragonId`, `YardTrained`, `BridgeCheckpoint`, `BreathReadyAt`) are set by the server. Changes a client makes to them do not reach it.
- The hidden dragon powers live only in a server script and are sent to the owner after the bond.
- Lag adds at most 0.1 s to the parry window and dash safety (`PING_ALLOWANCE_MAX`). Acceptable.
- Leaving and rejoining restarts the session, so it cannot dodge a failed trial.

## Not checked
- The place file. Someone with the Studio turn should confirm:
  - `Workspace.RejectCharacterDeletions` is not `Disabled` (the [default](https://create.roblox.com/docs/reference/engine/enums/RejectCharacterDeletions.md) currently acts as `Enabled`).
  - No unknown scripts sit in inserted models.
  - Players do not collide with each other. No code sets collision groups, so a cheater may be able to fling others off the bridge.
- Auto-parry scripts. The attack start time is sent to all clients for the animations, so perfect parry bots are possible and cannot be fully stopped by the server.
- DataStores and monetisation: none exist in the slice.

## Suggested order
1. Findings 2, 3, 8 and 9, plus both small parts of 1: small and local, no design change.
2. Finding 5, then 7.
3. Director decides 4, 6 and 10.
4. The full movement check, before anything is saved.
