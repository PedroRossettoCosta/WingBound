--!strict
-- Pro Sound Effects and our own ForgeGUI recordings (docs/sound-ids.md). Empty slots stay silent.
local Sound = {}
Sound.Groups = {Effects = 1, Ambience = 1, UI = 1}
Sound.MaxShots = 12
Sound.Near = 10
Sound.Far = 90
Sound.Pitch = {Min = 0.95, Max = 1.05}
-- Two alternating pitch bands for the single approved heavy impact recording.
Sound.HeavyPitchBands = {{Min = 0.95, Max = 0.99}, {Min = 1.01, Max = 1.05}}
-- Seconds of near silence before the strike in the recording. Skipped so the sound starts on the hit.
Sound.Skip = {["9119747138"] = 0.065, ["9119747163"] = 0.035, ["9116197252"] = 0.05,
	["9116197520"] = 0.015, ["9116197517"] = 0.015, ["9116197790"] = 0.028, ["9113836102"] = 0.08,
	["101860890601469"] = 0.12, ["97591976356023"] = 0.04, ["85894185685663"] = 0.1} :: {[string]: number}
-- Extra level for recordings that came out quiet (measured), times the cue volume.
Sound.Gain = {["131980461524698"] = 10, ["92262018198573"] = 10, ["113480057445006"] = 8, ["72568053702060"] = 7, ["95230592984943"] = 8,
	["85894185685663"] = 1.3, ["99030853823649"] = 8} :: {[string]: number}
Sound.Wind = {Bridge = "9113286969", Woods = "99030853823649", Outpost = "9113286969", Yard = "99030853823649"}
Sound.WindDb = -6
Sound.Crossfade = 1.25
Sound.OutpostRadius = 200
Sound.DuckDb = -4
Sound.DuckSeconds = 0.3
Sound.FootLift = 0.14
Sound.FootDown = 0.06
Sound.MinStepSpeed = 1.5
Sound.MinAirTime = 0.18
-- Match the airborne sine phases in DragonRig.pose.
Sound.BoneBeat = 4.2
Sound.MotorBeat = 8
-- Sounds of a trial dragon's strikes, started this long before the hit.
Sound.ActLead = 0.05
Sound.Acts = {Roar = {"Roar"}, Breath = {"Breath"}, Swipe = {"Wing"}, Sweep = {"Wing"}} :: {[string]: {string}}
export type Cue = {ids: {string}, volume: number, pitch: number?, group: string?}
Sound.Cues = {
	Swing = {ids = {"9126013382", "9126013644", "9126013302"}, volume = 0.38},
	HeavySwing = {ids = {"9119749145", "9119749263"}, volume = 0.47},
	LightHit = {ids = {"9117969717", "9117969687"}, volume = 0.63},
	HeavyHit = {ids = {"9117969717"}, volume = 0.8, pitch = 0.8},
	-- Sword on a body: the stab, a wet slap and a short tear. Fists keep LightHit and HeavyHit.
	BladeHit = {ids = {"9116197520", "9116197517", "9116197790"}, volume = 1},
	BladeWet = {ids = {"9120640372", "9120644322", "9120643834"}, volume = 0.5, pitch = 0.85},
	BladeRip = {ids = {"106854731610924", "96204240829977", "90203480988565", "100812786202766"}, volume = 0.7, pitch = 1.1},
	BladeRipHeavy = {ids = {"106854731610924", "96204240829977", "90203480988565", "100812786202766"}, volume = 1, pitch = 0.86},
	HeavyLayer = {ids = {"9113552058"}, volume = 0.19},
	-- Pedro wants the parry sharp: raised pitch, a hard blade click on top, a bright ring under it.
	Parry = {ids = {"9119747138", "9119747163", "9119747120"}, volume = 1, pitch = 1.15},
	ParryClick = {ids = {"9113449585"}, volume = 0.8, pitch = 1.1},
	Ring = {ids = {"9113134222", "9116197252"}, volume = 0.45, pitch = 1.1},
	Block = {ids = {"9119072660"}, volume = 0.54},
	PostureBreak = {ids = {"9113224751"}, volume = 0.72},
	Hurt = {ids = {"83025132776738", "85894185685663"}, volume = 0.36},
	Fall = {ids = {"9113480915", "9113470178", "9113469292"}, volume = 0.5},
	Dash = {ids = {"9120709477"}, volume = 0.42},
	Walk = {ids = {"113480057445006", "72568053702060", "71999398027552", "95230592984943"}, volume = 0.21},
	Run = {ids = {"113480057445006", "72568053702060", "71999398027552", "95230592984943"}, volume = 0.3},
	-- On grass, earth and snow.
	WalkSoft = {ids = {"131980461524698", "92262018198573"}, volume = 0.21},
	RunSoft = {ids = {"131980461524698", "92262018198573"}, volume = 0.3},
	Land = {ids = {"97591976356023"}, volume = 0.4},
	Click = {ids = {"9119717529"}, volume = 0.32, group = "UI"},
	Quest = {ids = {"9116394876"}, volume = 0.5, group = "UI"},
	Bond = {ids = {"9116395085"}, volume = 0.78, group = "UI"},
	Wing = {ids = {"96603440962942", "101860890601469", "114448427202681"}, volume = 0.3},
	Breath = {ids = {"107167382535854", "96938718382231"}, volume = 0.5},
	-- A dragon's landing: a deep thud with a low heavy step under it.
	Slam = {ids = {"9113552058"}, volume = 1, pitch = 0.6},
	SlamStep = {ids = {"9114166137", "9114166629", "9114165461"}, volume = 0.9, pitch = 0.7},
	Roar = {ids = {"111775924820305", "9113985604"}, volume = 0.8},
	-- Parapet and trials (docs/sound-demo3.md).
	RainLoop = {ids = {"9112793875"}, volume = 0.38, group = "Ambience"},
	GustWarn = {ids = {"9120735973"}, volume = 0.55, pitch = 1.3},
	GustStrong = {ids = {"9113079906"}, volume = 0.75},
	FootSlip = {ids = {"9113312788"}, volume = 0.5, pitch = 1.3},
	Wobble = {ids = {"9125442143"}, volume = 0.45, pitch = 1.5},
	-- A lower metallic warning, distinct from the bright parry and ring ticks.
	Danger = {ids = {"9116197252"}, volume = 0.9, pitch = 0.65, group = "UI"},
	RingTick = {ids = {"9119717529"}, volume = 0.3, pitch = 1.25, group = "UI"},
	GoodPress = {ids = {"9116394876"}, volume = 0.5, pitch = 1.35, group = "UI"},
	BadPress = {ids = {"9119072660"}, volume = 0.5, pitch = 0.6, group = "UI"},
	LeapWhoosh = {ids = {"9125442175"}, volume = 0.65},
	GroundWarn = {ids = {"9114344093"}, volume = 0.6, pitch = 1.4},
}
return Sound
