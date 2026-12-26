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
	PoseDistance = 240,
	Speed = 36,
	Climb = 18,
	Clearance = 20,
	ProbeDepth = 120,
	MaxStep = 0.1,
	SteerInterval = 0.08,
	InputTimeout = 0.45,
	ActionInterval = 0.25,
	Saddle = 5,
	Zoom = 20,
	BreathCooldown = 20,
	BreathDamage = 30,
	BreathRange = 42,
	BreathCos = 0.82,
}
