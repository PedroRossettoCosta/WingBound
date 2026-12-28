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
	SwipeDelay = 0.12, -- let a press at zero reach the server
	DefenseWindow = 0.4, -- a press counts this long before the hit (each trial sets its own)
	Rest = 1.2,
	-- One trial per dragon, easiest first. chance = how likely the dragon is in the woods after each roll.
	-- Attacks: count = chains to survive, chain = hits per chain, windup = first hit, quick = the hits after it,
	--   window = how early a press counts, dash = share of dash-only sweeps, feint = share of fake-outs
	--   (fooled = pressing on one costs a heart), fire = chance of a fire circle under you at the same time.
	-- Sneak: sleep = seconds asleep, grace = seconds to stop. Fire: extra = extra circles. Stones: count = length.
	Trials = table.freeze({
		Brown = {title = "Stand your ground", hearts = 3, chance = 1, tasks = {
			{kind = "Attacks", count = 5, chain = {1, 3}, windup = 1.15, quick = {0.7, 1}, window = 0.42},
		}},
		Green = {title = "Quiet steps", hearts = 3, chance = 0.9, tasks = {
			{kind = "Sneak", count = 6, sleep = {1, 2.4}, grace = 0.5},
			{kind = "Attacks", count = 3, chain = {2, 3}, windup = 1.05, quick = {0.7, 1}, window = 0.4},
		}},
		Navy = {title = "Claw and tail", hearts = 3, chance = 0.6, tasks = {
			{kind = "Attacks", count = 6, chain = {2, 4}, windup = 1, quick = {0.65, 0.95}, window = 0.36, dash = 0.45, feint = 0.12},
		}},
		Red = {title = "Dance with fire", hearts = 3, chance = 0.45, tasks = {
			{kind = "Fire", count = 10, windup = 0.95, extra = 2},
			{kind = "Attacks", count = 4, chain = {2, 3}, windup = 1, quick = {0.75, 1}, window = 0.36, dash = 0.3, fire = 0.4},
		}},
		White = {title = "The singing stones", hearts = 3, chance = 0.2, tasks = {
			{kind = "Stones", count = 5}, {kind = "Stones", count = 6, fire = 1},
			{kind = "Attacks", count = 5, chain = {2, 4}, windup = 0.95, quick = {0.6, 0.95}, window = 0.33, dash = 0.4, feint = 0.25, fooled = true},
		}},
		Black = {title = "The long night", hearts = 3, chance = 0.05, tasks = {
			{kind = "Sneak", count = 7, sleep = {0.8, 2}, grace = 0.42},
			{kind = "Fire", count = 12, windup = 0.85, extra = 3},
			{kind = "Stones", count = 7, fire = 1},
			{kind = "Attacks", count = 7, chain = {3, 5}, windup = 0.9, quick = {0.55, 0.95}, window = 0.3, dash = 0.45, feint = 0.3, fooled = true, fire = 0.35},
		}},
	}),
	DragonRoll = 300, -- seconds between rolls for which dragons are in the woods
	ShowAllInStudio = true, -- testing: every dragon is there
	ApproachTimeout = 120, -- a picked dragon is free again after this long
	FreezeGrace = 0.7, -- seconds to stop moving once the dragon wakes
	FreezeSlack = 1.5, -- studs you may still slide
	FireRadius = 6.5,
	LungeGap = 5, -- a striking dragon stops this many studs before the player
	LungeMax = 14,
	FireDelay = 0.15, -- lets the last step reach the server
	StoneHold = 0.45, -- a stone counts after standing on it this long
	DashAgain = 1.1, -- shortest time between two sweeps (the dash cooldown is 0.9)
	EarlyPressPenalty = 0.45, -- pressing too early delays the accepted window, so mashing never works
	BondSeconds = 2,
	LandingRadius = 25,
	FlightMinSeconds = 20,
	Waves = {{1, 3}, {2, 4}},
	Names = {"Pip", "Juniper", "Storm", "Kite", "Vale", "Echo"},
})
