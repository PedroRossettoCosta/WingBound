# Sound ids (T-040)

Roblox store, free, artist "Pro Sound Effects" (checked with GetAudioMetadataAsync, all load in Studio, 2026-12-26). Nobody has listened to them in the game yet.
Do not use other uploaders: many store sounds are copied from other games.

| Event | Ids |
| --- | --- |
| Swing light | 9126013382, 9126013644, 9126013302 |
| Swing heavy | 9119749145, 9119749263 |
| Hit light | 9117969717, 9117969687 |
| Hit heavy | 9117969717 pitched to 0.8 + 9113552058 quiet underneath |
| Sword on a body | stab 9116197520, 9116197517, 9116197790 + wet 9120640372, 9120644322, 9120643834 + tear 9113836102, 9113836527 (heavy: 9113836182) |
| Parry (sharp, pitch 1.15) | 9119747138, 9119747163, 9119747120 + click 9113449585 + ring 9113134222, 9116197252 |
| Block | 9119072660 |
| Posture break | 9113224751 |
| Body falls | 9113480915, 9113470178, 9113469292 |
| Dash | 9120709477 |
| Dragon step | 9114166137, 9114166629, 9114165461 |
| Wing beat | 9120778367, 9113981169, 9125472051 |
| Dragon roar | 9113985604 |
| Fire breath | 9114446277, 9114446852 |
| UI click | 9119717529 |
| Quest step | 9116394876 |
| Bond success | 9116395085 |
| Wind (bridge, outpost) | 9113286969 |

## Made with ForgeGUI (2026-12-27, Pedro's account, private)
These replace the rows above for the same event. `ConfigSound` is the truth. Nobody has listened to them by ear yet.
ForgeGUI loudness is uneven: measure a new file and set `Sound.Gain[id]` (quiet ones need 7 to 10 times).

| Event | Ids |
| --- | --- |
| Blade cuts a body | 106854731610924, 96204240829977, 90203480988565, 100812786202766 |
| Hurt | 83025132776738, 85894185685663 |
| Steps on stone | 113480057445006, 72568053702060, 71999398027552, 95230592984943 |
| Steps on grass and earth | 131980461524698, 92262018198573 |
| Landing | 97591976356023 |
| Wing beat | 96603440962942, 101860890601469, 114448427202681 |
| Fire breath | 107167382535854, 96938718382231 |
| Dragon roar | 111775924820305 (+ store 9113985604) |
| Woods and yard ambience | 99030853823649 |

Parry and fist hits are unchanged on purpose (Pedro likes them). Bridge and outpost keep the store wind 9113286969.
Not used: 139033017040906 (canyon, a loud gust in the middle), 109560458804416 (louder woods), 117936731403891.
Lost in ForgeGUI (`outcome_unknown`, do not remake): yard loop, outpost loop, dragon step.
