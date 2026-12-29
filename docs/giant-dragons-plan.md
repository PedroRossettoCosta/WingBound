# Giant dragons: how a small player meets one (T-095, Director, 2026-12-29, revision 3)

**The rule: the dragon grows, the child's game does not.** Player speed, buttons, timing rings, press windows and fire circles keep their size. Only what reaches into the fight is huge: one claw, the tail tip, the lowered head, fire. Whatever must be read is on the ground or below 15 studs, in front of the player.

**Revision 2, Pedro:** the area is far bigger, so all six giants have their own landing ground and trial ring at the same time. No turns.

Sizes: Pedro's back heights, 26 to 52 studs. Measured by the Lead Animator (±20 %) for Brown / Red / Black: wings 156 / 251 / 310, length 92 / 149 / 185, landing room (radius) 90 / 140 / 170.

## The player's way, and where
| Part | Place | What happens |
| --- | --- | --- |
| Meet | Woods gate, then the plaza of the big valley | Keeper Linnet talks at the gate as now. Walk through the stone arch beside her, short fade, and you stand on the plaza with six giants around you. Pick one on the existing card, or walk up to it. |
| Land | That dragon's own ground | It leaves over its open side while the child walks to the ring, and comes back in. Shadow over the player, wind, touch-down, head comes down to look, roar. The landing scene we have, restaged. Skip stays. |
| Fight | A marked ring on that ground, in front of the dragon's chest | The dragon stands beside the ring, half turned, and reaches in: at most one heavy step per chain. Its body stays outside. |
| Bond | Same ring | It lays its chin on the ground. The child walks to the nose and holds the bond button we have. |
| Ride | Same ground | Press Mount: it lies down, short fade, the child sits on a small saddle at the neck base. No climbing. |
| Arrive | Outpost | The pad is too small to stand on. The dragon hovers beside it, short fade, the child stands on the pad and the dragon flies off. The outpost fights stay as they are. |

## The valley: a wheel with six grounds
Centre **(1200, 0)**, round, radius 560: about six times today's woods. A plaza in the middle, six round grounds around it, each 330 studs from the centre. Seen from above, north is up:

```
              open            open
         BLACK r170        BROWN r90
       (1035,-286)         (1365,-286)
                                      GREEN r105
 open                PLAZA            (1522,-72)  open
   WHITE r155      (1200, 0)
   (878, 73)                        NAVY r120
                                   (1451, 214)
                RED r140                   open
               (1141, 325)
                   open
```

| | Brown | Green | Navy | Red | White | Black |
| --- | --- | --- | --- | --- | --- | --- |
| Tree-free radius | 90 | 105 | 120 | 140 | 155 | 170 |

Brown, Red and Black are measured; the other three are in between by size.
- **Wings never meet on the ground:** at least 67 studs between two grounds, about 95 between wingtips with both dragons' wings fully open.
- **Room to land beside a neighbour:** Red needs 210 studs from middle to middle, Black 260 (measured). The closest pairs here have 265 (Brown and Green) to 392 (White and Black), so all pairs have enough.
- **Fixed places:** all six rest on their own ground, wings folded. Two neighbours never take off or land at the same moment: the second waits until the first is down, at most about 7 seconds, while it lifts its head and roars. A trial next door never has to wait.
- **Open side:** always outwards, away from the plaza. Each dragon flies straight out and straight back in, so the lanes spread apart. It turns far outside, in the haze. No circling above the valley.
- **Facing in:** every dragon looks at the plaza. The ring's centre is 52 studs from Red's chest and 58 from Black's (measured); the others in between by size.
- **Cliffs:** a rim at radius 510 to 560, with a low gap (at most 20 high) behind each ground, as wide as its wings. High peaks stand only between the gaps. An invisible wall stops people on foot, not dragons.
- **What moves:** only the dragon grounds. **Citadel, bridge, yard, woods gate and outpost stay where they are.** The arch stands at the gate (106, 0). Today's woods stay as scenery behind it, closed to walkers, with the clearings planted over.

**No boring walk:** the arch saves about a kilometre. From the middle of the plaza to a ring is 225 to 260 studs: 9 to 10 s running, 14 to 16 s walking, straight towards a growing giant. The arch also leads back to the gate.

**Nobody gets lost:** a tall stone tower with a light on the plaza is seen from every ground. Each ground has a coloured banner path from the plaza and one big landmark: Brown sunlit rock arch, Green brook and willow, Navy standing stones, Red smoking black ridge, White pale crags, Black dark glass spires. Going clockwise from Brown they get bigger and harder. Compass and quest marker point to the chosen ring.

**On a phone:** all six are always there, but only one is there in full.
| Distance | What is drawn |
| --- | --- |
| Under 150 studs | Full model (about 100,000 triangles), full motion. Never more than one. |
| 150 to 700 | Far model (about 15,000), breathing and head at about 10 steps a second. |
| Beyond 700 | Not drawn. From the citadel you see only the haze. |

So about 90,000 triangles of dragon on the plaza and 175,000 in a ring. Today's code stops moving dragons beyond 240 studs; that has to become these steps. Trees only on the rim and between grounds, small rocks and grass only near the player. The arch's fade hides loading: open the picture when the ground and the six far models are there.

