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
	-- Set assetId to the uploaded Roblox model id. Zero uses the existing
	-- DragonModels template. Keep the ring order aligned with Dragons above.
	Fields = {
		Brown = {motion = 3.69, assetId = 0, neckRatio = 5.495/7.419, back = 16, ring = 17, stand = 20, speed = 67, zoom = 75},
		Green = {ring = 20}, Navy = {ring = 23},
		Red = {motion = 6.68, assetId = 0, neckRatio = 5.95/7.581, back = 29, ring = 26, stand = 36, speed = 90, zoom = 75},
		White = {ring = 28},
		Black = {motion = 8.3, saddle = 41.7, pad = 2.4, forward = 15, assetId = 109585476685944, chestRatio = 31.51/35.93, neckRatio = 7.341/10.153, back = 36, ring = 30, stand = 40, speed = 100, zoom = 90},
	} :: {[string]: {ring: number, motion: number?, saddle: number?, pad: number?, forward: number?, assetId: number?, chestRatio: number?, neckRatio: number?, back: number?, stand: number?, speed: number?, zoom: number?}},
	FightCamera = {back = 16, tilt = 12, fov = 75},
	StandAngle = 40,
	GiantFrom = 2, -- a dragon larger than this moves as a giant: slower by the root of its size, with its own leap and landing (DragonGround, DragonRig)
	ModelScale = 0.58, -- uploaded models: the saddle lands at the rider height the flight code uses
	-- Rider's root on the uploaded models, measured from their backs: height and studs toward the head.
	SeatForward = 0.8,
	-- The seated rider's hips end 1 stud below the root: saddle top + 1.1 (tools/luau/test_dragon_motion.py measures it).
	SeatHeight = table.freeze({ Brown = 4.75, Green = 4.45, Navy = 4.8, Red = 5.6, White = 7.3, Black = 8.25 }) :: { [string]: number },
	-- The point the body turns around in the air, and the dragon's size for the landing camera.
	TurnHeight = table.freeze({ Brown = 5.5, Green = 5.15, Navy = 5.6, Red = 6.6, White = 7.8, Black = 8.8 }) :: { [string]: number },
	PoseDistance = 240,
	-- How often a dragon is posed (DragonRig.due): studs from the camera at size 1, and times a second. Nearer than Near: every frame.
	Detail = table.freeze({ Near = 150, Middle = 240, MiddleRate = 12, FarRate = 12, HiddenRate = 10 }),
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
	-- How a wild dragon's body answers to its flight (DragonRig). Angles in radians.
	Air = table.freeze({
		Beat = 4.2, HoverBeat = 2.2, -- wing beat speed, and how much faster it works while hovering or braking
		FlapTime = 3.2, GlideTime = 1.9, -- beats this long, then sails
		GlideUp = 0.14, Flap = 0.5, ClimbFlap = 0.16, BrakeFlap = 0.2,
		FoldFrom = 0.16, FoldBack = 1.15, FoldTip = 0.5, FoldDrop = 0.8, -- diving steeper than this pulls the wings in
		SpreadForward = 0.3, -- braking: the wings reach forward
		Heave = 0.55, BodyPitch = -0.16,
		NeckUp = -0.08, BrakeNeckUp = 0.45, HeadShare = 0.55, BrakeHead = -0.2, -- neck above the back; the head looks where it goes
		NeckTurn = 0.42, HeadTurn = 0.3,
		TailLag = 7, TailBend = 0.4, TailWave = 0.09, BrakeTail = -0.2, BrakeTailRoot = -0.35, -- the tail follows the way the body went
		LegBack = -1.35, ForeLegBack = -1.4, -- legs along the belly
		LegReach = 0.35, ForeLegReach = 0.35, ReachFrom = 1.2, ReachTime = 0.6, -- before the touch-down they reach for the ground
		LowFrom = 0.75, LowTime = 0.3, LowUp = 0.12, SmallSize = 0.95, FirstBeat = 0.55, FirstBeatHeld = 0.75, -- seconds before the touch-down from which the wings stay above the ground
		LeapTail = 0.15, LeapTailUp = -0.65, -- the tail while it leaps
		HeadHold = 0.16, HeadRise = 0.45, -- after the touch-down
	}),
	-- Whole-body flight of the 48-bone dragons (DragonFlight). Angles in degrees; up = above the horizon.
	Fly = table.freeze({
		Beat = 0.74, BeatBySize = 1.4, DepthBySize = 0.6, -- beats per second at size 1; big dragons beat slower and deeper
		HoverBeat = 0.4, ClimbBeat = 0.1, ClimbDepth = 0.3, DownShare = 0.57, -- share of the beat that goes down
		BeatsInRow = 4, SailTime = 2.6, GlideFrom = 0.05, -- level flight: beats, then seconds of sailing
		LiftLate = 0.6, WaveLate = 1.4, TailLate = 0.45, -- chest after the wings, hips after the chest, each tail segment after the one before (a whole beat = 6.28)
		SeatHold = 0.7, ArmTop = 28, ArmTopTurn = 22, ClimbReach = 0.6, BodyShare = 0.55, BodyHeave = 0.24, ChestHeave = 0.16, BodyBeat = 1, ChestBeat = 7, HipsBeat = 6, -- studs, degrees
		TailBeat = table.freeze({ 11, 27 }), JawBeat = 3, -- first and last tail segment
		HeadLevel = 0.85, -- share of the chest's movement that the neck takes up
		CruiseUp = 3, HoverUp = 32, BrakeUp = 40, PathShare = 0.8, -- how the trunk points
		ChestDive = -4, ChestBrake = 12, HipsCruise = 0, HipsBrake = -14,
		Bank = 42, BankGravity = 34, BodyRoll = 0.8, ChestTurn = 7, HeadTurn = 26, HeadRoll = 0.3,
		SailNeck = table.freeze({ 38, 8 }), BeatNeck = table.freeze({ 42, 10 }), DiveNeck = table.freeze({ 12, 2 }), BrakeNeck = table.freeze({ 72, 34 }), -- first and last neck segment
		NeckFollow = 0.8, GazeSide = 70, GazeUp = 35, GazeDown = 50, BrakeLook = -16,
		TailFollow = 7, TailStraight = 0.85, TailDown = 1, BrakeTail = 34, LeapTail = 30, Rudder = 16, TailTwist = 22, TailIdle = 5,
		-- up: sailing, middle of the beat, half its depth, dive, brake | forward: beat, folded, dive, brake | twist: cruise, under load, brake | up while folded | ridden dive: up, forward
		Arm = table.freeze({ 24, 16, 35, 26, 36, 9, -12, -44, 24, -8, -6, 6, 4, 16, -46 }),
		Fore = table.freeze({ 27, 24, 38, 8, 38, 8, 8, -62, 20, -16, -8, 8, 16, 8, -58 }),
		Hand = table.freeze({ -1, 0, 40, -10, 10, 6, -38, -88, 6, -34, -10, 4, -25, 0, -70 }),
		Close = 0.6, DiveClose = 0.95, InnerFold = 0.25, TurnLift = 8, LowUp = 14, LowHeight = table.freeze({ 4, 7 }), -- fingers, turns, close to the ground (ridden: all of it below the first height, none above the second, studs at size 1)
		Billow = 13, TipBend = 17,
		HindLeg = table.freeze({ -82, 42, -66, 24, 14, -20 }), ForeLeg = table.freeze({ -24, -70, -38, 30, -12, 10 }), -- thigh, shin, foot: trailing, then reaching for the ground
		CarryOver = 6, CarryFrom = 0.15, -- a landing asked for low or broken off: how fast the pose changes, seconds of jump that count
		HangShare = 0.55, LegSwing = 4, LegSide = 8, ReachFrom = 1.2, ReachTime = 0.6,
		TailGuardFrom = 2, SinkShare = 0.35, TouchSink = 5, TailRoom = table.freeze({ 2.2, 1.1 }), TailEnd = 1.2, TailCurl = 0.6, TailAhead = 0.12, TailAheadRidden = 0.2, TailSoft = 24, -- the tail stays above the ground: root and tip of it, studs
		-- the dive of a ridden dragon: from this slope on, a short lift first (seconds, degrees), then nose, trunk and neck down
		StoopFrom = 0.15, StoopOver = 0.2, LiftTime = 0.28, LiftWings = 14, LiftTrunk = 5, StoopDown = 31, StoopBody = 0.85, StoopNeck = 6,
		FlareFrom = 1.5, FlareOver = 0.35, TuckIn = 8, SnapOpen = 11, BrakeFrom = 9, BrakeOver = 22, DiveFrom = 0.22, DiveOver = 0.35, DiveSpeed = table.freeze({ 16, 30 }),
	}),
	-- Flight feel (server)
	-- A picked wild dragon takes off, circles above its clearing and lands in front of the player (LandingPath).
	Landing = table.freeze({
		Crouch = 0.8, LeapTurn = 0.95, LeapPitch = 1.7, -- take-off: it notices and gathers itself, then the hind legs throw it forward and up; seconds until it points where it flies
		LeapSpeed = 0.6, LeapJoin = 4.5, LeapMiddle = 3.2, LeapRoll = 1.2, -- it leaves the ground at this share of its flying speed and gains slowly; from LeapJoin (seconds after the take-off) on it is on the circle's own time
		CircleFrom = 0.55, CircleEase = 0.32, -- the circle's time. It fixes where a dragon is at any moment: do not change
		ClimbRadius = 23, ClimbOut = 1.35, ClimbTurn = 1.7, ClimbTurnTime = 2, -- the climbing turn inside the clearing
		Rise = 3, WidenAfter = 3.4, Widen = 5, -- climbs slower and slower, then out to the wide circle
		Radius = 34, Height = 62, Speed = 32, -- the circle: studs, studs, studs per second
		HeightWave = 11, SpeedWave = 0.3, RadiusWave = 0.09, RadiusTurn = math.rad(-90), -- sinks and speeds up, climbs and slows down
		Bank = math.rad(48), BankGravity = 30, MaxPitch = math.rad(50), PitchShare = 0.85,
		DiveFrom = 1.5, -- a dive asked for sooner after the take-off starts here, and is shorter
		Dive = 7.1, FlareTime = 1.35, -- seconds from the circle to the feet on the ground, and the last part of it
		-- on the way it passes the player and turns back above the clearing, at PassAt and TopAt
		PlayerAt = 18, -- studs from the landing place to the player
		PassOut = 11, PassHeight = 10.5, PassSpeeds = table.freeze({ 24, 31, 38, 45 }), PassSpread = math.rad(144), PassWays = 7, PassLeast = 1.6, -- beside the player, above the ground
		TopBack = 34, TopHeight = 48, TopSpeed = 12, WingLong = 13.8, WingRoom = 6, BankLook = 0.26,
		ApproachBack = 18, ApproachHeight = 19, ApproachSpeed = 23, ApproachSink = 24, -- where the flare begins
		DiveSpeed = 48, -- faster than this only if nothing else fits
		FullChecks = 10, GlancesASlice = 40, ChecksASlice = 3, PlansKept = 12, -- choosing the approach: the best few are looked at closely; work for one frame
		ClearRadius = 34, TreeEdge = 9, TreeTop = 47, -- the woods around a clearing, for choosing the approach
		Flare = math.rad(44), FlareEarly = 0.4, FlareRaise = 1.1, LevelTime = 0.5, RollIn = 0.7, RollOut = 0.9,
		TouchSpeed = 3, TouchSink = 9,
		LegsOut = 0.2, ShadowTime = 1.8,
		RoarAt = 1.9, Settle = 3.7, CardPause = 0.3, -- seconds after the landing: roar, end of the scene, then the card
		DustCount = 70, Stones = 12,
		PassAt = 4.6, TopAt = 2.9, -- seconds before the touch-down: closest to the player, and top of the climb after it
		LookAt = 0.9, -- seconds after the touch-down: it looks at the player, then roars
		-- camera of the scene (LandingShots): 1 High, 2 Land, 3 Roar. Studs, degrees and seconds; Roar and Fit grow with the dragon
		Shots = table.freeze({
			LandAt = 1.2, RoarAt = 1, -- cuts: before the touch-down, and after it
			SearchPoints = 4, SearchTurns = 3, HighOut = 30, HighUp = { 36, 44, 52, 60 }, HighStep = 0.35, HighNear = 20, HighFar = 48, HighRise = 2, HighPan = 65,
			HighFit = 11.3, HighDrop = 2.6, HighLens = { 20, 70 }, HighLag = 0.18,
			TreeTops = 29, TreesAway = 74, TreeShare = 0.7, TreeOpen = 1.3, ZoomLag = 0.35,
			LandUp = 4.5, PlayerTall = 5.5, PlayerShare = 0.25, LandFeet = 2.5, LandAim = 0.2, LandLag = 0.2, -- the player's part of the height
			LandPlaces = { { 40, 28 }, { 40, 20 }, { 40, 36 }, { 37, 28 }, { 37, 20 }, { 37, 36 }, { 40, 44 }, { 34, 32 }, { 34, 24 }, { 34, 40 }, { 31, 34 }, { 31, 26 }, { 31, 42 } }, -- studs from the landing, degrees beside the player
			LandRoom = 10, -- studs to the nearest trunk: outside its branches
			RoarFront = 11.8, RoarSide = 3, RoarUp = 0.9, RoarFov = 70, FaceFront = 2, FaceHeight = 0.85, FaceSide = 2, Push = 0.35,
		}),
		SkipAfter = 0.6, Bars = 0.1,
		PassDust = 30, PassShake = 0.05,
		TitleAt = 2.1,
		Shake = 0.16, RoarShake = 0.07, ShakeTime = 0.9,
	}),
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
	PadDrop = 1.1,
	GiantZoomMin = 30, GiantZoomMax = 150,
	RiderCloseTime = 3, RiderPullback = 1.2,
	BreathCooldown = 20,
	BreathDamage = 30,
	BreathRange = 42,
	BreathCos = 0.82,
}
