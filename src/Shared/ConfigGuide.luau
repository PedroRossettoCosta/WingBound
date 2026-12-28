--!strict
-- People who greet the player at each part of the first year and hand out the task.
-- marker + offset = where they stand. gate = the task waits until the player has met them.
export type Guide = {
	step: string, name: string, marker: string, offset: Vector3, gate: boolean,
	outfit: string, skin: Color3, lines: {string},
}
local guides: {[string]: Guide} = {
	Warden = {
		step = "Bridge", name = "Warden Orla", marker = "BridgeStart", offset = Vector3.new(6, 0, -7), gate = false,
		outfit = "Warden", skin = Color3.fromRGB(141, 95, 66),
		lines = {
			"Step onto the wall. You walk on your own. Lean left or right to stay level.",
			"Lean into the wind. Jump on green. At the last gap, press again to land!",
		},
	},
	Instructor = {
		step = "Yard", name = "Instructor Bram", marker = "YardCenter", offset = Vector3.new(9, 0, 58), gate = true,
		outfit = "Instructor", skin = Color3.fromRGB(224, 178, 140),
		lines = {
			"You made it across! Now you learn to stay alive.",
			"Take a sword from the rack. Then block when your partner swings.",
			"Do not mash the button. Wait for the swing, then press once.",
		},
	},
	Keeper = {
		step = "Trial", name = "Keeper Linnet", marker = "WoodsEntrance", offset = Vector3.new(12, 0, -7), gate = true,
		outfit = "Keeper", skin = Color3.fromRGB(196, 144, 102),
		lines = {
			"Shh. The dragons are watching you.",
			"Every dragon has its own trial. The dark one is the hardest of all.",
			"Pick one and be brave. If you fail, your year starts over.",
		},
	},
	Scout = {
		step = "Raiders", name = "Scout Fenn", marker = "OutpostLanding", offset = Vector3.new(8, 0, -6), gate = true,
		outfit = "Scout", skin = Color3.fromRGB(240, 200, 165),
		lines = {
			"Nice landing! Raiders took our outpost last night.",
			"They come in two groups. Their Captain waits at the top.",
			"Dash away from his big sweep. You cannot block it!",
		},
	},
}
return {
	Guides = guides,
	TalkRadius = 13, -- walking this close starts the talk
	LineSeconds = 4.5, -- a line turns by itself after this long
	BoxFullHeight = 600, -- the speech box shrinks on screens lower than this (pixels)
	BoxMinScale = 0.62,
	LetterSeconds = 0.025,
	FaceRadius = 30, -- they turn to the nearest player inside this
	FaceSeconds = 0.35,
	FaceMinAngle = 8, -- degrees; smaller turns are ignored
	Idle = "rbxassetid://507766388",
	Wave = "rbxassetid://507770239",
}
