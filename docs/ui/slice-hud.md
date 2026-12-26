# Slice HUD spec (phone first)

Basis: `HUDController`, `InputController` (night branch), `FlightController` and `DragonService` (`origin/agent/animator`), `slice-contract.md`.
Design screen 667x375 (small phone, landscape). Positions worked out on paper, **not tested** in Device Simulator.
No reference-game research was done for this pass (short task).

## Rules
- Every ScreenGui: `IgnoreGuiInset = true`, `ResetOnSpawn = false`, `ScreenInsets = DeviceSafeInsets`.
- `touch = UserInputService.TouchEnabled`. Where two values are given: phone / PC.
- Panel style: color (25,25,30), transparency 0.25, `UICorner` 8. Text GothamBold, white, stroke 0.5. Accent gold (255,228,164).
- Client only shows server state. Tap targets at least 55x55.
- DisplayOrder: HUD 1, flight buttons 2, modals 10.

## HUD

| Element | Anchor | Position phone / PC | Size phone / PC |
|---|---|---|---|
| Bars (existing) | 0,0 / .5,1 | `UDim2.new(0,12,0,62)` / unchanged | `fromOffset(180,48)` / unchanged |
| Escape text | 0,0 / 0,1 | `UDim2.new(0,12,0,112)` / unchanged | `fromOffset(180,16)` / unchanged |
| Task list | 0,0 | `UDim2.new(0,8,0,134)` / `UDim2.new(0,12,0,70)` | `fromOffset(190,84)` / `fromOffset(260,96)` |
| Compass | .5,0 | `UDim2.new(.5,0,0,8)` | `fromOffset(260,28)` / `fromOffset(360,32)` |
| IN COMBAT | .5,0 | `UDim2.new(.5,0,0,40)` | `fromOffset(200,22)`, TextSize 18 |
| Pressured | .5,0 | `UDim2.new(.5,0,0,64)` | `fromOffset(240,20)`, TextSize 14 |
| Mini map | 1,0 | `UDim2.new(1,-8,0,8)` / `UDim2.new(1,-12,0,12)` | `fromOffset(96,96)` / `fromOffset(160,160)` |

- **Bars on phone move to top left.** At 667 wide the bottom bars sit under the Attack button. Hide the outside labels on phone (they would be off screen).
- **Task list:** title "Year 1", current step in gold (TextSize 14, wraps 2 lines), one progress line below ("Raiders 1/3"). Only the current step, no scrolling. Not clickable (`Active = false`).

| QuestStep | Text |
|---|---|
| Bridge | Cross the bridge |
| Yard | Train in the yard |
| Trial | Earn your dragon |
| Fly | Fly to the outpost |
| Raiders | Defeat the raiders |
| Captain | Defeat the Raider Captain |
| Done | First year complete |

- **Compass:** strip showing 180 degrees of camera yaw. N/E/S/W labels at `x = .5 + delta/180`, hidden outside -90..90. Gold diamond (12x12) for the objective, pinned to the edge when behind, with distance in studs under it (`UDim2.new(x,0,1,2)`, size `fromOffset(60,14)`, TextSize 12).
- **Quest arrow:** target on screen: BillboardGui diamond 28x28 px over it, `AlwaysOnTop`. Off screen: 40x40 arrow (anchor .5,.5) rotated toward it, at `UDim2.fromScale(.48 + .18*math.sin(a), .46 - .18*math.cos(a))`, a = bearing from camera (0 = ahead). Hide within 15 studs and in modals.
- **Mini map:** round (`UICorner` 1,0), north up, radius 250 studs, no map art. Player = white arrow 10x10 at `fromScale(.5,.5)`, rotates. Objective = gold dot 8x8, clamped to the rim. Enemies within range = red dots 6x6. Update 10 times a second.
- **Objective source:** QuestController needs the target position. Suggested: player attribute `ObjectivePosition: Vector3`, set by QuestService (T-013 owner to confirm).

## Buttons

Combat buttons stay as they are (Block, Attack, Heavy, Dash, Run, Sword): right 310 px, bottom 235 px. Jump keeps the corner.
Flight and breath stay **own TextButtons**, not `ContextActionService` touch buttons (CAS allows 7 and 6 are used).
All phone buttons: anchor 0,0, position from the bottom right corner.

