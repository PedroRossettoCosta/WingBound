# Demo 3 numbers: trial timing (T-049) and parapet (T-048)

Balance, checked against the code on `origin/feat/demo2` at `ec43ce5` (with T-051 and T-058). Nothing in `src/` was changed.
Script: `python docs/balance/demo3_sim.py`. **All player values are assumptions**, and no device or playtest was used.

## Changes to make
| File | Value | Now | New |
| --- | --- | --- | --- |
| ConfigQuest | `SwipeDelay` | 0.12 | **0.20** |
| ConfigQuest | Brown `window` | 0.55 | **0.65** |
| ConfigQuest | Green `window` | 0.50 | **0.60** |
| ConfigQuest | Navy `window` | 0.48 | **0.58** |
| ConfigQuest | Red `window` | 0.45 | **0.55** |
| ConfigQuest | White `window` | 0.42 | **0.50** |
| ConfigQuest | Black `window` | 0.38 | **0.45** |
| ConfigQuest | Black Fire `extra` | 3 | **2** |
| ConfigQuest | White second Stones `count` | 6 | **5** |
| ConfigQuest | Black Stones `count` | 7 | **6** |
| ConfigParapet | `WetResponse` | 5 | **8** |
| ConfigParapet | `WetTip` | 1.13 | **1.08** |

Keep as they are: windups, follow-ups, chains, counts, feints, hearts, `EarlyPressPenalty`, pendulum (`Tip`, `Drift`, `Correction`), wind and rain timing, jump ring.

## Why the trial needs it
- **The press is lost just after impact.** The server accepts it only up to 0.12 s after. A phone whose press takes 0.15 s to arrive fails when pressing as the ring closes. 0.20 covers that.
- **Kids on touch are on the edge.** Assumed reaction after the ring turns green: 0.45 s (spread 0.12). Brown has 0.67 s in total and the network takes part of it.
- **The windups are fine.** Every hit shows for at least 1.05 s, enough to read the colour and choose the button. Difficulty still rises through longer chains, more sweeps and feints.

**Chance to handle one hit, kid who reacts to green** (network 0.08 s / 0.15 s):

| Dragon | Now | New |
| --- | --- | --- |
| Brown | 88% / 72% | 100% / 98% |
| Green | 77% / 57% | 99% / 95% |
| Navy | 72% / 50% | 98% / 93% |
| Red | 63% / 40% | 97% / 89% |
| White | 53% / 31% | 92% / 80% |
| Black | 40% / 20% | 84% / 66% |

**Chance to lose all 3 hearts in the claw task alone** (network 0.08 s):

| Dragon | Kid 0.45 s, now | new | Slow kid 0.55 s, now | new | Good player 0.30 s, now | new |
| --- | --- | --- | --- | --- | --- | --- |
| Brown | 19% | 0% | 87% | 1% | 0% | 0% |
| Green | 44% | 0% | 97% | 5% | 0% | 0% |
| Navy | 96% | 1% | 100% | 40% | 0% | 0% |
| Red | 91% | 1% | 100% | 34% | 0% | 0% |
| White | 100% | 17% | 100% | 92% | 1% | 0% |
| Black | 100% | 90% | 100% | 100% | 37% | 0% |

- A kid who **times the closing ring** instead of waiting for green does much better today (94% per hit on Brown, 83% on Black). The truth lies between the two.
- **Trade-off:** with the new windows a good player almost never misses a claw. If Black should still beat good players, use 0.42 for Black instead of 0.45. Fakes and sweeps are not in these figures, so real fail rates are higher.

## Other tasks (by reasoning, not simulated)
| Task | Verdict |
| --- | --- |
| Sneak | Fine. Yellow 0.6 s plus 0.5 to 0.6 s grace is over 1 s to stop. |
| Fire | Red is fine. Black's last wave gives 1.19 s with 4 circles. Reaction (0.55 s) plus a 10 to 14 stud escape (0.6 to 0.9 s) can exceed it, so `extra` 2. |
| Stones | Children aged 7 to 10 average a span of about 5 on the block-tapping test ([review table](https://pmc.ncbi.nlm.nih.gov/articles/PMC3538562/table/T3), Isaacs and Vargha-Khadem 1989, read from a garbled extract). So 6 and 7 become 5 and 6. |

## Parapet: pendulum, wind, rain
| Plan goal | Result now |
| --- | --- |
| No input falls in 3 to 5 s | Met: 3.3 to 4.0 s |
| Calm player, 0.25 s, can finish | Met: 0% falls in the model, dry and wet |
| Part 1 weak, harder per part | Met: no wind or rain on part 1, then rising |

- The weak spot is **wet stone on parts 3 and 4** for a player who does not read which way the needle moves: 31% and 57% falls per try now, 0% and 14% with `WetResponse` 8 and `WetTip` 1.08.
- A kid who does read the needle almost never falls (0 to 9%), so I do **not** recommend making gusts or the pendulum stronger or weaker before a playtest. A much softer set (lower `Tip` and `GustForce`) removed every fall, which leaves no game.
- Rain stays: `RainChance` 0.65, part 3 always, 6 s. Wind stays: warning 1 s, push 1 to 1.6 s, force 0.32 / 0.40 / 0.48.
- The jump ring (0.72 s before to 0.12 s after, ring closes in 1.7 s) is easy and can stay: it is a moment to look good.
- T-060 already eases a part after two falls, so no extra help is needed.

## Not tested
- No Studio, touch hardware or real latency. Nothing here was felt by a person.
- No millisecond reaction figure for children on touch was found; 0.45 s is my assumption.
- The parapet model places gusts evenly, has no camera, and its "player" is a simple formula. Read its percentages as comparisons.
- Ask QA to count early, late and good presses per dragon, and falls per part. That replaces the guesses.
