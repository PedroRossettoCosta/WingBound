# Block rhythm per dragon (T-092)

Balance to Developer (via the Producer). Check: `python docs/balance/block_rhythm_sim.py`.
**Model results, not playtest results.**

## Table for `ConfigQuest`
Times are windups in seconds: from the start of the attack to the hit.
H = slow heavy, N = normal, Q = quick, W = held (moving time, pause), D = quick double (first hit, second hit).

```lua
Rhythm = table.freeze({
	HoldAt = 0.35,      -- a held ring stops this long before it turns green
	DoubleExtra = 0.05, -- added to the window of a double's second hit
	Brown = {beats = {H = 2.4, N = 1.8, Q = 1.35, W = {1.5, 0.4}},
		patterns = {"H", "NN", "HQ", "NW", "HHN"}},
	Green = {beats = {H = 2.3, N = 1.7, Q = 1.25, W = {1.4, 0.5}, D = {1.5, 1.05}},
		patterns = {"NQ", "WN", "HD", "HN", "QNQ"}},
	Navy = {beats = {H = 2.2, N = 1.6, Q = 1.2, W = {1.35, 0.55}, D = {1.4, 1.0}},
		patterns = {"HNN", "WQ", "NQD", "HWN", "DN"}, dash = 0.6},
	Red = {beats = {H = 2.1, N = 1.55, Q = 1.15, W = {1.3, 0.6}, D = {1.35, 1.0}},
		patterns = {"QN", "HD", "WQ", "DW", "NQH"}, dash = 0.65},
	White = {beats = {H = 2.1, N = 1.5, Q = 1.1, W = {1.25, 0.7}, D = {1.3, 0.95}},
		patterns = {"WW", "DNQ", "HQQ", "NWD", "HW"}, dash = 0.75},
	Black = {beats = {H = 2.0, N = 1.4, Q = 1.0, W = {1.2, 0.8}, D = {1.2, 0.95}},
		patterns = {"HDQ", "WWQ", "DDN", "HQWD", "NWH", "QQD"}, dash = 0.8},
}),
```

One change outside it: **Black Attacks `window` 0.42 -> 0.50**. The other windows stay.

## Rules
- One pattern = one chain. Pick at random, **never the same one twice in a row**. Patterns replace `chain`, `quick`
  and the first-hit `windup` in the Attacks task. Practice tasks and the Fire task stay as they are.
- **Shortest times:** no windup under 0.95 s, no sweep under 1.2 s. Do not shorten them for effect.
- **Held:** total windup `T = move + pause`; `left` = seconds to the hit. The ring stops for `pause` seconds while still
  0.35 s before green, then closes. With `edge = window + HoldAt` and `share` going from 1 (start) to 0 (hit):
  - `left > edge + pause`: `share = (left - pause) / move`
  - `left > edge`: `share = edge / move`
  - else: `share = left / move`
- **One clock for everything:** ring, ground mark, dragon pose, lunge and ring ticks all use that `share`, so the
  dragon stops too. This needs a small change in `TimingRing`, and the pose timing for the dragon.
- **Double:** two normal hits back to back; the second starts when the first is decided. Hits land at least 1.15 s apart.
- **Sweeps** (`dash`, chance per beat): only on H, N, W, and on Q if it is 1.2 s or longer. Never inside a D.
  The chance is higher than today's because fewer beats may sweep; Black ends up near 30% of hits instead of 45%.
- **Feints:** same chances as today, only before H, N or W. **Fire under you:** same chances, only with H or N.

## Success rates
Two assumed children: one **waits for green** (0.45 s reaction, spread 0.12), one **times the closing ring**.
"Passed" = gets through the claw task with 3 hearts. "Today" = same child, today's random timing and windows.

| Dragon | Window | Hit, waits / times | Passed, waits (today) | Passed, times (today) |
| --- | --- | --- | --- | --- |
| Brown | 0.65 | 100% / 97-100% | 100% (100%) | 100% (100%) |
| Green | 0.60 | 99% / 96-99% | 100% (100%) | 100% (100%) |
| Navy | 0.58 | 98% / 95-99% | 99% (99%) | 99% (100%) |
| Red | 0.55 | 96-97% / 94-99% | 99% (99%) | 99% (100%) |
| White | 0.50 | 92-93% / 92-98% | 83% (82%) | 93% (99%) |
| Black | **0.50** | 92-93% / 92-98% | **53% (1%)** | 80% (86%) |

- The rhythm mostly catches the child who times the ring: held beats and doubles are their weakest (W and the second
  D). The child who waits for green is hardly affected, because the green time is the same on every beat.
- **Why Black's window:** at 0.42 the waiting child blocks only 77% of hits and passes 1% of the time. With 4 hits a
  chain over 7 chains that is not fair. At 0.50 it is still the hardest dragon (longest chains, shortest windups,
  longest holds). If Black should stay at 0.42, the rhythm works unchanged.

## Not tested
- No Studio, phone, child or real latency (0.08 s assumed). The reaction time and timing spread are my assumptions.
- The claw task only: feints, fire, sweeps' button choice and the other trial tasks are not in the figures, so real
  pass rates are lower.
- Nobody has seen a held ring or felt whether the speeds read as clearly different.
