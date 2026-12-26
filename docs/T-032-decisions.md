# T-032: Director decisions on pacing (2026-12-26)

Input: `docs/balance/T-032-pacing.md`. Kids first, everything reversible, Pedro can overrule any line.
**Based on code and simulation, not on a playtest.** Nothing here is built yet.

## (a) The five number changes
| # | Value | Now | Decision | Why |
| --- | --- | --- | --- | --- |
| 1 | `Config.NPC.PARRY_CHANCE.Raider` | 0.25 | **Yes: 0.15** | Two raiders are where kids die most |
| 1 | `Config.NPC.PARRY_CHANCE.Captain` | 0.4 | **No: stays 0.4** | With the cut a new kid almost never dies to the boss. He should stay the hardest fight |
| 2 | `Config.Attacks.NpcLight` damage, posture | 8, 10 | **Yes: 6, 7** | Fewer deaths per wave |
| 3 | `Config.Attacks.NpcHeavy` damage, posture | 15, 20 | **Yes: 11, 14** | Same. The partner's heavy plus two lights, all blocked, no longer breaks a child's guard (120 posture before, 84 now, of 100) |
| 4 | `Config.NPC.MIN_ATTACK_GAP` | 0.8 | **No: stays 0.8** | Small gain on top of the rest, and it touches the pressure and escape dash rhythm Pedro tuned. Next thing to try if raiders are still too hard |
| 5 | `ConfigQuest.DefenseWindow`, `SwipeDelay` | 0.6, 0.15 | **Yes: 1.0, 0.3** | See below |
| 5b | `ConfigQuest.DefenseCue` (new) | 0.4 | **0.6** | The signal appears just after presses start to count, so "press when you see it" is always right |

Simulation for a new kid, sword kept after a death (600 runs, `pacing_sim.py` with only that line and the numbers changed):

| Fight | Now | With these decisions |
| --- | --- | --- |
| 2 raiders | 39 s, 1.5 deaths | 33 s, 0.8 deaths |
| Captain | 37 s, 0.4 deaths | 35 s, 0.2 deaths, always beaten within 3 tries (the MVP target) |

Keeping the sword alone takes two raiders from 2.5 to 1.5 deaths, the largest single gain.
Adding change 4 would give 0.55 deaths per raider wave instead of 0.77.

**Number 5, weighed again.** I wanted the trial left alone so that it would not get *harsher*: a fail restarts the whole first year. This makes it kinder, so it fits. After the signal a child has 0.9 s to press (today 0.55 s). Cost: blind tapping gets even easier, which I already accepted because it harms nobody. Swipes stay 2, 3 and 4, so harder dragons stay harder. The restart after a fail stays, as Pedro decided.

## (b) Give the sword back?
- **After a death: yes**, if the player had taken it this year. Raiders and Captain: in the hand. Other steps: on the back. Replaces nothing else; health and quest progress work as today.
- **After a trial fail or replay: no.** The year starts again from the start, and the yard now sends the player to the rack before any fight, so nobody misses it.
- Putting the sword back on the rack, a trial fail and a replay all clear "has taken the sword".
- Switch: `ConfigQuest.KeepSwordOnDeath = true`.

## (c) Tell the player to take the sword?
**Yes, as the first part of the Yard step**, not a new `QuestStep`.
- Text: **"Take the sword from the rack"**. Marker and compass point at the rack. Once taken, the marker moves to the partner.
- Defenses count only after the sword is taken.
- If no sword rack with a working prompt exists, skip this part, so nobody gets stuck.
- Switch: `ConfigQuest.YardNeedsSword = true`.

## (d) Require a parry in the yard?
**No. Teach the fresh press instead.** A 0.30 s parry as a gate would stop some children at the first lesson.
- The yard ends after **3 fresh presses** that stop a sparring partner's hit. Block or parry both count.
- Fresh = Block pressed at most **1.0 s** before the hit, the same window as the trial. One press counts once, so holding gives at most 1. A press during the 0.5 s cooldown does not count, as in the trial.
- Text: **"Press Block when your partner swings  0/3"**. When a held Block stops a hit but does not count: **"Let go, then press again!"**
- Numbers: `ConfigQuest.YardDefenses = 3`, `ConfigQuest.YardFreshWindow = 1.0`. To undo: 1 defense and a very large window.
- **Do security finding 5 first** (part of T-028: partner cannot die or be held by others). With 3 defenses a blocked partner hurts more.

## (e) Longer first run: options for Pedro, not decided
Minutes are my estimates. All use existing systems, code-built parts, no saving, no money, no new art.

| # | Option | New kid | Good player |
| --- | --- | --- | --- |
| 1 | **Yard lessons:** light combo on the dummy, one heavy, one dash through a swing, then a one-on-one bout with a raider on the challenge mat | +2 to 3 | +1 to 1.5 |
| 2 | **Flight drill:** 8 to 10 glowing rings on a winding route to the outpost. Missing a ring costs nothing | +1.5 to 2 | +1 |
| 3 | **Fuller outpost:** one lone raider as a warm-up wave, and a second Captain phase at half health (faster sequence, more sweeps). Never 3 raiders at once | +1 to 1.5 | +0.5 to 1 |

- Options 1 and 2 follow the GDD's Training step (challenge-mat duels, flight drills). The second phase follows the Trello card "Boss: Raider Captain", done when he has 2 or more phases.
- All three: a new kid at roughly 15 to 17 minutes, a good player at roughly 7 to 9. **The good player still misses 15.** I advise aiming the 15 to 25 minutes at a new kid and not padding the bridge or walks.
- If only one: option 1. It adds the most minutes and prepares kids for the raiders.

## Build and check
1. Developer: security finding 5, then the numbers in (a), then (b), (c) and (d).
2. QA in Studio: die at the outpost and keep the sword; fail the trial and take it again; hold Block in the yard (must not finish); press at the signal, at zero and 0.2 s after zero in the trial (all pass); no press (fails).
3. Real kids: count deaths per raider wave and trial fails. More than 1 death per wave: try change 4 at 1.1.

## Not checked
No Studio and no playtest. The simulation has no movement, range, ping or normal dodges, and player skill is assumed. The rack's place was not checked in the place file. I read the GDD, `design.md` and the Trello notes in `docs/slice-contract.md`, but not the MVP Claude Doc itself. No research on other games was done for this.