## Several children at once
**Yes by design, not proven.** The code already keeps one trial per child and one child per dragon, so six children can do six trials side by side. Rings and danger marks should go only to children near that ground. Two players together have never been tested.
- Two children want the same dragon: the card says "busy", the second picks another or watches from outside the ring. So nobody waits for the valley, only for one particular dragon.
- When a child rides off, that ground stays empty for 30 seconds, then the wild dragon flies back in. The dragon you ride is the one you bonded with, never a second one inside it.
- More than six children in one server means waiting again. Default: at most six per server until tested.
- **For Pedro:** today Black is in the woods only 5 % of the time and White 20 %, outside Studio. Default for the demo: all six are always there, and difficulty makes Black special. In the full game rarity can come back; then some grounds stand empty.

## The trials at claw height
Ring: radius 30 with a visible edge. Claws and tail aim at the inner 19, as today. A block stops the claw tip: sparks, the child slides back 3 studs, the paw lifts. No whole-body lunge.

| Dragon | Task stays | What the giant does |
| --- | --- | --- |
| Brown | Attacks | One front paw comes down along the blue lane. Slowest, one paw only. |
| Green | Sneak, attacks | Sleeps with its head beside the ring. The eye shows it: shut = go, half open = stirs, open = freeze. Colours and words stay. |
| Navy | Claw and tail | Paw = block. The tail comes round its side, low over the ground = dash. |
| Red | Fire, attacks | Neck bends down, jaw glows, it breathes into the ring. Same circles and flame columns. |
| White | Stones, attacks | Head hangs over the ring and turns to each stone as it lights up. |
| Black | All of them | The same moves, one after another, in the dark. |

- The red danger sign (T-093) sits above the **paw or tail that strikes**, not above the head: the head is out of the picture.
- Wind-ups follow the block rhythm table. If a paw looks rushed, start the paw earlier; never shorten the ring.
- **Paw:** the body stands turned 40 degrees, with the neck bent back to the ring. The first hit of a chain has one heavy step (15 to 18 studs) in its wind-up: a thump and dust, so the step itself warns the child. For the quick hits it stays forward. If the paw still ends a little short, a crack in the ground runs down the lane to the child. After the chain it steps back.
- **Tail:** the body must turn about 45 degrees more. So the tail only comes as the first hit of a chain, or with a wind-up of at least 1.5 seconds. Quicker dash hits are a low sideways paw, with the same sign and Dash. Balance checks this against the rhythm table.
- **Head:** reaches about the ring's centre, enough for fire, the stones, the sleeping eye and the bond.

## Camera (phone first)
- **Fight:** 16 studs behind the player, view angle 80 (now 70), tilted a little up. That shows the player's feet and about 60 studs of dragon at the claw. During attacks the neck stays low; the raised head (Red 88 high) belongs to the landing scene.
- **Mount:** 3 seconds close behind the rider. **Flight:** 110 studs away by default, pinch 40 to 200. At 110 the rider is only about 13 pixels tall on a phone, so the dragon is the hero. The view must not jump when a wing passes.
- **Speed:** 85 to 120 studs a second. The first flight goes over the citadel, then north to the outpost: about 2,400 studs, 22 s on Red. It leaves by its open side and climbs before it crosses the valley. The 20 s rule stays. Use the quest marker we have.

## First proof: Red, one evening's play, nothing new in art
Red because the stand-in shape exists, the measurements are his, and he has claw, dash and fire. Scaled up he will look blurry: this tests size, not beauty. New place file; Demo 4 stays untouched.
1. **Stand and look (unchanged, goes on now).** In today's woods: field at (330, 0), radius 170, Red standing at 8x, ring marked, fight camera. Black at 10x for one picture. *Stop here and show Pedro.*
2. **Fight.** One paw with the heavy step, ring and lane; block, and dash from the low sideways paw; then 3 fire waves, 3 hearts. No full trial, no year restart.
3. **Bond, mount, fly** one loop and land on the field. No outpost yet.
4. **The big valley in plain shapes:** flat ground, rim, plaza, tower, arch, six scaled-up stand-ins. Check walk, view and phone speed with all six, then two players in two trials.

**Good enough when**, on a phone screen: a new player says what hit them and why; blocks are no harder than in Demo 4; the dragon feels huge in the first 5 seconds; no body part blocks the view for longer than a second; the phone holds 30 frames a second.
**If it fails:** camera first, then dragon distance, then paw speed. Size last, and only Pedro changes that.

**After it:** the valley's look, the outpost arrival, then Brown and Black (smallest and largest), then the other three. New models (T-094) go in when ready; nothing here waits for them.

## Who (Producer decides)
Developer: field, ring, camera, flight numbers, valley, arch, far models. Lead Animator: low paw pose, heavy step, tail turn, neck, landing. Balance: ring and wind-ups. UI Designer: sign on the paw. QA: phone frames and the list above.

## Not known yet
Whether the new low paw pose, the step and the turn look right (reach is worked out, no pose is built); phone cost of a dragon filling the screen; phone speed with six giants, and how Roblox swaps near and far versions of a moving model; whether the haze still lets you see 500 studs across the valley; whether the camera squeezes in when a wing passes. Camera and layout numbers are calculated, not seen. Written from code, `design.md` and the team's sheets; the Trello board did not load today. Nothing was tested in Studio.
