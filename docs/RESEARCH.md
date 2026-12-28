# Research

Findings on the reference games (Dueling Grounds, Demon Hunter, The Strongest Battlegrounds, Deepwoken, VV: Ultimatum).
Add an entry before designing or building a system. Learn from them, never copy names, assets, art, animations or UI.
Mark anything you could not confirm as "unconfirmed". Never invent a number or a source.

## Entry format

```
### <System>: <Game>  (YYYY-MM-DD, <agent>)
- Source: <link, with timestamp for video>
- What they do:
- Numbers: <timings, windows, costs; measured or quoted; or "unknown">
- What we take for WingBound:
```

## Findings

### Flight and dodge keys: Demon Hunter and two other Roblox games  (2026-12-26, Animator)
- Source: https://www.roblox.com/games/94217045453265, https://www.roblox.com/games/10449761463, https://spawnradar.com/games/4127666953/demon-hunter (reported by the Animator, not re-checked by the Producer)
- What they do: Q is the dodge or dash key.
- Numbers: unknown
- What we take for WingBound: Q stays the dash, so flight uses its own keys (M mount, E and G on PC). Flight controls in Deepwoken and VV: Ultimatum are unconfirmed.

### Teaching, trial and group fights: sources used for T-013  (2026-12-26, Developer)
Reported by the Developer, not re-checked by the Producer. The lessons taken were not written down, so treat these as links to read, not as findings.
- Parry guide: https://www.youtube.com/watch?v=RxNyxQyYiRw
- Starter events: https://www.youtube.com/watch?v=wKxO0JMJopY (9:37)
- Dash follows the move direction, The Strongest Battlegrounds: https://games.gg/roblox/guides/the-strongest-battlegrounds-blocking-guide-master-defense/
- One-player trial, Deepwoken: https://deepwoken.co/wiki/location/Trial_of_One
- Faction fights: https://www.roblox.com/games/125575930523029
- Defaults in our build: one successful defense against the sparring partner, 2 s hold to bond, 6 preset dragon names, raiders in two waves of 2.

### T-048 | Reading a movement challenge (2026-12-27)

- [Dueling Grounds](https://dueling-grounds.wiki/mechanics/parry/) separates startup and active defense. Show the approach before a press counts.
- [Demon Hunter controls](https://www.youtube.com/watch?v=KuXbNhMGs24) list dash and shift lock separately. Pause both during the guided walk.
- [The Strongest Battlegrounds](https://www.roblox.com/games/10449761463/The-Strongest-Battlegrounds) supports phone, computer and console. Use movement direction for lean and the normal jump button for timing.
- [Deepwoken Trial of One guide](https://www.youtube.com/watch?v=nrEvt8wrRec) covers an individual trial. Start with a solo balance lesson.
- [VV Ultimatum](https://allthings.how/vv-ultimatum-on-roblox-factions-combat-and-leveling-explained/) combines timing with limited onboarding. Have Orla teach green and the second press explicitly.

No comparable balance timings verified. The 0.72 s green window is a WingBound playtest value.

### Dragon flight: how birds take off, turn and land  (2026-12-28, Rook)
- Source: https://pmc.ncbi.nlm.nih.gov/articles/PMC6877630 (perching birds), https://www.animationmentor.com/blog/tutorial-how-to-animate-birds-in-flight/, https://souhad.itch.io/dragon-flight/devlog/121703/making-flight-fun
- What they do: birds of prey brake with a quick pitch-up and wide wings at the end of a glide. The body rises as the wings push down. Flying animals do not turn like airplanes.
- Numbers: unknown
- What we take for WingBound: the wild dragon spirals in, folds its wings in the dive, then flares with the chest up and legs reaching (T-051, `LandingPath`, `ConfigDragon.Landing`). The Roblox reference games were not checked for this.

### Balancing on a beam: how people really do it  (2026-12-28, Lead Animator)
- Source: https://pmc.ncbi.nlm.nih.gov/articles/PMC5758518, https://www.frontiersin.org/articles/10.3389/fnhum.2018.00008/text
- What they do: trunk rotation does most of the correcting. Arm movements are large and never the same twice. Close to falling, the free leg swings out to the side.
- Numbers: unknown
- What we take for WingBound: every correction travels hips, chest, arms; no two steps alike; the free leg flies out in a near-fall (T-076, `ParapetPoses`). No breakdown of a parapet walk in the reference games was found.
