# Animation assets

Generated 2026-11-28 with Roblox Studio's AI animation generator (`generate_animation`, R15). Published under the user's account.
Source clips (KeyframeSequences) are in `ServerStorage.RBX_ASSISTANT_ANIMGEN` in the place file.
Not wired into the game yet: next step is to play these as AnimationTracks, trimmed and retimed so each strike frame lands
exactly on the server hit (AdjustSpeed), with the procedural system kept only for trail / glint / hit-stop / lunge.

| Move | Asset id | Clip name |
| --- | --- | --- |
| Light 1 (R->L slash) | rbxassetid://131712132702794 | katanaFighterFirstCo |
| Light 2 (backhand) | rbxassetid://77256432964574 | katanaFighterSecondC |
| Light 3 (overhead diagonal) | rbxassetid://120604969593441 | katanaFighterThirdCo |
| Light 4 (rising slash) | rbxassetid://99374638342931 | katanaFighterFourthC |
| Light 5 (lunging thrust) | rbxassetid://96388577475392 | katanaFighterComboFi |
| Heavy (jumping slam) | rbxassetid://137251109210641 | heavyTwoHandedJumpin |
| Sweep (NPC unparryable) | rbxassetid://100227644572918 | lowCrouchingSpinning |
| Combat idle | rbxassetid://81510158789649 | samuraiSwordFighting |
| Block | rbxassetid://92712596256083 | holdingAKatanaUpHori |
| Parry | rbxassetid://91016659451236 | quickKatanaParryDefl |
| Hit / flinch | rbxassetid://111195016766794 | gettingHitInTheChest |
| Dash | rbxassetid://120514665486725 | quickLowDodgeDashFor |
| (test) slash | rbxassetid://79852490286725 | fastSwordSlashFromRi |

Findings: clips are ~4 s with the action in the first ~1 s and a still tail; motion is natural but slow
(hand peaks ~4 studs/s), so play ~3x faster and trim the tail.

Preview in edit mode without playing: `_G.WB_FK(model, poses, rootCF)` (FK from KeyframeSequence poses; anchored parts).
