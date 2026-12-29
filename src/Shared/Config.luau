--!strict
-- All tunable game numbers live here. Change values here, never hard-code them in systems.
-- Source: GDD v0.2 MVP scope ("Combat MVP") + movement decisions of 2026-11-28.

local Config = {}

-- Which fist animations to use (no sword in hand). Switch back and forth by changing this one word:
--   "Template" = Unreal template mocap: jab, cross, high kick (3 hits) + charged punch
--   "Motifect" = Motifect pack: cross, cross, hook, roundhouse kick (4 hits) + spinning kick
local FIST_SET = "Template"
local FIST_CHAINS = { Template = 3, Motifect = 4 }

Config.Impact = table.freeze({
	ReducedMotion = false,
	TrailLifetime = 0.08,
	TrailWidth = 0.10,
	TrailOpacity = 0.60,
	HeavyTrailLifetime = 0.11,
	HeavyTrailWidth = 0.18,
	HeavyTrailOpacity = 0.75,
	TrailMid = 0.45,
	TrailEmission = 0.6,
	TrailColor = ColorSequence.new(Color3.new(1, 1, 1), Color3.fromRGB(190, 215, 255)),
	HeavyTrailColor = ColorSequence.new(Color3.fromRGB(255, 240, 200), Color3.fromRGB(255, 170, 60)),
	WindupColor = Color3.new(1, 1, 1),
	WindupFill = 0.65,
	UnparryableColor = Color3.fromRGB(235, 25, 65),
	UnparryableFill = 0.75,
	HitColor = Color3.fromRGB(230, 25, 40),
	FlashFill = 0.25,
	HeavyFlashFill = 0.10,
	HeavyFlash = 0.12,
	LightStop = 0.05,
	HeavyStop = 0.09,
	LightVictimExtra = 0.02,
	HeavyVictimExtra = 0.03,
	BlockStop = 0.022,
	BlockSparks = 6,
	BlockBrightness = 1.5,
	BlockSpeed = NumberRange.new(3, 5),
	BlockColor = Color3.fromRGB(120, 170, 255),
	ParryGold = Color3.fromRGB(255, 225, 70),
	ParryDefenderStop = 0.13,
	ParryAttackerStop = 0.16,
	ParrySnap = 0.065,
	ParryFade = 0.18,
	ParryHold = 0.10,
	ParryShoulder = Vector3.new(24, -14, 103),
	ParryElbow = Vector3.new(14, 0, 0),
	ParryFlash = 0.08,
	ParryBurstColor = Color3.fromRGB(255, 200, 40),
	ParryBrightness = 0.45,
	ParryBurstScale = 0.48,
	ParryEmission = 0.3,
	GlintPeak = 1.1,
	ParryFill = 0.52,
	ParryReducedFill = 0.85,
	ParryFov = 3,
	ParryFovTime = 0.25,
	RingCount = 14,
	RingRadius = 0.42,
	RingHeight = 0.75,
	RingSpeed = 12,
	RingLifetime = 0.16,
	RingSize = 0.32,
	PhoneParticlesPerSecond = 100,
	GlintCount = 2,
	BreathCount = 60,
	Flash = 0.10,
	FlashPool = 10,
	BurstPool = 5,
	SpeedLines = 3,
	LineSpeed = 24,
	LineThickness = 0.05,
	LineLengths = {2.4, 1.6, 1.0},
	MinCutSpeed = 8,
	LineTime = 0.10,
	LightRange = 7,
	LightTime = 0.08,
	Brightness = 2,
	HeavyBrightness = 3.5,
	HeavyLightRange = 10,
	HeavySparkSpeed = NumberRange.new(16, 28),
	SparkSpeed = NumberRange.new(10, 18),
	Sparks = 8,
	SparkSize = 0.35,
	HeavySparkSize = 0.55,
	SparkSpread = 22,
	SparkLife = NumberRange.new(0.08, 0.20),
	HeavySparks = 18,
	DustCount = 10,
	DustSize = NumberSequence.new(0.6, 2.2),
	DustLife = NumberRange.new(0.30, 0.50),
	KickTime = 0.14,
	LightKick = 0.15,
	HeavyKick = 0.40,
	BodyTime = 0.24,
	StaggerTime = 0.46,
	FallTime = 0.36,
	FloorBlend = 0.12,
	RiseTime = 0.66,
	KnockdownImmunity = 1.5, -- after standing up
	BlendIn = 0.055,
	BlendOut = 0.12,
	FlinchRoll = 16,
	-- Light-hit waist pitch, twist and roll in degrees. Twist and roll follow the cut.
	LightFlinches = {
		Vector3.new(-5, 6, 13),
		Vector3.new(3, 12, 9),
		Vector3.new(-8, 3, 16),
	},
	PushDistance = 3.6,
	PushTime = 0.20,
	PathStep = 0.6,
	PathBox = Vector3.new(2.6, 4, 2.6),
	EdgeMargin = 1.6,
	GroundSlack = 0.65,
	MinFloorNormal = 0.8,
})

