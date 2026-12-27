--!strict
-- Official Pro Sound Effects only (docs/sound-ids.md). Empty slots stay silent.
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
	["9116197520"] = 0.015, ["9116197517"] = 0.015, ["9116197790"] = 0.028, ["9113836102"] = 0.08} :: {[string]: number}
Sound.Wind = {Bridge = "9113286969", Woods = "", Outpost = "9113286969"}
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
export type Cue = {ids: {string}, volume: number, pitch: number?, group: string?}
Sound.Cues = {
	Swing = {ids = {"9126013382", "9126013644", "9126013302"}, volume = 0.38},
	HeavySwing = {ids = {"9119749145", "9119749263"}, volume = 0.47},
	LightHit = {ids = {"9117969717", "9117969687"}, volume = 0.63},
	HeavyHit = {ids = {"9117969717"}, volume = 0.8, pitch = 0.8},
	-- Sword on a body: the stab, a wet slap and a short tear. Fists keep LightHit and HeavyHit.
	BladeHit = {ids = {"9116197520", "9116197517", "9116197790"}, volume = 1},
	BladeWet = {ids = {"9120640372", "9120644322", "9120643834"}, volume = 0.5, pitch = 0.85},
	BladeRip = {ids = {"9113836102", "9113836527"}, volume = 0.4, pitch = 1.25},
	BladeRipHeavy = {ids = {"9113836102", "9113836182"}, volume = 0.65, pitch = 0.9},
	HeavyLayer = {ids = {"9113552058"}, volume = 0.19},
	-- Pedro wants the parry sharp: raised pitch, a hard blade click on top, a bright ring under it.
	Parry = {ids = {"9119747138", "9119747163", "9119747120"}, volume = 1, pitch = 1.15},
	ParryClick = {ids = {"9113449585"}, volume = 0.8, pitch = 1.1},
	Ring = {ids = {"9113134222", "9116197252"}, volume = 0.45, pitch = 1.1},
	Block = {ids = {"9119072660"}, volume = 0.54},
	PostureBreak = {ids = {"9113224751"}, volume = 0.72},
	Hurt = {ids = {""}, volume = 0.36},
	Fall = {ids = {"9113480915", "9113470178", "9113469292"}, volume = 0.5},
	Dash = {ids = {"9120709477"}, volume = 0.42},
	Walk = {ids = {"", ""}, volume = 0.21},
	Run = {ids = {"", ""}, volume = 0.3},
	Land = {ids = {""}, volume = 0.4},
	Click = {ids = {"9119717529"}, volume = 0.32, group = "UI"},
	Quest = {ids = {"9116394876"}, volume = 0.5, group = "UI"},
	Bond = {ids = {"9116395085"}, volume = 0.78, group = "UI"},
	Wing = {ids = {"9120778367", "9113981169", "9125472051"}, volume = 0.42},
	Breath = {ids = {"9114446277", "9114446852"}, volume = 0.7},
	-- Reserved for dragon locomotion and roar cues.
	DragonStep = {ids = {"9114166137", "9114166629", "9114165461"}, volume = 0.43},
	Roar = {ids = {"9113985604"}, volume = 0.72},
}
return Sound
