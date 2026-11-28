--!strict
-- All tunable game numbers live here. Change values here, never hard-code them in systems.
-- Source: GDD v0.2 MVP scope, "Combat MVP" section.

local Config = {}

Config.Combat = table.freeze({
	-- One button: press opens the parry window, holding past it = block.
	PARRY_WINDOW = 0.38, -- seconds, vs NPCs (test 0.35-0.40)
	PARRY_COOLDOWN = 0.5, -- seconds after a missed tap
	PING_ALLOWANCE_MAX = 0.1, -- extra seconds of forgiveness for high ping

	BLOCK_DAMAGE_MULTIPLIER = 0.3, -- block takes 30% of the hit
	BLOCK_POSTURE_DRAIN = 20, -- per blocked hit

	MAX_POSTURE = 100,
	PARRY_POSTURE_DAMAGE = 25, -- dealt to the attacker
	PARRY_STUN = 0.6, -- seconds
	POSTURE_BREAK_WINDOW = 1.5, -- seconds of critical window
	POSTURE_BREAK_DAMAGE_MULTIPLIER = 2,

	MIN_WINDUP = 0.5, -- every NPC attack telegraphs at least this long
	LIGHT_ATTACK_DAMAGE = 10,
	LIGHT_ATTACK_CHAIN = 3,
})

Config.Dragon = table.freeze({
	BREATH_COOLDOWN = 20, -- seconds
	-- Rarity comes from color; order/odds/traits not decided yet. Gray is reserved for high-class venin players.
	COLORS = table.freeze({ "DarkNavyBlue", "Brown", "WhiteBlueEyes", "Red", "Black", "Green", "Gray" }),
})

return table.freeze(Config)
