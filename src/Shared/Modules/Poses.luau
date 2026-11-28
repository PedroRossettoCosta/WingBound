--!strict
-- Combat poses for the procedural animation system (Client/Controllers/AnimController).
-- Each pose = joint name -> rotation in degrees (X, Y, Z), in character space:
--   X+ = swing forward/up (arms), lean back (Waist/Neck)   X- = arm back, lean forward
--   Y+ = turn left (Waist) / swing arm toward the left      Y- = turn right
--   Z+ = right arm out to the side                          Z- = left arm out to the side
-- Joints not listed stay as the normal walk/idle animation has them.
-- Attacks have a "wind" pose (anticipation) and a "strike" pose (the moment the hit lands).

export type Pose = { [string]: Vector3 }

local function pose(t: { [string]: { number } }): Pose
	local p: Pose = {}
	for joint, v in t do
		p[joint] = Vector3.new(v[1], v[2], v[3])
	end
	return table.freeze(p)
end

local Poses = {}

-- Joints the combat poses may drive (upper body only; legs keep walking).
Poses.JOINTS = table.freeze({ "Waist", "Neck", "RightShoulder", "RightElbow", "RightWrist", "LeftShoulder", "LeftElbow" })

export type AttackPoses = { wind: Pose, strike: Pose }

Poses.Attacks = table.freeze({
	-- Light 1: horizontal slash right -> left
	Light1 = table.freeze({
		wind = pose({ Waist = { 0, -40, 0 }, RightShoulder = { 0, -45, 95 }, RightElbow = { 25, 0, 0 }, LeftShoulder = { 20, 0, -20 } }),
		strike = pose({ Waist = { -5, 35, 0 }, RightShoulder = { 0, 105, 90 }, RightElbow = { 5, 0, 0 }, LeftShoulder = { -10, 0, -25 } }),
	}),
	-- Light 2: backhand slash left -> right
	Light2 = table.freeze({
		wind = pose({ Waist = { 0, 40, 0 }, RightShoulder = { 0, 115, 80 }, RightElbow = { 70, 0, 0 }, LeftShoulder = { 0, 0, -30 } }),
		strike = pose({ Waist = { -5, -35, 0 }, RightShoulder = { 0, -35, 95 }, RightElbow = { 0, 0, 0 }, LeftShoulder = { 20, 0, -20 } }),
	}),
	-- Light 3 (finisher): forward thrust
	Light3 = table.freeze({
		wind = pose({ Waist = { 10, -35, 0 }, RightShoulder = { -35, 0, 15 }, RightElbow = { 100, 0, 0 }, LeftShoulder = { 60, 0, -10 }, LeftElbow = { 30, 0, 0 } }),
		strike = pose({ Waist = { -15, 20, 0 }, RightShoulder = { 92, 0, 0 }, RightElbow = { 0, 0, 0 }, LeftShoulder = { -20, 0, -20 } }),
	}),
	-- Heavy: two-handed overhead chop
	Heavy = table.freeze({
		wind = pose({ Waist = { 15, 0, 0 }, Neck = { 10, 0, 0 }, RightShoulder = { 165, 10, 0 }, RightElbow = { 20, 0, 0 }, LeftShoulder = { 160, -15, 0 }, LeftElbow = { 25, 0, 0 } }),
		strike = pose({ Waist = { -30, 0, 0 }, Neck = { -10, 0, 0 }, RightShoulder = { 55, 10, 0 }, RightElbow = { 0, 0, 0 }, LeftShoulder = { 55, -15, 0 }, LeftElbow = { 0, 0, 0 } }),
	}),
	-- Sweep (unparryable): wide spinning low slash
	Sweep = table.freeze({
		wind = pose({ Waist = { -15, -85, 0 }, RightShoulder = { 0, -70, 80 }, RightElbow = { 10, 0, 0 }, LeftShoulder = { 30, 0, -40 } }),
		strike = pose({ Waist = { -20, 85, 0 }, RightShoulder = { 0, 135, 75 }, RightElbow = { 0, 0, 0 }, LeftShoulder = { -20, 0, -50 } }),
	}),
})

-- Always on under everything for sword holders: forearm forward so the blade points ahead.
Poses.Ready = pose({ RightShoulder = { 15, 0, 8 }, RightElbow = { 75, 0, 0 } })
-- Holding the defend button: sword held across the body in front of the face.
Poses.Block = pose({ Waist = { 0, 15, 0 }, RightShoulder = { 95, 45, 0 }, RightElbow = { 45, 0, 0 }, LeftShoulder = { 80, -35, 0 }, LeftElbow = { 50, 0, 0 } })
-- Successful parry: sharp outward deflect.
Poses.Parry = pose({ Waist = { 5, -25, 0 }, RightShoulder = { 130, -35, 20 }, RightElbow = { 15, 0, 0 }, LeftShoulder = { 40, 0, -45 } })
-- Got parried: arm knocked up and back, body rocked back.
Poses.Recoil = pose({ Waist = { 25, -15, 0 }, Neck = { 15, 0, 0 }, RightShoulder = { 150, -30, 35 }, RightElbow = { 30, 0, 0 }, LeftShoulder = { 20, 0, -50 } })
-- Took a clean hit: flinch back.
Poses.Flinch = pose({ Waist = { 22, 10, 8 }, Neck = { 15, 0, 0 }, RightShoulder = { 20, 0, 35 }, LeftShoulder = { 20, 0, -35 } })
-- Posture broken / stunned: slumped, guard dropped.
Poses.Broken = pose({ Waist = { -28, 0, 5 }, Neck = { -25, 0, 0 }, RightShoulder = { -10, 0, 12 }, RightElbow = { 15, 0, 0 }, LeftShoulder = { -10, 0, -12 }, LeftElbow = { 15, 0, 0 } })
-- Dash: lean into the move, arms swept back.
Poses.DashForward = pose({ Waist = { -25, 0, 0 }, RightShoulder = { -45, 0, 15 }, LeftShoulder = { -45, 0, -15 } })
Poses.DashBack = pose({ Waist = { 20, 0, 0 }, RightShoulder = { 35, 0, 25 }, LeftShoulder = { 35, 0, -25 } })

-- Which attack poses each server attack uses. Light alternates by combo step.
function Poses.forAttack(attackName: string, combo: number?): AttackPoses
	if attackName == "PlayerLight" then
		local step = combo or 1
		return if step >= 3 then Poses.Attacks.Light3 elseif step == 2 then Poses.Attacks.Light2 else Poses.Attacks.Light1
	elseif attackName == "PlayerHeavy" or attackName == "NpcHeavy" then
		return Poses.Attacks.Heavy
	elseif attackName == "NpcSweep" then
		return Poses.Attacks.Sweep
	end
	-- NpcLight: alternate between the two slashes
	return if (combo or 1) % 2 == 0 then Poses.Attacks.Light2 else Poses.Attacks.Light1
end

return table.freeze(Poses)
