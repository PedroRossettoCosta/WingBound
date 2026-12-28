# T-057 · DEMO3 round 1 · 2026-12-28

QA branch fast-forwarded to 402efea. Only WingBound_DEMO3.rbxl ran. Desktop 2229×586 and Studio iPhone 7 landscape 667×375 (client reported 666×374, PreferredInput Touch). Scripted inputs through gameplay remotes, staged positions and camera. No result attributes changed. Play stopped and simulator restored. [Combined Studio output](console.txt).

## Failures in priority order

1. **Phone trial clarity FAIL · UI Designer.** Enter TestTrial, choose Navy, skip landing, approach, Ready. Studio's P/L/O/K panel covers the shield and BLOCK text during practice and scored play, including the entire green window. Seen in both phases on one phone session. Right-side Block button remains visible. Studio-only panel, no published-build inference. [Practice](t36.jpg) · [windup](navy0.jpg) · [green](navy2.jpg) · [late](navy4.jpg).
2. **Startup clean FAIL · Environment Art.** First desktop boot logged three content representation failures for 114070140530075. Marketplace reports image named “image” by Million_ye. Runtime texture scan matched 26 brazier/beacon objects including StormspanBridge.StartBrazierL_Model, HighspireCitadel.TowerSW_Beacon_Model and EldervaleWoods.WoodsEntranceBrazierS_Model. No literal in 402efea. Phone startup clean. Both started 8 services and 14 controllers. Visible texture loss unconfirmed.
3. **Phone spacing FAIL · UI Designer.** [Jump ring](mobileJump.jpg) crosses the left stick edge while the actual Jump button remains on the right. [Green](mobileLand.jpg) still clears avatar. No evidence of blocked touch input. [Dialogue](phone.jpg) fits, [trial confirmation](intro3.jpg) fits.

![Touch warning behind test controls](navy2.jpg)

## Parapet · P2–P5 partial

J equivalent on Bridge, final span only. [Desktop walk](bridge0.jpg), [phone stride](mobileWalk.jpg), [opposite foot](jump17.jpg), [Space](p2.jpg). Walk visible, enlarged gauge readable. Speech, bars and test panel hidden while balancing. Combat touch buttons remain visible. Foot contact looks plausible from behind, continuous sole planting unverified.

Desktop simulated corrections gave three gusts, dry, Ring 124.69, Good 126.08, Leap and second Ring 126.43, Good 127.34, Stop 137.04 (session seconds). Phone runs also gave three gusts, both directions across runs. Wet intervals 15.60–21.64 and 13.05–19.09 in separate sessions, another dry. Config calls for 0/2/2–3/3 across spans, only fourth observed. Rain visuals and audio ungraded.

Leap and landing pose changes confirmed by client samples. Server time 1798432708.40→2708.96→2709.86, root Y 36.54→40.24→36.17, left/right foot offsets −3.32/−2.79→−2.61/−2.10→−2.89/−3.32, hands rise to +1.86 then drop to +0.40/+0.83. Midair pose held through descent. Burst missed apex, air images show the exit. P1, P6, full crossing, throttle and recovery matrix unrun.

## Trial readability · T1–T6 sampled

Desktop opening cues passed visual inspection unless noted. Advance times below are configured, not measured reaction times. No child participants. Practice demonstrated before scored play. Shared desktop session with TestTrial reset per choice.

| Dragon | Observed warning | Assessment |
|---|---|---|
| Brown | [Briefing](intro1.jpg) · [Block](t12.jpg) | Action named, 2 s base. Generic briefing mentions dash even here. |
| Green | [Grab/freeze](t23.jpg) · [Go](t25.jpg) | Clear rule, active target visible. |
| Navy | [Rule](t33.jpg) · [F](extra30.jpg) · [green](extra31.jpg) · [Q](extra33.jpg) · [sweep](extra35.jpg) · [late](extra37.jpg) | Desktop pass, phone fail. 1.8 s base, 0.48 s acceptance. Briefing calls block ring white but actual ring is blue around F, white on dragon. UI Designer review. |
| Red | [Instruction](t43.jpg) · [RUN](t45.jpg) | Large orange floor circle and explicit escape direction, 1.6 s base. |
| White | [Instruction](t53.jpg) · [Watch](t55.jpg) · [Your turn](extra50.jpg) | Phase clear. No readable number in sampled beam frame. Order legibility unresolved for UI Designer. |
| Black | [Rule](t63.jpg) · [Go](freeze.jpg) · [Freeze](freeze2.jpg) | Color plus text clear. Later mixed attacks unverified. |

No completed six-trial progression, feint capture, full numbered replay, combined hazards, wrong-input matrix or human reaction test. No hardware touch/gamepad, FPS measurement or per-hit server log. F1/F2 deferred by Producer.

## Sword · S1/S2 partial · Lead Animator

[Rack](rack.jpg). One avatar. Each style returned Sheathed true then false after separate ToggleSheath actions sampled at 0.95 s. Movement measured 11.25 studs/s. Defending true on all four. Guard stays beside fist in sampled views. Block looks very similar to idle in hand camera, review full-body pose before calling a defect.

| Style | Idle | Moving | Block |
|---|---|---|---|
| Tempest | [idle](idle1.jpg) | [move](motion1.jpg) | [block](block1.jpg) |
| Duelist | [idle](idle2.jpg) | [move](motion2.jpg) | [block](block2.jpg) |
| Heavy Guard | [idle](idle3.jpg) | [move](motion3.jpg) | [block](block3.jpg) |
| Classic | [idle](idle4.jpg) | [move](motion4.jpg) | [block](block4.jpg) |

[Stowed](stow.jpg) · [drawn rear angle](unsheathe.jpg) · [Sparring Partner](npc.jpg). Rear view obscures drawn grip. Transition frames, sprint, second hand size, light attacks and NPC pursuit/strike/recovery remain unverified. Extra images are raw samples, including occluded views. Files named sheath/draw were failed capture attempts and are excluded from findings.
