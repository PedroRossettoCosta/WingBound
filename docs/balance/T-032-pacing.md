# T-032: slice pacing check (Balance, 2026-12-26)

**Verdict**
- **Too short.** A good player finishes in about 4 to 5 minutes, a new kid in about 11 (about 15 with one failed trial). The target is 15 to 25.
- **Too hard for a kid** in two places: raider fights and the bonding trial.
- **Numbers cannot fix the length.** A good player is about 11 minutes short. That needs more content (decision for the Producer / Game Director).

None of this is a playtest. Fights come from `pacing_sim.py` (Config values plus a simplified copy of the combat rules). Player skill, bridge falls and reading time are **my assumptions**. Run again with `python docs/balance/pacing_sim.py`.

## Assumptions
| | New kid | Good player |
| --- | --- | --- |
| Per enemy swing: parry / block / takes it | 15% / 35% / 50% | 70% / 15% / 15% |
| Dodges the Captain's sweep | 30% | 90% |
| Uses the escape dash when it can | 20% | 80% |
| Pause between own attacks | 0.35 s | 0.05 s |

Player health 100 and regen 1 per second are Roblox defaults. Raider 100 and Captain 250 health are not in code (place file); taken from `docs/qa/2026-12-26.md`.

## Minutes per step (first run, current numbers)
| Step | New kid | Good | Basis |
| --- | --- | --- | --- |
| Bridge | 3.0 | 1.1 | 904 studs at speed 16 = 57 s without a miss; kid falls are a guess |
| Yard | 0.7 | 0.3 | walk, then one block or parry ends the step |
| Trial (walk, pick, 2 to 4 swipes, hold) | 1.3 | 0.8 | 2.9 s per swipe, 2 s hold, rest is walking and reading |
| Fly (name, fly, dismount) | 1.5 | 0.8 | flight alone 32 to 37 s (1150 to 1340 studs at speed 36) |
| Raiders (2 waves of 2) | 2.8 | 0.6 | sim plus walking |
| Captain | 1.5 | 0.6 | sim plus walking |
| **Total** | **about 11** | **about 4 to 5** | |

A failed trial restarts from the bridge: about 4 more minutes for a kid.

## Hits to win (sword / fists, light attacks)
| Enemy | Hits |
| --- | --- |
| Raider (100) | 10 / about 16 |
| Captain (250) | about 24 / about 39 (posture break doubles the last few) |

## Hits to die (player, clean hits, posture break included)
| Attack | Now | With changes 2 and 3 |
| --- | --- | --- |
| NPC light | 12 | 16 |
| NPC heavy | 6 | 9 |
| Captain sweep | 5 | 5 |

Blocking: 4 blocked lights or 2 blocked heavies break posture, then damage doubles. The sparring partner cannot kill.

## Fights (median seconds / deaths per fight)
| Fight | Kid now | Kid after | Good now | Good after |
| --- | --- | --- | --- | --- |
| 2 raiders, sword | 68 s / 2.5 | 37 s / 0.7 | 14 s / 0.0 | 12 s / 0.0 |
| 2 raiders, fists | 88 s / 3.6 | 66 s / 1.7 | 28 s / 0.0 | 23 s / 0.0 |
| Captain, sword | 37 s / 0.5 | 29 s / 0.0 | 26 s / 0.0 | 18 s / 0.0 |
| Captain, fists | 76 s / 1.2 | 55 s / 0.3 | 47 s / 0.0 | 35 s / 0.0 |

"After" means changes 1 to 4 below. **Do not add groups of 3 raiders:** even after the changes a kid dies about 5 times in one.

## Trial fail chance (one attempt = 1 - p^swipes)
| Success per swipe | 2 swipes | 3 swipes | 4 swipes |
| --- | --- | --- | --- |
| 0.70 (kid, assumed) | 51% | 66% | 76% |
| 0.90 (kid with change 5, assumed) | 19% | 27% | 34% |
| 0.95 (good) | 10% | 14% | 19% |

The per-swipe values are guesses. The formula is exact; measure p in a playtest.

## Proposed changes (5)
| # | Value | Now | New | Why |
| --- | --- | --- | --- | --- |
| 1 | `Config.NPC.PARRY_CHANCE` Raider, Captain | 0.25, 0.4 | 0.15, 0.25 | An NPC parry hands it an endless chain on a kid |
| 2 | `Config.Attacks.NpcLight` damage, posture | 8, 10 | 6, 7 | Deaths per wave |
| 3 | `Config.Attacks.NpcHeavy` damage, posture | 15, 20 | 11, 14 | Deaths per wave |
| 4 | `Config.NPC.MIN_ATTACK_GAP` | 0.8 | 1.1 | A small opening to get out of the chain |
| 5 | `ConfigQuest.DefenseWindow`, `SwipeDelay` | 0.6, 0.15 | 1.0, 0.3 | Press counts from 0.7 s before zero to 0.3 s after (now 0.45 / 0.15) |

Your earlier choices stay as they are: parry window 0.30, attack windups, block posture x3. Changes 2 to 4 also touch the sparring partner. Change 4 sits next to the 2026-12-02 pressure fix, so retest the escape dash with it. Changes 1 to 4 make fights shorter, so they do not help the length.

## Found while reading the code (not numbers, for the Producer)
1. **The sword is lost on every death, trial fail and replay.** The rack is only at the college, so a player who dies at the outpost fights the rest with fists. Biggest single hardship found. Fix: give the sword back on respawn.
2. **No quest step tells the player to take the sword**, so a kid may never have one.
3. **The yard teaches the wrong habit for the trial.** Holding block passes the yard, but the trial only counts a fresh press. Holding early or tapping repeatedly fails (0.5 s parry cooldown).
4. **Boring:** breath from the air is risk-free but slow (about 9 breaths, 160 s, for the Captain). Already open as question 3 in the morning report.

## Not tested
- No Studio, no playtest, no console.
- The sim has no positions, range, lunges, knockback, ping or dodge of normal attacks, and the sword hits one raider at a time. Read the fight numbers as before-and-after comparisons, not exact times.
- NPC health, player health and regen were not checked in the place file.