Config.Combat = table.freeze({
	MIN_HORIZONTAL_LOOK = 0.01,
	MELEE_UPPER_RAY = 2,
	HITBOX_HEIGHT = 6,
	-- One button: press opens the parry window, holding past it = block.
	GUARD_REQUEST_MAX = 2147483647, -- positive press IDs, sign reserved for replies
	WINDUP_CONFIRM_TIMEOUT = 0.15, -- plus ping, until Windup confirms the attack
	GUARD_CONFIRM_TIMEOUT = 0.4, -- plus ping, visual prediction only
	PARRY_WINDOW = 0.30, -- seconds, vs NPCs. Was 0.38; user asked for 20% harder (2026-11-28)
	PARRY_COOLDOWN = 0.7, -- from a missed press
	PARRY_SUCCESS_COOLDOWN = 0.25, -- from contact
	PARRY_MISS_HISTORY = 1.5,
	PARRY_RESET = 1.0,
	PARRY_REDUCED_WINDOW = 0.15,
	PING_ALLOWANCE_MAX = 0.1, -- extra seconds of forgiveness for high ping

	BLOCK_DAMAGE_MULTIPLIER = 0.3, -- block takes 30% of the hit
	-- Blocking (holding without parrying) costs a lot of posture: attack's posture damage x this.
	-- NpcLight 7 -> 21, NpcHeavy 14 -> 42. One heavy and two lights cost 84 posture.
	BLOCK_POSTURE_MULTIPLIER = 3,

	MAX_POSTURE = 100,
	CAPTAIN_POSTURE = 200,
	PARRY_POSTURE_DAMAGE = 25, -- dealt to the attacker
	PARRY_STUN = 0.6, -- seconds the parried attacker can't attack (can still parry/block): the parrier's window to strike
	POSTURE_BREAK_WINDOW = 1.5, -- seconds of critical window (stunned, takes extra damage)
	POSTURE_BREAK_DAMAGE_MULTIPLIER = 2,
	POSTURE_REGEN = 12, -- per second
	POSTURE_REGEN_DELAY = 1.5, -- seconds after last posture damage

	HIT_STUN = 0.25, -- minimum time a hit (or blocked hit) stops you attacking; parry/block/dash still work
	-- Hits and blocks earn recovery plus grace. Only nearby parryable swings
	-- bridge to the next contact. A miss leaves just the previously earned time.
	PRESSURE_RESOLVE_PAD = 0.1, -- cover scheduler delay until hit resolution
	PRESSURE_GRACE = 0.2,
	-- If the presser starts their next attack within this long after the lock ran out (and you haven't started an
	-- attack or a block in that gap), the lock picks up again: a combo with small pauses (NPCs) still counts as one
	-- combo, so dashing out of it is an escape (on cooldown), not a free normal dash.
	PRESSURE_CHAIN = 0.6,
	PRESSURE_MARGIN = 2, -- root distance allowance in studs
	-- Hit while winding up an attack = counter hit: the attack is cancelled and you're staggered (full stun:
	-- no parry, block or dash) for this long. Applies to NPCs too (they no longer have windup armor).
	WINDUP_STAGGER = 0.5,
	COMBO_RESET = 1.0, -- seconds without attacking before the light combo restarts
	LIGHT_ATTACK_CHAIN = 5, -- 5-hit light combo; the 5th hit is the finisher
	FIST_SET = FIST_SET,
	FIST_ATTACK_CHAIN = FIST_CHAINS[FIST_SET], -- fist light combo length; the last hit is the finisher
	ATTACK_READY_TOLERANCE = 0.02,
	ATTACK_INPUT_BUFFER = 0.4, -- an attack pressed this long before you're free still goes off (no dropped clicks)
	COMBO_CANCEL = 0.5, -- a buffered light attack may cut in after this fraction of the previous one's recovery
	FINISHER_POSTURE_MULTIPLIER = 1.5, -- last hit of the light combo

})

-- windup = time from start to the hit landing; recovery = lock after the hit.
-- range/width = hitbox in front of the attacker (studs).
export type AttackDef = {
	windup: number,
	recovery: number,
	damage: number,
	posture: number,
	range: number,
	width: number,
	stamina: number?,
	unparryable: boolean?,
	lunge: number?, -- studs the attacker steps forward during the end of the windup (x2 on the combo finisher)
}

