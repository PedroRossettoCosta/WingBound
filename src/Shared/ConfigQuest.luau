--!strict
return table.freeze({
	Tick = 0.08,
	InputGap = 0.12,
	SpawnLift = 4,
	BridgeRadius = 12,
	ChooseRadius = 18,
	TrialRadius = 19,
	Leash = 33,
	Windup = 1.25,
	DefenseCue = 0.32, -- cue slightly ahead of the defense window for reaction time
	Rest = 1.5,
	Swipes = {2, 3, 4},
	BondSeconds = 2,
	LandingRadius = 25,
	Waves = {{1, 3}, {2, 4}},
	Names = {"Ember", "Briar", "Storm", "Kite", "Vale", "Echo"},
})
