--!strict
-- All tunable game numbers live here. Change values here, never hard-code them in systems.
-- Source: GDD v0.2 MVP scope ("Combat MVP") + movement decisions of 2026-11-28.

local Config = {}

Config.Combat = table.freeze({
	-- One button: press opens the parry window, holding past it = block.
	PARRY_WINDOW = 0.30, -- seconds, vs NPCs. Was 0.38; user asked for 20% harder (2026-11-28)
	PARRY_COOLDOWN = 0.5, -- seconds after a press that didn't parry
	PING_ALLOWANCE_MAX = 0.1, -- extra seconds of forgiveness for high ping

	BLOCK_DAMAGE_MULTIPLIER = 0.3, -- block takes 30% of the hit
	-- Blocking (holding without parrying) costs a lot of posture: attack's posture damage x this.
	-- NpcLight 10 -> 30, NpcHeavy 20 -> 60, so ~3 blocked lights or 2 blocked heavies break you.
	BLOCK_POSTURE_MULTIPLIER = 3,

	MAX_POSTURE = 100,
	PARRY_POSTURE_DAMAGE = 25, -- dealt to the attacker
	PARRY_STUN = 0.6, -- seconds the attacker is stunned after being parried
	POSTURE_BREAK_WINDOW = 1.5, -- seconds of critical window (stunned, takes extra damage)
	POSTURE_BREAK_DAMAGE_MULTIPLIER = 2,
	POSTURE_REGEN = 12, -- per second
	POSTURE_REGEN_DELAY = 1.5, -- seconds after last posture damage

	HIT_STUN = 0.25, -- short flinch on a clean hit
	COMBO_RESET = 1.0, -- seconds without attacking before the light combo restarts
	LIGHT_ATTACK_CHAIN = 5, -- 5-hit light combo; the 5th hit is the finisher
	ATTACK_INPUT_BUFFER = 0.4, -- an attack pressed this long before you're free still goes off (no dropped clicks)
	COMBO_CANCEL = 0.5, -- a buffered light attack may cut in after this fraction of the previous one's recovery
	FINISHER_POSTURE_MULTIPLIER = 1.5, -- last hit of the light combo
	FINISHER_KNOCKBACK = 30, -- studs/s push on the last hit

	MIN_WINDUP = 0.5, -- every NPC attack telegraphs at least this long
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
	PlayerLight = attack({ windup = 0.22, recovery = 0.28, damage = 10, posture = 8, range = 6, width = 5, lunge = 1.5 }),
	PlayerHeavy = attack({ windup = 0.55, recovery = 0.5, damage = 18, posture = 22, range = 7, width = 6, stamina = 15, lunge = 4 }),
	NpcLight = attack({ windup = 0.55, recovery = 0.6, damage = 8, posture = 10, range = 6.5, width = 5, lunge = 1.5 }),
	NpcHeavy = attack({ windup = 0.85, recovery = 0.8, damage = 15, posture = 20, range = 7.5, width = 6, lunge = 3 }),
	NpcSweep = attack({ windup = 0.9, recovery = 1.0, damage = 20, posture = 0, range = 9, width = 10, unparryable = true, lunge = 1 }),
})

Config.Movement = table.freeze({
	WALK_SPEED = 16,
	SWORD_WALK_SPEED = 7, -- sword drawn, not sprinting: a combat-stance walk the walk animations can keep up with
	SPRINT_SPEED = 26,
	BLOCK_SPEED = 9,
	ATTACK_SPEED = 10, -- while winding up / recovering

	DASH_SPEED = 70, -- studs/s
	DASH_DURATION = 0.2,
	DASH_IFRAMES = 0.28, -- invulnerable time (server), a bit longer than the dash
	DASH_COOLDOWN = 0.9,
})

Config.Stamina = table.freeze({
	MAX = 100,
	REGEN = 30, -- per second
	REGEN_DELAY = 0.8, -- seconds after spending stamina
	SPRINT_DRAIN = 14, -- per second
	DASH_COST = 25,
	MIN_TO_SPRINT = 10,
})

Config.Camera = table.freeze({
	SHIFT_LOCK_OFFSET = Vector3.new(1.75, 0.5, 0),
})

Config.NPC = table.freeze({
	-- How close a player must be before each NPC type engages. Training NPCs only fight up close.
	AGGRO_RANGE = table.freeze({ Dummy = 0, Sparring = 14, Raider = 35, Captain = 35 }),
	LEASH_RANGE = 50, -- NPC gives up and walks home if dragged this far from its spot
	ATTACK_RANGE = 6,
	THINK_INTERVAL = 0.1,
	RESPAWN_TIME = 5,
	MIN_ATTACK_GAP = 0.8, -- seconds between NPC attacks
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
	BACK_SHEATH_C0 = backFrame(BACK_GUARD - BACK_BLADE * 1.01), -- Handle, relative to UpperTorso
	BACK_SCABBARD_C0 = backFrame(BACK_GUARD + BACK_BLADE * 2.16), -- scabbard centre, mouth at the guard
	BACK_BLADE_DIR = BACK_BLADE,
	DRAW_TIME = 0.6, -- reach back, grab, pull over the shoulder, into guard
	DRAW_GRAB = 0.24, -- when the hand closes on the hilt (sword moves from back to hand)
	SHEATHE_TIME = 0.6,
	SHEATHE_INSERT = 0.36, -- when the blade is in and the sword moves from hand to back
})

return table.freeze(Config)
