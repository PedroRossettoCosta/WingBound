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
	LeashMargin = 3,
	ReturnSeconds = 4, -- lose one heart per uninterrupted interval outside
	PracticeReturnSeconds = 12, -- abandon the lesson without spending real hearts
	BoundarySegments = 40,
	FireEscape = 5, -- safe strip between the outermost flame and the edge
	Windup = 1.8,
	SwipeDelay = 0.2, -- a press at zero may take this long to reach the server
	DefenseWindow = 0.4, -- a press counts this long before the hit (each trial sets its own)
	Rest = 1.2,
	-- One trial per dragon, easiest first. level = shown in the dragon picker, chance = how likely the dragon is in the woods after each roll.
	-- Attacks: count = chains to survive. Rhythm chooses the hits and timing.
	--   window = how early a press counts, dash = share of dash-only sweeps, feint = share of fake-outs
	--   (fooled = pressing on one costs a heart), fire = chance of a fire circle under you at the same time.
	-- Sneak: sleep = seconds of green, then StirTime of yellow, grace = seconds to stop once it is red.
	-- Fire: extra = extra circles. Stones: count = length.
	Trials = table.freeze({
		Brown = {title = "Stand your ground", level = "Easy", hearts = 3, chance = 1, tasks = {
			{kind = "Attacks", count = 5, window = 0.65},
		}},
		Green = {title = "Quiet steps", level = "Easy", hearts = 3, chance = 0.9, tasks = {
			{kind = "Sneak", count = 6, sleep = {1, 2.4}, grace = 0.6},
			{kind = "Attacks", count = 3, window = 0.6},
		}},
		Navy = {title = "Claw and tail", level = "Medium", hearts = 3, chance = 0.6, tasks = {
			{kind = "Attacks", count = 6, window = 0.58, dash = 0.45, feint = 0.12},
		}},
		Red = {title = "Dance with fire", level = "Medium", hearts = 3, chance = 0.45, tasks = {
			{kind = "Fire", count = 8, windup = 1.6, extra = 2},
			{kind = "Attacks", count = 4, window = 0.55, dash = 0.3, fire = 0.4},
		}},
		White = {title = "The singing stones", level = "Hard", hearts = 3, chance = 0.2, tasks = {
			{kind = "Stones", count = 5}, {kind = "Stones", count = 5, fire = 1},
			{kind = "Attacks", count = 5, window = 0.5, dash = 0.4, feint = 0.25, fooled = true},
		}},
		Black = {title = "The long night", level = "Very hard", hearts = 3, chance = 0.05, tasks = {
			{kind = "Sneak", count = 7, sleep = {0.8, 2}, grace = 0.5},
			{kind = "Fire", count = 10, windup = 1.4, extra = 2},
			{kind = "Stones", count = 6, fire = 1},
			{kind = "Attacks", count = 7, window = 0.50, dash = 0.45, feint = 0.3, fooled = true, fire = 0.35},
		}},
	}),
	-- H heavy, N normal, Q quick, W held (motion, pause), D double (first, second).
	Rhythm = table.freeze({
		HoldAt = 0.35,      -- a held ring stops this long before it turns green
		DoubleExtra = 0.05, -- added to the window of a double's second hit
		MinSweep = 1.2,
		Brown = {beats = {H = 2.4, N = 1.8, Q = 1.35, W = {1.5, 0.4}},
			patterns = {"H", "NN", "HQ", "NW", "HHN"}},
		Green = {beats = {H = 2.3, N = 1.7, Q = 1.25, W = {1.4, 0.5}, D = {1.5, 1.05}},
			patterns = {"NQ", "WN", "HD", "HN", "QNQ"}},
		Navy = {beats = {H = 2.2, N = 1.6, Q = 1.2, W = {1.35, 0.55}, D = {1.4, 1.0}},
			patterns = {"HNN", "WQ", "NQD", "HWN", "DN"}, dash = 0.6},
		Red = {beats = {H = 2.1, N = 1.55, Q = 1.15, W = {1.3, 0.6}, D = {1.35, 1.0}},
			patterns = {"QN", "HD", "WQ", "DW", "NQH"}, dash = 0.65},
		White = {beats = {H = 2.1, N = 1.5, Q = 1.1, W = {1.25, 0.7}, D = {1.3, 0.95}},
			patterns = {"WW", "DNQ", "HQQ", "NWD", "HW"}, dash = 0.75},
		Black = {beats = {H = 2.0, N = 1.4, Q = 1.0, W = {1.2, 0.8}, D = {1.2, 0.95}},
			patterns = {"HDQ", "WWQ", "DDN", "HQWD", "NWH", "QQD"}, dash = 0.8},
	}),
	-- Before a new kind of task: a card (icon from ConfigUI.Images or a short symbol, at most 6 words), then slow practice without hearts.
	-- Practice entries are tasks like the ones above; every entry repeats until it went right once. No entry = card only.
	PracticeTries = 3, -- then it goes on anyway
	PracticeReason = 1.5, -- seconds to read what went wrong...
	PracticeAgain = 1, -- ...and to read "Try again!"
	CardTime = 2.6,
	Cards = table.freeze({
		Attacks = {icon = "Block", text = "Ring closes? Press Block!"},
		AttacksDash = {icon = "Dash", text = "Blue: Block. Red: Dash."},
		Feint = {icon = "?", text = "Some are fakes. Wait!"},
		Sneak = {icon = "Zz", text = "Green: grab. Red: freeze!"},
		Fire = {icon = "Fire", text = "Leave before the circle fills!"},
		Stones = {icon = "123", text = "Remember, then walk the order."},
		StonesFire = {icon = "Fire", text = "Same again, but with fire!"},
	}) :: {[string]: {icon: string, text: string}},
	Practice = table.freeze({
		Attacks = {{kind = "Attacks", count = 1, chain = {1, 1}, windup = 3, window = 0.8}},
		AttacksDash = {
			{kind = "Attacks", count = 1, chain = {1, 1}, windup = 3, window = 0.8},
			{kind = "Attacks", count = 1, chain = {1, 1}, windup = 3, window = 0.8, dash = 1},
		},
		Sneak = {{kind = "Sneak", count = 1, sleep = {2.4, 2.4}, grace = 1}},
		Fire = {{kind = "Fire", count = 1, windup = 2.8, extra = 0}},
		Stones = {{kind = "Stones", count = 2}},
	}) :: {[string]: {any}},
	StirTime = 0.6, -- yellow "it stirs" before the dragon wakes
	StoneShow = 0.75, -- each stone of the order shines this long...
	StoneGap = 0.3, -- ...with this pause between them
	StoneDim = Color3.fromRGB(70, 90, 120),
	StoneBright = Color3.fromRGB(150, 230, 255),
	StoneFire = 1.8, -- warning before fire while walking the stones
	WrongPressShown = 0.9, -- only a wrong button this close to the hit is called wrong
	-- How the danger is drawn on the ground (TrialController)
	Marks = table.freeze({
		LaneWidth = 7, LanePast = 3, -- claw: a lane that ends this many studs behind the player
		LaneFollow = 0.25, -- it follows the player until this long before the hit
		ArcAngle = 160, ArcPieces = 8, ArcPast = 4, -- tail: degrees, and studs beyond TrialRadius
		Lift = 0.3, FlashTime = 0.35,
		FlameHeight = 26, FlameTime = 0.7,
	}),
	DragonRoll = 300, -- seconds between rolls for which dragons are in the woods
	ShowAllInStudio = true, -- testing: every dragon is there
	ApproachTimeout = 120, -- a picked dragon is free again after this long
	FreezeGrace = 0.7, -- seconds to stop moving once the dragon wakes
	FreezeSlack = 1.5, -- studs you may still slide
	FireRadius = 6.5,
	LungeGap = 5, -- a striking dragon stops this many studs before the player
	LungeMax = 14,
	FireDelay = 0.24, -- accept an escape seen from fill through this replication allowance
	StoneHold = 0.45, -- a stone counts after standing on it this long
	DashAgain = 1.1, -- shortest time between two sweeps (the dash cooldown is 0.9)
	EarlyPressPenalty = 0.45, -- pressing too early delays the accepted window, so mashing never works
	BondSeconds = 2,
	WildReturn = 30, -- leave room for a newly bonded rider
	LandingRadius = 25,
	FlightMinSeconds = 15,
	Waves = {{1, 3}, {2, 4}},
	Names = {"Pip", "Juniper", "Storm", "Kite", "Vale", "Echo"},
})