local function attack(def: AttackDef): AttackDef
	return table.freeze(def)
end

Config.Attacks = table.freeze({
	-- 2026-12-03: all attacks 15% slower (user: too hard to react). Before: PlayerLight 0.22/0.28, PlayerHeavy 0.55/0.5,
	-- FistLight 0.25/0.3, FistHeavy 0.75/0.56, NpcLight 0.22/0.28, NpcHeavy 0.55/0.5, NpcSweep 0.58/0.65.
	PlayerLight = attack({ windup = 0.25, recovery = 0.32, damage = 10, posture = 8, range = 6, width = 5, lunge = 1.5 }),
	PlayerHeavy = attack({ windup = 0.63, recovery = 0.58, damage = 18, posture = 22, range = 7, width = 6, stamina = 15, lunge = 4 }),
	-- Sword sheathed = fists: slower and weaker than the sword, same parry/block rules.
	-- 2026-11-30: user asked for 25% slower punches (was windup 0.2 / recovery 0.24, heavy 0.6 / 0.45)
	FistLight = attack({ windup = 0.29, recovery = 0.35, damage = 6, posture = 6, range = 5, width = 4.5, lunge = 1 }),
	FistHeavy = attack({ windup = 0.86, recovery = 0.64, damage = 13, posture = 20, range = 5.5, width = 5, stamina = 15, lunge = 3 }),
	-- 2026-12-03: user asked for NPC attacks at player speed (were light 0.55/0.6, heavy 0.85/0.8, sweep 0.9/1.0).
	NpcLight = attack({ windup = 0.50, recovery = 0.32, damage = 6, posture = 7, range = 6.5, width = 5, lunge = 1.5 }),
	NpcHeavy = attack({ windup = 0.63, recovery = 0.58, damage = 11, posture = 14, range = 7.5, width = 6, lunge = 3 }),
	NpcSweep = attack({ windup = 0.67, recovery = 0.75, damage = 20, posture = 0, range = 9, width = 10, unparryable = true, lunge = 1 }),
})

