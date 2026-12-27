--!strict
return table.freeze({
	Tick = 0.08,
	KeepSwordOnDeath = true,
	YardNeedsSword = true,
	YardDefenses = 3,
	YardFreshWindow = 1.0,
	LessonPressIgnoresCooldown = true,
	YardCooldownHintSeconds = 2,
	InputGap = 0.12,
	SpawnLift = 4,
	WaveSpacing = 5, -- studs between neighboring player spawns
	FallDepth = 24, -- return a living enemy this far below its spawn
	BridgeRadius = 12,
	ChooseRadius = 18,
	TrialRadius = 19,
	Leash = 33,
	Windup = 1.25,
	DefenseCue = 0.6, -- seconds before the displayed zero
	SwipeDelay = 0.3, -- let a press at zero reach the server
	DefenseWindow = 1.0, -- accepted input starts before actual impact
	Rest = 1.5,
	Swipes = {2, 3, 4},
	BondSeconds = 2,
	LandingRadius = 25,
	FlightMinSeconds = 20,
	Waves = {{1, 3}, {2, 4}},
	Names = {"Pip", "Juniper", "Storm", "Kite", "Vale", "Echo"},
})
