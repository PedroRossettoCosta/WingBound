--!strict
-- Official Pro Sound Effects only (docs/sound-ids.md). Empty slots stay silent.
local Sound = {}
Sound.Groups = {Effects = 1, Ambience = 1, UI = 1}
Sound.MaxShots = 12
Sound.Near = 10
Sound.Far = 90
Sound.Pitch = {Min = 0.95, Max = 1.05}
export type Cue = {ids: {string}, volume: number, pitch: number?, group: string?}
Sound.Cues = {
	Swing = {ids = {"9126013382", "9126013644", "9126013302"}, volume = 0.38},
	HeavySwing = {ids = {"9119749145", "9119749263"}, volume = 0.47},
	LightHit = {ids = {"9117969717", "9117969687"}, volume = 0.63},
	HeavyHit = {ids = {"9117969717"}, volume = 0.8, pitch = 0.8},
	HeavyLayer = {ids = {"9113552058"}, volume = 0.19},
	Parry = {ids = {"9119747138", "9119747163", "9119747120"}, volume = 1},
	Ring = {ids = {"9119072674"}, volume = 0.28},
	Block = {ids = {"9119072660"}, volume = 0.54},
}
return Sound