| Button | Shown when | Position | Size |
|---|---|---|---|
| Breath | on foot, has dragon | `UDim2.new(1,-380,1,-150)` | `fromOffset(60,60)` |
| Mount | on foot, has dragon | `UDim2.new(1,-380,1,-235)` | `fromOffset(55,55)` |
| Up (hold) | mounted, airborne | `UDim2.new(1,-100,1,-200)` | `fromOffset(76,76)` |
| Down (hold) | mounted, airborne | `UDim2.new(1,-190,1,-130)` | `fromOffset(76,76)` |
| Breath | mounted | `UDim2.new(1,-190,1,-220)` | `fromOffset(76,76)` |
| Fly / Land | mounted | `UDim2.new(1,-276,1,-175)` | `fromOffset(64,64)` |
| Off | mounted, on ground | `UDim2.new(1,-276,1,-250)` | `fromOffset(60,60)` |

- Mounted: hide the six combat buttons (already done in FlightController).
- PC / gamepad: keep the current right-edge column and keys; add Up = Space, Down = LeftControl (gamepad R2 / L2, bound with higher priority than combat).
- **Breath cooldown:** `left = BreathReadyAt - workspace:GetServerTimeNow()`. While > 0: dark overlay child, anchor 0,1, `Position = fromScale(0,1)`, `Size = fromScale(1, left / ConfigDragon.BreathCooldown)`, transparency .35; big number `math.ceil(left)`, TextSize 24; button dimmed. At 0: scale pop 1.15 for 0.15 s. Update every frame, on foot too.

## Full screens (DisplayOrder 10)
Scrim: `fromScale(1,1)`, black, `Active = true`. Panel: anchor .5,.5, `fromScale(.5,.5)`, `UDim2.fromScale(.8,.75)` with `UISizeConstraint.MaxSize = 460,280`. Title: `UDim2.new(0,16,0,12)`, size `UDim2.new(1,-32,0,44)`, TextSize 26, TextScaled max 26. Body: `UDim2.new(0,16,0,64)`, size `UDim2.new(1,-32,1,-132)`, TextSize 16, wraps. One button: anchor .5,1, `UDim2.new(.5,0,1,-12)`, `fromOffset(200,48)`. Two buttons: `UDim2.new(.27,0,1,-12)` and `UDim2.new(.73,0,1,-12)`, size `UDim2.new(.42,0,0,48)`. Block combat and flight input while open; gamepad selects the safe button.

| Screen | Trigger | Scrim | Title / body | Buttons |
|---|---|---|---|---|
| Trial warning | player reaches the clearing, **before** the trial starts | 0.4 | "The bonding trial" / "Parry or dodge the swipes, then hold to bond. **If you fail, your first year begins again from the bridge.** You lose all progress." | "Not yet" (safe), "I am ready" |
| Year restarts | step goes Trial -> Bridge | 0 | "Your first year begins again" / "The dragon was not convinced. Cross the bridge and try once more." | "Continue" after 2 s, auto close at 8 s |
| To be continued | QuestStep = Done, after 2 s | 0.2 | "To be continued" / "You finished your first year with your dragon." | "Keep exploring", "Play again" |

Fade in 0.3 s.

## Needs from others (current code does not do these)
1. TrialService: trial must wait for a validated "I am ready" remote.
2. QuestService: validated replay remote (only when `Done`) for "Play again". Until then, show only "Keep exploring".
3. DragonService: breath works **only while mounted**; the contract wants it on foot too.
4. DragonService / FlightController: **no up/down input** (steer drops Y); the MVP wants two buttons.
5. FlightController gui lacks `IgnoreGuiInset = true`; without it the positions above shift down.

## Developer checks (Device Simulator, 667x375 and 844x390)
- CAS `SetPosition` is relative to Roblox's own button container: confirm combat buttons land where assumed.
- On paper the Block button overlaps the default Jump button on small phones (existing layout). If it does, move the six combat buttons up 35 px; flight and breath positions on foot stay.
