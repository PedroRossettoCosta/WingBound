# Demo 3 Sound Spec (T-052)

**Owner:** Sound  
**Source policy:** Free Roblox Creator Store, artist **Pro Sound Effects** only (verify every ID with `GetAudioMetadataAsync` before wiring, per `docs/sound-ids.md`). No other uploaders, no ForgeGUI, no external downloads.

> **Status:** Could not search the Roblox Creator Store directly from this environment, so `Id` is marked `TBD (search)` for all 10 cues. Each cue below gives exact Pro Sound Effects search terms, wanted length, acoustic character, target `ConfigSound` volume/group, and what plays it so the Producer can search, verify IDs, and wire them directly into `src/Shared/ConfigSound.luau` and `src/Client/Controllers/SoundController.luau`.

---

## Summary Table (10 Cues)

| Cue name | Id | Group | Volume | Pitch | Wanted length | What plays it | Why |
| --- | --- | --- | ---: | --- | --- | --- | --- |
| `RainLoop` | TBD (search) | `Ambience` | `0.38` | `1.0` | `15–30 s` (loopable) | `SoundController` (faded in/out by `ParapetController` during rain showers) | Signals wet, slippery stone immediately alongside rain visuals without drowning gusts or QTE ticks. |
| `GustWarn` | TBD (search) | `Effects` | `0.55` | `1.0` | `0.8–1.2 s` | `ParapetController` ~1.0 s before a gust hits (same frame as wind streaks + arrow) | Gives kids a clear 1 s audio heads-up to prepare to lean against the incoming wind. |
| `GustStrong` | TBD (search) | `Effects` | `0.70` | `0.95–1.05` | `1.2–1.8 s` | `ParapetController` when the gust push begins (matches 1.0–1.6 s push duration) | Communicates active sideways force on the parapet so the player feels when to hold the lean and when it ends. |
| `FootSlip` | TBD (search) | `Effects` | `0.52` | `0.94–1.08` | `0.25–0.50 s` | `ParapetController` on wet stone when balance shifts sharply or crosses `\|Balance\| >= 0.5` | Tactile feedback that rain made the stone slick; distinct from dry stone `Walk`/`Run`. |
| `Wobble` | TBD (search) | `Effects` | `0.48` | `0.95–1.05` | `0.30–0.55 s` | `ParapetController` on entering the red danger zone (`\|Balance\| >= 0.65`, cooldown `0.6 s`) | Urgent "about to topple!" cue matching arm windmilling (T-053) and red gauge shake (T-054). |
| `RingTick` | TBD (search) | `UI` | `0.34` | `1.0` (optional `+0.08` on final beat) | `0.05–0.12 s` | `TimingRing` / `ParapetController` / `TrialController` as the ring closes (1–2 soft lead ticks + 1 crisp tick at window open) | Helps players feel the rhythm of QTE jumps and dragon trial windows, especially on phones. |
| `GoodPress` | TBD (search) | `UI` | `0.58` | `1.0` | `0.25–0.55 s` | `TimingRing:result("Good")` (called by `ParapetController` QTE jump & `TrialController` successful block/dash) | Instant positive confirmation that the press landed inside the green window; distinct from combat `Parry`. |
| `BadPress` | TBD (search) | `UI` | `0.55` | `1.0` | `0.25–0.50 s` | `TimingRing:result("Early" \| "Late" \| "Wrong")` (called by `ParapetController` & `TrialController`) | Clear, non-harsh "missed timing / wrong action" feedback paired with text ("Too early!", "Orange means dash!"). |
| `LeapWhoosh` | TBD (search) | `Effects` | `0.62` | `0.95–1.05` | `0.45–0.85 s` | `ParapetController` on a successful slow-motion QTE gap leap (played on character root) | Sells the heroic slow-mo jump across broken parapet arches; weightier and longer than combat `Dash`. |
| `GroundWarn` | TBD (search) | `Effects` | `0.58` | `0.95–1.05` | `1.2–2.0 s` | `TrialController` when a dragon danger zone starts filling (claw lane, orange tail arc, fire ring) | Makes dragon trial telegraphs unmistakable before impact, synced to the longer 1.45–2.0 s windups. |

---

## Per-Cue Search Guide (Roblox Creator Store → Audio → Sound Effects → Artist: Pro Sound Effects)

### 1. `RainLoop` (rain loop)
- **Search words:**
  1. `rain stone loop`
  2. `rain steady medium loop`
  3. `rain exterior ambience`
