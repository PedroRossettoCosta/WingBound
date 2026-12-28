# WingBound design (code-facing summary)

Source of truth for scope: GDD v0.2 MVP doc, https://claude.ai/artifact/9GkbokoVVhQxWPEYH1RoFM
Full vision: `Wingbound_GDD_v0.1.pdf` in this folder. This file overrides GDD v0.1 where they differ.

## MVP slice (15-20 min)

> **Demo, not the final layout (Pedro, 2026-12-26):** the slice packs everything close together. In the full game these sections are more separated, with NPCs that give quests and guide the player from one to the next.
1. Bridge obby tutorial (respawn on fall)
2. Training yard: dummies + sparring partner teach parry/block
3. Bonding Trial (placeholder name): a dragon chooses you, color roll is cosmetic, earn-only
4. Fly to one border outpost, fight raiders
5. Boss: raider captain

Out of scope for now: family gacha, powers, day/night, corruption/venin, PvP, monetization, other zones.

## Combat (decided 2026-11-27)
One button (F on PC, big button on mobile): tap to parry, hold to block.
1. Press opens the parry window (300 ms vs NPCs; was 380, made 20% harder on 2026-11-28).
2. Hit inside the window: parry. No damage, attacker loses posture, is stunned, counter window.
3. Still holding after the window: block. 30% damage, but MAJOR posture damage (attack's posture x3: ~3 blocked lights
   or 2 blocked heavies break you). Decided 2026-11-28: blocking is a safety net, parrying is the real defense.
4. Tapped and released before the hit: full hit, plus 0.5 s parry cooldown.
5. Nothing pressed: full hit.
Forgiving = wide window + clear cues (NPC windup >= 0.5 s, flash + sound), never protecting misses.
Pressure (decided 2026-12-02): getting hit or blocking a hit stops you ATTACKING, but parry, block and dash still work.
Contact locks attacks through recovery + 0.2 s. A living attacker within reach + 2 studs can chain for another 0.6 s unless you attack, raise guard or dash in the gap. A miss ends the chain. During a sweep windup you can dash normally even with escape on cooldown.
A parry takes the initiative: the parried attacker can't attack for 0.6 s (can still defend), and if the parrier attacks
in that window the pressure continues. Blocking during the lock keeps pressure; only a parry does. Posture break = full stun.
Escape (2026-12-02): dashing while under pressure breaks out of the combo, then the escape has a 10 s cooldown (HUD shows it);
normal dashes are unaffected. In combat: attacking or being attacked (hit, block, parry, dodge) keeps you in combat for 33 s,
shown as "IN COMBAT" at the top centre; leaving combat makes the escape ready again. Counter hit: getting hit while winding up an attack cancels it and staggers you 0.5 s (full stun),
NPCs included (no more NPC windup armor). NPCs parry some player attacks (Sparring 35%, Raider 25%, Captain 40%, Dummy 0%).
Unparryable (red glow) attacks must be dodged (short dash). Numbers: `src/Shared/Config.luau`.

## Movement + controls (decided 2026-11-28)
| Action | PC | Gamepad | Mobile |
| --- | --- | --- | --- |
| Defend (tap = parry, hold = block) | F | L2 | big "Block" button |
| Light attack (5-hit combo, 5th = finisher thrust) | Left click | R2 | "Attack" |
| Heavy attack (costs stamina) | R | R1 | "Heavy" |
| Sprint (stamina) | hold Left Shift | L3 | "Run" toggle |
| Dash (i-frames, stamina, ~0.9 s cooldown) | Q | B | "Dash" |
| Free mouse / re-lock camera | Left Ctrl | - | - |
- Camera: shift-lock style (character faces camera, over-the-shoulder). Roblox's own Shift Lock is off.
- Stamina bar shared by sprint, dash and heavy attacks. Posture bar: blocking drains yours, parries drain theirs.
- NPC attacks flash white before landing (parry it); red flash = unparryable (dodge it).
- All numbers: `src/Shared/Config.luau`.

## Dragon (MVP) (user's version, 2026-11-27; may still change)
Option (a): ground combat; dragon = mount + one support move (fire breath, ~20 s cooldown).
- **Models:** multiple dragon models, varying in size.
- **Colors:** gray (reserved for high-class venin players), dark navy blue, brown, white with blue eyes, red, black, green.
  Rarity comes from color; color gives the dragon certain characteristics.
- **Mana:** riders draw their power from their dragon. Color + size set the dragon's base mana.
  Players can train their dragon to raise it, up to a ceiling set by size + color.
- **Rare baby dragon:** small chance a rare chameleon-like baby dragon spawns (internal reference: Andarna; needs an
  original name before any public build). She grows over time and becomes very powerful. A player may bond her,
  and then may try to bond a second dragon or leave with just her.
- **Bonding Trial:** many dragons roam the woods. The player chooses which one to try for; some are harder than others.
  The player completes tasks to win the bond. **Failing starts the player's first year again from the start** (confirmed 2026-12-26).
- **Powers (decided 2026-11-28):** each dragon in the Bonding Trial carries one pre-defined ability, **hidden from the
  player** until they bond it. Bonding that dragon links the player to that ability (saved with the bond) and reveals it.
  After bonding, players must train themselves before they can channel it. Players pick a dragon by its looks
  (color, size, difficulty), not its power, so the power is a surprise. (Replaces the GDD v0.1 separate "power roll" step.)
- **Quest guidance:** compass at the top of the screen + minimap.
- Saved: dragon (model, color, name), mana, tutorial progress.

Not decided yet: the exact rarity order and odds per color, what each color's characteristics are, mana numbers,
the bonding tasks, how the rare baby grows, and whether a wipe is too harsh for younger players (GDD v0.1 had
failed bonders retry at the next event instead).

## Milestones
M1 Foundation -> M2 Combat core (gate: parry feels fair) -> M3 Dragon -> M4 Slice -> M5 Playtest (gate: success criteria).
