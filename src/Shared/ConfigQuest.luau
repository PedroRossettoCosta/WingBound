--!strict
return table.freeze({
	Tick = 0.08,
	InputGap = 0.12,
	SpawnLift = 4,
	WaveSpacing = 5, -- studs between neighboring player spawns
	FallDepth = 24, -- return a living enemy this far below its spawn
	BridgeRadius = 12,
	ChooseRadius = 18,
	TrialRadius = 19,
	Leash = 33,
	Windup = 1.25,
	DefenseCue = 0.25, -- inside both windows, with time for the input to arrive
	Rest = 1.5,
	Swipes = {2, 3, 4},
	BondSeconds = 2,
	LandingRadius = 25,
	Waves = {{1, 3}, {2, 4}},
	Names = {"Pip", "Juniper", "Storm", "Kite", "Vale", "Echo"},
})