- **Wanted length:** `15–30 s` (seamless or even-textured steady rain so Roblox `Looping = true` has no loud thunderclap or abrupt drop).
- **Character:** Medium steady rain hitting stone/courtyard, even spectral wash (`600 Hz–6 kHz`), **no thunderclaps**, no heavy indoor roof drumming, no sudden volume swells. Must sit cleanly under `GustWarn` and `GustStrong`.
- **Mix / wiring:** `group = "Ambience"`, `volume = 0.38` (crossfade over `0.8–1.2 s` on shower start/end, similar to `SoundController`'s `wind` loops; apply `DuckDb` if needed).
- **What plays it:** `SoundController` (toggled by `ParapetController` while a rain shower is active on the bridge).

### 2. `GustWarn` (gust warning)
- **Search words:**
  1. `wind whistle swell`
  2. `wind gust rise`
  3. `wind howl short`
- **Wanted length:** `0.8–1.2 s` (matches the ~1 s warning window before the gust pushes).
- **Character:** Rising, airy canyon wind swell with a soft whistling pitch lift so the player hears "wind is building" before it hits. **Avoid** sudden loud bangs or harsh screeching.
- **Mix / wiring:** `group = "Effects"`, `volume = 0.55`, 2D camera-space (non-positional) or slightly offset toward the gust side.
- **What plays it:** `ParapetController` when a wind gust warning triggers (~1.0 s before push).

### 3. `GustStrong` (strong gust)
- **Search words:**
  1. `wind gust strong whoosh`
  2. `wind blow heavy gust`
  3. `canyon wind gust`
- **Wanted length:** `1.2–1.8 s` (matches the `1.0–1.6 s` gust push; fade out cleanly when push ends).
- **Character:** Full-bodied roaring wind rush with low-mid air pressure (`100–600 Hz` body + brisk airy rush) that feels physically pushy on phone speakers. Clearly louder and thicker than `GustWarn` and ambient `Bridge` wind (`9113286969`).
- **Mix / wiring:** `group = "Effects"`, `volume = 0.70`, `pitch = 0.95–1.05`.
- **What plays it:** `ParapetController` at the start of the active gust push.
- **Verified fallback (already in `docs/sound-ids.md`):** `9113286969` (existing store wind) played as a 1.4 s one-shot at `pitch = 1.15`, `volume = 0.75` if no distinct Pro Sound Effects gust is found.

### 4. `FootSlip` (foot slip)
- **Search words:**
  1. `footstep slip gravel`
  2. `shoe scuff stone wet`
  3. `skid slide pebbles`
- **Wanted length:** `0.25–0.50 s` (aim for 2–3 IDs if available so repeated slips don't sound identical).
- **Character:** Short, gritty wet-stone scrape / pebble skid — immediately readable as losing footing on slick rock. **Avoid** cartoonish banana-peel slide whistles.
- **Mix / wiring:** `group = "Effects"`, `volume = 0.52`, `pitch = 0.94–1.08`, 3D on character's `HumanoidRootPart` (or feet). Check `Sound.Skip` so the scrape starts on frame 0.
- **What plays it:** `ParapetController` when wet and the player over-leans, reverses lean abruptly, or crosses `|Balance| >= 0.5` (debounce `0.45 s`).

### 5. `Wobble` (wobble)
- **Search words:**
  1. `cloth whoosh arm swing`
  2. `stone gravel tumble small`
  3. `balance stumble scuff`
- **Wanted length:** `0.30–0.55 s` (1–2 IDs).
- **Character:** Tense, grounded "losing balance on a stone ledge" cue — quick cloth/air flail + tiny loose stone grit or soft leather/gear creak. Must read as urgent danger without sounding silly/cartoonish, and must not mask `GustWarn`.
- **Mix / wiring:** `group = "Effects"`, `volume = 0.48`, `pitch = 0.95–1.05`, 3D on character `HumanoidRootPart`.
- **What plays it:** `ParapetController` when `|Balance|` enters the red zone (`>= 0.65`, matching T-053 arm windmill and T-054 red gauge shake; cooldown `0.6 s`).

### 6. `RingTick` (ring tick)
- **Search words:**
  1. `UI tick wood clean`
  2. `clock tick subtle UI`
  3. `interface blip short soft`
- **Wanted length:** `0.05–0.12 s` (ultra-short transient, zero tail).
- **Character:** Crisp, dry, focused rhythmic tick (soft woodblock / clean mechanical UI pip). Must stay gentle and non-annoying across repeated trial attempts, and clearly quieter/softer than `GoodPress` and `Parry`.
- **Mix / wiring:** `group = "UI"`, `volume = 0.34`, 2D (`source = nil`). Check `Sound.Skip` for zero dead air at start.
- **What plays it:** `TimingRing` (or `ParapetController` / `TrialController`) on ring show / countdown beats / window-open moment.
- **Verified fallback (already in `docs/sound-ids.md`):** `9119717529` (existing `Click`) at `volume = 0.30`, `pitch = 1.25`.

### 7. `GoodPress` (good press)
- **Search words:**
  1. `UI success chime bright`
  2. `positive confirm bell short`
  3. `game pickup chime clean`
- **Wanted length:** `0.25–0.55 s`.
- **Character:** Bright, rewarding, clean positive chime (warm rising 2-note or crisp harmonic ding). Kid-friendly and unmistakable on phone speakers; softer/cleaner than steel `Parry` (`9119747138`) and shorter than `Quest` (`9116394876`) / `Bond` (`9116395085`).
- **Mix / wiring:** `group = "UI"`, `volume = 0.58`, 2D (`source = nil`), fixed `pitch = 1.0` (no random pitch smear on musical UI chimes, or narrow `0.99–1.01`).
- **What plays it:** `TimingRing:result("Good")` — fires on a successful QTE jump press (`ParapetController`) and on a well-timed Block/Dash in dragon trials (`TrialController`).

### 8. `BadPress` (bad press)
- **Search words:**
  1. `UI error dull thud`
  2. `negative buzzer soft wood`
  3. `interface deny low tone`
- **Wanted length:** `0.25–0.50 s`.
- **Character:** Low, dull, gentle "nope / mistimed" thud or descending muted double-tone. Clear contrast against `GoodPress`, **never** a loud harsh game-show buzzer (kids will hear this during practice and early misses).
- **Mix / wiring:** `group = "UI"`, `volume = 0.55`, 2D (`source = nil`), `pitch = 1.0`.
- **What plays it:** `TimingRing:result("Early" | "Late" | "Wrong")` — fires on early/missed QTE jump (`ParapetController`) or early/late/wrong defense in trials (`TrialController`).

### 9. `LeapWhoosh` (leap whoosh)
- **Search words:**
  1. `whoosh jump air deep`
  2. `swoosh cinematic slow motion`
  3. `wind rush jump heavy`
- **Wanted length:** `0.45–0.85 s`.
- **Character:** Sweeping, heroic air-displacement whoosh with warm low-mid body so it feels great during the slow-motion gap leap (longer and fuller than the snappy `Dash` cue `9120709477`).
- **Mix / wiring:** `group = "Effects"`, `volume = 0.62`, `pitch = 0.95–1.05`, 3D on character `HumanoidRootPart`.
- **What plays it:** `ParapetController` when the player lands a QTE gap jump and launches in slow motion (and optionally a slightly higher-pitched `1.1` replay on the part-4 landing second press).
- **Verified fallback (already in `docs/sound-ids.md`):** `9120709477` (existing `Dash`) pitched to `0.78` at `volume = 0.60`.

### 10. `GroundWarn` (ground warning)
- **Search words:**
  1. `low rumble swell warning`
  2. `earth rumble charge up`
  3. `fire whoosh rumble build`
- **Wanted length:** `1.2–2.0 s` (matches the `1.45–2.0 s` dragon trial windups in T-049; stops or fades immediately on impact).
- **Character:** Rising, tense low-mid rumble / energy-charge swell (`80–450 Hz` core with a subtle rising sheen so it reads on phone speakers, not just sub-bass). Clearly says "ground danger is filling up — watch the color!" without overpowering the dragon's `Roar` / `Wing` / `Breath`.
- **Mix / wiring:** `group = "Effects"`, `volume = 0.58`, `pitch = 0.95–1.05`, 3D at the danger zone center (or dragon root).
- **What plays it:** `TrialController` when a dragon attack telegraph starts filling on the ground (claw lane, orange tail arc, or fire ring).

---

## Producer Wiring Notes (`ConfigSound.luau`)

Once IDs are found and verified with `GetAudioMetadataAsync`, add these entries to `Sound.Cues` in `src/Shared/ConfigSound.luau` (and wire `RainLoop` as a looping `Ambience` player in `SoundController.luau`, crossfaded like `wind`):

```luau
-- Demo 3 (T-052): parapet balance run + readable trials
RainLoop   = {ids = {}, volume = 0.38, group = "Ambience"}, -- looped via SoundController
GustWarn   = {ids = {}, volume = 0.55},
GustStrong = {ids = {}, volume = 0.70},
FootSlip   = {ids = {}, volume = 0.52},
Wobble     = {ids = {}, volume = 0.48},
RingTick   = {ids = {}, volume = 0.34, group = "UI"},
GoodPress  = {ids = {}, volume = 0.58, group = "UI"},
BadPress   = {ids = {}, volume = 0.55, group = "UI"},
LeapWhoosh = {ids = {}, volume = 0.62},
GroundWarn = {ids = {}, volume = 0.58},
```

- **Trim leading silence (`Sound.Skip`):** Check `RingTick`, `GoodPress`, `BadPress`, `FootSlip`, and `LeapWhoosh` for dead air at the start of the Pro Sound Effects asset; add any lead-in to `Sound.Skip[id]` so timing cues land on the exact frame.
- **Volume check (`Sound.Gain`):** If any Pro Sound Effects clip is mastered noticeably quieter than the existing `ConfigSound` cues, boost via `Sound.Gain[id]` rather than pushing `volume` past `1.0`.

## What Was Not Done / Not Tested
- Did **not** search the Roblox Creator Store live or verify any new asset IDs with `GetAudioMetadataAsync` (no Creator Store search tool available in this CLI environment).
- Did **not** audition any Pro Sound Effects assets by ear or test mix levels in Studio.
- Did **not** touch `ConfigSound.luau`, `SoundController.luau`, or any `.rbxl` file (Producer wires the IDs per T-052).
