--!strict
-- Array order also selects the six DragonSpot markers. Powers live in DragonService.
return {
	Dragons = {
		{ id = "Brown", size = 0.85, color = Color3.fromRGB(128, 70, 38), difficulty = 1 },
		{ id = "Green", size = 0.95, color = Color3.fromRGB(44, 137, 83), difficulty = 1 },
		{ id = "Navy", size = 1, color = Color3.fromRGB(21, 40, 91), difficulty = 2 },
		{ id = "Red", size = 1.08, color = Color3.fromRGB(184, 46, 37), difficulty = 2 },
		{ id = "White", size = 1.16, color = Color3.fromRGB(238, 247, 255), difficulty = 3 },
		{ id = "Black", size = 1.24, color = Color3.fromRGB(28, 20, 39), difficulty = 3 },
	},
	ModelScale = 0.58, -- uploaded models: the saddle lands at the rider height the flight code uses
	-- Rider's root on the uploaded models, measured from their backs: height and studs toward the head.
	SeatForward = 0.8,
	SeatHeight = table.freeze({ Brown = 5.5, Green = 5.15, Navy = 5.6, Red = 6.6, White = 7.8, Black = 8.8 }) :: { [string]: number },
	PoseDistance = 240,
	Speed = 36,
	Climb = 18,
	Clearance = 20,
	MinClearance = 8,
	ApproachDistance = 530,
	LookAhead = 50,
	ZoneMargin = 160,
	Ceiling = 65,
	ZoneDepth = 40,
	FallbackRadius = 1500,
	ProbeDepth = 220,
	MaxStep = 0.1,
	SteerInterval = 0.08,
	InputTimeout = 0.45,
	-- Flight feel (server)
	Accel = 4, -- how quickly the speed follows the stick (per second)
	TurnRate = 5, -- fastest turn, radians per second
	TurnEase = 8, -- turning slows down near the wanted direction
	ClimbAccel = 8, -- how quickly climbing and sinking start and stop (per second)
	ClimbEase = 2.5, -- climbing slows down near the wanted height (studs per second, per stud left)
	WallGap = 2, -- studs kept from walls and trees; the dragon slides along them
	FloorAhead = 0.5, -- seconds of flight: the ground is also checked this far ahead
	FloorFall = 6, -- studs per second the wanted height sinks after a bump, so low flight does not bob
	SendInterval = 1 / 30, -- seconds between the positions sent to the clients
	-- Smooth playback of those positions (client, RideTrack)
	Playback = table.freeze({
		Delay = 0.1, -- seconds shown behind the newest position
		Guess = 0.1, -- keep flying straight this long when messages are missing
		Snap = 0.5, -- further off than this: jump to the right moment
		Catch = 2, -- playback speed change per second of error
		MaxCatch = 0.15, -- at most this much faster or slower
		Samples = 12,
	}),
	ActionInterval = 0.25,
	RemountDelay = 1,
	Saddle = 5,
	Zoom = 20,
	BreathCooldown = 20,
	BreathDamage = 30,
	BreathRange = 42,
	BreathCos = 0.82,
}
