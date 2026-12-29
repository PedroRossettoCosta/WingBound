# Giant dragons: how a small player meets one (T-095, Director, 2026-12-29, revision 4)

**New sizes from Pedro (3x to 7x). This replaces revisions 1 to 3.** All six dragons are always there in the demo, each with its own ground and trial ring. No turns.

**The rule: the dragon grows, the child's game does not.** Player speed, buttons, press windows and fire circles keep their size. Whatever must be read is on the ground or below 15 studs, in front of the player.

| Studs | Brown | Green | Navy | Red | White | Black |
| --- | --- | --- | --- | --- | --- | --- |
| Back height | 16 | 21 | 26 | 29 | 31 | 36 |
| Wingspan / length | 96 / 57 | 126 / 74 | 156 / 92 | 173 / 103 | 185 / 110 | 215 / 128 |
| Tree-free radius | 55 | 75 | 90 | 100 | 105 | 120 |
| **Trial ring radius** | **17** | **20** | **23** | **26** | **28** | **30** |
| Flight speed, studs/s | 67 | 77 | 86 | 90 | 93 | 100 |

Brown, Red and Black come from the Lead Animator (±20 %, Red's ground rounded up from 95); the others are in between by size.

## The player's way
1. **Meet.** Keeper Linnet at the woods gate, as now. Behind the pass the valley opens: Brown rests on the left, Black on the right, a light tower straight ahead.
2. **Choose** on the plaza with the existing card, or walk up to a dragon.
3. **Land.** While the child walks to the ring, the dragon leaves over its open side and comes back in: shadow, wind, touch-down, head down to look, roar. Skip stays.
4. **Fight** in the ring. The dragon stands beside it, half turned, and reaches in.
5. **Bond.** It lays its chin down; the child walks to the nose and holds the bond button.
6. **Ride.** Mount: it lies down, short fade, small saddle at the neck base.
7. **Arrive.** It hovers beside the outpost pad, short fade, the child stands on the pad. Outpost fights unchanged.

## The valley: a smaller wheel, right behind today's gate
Centre **(500, 0)**, radius 400, about three times today's woods and in their place. Grounds 230 studs from the centre. Seen from above, north is up:

```
             GREEN r75
            (444,-223)        NAVY r90
  BROWN r55                  (648,-176)
  (304,-120)
GATE ----->      PLAZA              RED r100
(106,0)         (500, 0)           (725, 46)
  BLACK r120
  (304, 120)        WHITE r105
                    (552, 224)
```

- **Room:** neighbours are 175 to 269 studs apart, middle to middle. The largest need, one landing beside a Black, is 180, and Black's neighbours are 239 and 269 away. Wingtips stay about 64 studs apart or more, even with both dragons' wings open.
- **Fixed places:** all rest with folded wings, facing the plaza, open side outwards. Two neighbours never take off or land at the same moment; the second waits at most about 7 seconds and roars. A trial next door never waits.
- **Nothing else moves:** citadel, bridge, yard, gate and outpost stay. The woods and the six old clearings make way; their pines and rocks go to the rim and between the grounds. Cliffs stand at radius 360 to 400, with a low gap behind each ground.
- **The stone arch and the second valley far away are dropped.** At this size nobody needs them.

**Run times** (running / walking): gate to plaza 15 s / 25 s, with giants growing on both sides; plaza to any ring 6 to 7 s / 10 to 12 s. Brown and Black can be reached straight from the path.

**Finding the way:** light tower on the plaza, a coloured banner path to each ground, one landmark each: Brown rock arch, Green brook and willow, Navy standing stones, Red smoking ridge, White pale crags, Black dark spires. Clockwise from Brown they get bigger and harder. Compass and marker point to the chosen ring.

## Reach: the ring grows with the dragon
**Choice: growing ring, not a heavy step in every wind-up.** With one ring of 30 a paw stops 19 studs short of the middle on Brown and 5 on Red. A step in every hit would make quick hits look rushed, blur the rhythm and move the body around the child. A growing ring needs no extra animation, and a small ring suits the smallest dragon.
- Claws aim at the inner 60 % of the ring (Brown 11, Red 16, Black 19). Only when the child stands in the far half does the **first** hit of a chain get one short step. A crack in the ground covers the last studs.
- **It fits, by numbers:** Brown has only blocks: no fire, dash or tail. A dash is 14 studs, so from the middle it stays inside every ring. Dash hits start with Navy (ring 23). Fire starts with Red: in a small simulation (1,500 waves per case, 0.4 and 0.6 s reaction) every wave could be escaped inside rings of 26, 28 and 30. Green's scales lie at 15, White's stones at 16.
- **Tail:** the body must turn first, so only with a wind-up of 1.5 s or more. Quicker dash hits are a low sideways paw with the same red sign.
- **In code:** ring, edge and fire limit become one number per dragon (`TrialRadius`, `Leash` and the fire limit are shared today). Leaving the ring keeps the T-091 rules.
- **Balance, please check** against `docs/balance/block-rhythm.md`: 1.5 s for the tail, and whether Brown's ring of 17 feels tight on a phone.

## The six trials
Tasks stay. The red danger sign sits above the paw or tail that strikes, not above the head.

| Dragon | What the giant does |
| --- | --- |
| Brown | One front paw along the blue lane. Slow and clear. |
| Green | Sleeps with its head beside the ring; the eye shows it: shut = go, half open = stirs, open = freeze. Then the paw. |
| Navy | Paw = block. Tail or sideways paw = dash. |
| Red | Neck bends down, jaw glows, fire into the ring. Then paw and dash. |
| White | Head turns to each stone as it lights up. Then paw and dash. |
| Black | All of it, one after another, in the dark. |

## Camera
- **Fight:** 16 studs behind the player, view angle 75 (now 70), tilted a little up. Shows about 60 studs of dragon: all of Red, Black up to the neck. The neck stays low during attacks.
- **Flight:** 75 studs away (Black 90), pinch 30 to 150. The rider is 15 to 19 pixels tall on a phone (13 before). First 3 seconds close behind the rider.
- **First flight:** over the citadel, then north to the outpost, about 1,700 studs: 19 s on Red, 17 s on Black, 25 s on Brown. So `FlightMinSeconds` goes from 20 to 15.

## On a phone, and several children
- Black's approved model has only about 15,500 triangles. Six like that are about 95,000, so **no separate far models for now**. If the skin repairs need more, stay under 30,000 each.
- Full motion for the dragon of your own trial and any within 150 studs; the rest 10 to 12 steps a second. Today's code stops moving them beyond 240 studs; across the valley it is up to about 560.
- One child per dragon, six trials side by side: yes by design, never tested with two players. Danger marks go only to children near that ground. At most six children per server until tested. After a child rides off, the wild dragon returns after 30 seconds.

## Proof
1. **Stand and look, new sizes.** In today's woods, a cleared field at (330, 0), radius 120: Red's stand-in at back height 29, ring 26, fight camera. Then one picture each of Black's approved model at 36 and Brown at 16. *Stop and show Pedro.* The question: does **Brown at 3x** still feel huge? If not, change the camera first; only Pedro changes sizes.
2. **Fight Red:** paw, block, dash from the sideways paw, 3 fire waves, 3 hearts. No restart of the year.
3. **Bond, mount, fly** one loop and land.
4. **The valley in plain shapes** with six stand-ins: run times, view, phone speed, then two players in two trials.

**Good enough when**, on a phone screen: a new player says what hit them and why; blocks are no harder than in Demo 5; no body part hides the view for more than a second; 30 frames a second.

## Not known yet
Whether the low paw pose and the turn look right; phone speed with six dragons; whether the haze lets you see across the valley; whether the camera squeezes in when a wing passes. Layout, reach and camera are calculated or scaled, not seen. Nothing was tested in Studio.
