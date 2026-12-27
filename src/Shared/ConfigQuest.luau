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
	-- One trial per dragon, easiest first. chance = how likely the dragon is in the woods after each roll.
	-- Kinds: Attacks (count, windup, dash = share of dash-only sweeps), Sneak, Fire (extra = extra circles), Stones.
	Trials = table.freeze({
		Brown = {title = "Stand your ground", hearts = 3, chance = 1, tasks = {{kind = "Attacks", count = 3, windup = 1.6}}},
		Green = {title = "Quiet steps", hearts = 3, chance = 0.9, tasks = {{kind = "Sneak", count = 3}}},
		Navy = {title = "Claw and tail", hearts = 3, chance = 0.6, tasks = {{kind = "Attacks", count = 5, windup = 1.4, dash = 0.4}}},
		Red = {title = "Dance with fire", hearts = 3, chance = 0.45, tasks = {
			{kind = "Fire", count = 5, windup = 1.4}, {kind = "Attacks", count = 2, windup = 1.3},
		}},
		White = {title = "The singing stones", hearts = 2, chance = 0.2, tasks = {
			{kind = "Stones", count = 4}, {kind = "Attacks", count = 3, windup = 1.2, dash = 0.34},
		}},
		Black = {title = "The long night", hearts = 2, chance = 0.05, tasks = {
			{kind = "Sneak", count = 4}, {kind = "Fire", count = 6, windup = 1.2, extra = 1},
			{kind = "Attacks", count = 7, windup = 1.05, dash = 0.45},
		}},
	}),
	DragonRoll = 300, -- seconds between rolls for which dragons are in the woods
	ShowAllInStudio = true, -- testing: every dragon is there
	ApproachTimeout = 120, -- a picked dragon is free again after this long
	FreezeGrace = 0.7, -- seconds to stop moving once the dragon wakes
	FreezeSlack = 1.5, -- studs you may still slide
	FireRadius = 7,
	FireDelay = 0.15, -- lets the last step reach the server
	EarlyPressPenalty = 0.45, -- pressing too early delays the accepted window, so mashing never works
	BondSeconds = 2,
	LandingRadius = 25,
	FlightMinSeconds = 20,
	Waves = {{1, 3}, {2, 4}},
	Names = {"Pip", "Juniper", "Storm", "Kite", "Vale", "Echo"},
})