Config.Movement = table.freeze({
	WALK_SPEED = 16,
	SWORD_WALK_SPEED = 11.25, -- sword drawn, not sprinting (2026-12-02: user asked 25% faster, was 9)
	SPRINT_SPEED = 26,
	BLOCK_SPEED = 9,
	ATTACK_SPEED = 10, -- while winding up / recovering

	-- Dash: a burst that bleeds off (speed = DASH_SPEED * (1 - t/DASH_DURATION)^DASH_FALLOFF) and hands over to
	-- walking, instead of a constant push with a hard stop. Distance ~ DASH_SPEED * DASH_DURATION / (1 + FALLOFF) = 14.
	DASH_SPEED = 95, -- studs/s at the start
	DASH_DURATION = 0.34,
	DASH_FALLOFF = 1.3,
	DASH_IFRAMES = 0.28, -- invulnerable time (server), a bit longer than the dash
	DASH_COOLDOWN = 0.9,
	-- Escape: dashing while someone has you under pressure (can't attack) breaks out of their combo and frees you,
	-- but it then has its own long cooldown before you can escape again (normal dashes are unaffected).
	ESCAPE_COOLDOWN = 10,
	-- In combat: starting an attack, or being hit / blocking / parrying / dodging an attack, keeps you "in combat"
	-- this long. The escape cooldown only counts in combat: leaving combat makes the escape ready again.
	COMBAT_TIMEOUT = 33,
})

Config.Stamina = table.freeze({
	MAX = 100,
	REGEN = 30, -- per second
	REGEN_DELAY = 0.8, -- seconds after spending stamina
	SPRINT_DRAIN = 14, -- per second
	DASH_COST = 25,
	MIN_TO_SPRINT = 10,
})

-- Sword styles with clipFeet (SwordSets) show the clip's own steps, turns and leaps. A foot on the ground never slides:
-- it is held where it landed. When the body travels differently than the clip expects (walking, lunge shortened or
-- skipped) and the held foot is too far off, it takes a quick step. Used by FootLock and AnimController.
Config.ClipFeet = table.freeze({
	WALK_SPEED = 3, -- studs/s outside the lunge: faster than this counts as walking
	MAX_ERROR = 0.8, -- studs a held foot may be off from where the clip wants it
	LAG = 0.035, -- seconds the body may run behind the clip during the lunge (adds LAG x lunge speed to MAX_ERROR)
	DOWN_HEIGHT = 0.08, -- studs above standing height at which a foot still counts as on the ground
	BLEND = 0.07, -- seconds a lifted foot takes from the held spot back to the clip
	STEP_TIME = 0.13, -- seconds of one quick step
	LEAD_TIME = 0.05, -- a step while walking lands this many seconds of walking ahead, so it can stay longer
	BOTH_STEP = 1.4, -- one foot at a time, unless a foot is this many times MAX_ERROR off
	SPIN_SPEED = 450, -- degrees/s: hips turning faster than this count as spinning (which way a crossfade turns)
})

Config.Camera = table.freeze({
	SHIFT_LOCK_OFFSET = Vector3.new(1.75, 0.5, 0),
})

Config.NPC = table.freeze({
	PATH_HEIGHT = 0.8, -- a target this much higher or lower needs a path, so nobody steps off the side of stairs
	PATH_REFRESH = 0.7, -- seconds between path searches
	PATH_REACH = 2.5, -- studs from a waypoint before taking the next one
	-- How close a player must be before each NPC type engages. Training NPCs only fight up close.
	AGGRO_RANGE = table.freeze({ Dummy = 0, Sparring = 8, Raider = 35, Captain = 35 }),
	LEASH_RANGE = 50, -- NPC gives up and walks home if dragged this far from its spot
	ATTACK_RANGE = 6,
	THINK_INTERVAL = 0.1,
	TURN_GAP = 0.7, -- resolution to next windup
	TURN_TIMEOUT = 2.5,
	ORBIT_MIN = 9,
	ORBIT_MAX = 12,
	ORBIT_SPEED = 3,
	ORBIT_APPROACH_SPEED = 12,
	ORBIT_LEAD = 0.3, -- radians ahead of the ring
	RESPAWN_TIME = 5,
	SPARRING_PAUSE = 2,
	SPARRING_TURN_TIMEOUT = 4,
	SPARRING_HOME_RADIUS = 20,
	SPARRING_MIN_HEALTH = 1,
	MIN_ATTACK_GAP = 0.8, -- seconds between NPC attacks
	-- Chance that an NPC parries a player's attack (rolled per attack). It raises its guard PARRY_LEAD seconds
	-- before the hit lands and holds it PARRY_HOLD seconds. Can't parry while winding up its own attack or stunned.
	PARRY_CHANCE = table.freeze({ Dummy = 0, Sparring = 0.35, Raider = 0.15, Captain = 0.4 }),
	PARRY_LEAD = 0.12,
	PARRY_HOLD = 0.3,
})

Config.Dragon = table.freeze({
	BREATH_COOLDOWN = 20, -- seconds
	-- Rarity comes from color; order/odds/traits not decided yet. Gray is reserved for high-class venin players.
	COLORS = table.freeze({ "DarkNavyBlue", "Brown", "WhiteBlueEyes", "Red", "Black", "Green", "Gray" }),
})

-- Sword on the back: hilt over the right shoulder, blade running down to the left hip, flat against the back.
-- Positions are in UpperTorso space (+X right, +Y up, +Z back). The Handle convention: -Y = blade direction,
-- centre 0.3 toward the pommel from the fist; the guard is 0.66-0.77 from the fist.
local BACK_GUARD = Vector3.new(0.55, 0.85, 0.62)
local BACK_BLADE = Vector3.new(-0.45, -1, 0).Unit
local function backFrame(centre: Vector3): CFrame
	return CFrame.fromMatrix(centre, Vector3.new(0, 0, 1), -BACK_BLADE)
end
Config.Sword = table.freeze({
	PROMPT_MARGIN = 4, -- studs of movement and replication tolerance
	PROMPT_DEBOUNCE = 0.5,
	STYLE_DEBOUNCE = 0.25,
	STYLE_HOLD = 0.4,
	GUARD_GAP = 0.05, -- studs between the front of the fist and the middle of the guard
	BACK_SHEATH_C0 = backFrame(BACK_GUARD - BACK_BLADE * 1.01), -- Handle, relative to UpperTorso
	BACK_SCABBARD_C0 = backFrame(BACK_GUARD + BACK_BLADE * 2.16), -- scabbard centre, mouth at the guard
	BACK_BLADE_DIR = BACK_BLADE,
	DRAW_TIME = 0.6, -- reach back, grab, pull over the shoulder, into guard
	DRAW_GRAB = 0.24, -- when the hand closes on the hilt (sword moves from back to hand)
	SHEATHE_TIME = 0.6,
	SHEATHE_INSERT = 0.36, -- when the blade is in and the sword moves from hand to back
})

return table.freeze(Config)
