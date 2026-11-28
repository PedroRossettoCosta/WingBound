--!strict
-- Combat poses for the procedural animation system (Client/Controllers/AnimController).
--
-- Each pose = joint name -> { rotX, rotY, rotZ [, moveX, moveY, moveZ] }: degrees, in character space:
--   X+ = swing forward/up (arms, legs), lean back (Waist/Neck)   X- = arm/leg back, lean forward
--   Knees: X- = bend.   Y+ = turn left / swing arm toward the left.   Z+ = right arm out, Z- = left arm out
--   "Root" (LowerTorso) may also move (studs): Y- = dip, Z- = lunge forward. Moves the whole body visually.
-- Joints not listed keep whatever the normal walk/idle animation does.
--
-- Every attack is 5 keys (see AnimController for timing + easing per segment):
--   antic   - anticipation: readable pull-back (enemy telegraph)
--   coil    - deepest wind-up, held a moment (last chance to read it)
--   contact - THE hit moment (lands exactly when the server resolves the hit)
--   follow  - follow-through past the target (overshoot; trail is visible here)
--   settle  - recovering back toward guard
-- Poses are exaggerated ~25% past "realistic" so they read at a distance.

export type Pose = { [string]: { number } }
export type AttackPoses = { antic: Pose, coil: Pose, contact: Pose, follow: Pose, settle: Pose }

local Poses = {}

-- Joints the combat poses may drive.
Poses.JOINTS = table.freeze({
	"Root",
	"Waist",
	"Neck",
	"RightShoulder",
	"RightElbow",
	"RightWrist",
	"LeftShoulder",
	"LeftElbow",
	"RightHip",
	"RightKnee",
	"LeftHip",
	"LeftKnee",
})
-- Leg/hip joints get less weight while the character is walking (avoids foot sliding).
Poses.LOWER_BODY = table.freeze({ Root = true, RightHip = true, RightKnee = true, LeftHip = true, LeftKnee = true })

-- Stances shared by several attacks
local LUNGE_LEFT = { LeftHip = { 35, 0, 0 }, LeftKnee = { -35, 0, 0 }, RightHip = { -30, 0, 0 }, RightKnee = { -20, 0, 0 } }
local LUNGE_RIGHT = { RightHip = { 35, 0, 0 }, RightKnee = { -35, 0, 0 }, LeftHip = { -30, 0, 0 }, LeftKnee = { -20, 0, 0 } }
local SET_FEET = { RightHip = { -12, 0, 0 }, RightKnee = { -15, 0, 0 }, LeftHip = { 12, 0, 0 }, LeftKnee = { -15, 0, 0 } }
local CROUCH = { RightHip = { 25, 0, 0 }, RightKnee = { -40, 0, 0 }, LeftHip = { 25, 0, 0 }, LeftKnee = { -40, 0, 0 } }

local function with(base: Pose, extra: { [string]: { number } }?): Pose
	local out: Pose = {}
	for k, v in base do
		out[k] = v
	end
	if extra then
		for k, v in extra do
			out[k] = v
		end
	end
	return table.freeze(out)
end

local function attack(t: { antic: Pose, coil: Pose, contact: Pose, follow: Pose, settle: Pose }): AttackPoses
	return table.freeze(t)
end

Poses.Attacks = table.freeze({
	-- 1: flat slash right -> left
	Light1 = attack({
		antic = with(SET_FEET, { Root = { 0, -18, 0 }, Waist = { 0, -45, 0 }, Neck = { 0, 40, 0 }, RightShoulder = { 10, -50, 100 }, RightElbow = { 40, 0, 0 }, LeftShoulder = { 40, 0, -30 }, LeftElbow = { 30, 0, 0 } }),
		coil = with(SET_FEET, { Root = { 0, -25, 0, 0, -0.1, 0.1 }, Waist = { 0, -62, 0 }, Neck = { 0, 55, 0 }, RightShoulder = { 15, -72, 105 }, RightElbow = { 55, 0, 0 }, LeftShoulder = { 50, 0, -35 }, LeftElbow = { 40, 0, 0 } }),
		contact = with(LUNGE_LEFT, { Root = { 0, 10, 0, 0, -0.25, -0.5 }, Waist = { -8, 12, 0 }, Neck = { 0, -12, 0 }, RightShoulder = { 0, 92, 95 }, RightElbow = { 0, 0, 0 }, LeftShoulder = { -20, 0, -40 }, LeftElbow = { 10, 0, 0 } }),
		follow = with(LUNGE_LEFT, { Root = { 0, 25, 0, 0, -0.3, -0.6 }, Waist = { -10, 45, 0 }, Neck = { 0, -40, 0 }, RightShoulder = { -10, 155, 85 }, RightElbow = { 10, 0, 0 }, LeftShoulder = { -35, 0, -55 } }),
		settle = with(SET_FEET, { Root = { 0, 10, 0, 0, -0.12, -0.25 }, Waist = { -4, 22, 0 }, Neck = { 0, -15, 0 }, RightShoulder = { 15, 110, 75 }, RightElbow = { 40, 0, 0 }, LeftShoulder = { 10, 0, -30 } }),
	}),
	-- 2: backhand left -> right
	Light2 = attack({
		antic = with(SET_FEET, { Root = { 0, 15, 0 }, Waist = { 0, 40, 0 }, Neck = { 0, -35, 0 }, RightShoulder = { 20, 130, 75 }, RightElbow = { 90, 0, 0 }, LeftShoulder = { 10, 0, -40 } }),
		coil = with(SET_FEET, { Root = { 0, 22, 0, 0, -0.1, 0.1 }, Waist = { 0, 60, 0 }, Neck = { 0, -52, 0 }, RightShoulder = { 25, 150, 70 }, RightElbow = { 105, 0, 0 }, LeftShoulder = { 0, 0, -50 } }),
		contact = with(LUNGE_RIGHT, { Root = { 0, -8, 0, 0, -0.25, -0.5 }, Waist = { -8, -8, 0 }, Neck = { 0, 10, 0 }, RightShoulder = { 0, 80, 95 }, RightElbow = { 15, 0, 0 }, LeftShoulder = { 30, 0, -25 } }),
		follow = with(LUNGE_RIGHT, { Root = { 0, -25, 0, 0, -0.3, -0.6 }, Waist = { -10, -45, 0 }, Neck = { 0, 40, 0 }, RightShoulder = { -5, -35, 95 }, RightElbow = { 0, 0, 0 }, LeftShoulder = { 40, 0, -20 } }),
		settle = with(SET_FEET, { Root = { 0, -10, 0, 0, -0.12, -0.25 }, Waist = { -4, -20, 0 }, Neck = { 0, 15, 0 }, RightShoulder = { 15, 10, 60 }, RightElbow = { 50, 0, 0 }, LeftShoulder = { 20, 0, -25 } }),
	}),
	-- 3: diagonal chop, high right -> low left
	Light3 = attack({
		antic = with(SET_FEET, { Root = { 0, -15, 0 }, Waist = { 10, -30, 0 }, Neck = { -5, 30, 0 }, RightShoulder = { 150, -20, 40 }, RightElbow = { 50, 0, 0 }, LeftShoulder = { 30, 0, -30 } }),
		coil = with(SET_FEET, { Root = { 0, -20, 0, 0, 0.05, 0.1 }, Waist = { 16, -42, 0 }, Neck = { -8, 40, 0 }, RightShoulder = { 168, -30, 45 }, RightElbow = { 72, 0, 0 }, LeftShoulder = { 40, 0, -35 } }),
		contact = with(LUNGE_LEFT, { Root = { 0, 10, 0, 0, -0.35, -0.5 }, Waist = { -20, 18, 0 }, Neck = { 5, -15, 0 }, RightShoulder = { 72, 38, 30 }, RightElbow = { 10, 0, 0 }, LeftShoulder = { -15, 0, -40 } }),
		follow = with(LUNGE_LEFT, { Root = { 0, 20, 0, 0, -0.45, -0.6 }, Waist = { -30, 35, 0 }, Neck = { 10, -30, 0 }, RightShoulder = { 10, 80, 15 }, RightElbow = { 0, 0, 0 }, LeftShoulder = { -30, 0, -55 } }),
		settle = with(SET_FEET, { Root = { 0, 8, 0, 0, -0.18, -0.25 }, Waist = { -10, 15, 0 }, Neck = { 0, -10, 0 }, RightShoulder = { 30, 50, 30 }, RightElbow = { 45, 0, 0 }, LeftShoulder = { 0, 0, -30 } }),
	}),
	-- 4: rising slash, low left -> high right (crouch, then spring up)
	Light4 = attack({
		antic = with(CROUCH, { Root = { 0, 20, 0, 0, -0.3, 0 }, Waist = { -15, 45, 0 }, Neck = { 10, -35, 0 }, RightShoulder = { 25, 0, -35 }, RightElbow = { 40, 0, 0 }, LeftShoulder = { 20, 0, -45 } }),
		coil = with(CROUCH, { Root = { 0, 25, 0, 0, -0.45, 0.05 }, Waist = { -25, 55, 0 }, Neck = { 18, -45, 0 }, RightShoulder = { 15, 0, -48 }, RightElbow = { 50, 0, 0 }, LeftShoulder = { 10, 0, -50 } }),
		contact = with(LUNGE_RIGHT, { Root = { 0, -5, 0, 0, -0.05, -0.45 }, Waist = { 8, -10, 0 }, Neck = { 0, 8, 0 }, RightShoulder = { 112, -18, 40 }, RightElbow = { 10, 0, 0 }, LeftShoulder = { 30, 0, -50 } }),
		follow = with(SET_FEET, { Root = { 0, -15, 0, 0, 0.15, -0.35 }, Waist = { 22, -30, 0 }, Neck = { 18, 20, 0 }, RightShoulder = { 172, -30, 60 }, RightElbow = { 0, 0, 0 }, LeftShoulder = { 0, 0, -60 } }),
		settle = with(SET_FEET, { Root = { 0, -6, 0, 0, 0, -0.15 }, Waist = { 8, -15, 0 }, Neck = { 5, 8, 0 }, RightShoulder = { 100, -10, 40 }, RightElbow = { 50, 0, 0 }, LeftShoulder = { 10, 0, -35 } }),
	}),
	-- 5 (finisher): wound-up lunging thrust with knockback
	Light5 = attack({
		antic = with(LUNGE_RIGHT, { Root = { 0, -25, 0, 0, -0.2, 0.3 }, Waist = { 10, -50, 0 }, Neck = { 0, 45, 0 }, RightShoulder = { -40, 0, 20 }, RightElbow = { 110, 0, 0 }, LeftShoulder = { 80, -20, 0 }, LeftElbow = { 20, 0, 0 } }),
		coil = with(LUNGE_RIGHT, { Root = { 0, -32, 0, 0, -0.35, 0.45 }, Waist = { 15, -66, 0 }, Neck = { 0, 58, 0 }, RightShoulder = { -52, 0, 25 }, RightElbow = { 128, 0, 0 }, LeftShoulder = { 90, -25, 0 }, LeftElbow = { 10, 0, 0 } }),
		contact = { Root = { 0, 10, 0, 0, -0.45, -1.0 }, Waist = { -20, 15, 0 }, Neck = { -5, -15, 0 }, RightShoulder = { 95, 5, 0 }, RightElbow = { 0, 0, 0 }, LeftShoulder = { -45, 0, -30 }, LeftElbow = { 0, 0, 0 }, LeftHip = { 50, 0, 0 }, LeftKnee = { -55, 0, 0 }, RightHip = { -45, 0, 0 }, RightKnee = { -10, 0, 0 } },
		follow = { Root = { 0, 15, 0, 0, -0.5, -1.15 }, Waist = { -26, 20, 0 }, Neck = { -8, -18, 0 }, RightShoulder = { 100, 10, 0 }, RightElbow = { 0, 0, 0 }, LeftShoulder = { -55, 0, -35 }, LeftHip = { 52, 0, 0 }, LeftKnee = { -58, 0, 0 }, RightHip = { -48, 0, 0 }, RightKnee = { -8, 0, 0 } },
		settle = with(LUNGE_LEFT, { Root = { 0, 8, 0, 0, -0.3, -0.6 }, Waist = { -12, 10, 0 }, Neck = { 0, -8, 0 }, RightShoulder = { 70, 5, 10 }, RightElbow = { 30, 0, 0 }, LeftShoulder = { -20, 0, -30 } }),
	}),
	-- Heavy: two-handed overhead chop, rises up then slams down
	Heavy = attack({
		antic = with(SET_FEET, { Root = { 0, 0, 0, 0, 0.1, 0.2 }, Waist = { 20, 0, 0 }, Neck = { 15, 0, 0 }, RightShoulder = { 170, 15, 0 }, RightElbow = { 40, 0, 0 }, LeftShoulder = { 165, -20, 0 }, LeftElbow = { 45, 0, 0 } }),
		coil = with(SET_FEET, { Root = { 0, 0, 0, 0, 0.18, 0.3 }, Waist = { 30, 0, 0 }, Neck = { 20, 0, 0 }, RightShoulder = { 188, 15, 0 }, RightElbow = { 62, 0, 0 }, LeftShoulder = { 183, -20, 0 }, LeftElbow = { 62, 0, 0 } }),
		contact = with(LUNGE_LEFT, { Root = { 0, 0, 0, 0, -0.5, -0.7 }, Waist = { -30, 0, 0 }, Neck = { -10, 0, 0 }, RightShoulder = { 72, 10, 0 }, RightElbow = { 0, 0, 0 }, LeftShoulder = { 72, -15, 0 }, LeftElbow = { 0, 0, 0 } }),
		follow = with(LUNGE_LEFT, { Root = { 0, 0, 0, 0, -0.62, -0.8 }, Waist = { -42, 0, 0 }, Neck = { -18, 0, 0 }, RightShoulder = { 32, 10, 0 }, RightElbow = { 0, 0, 0 }, LeftShoulder = { 32, -15, 0 }, LeftElbow = { 0, 0, 0 } }),
		settle = with(SET_FEET, { Root = { 0, 0, 0, 0, -0.3, -0.4 }, Waist = { -20, 0, 0 }, Neck = { -8, 0, 0 }, RightShoulder = { 45, 10, 0 }, RightElbow = { 30, 0, 0 }, LeftShoulder = { 45, -15, 0 }, LeftElbow = { 30, 0, 0 } }),
	}),
	-- Sweep (unparryable): low crouching spin-slash
	Sweep = attack({
		antic = with(CROUCH, { Root = { 0, -35, 0, 0, -0.3, 0 }, Waist = { -10, -80, 0 }, Neck = { 0, 70, 0 }, RightShoulder = { 0, -70, 85 }, RightElbow = { 20, 0, 0 }, LeftShoulder = { 40, 0, -40 } }),
		coil = with(CROUCH, { Root = { 0, -45, 0, 0, -0.45, 0 }, Waist = { -15, -100, 0 }, Neck = { 0, 85, 0 }, RightShoulder = { 0, -88, 85 }, RightElbow = { 25, 0, 0 }, LeftShoulder = { 50, 0, -45 } }),
		contact = with(CROUCH, { Root = { 0, 30, 0, 0, -0.5, 0 }, Waist = { -20, 20, 0 }, Neck = { 0, -30, 0 }, RightShoulder = { 0, 95, 80 }, RightElbow = { 0, 0, 0 }, LeftShoulder = { -20, 0, -60 } }),
		follow = with(CROUCH, { Root = { 0, 60, 0, 0, -0.5, 0 }, Waist = { -20, 92, 0 }, Neck = { 0, -60, 0 }, RightShoulder = { 0, 152, 75 }, RightElbow = { 0, 0, 0 }, LeftShoulder = { -30, 0, -70 } }),
		settle = with(SET_FEET, { Root = { 0, 25, 0, 0, -0.2, 0 }, Waist = { -8, 40, 0 }, Neck = { 0, -25, 0 }, RightShoulder = { 10, 120, 70 }, RightElbow = { 30, 0, 0 }, LeftShoulder = { 0, 0, -40 } }),
	}),
})

-- Always on under everything for sword holders: forearm forward so the blade points ahead.
Poses.Ready = with({ RightShoulder = { 15, 0, 8 }, RightElbow = { 75, 0, 0 } })
-- Holding the defend button: sword across the body in front of the face, weight down.
Poses.Block = with(SET_FEET, { Root = { 0, 10, 0, 0, -0.15, 0 }, Waist = { -5, 10, 0 }, RightShoulder = { 92, 55, 0 }, RightElbow = { 65, 0, 0 }, LeftShoulder = { 80, -35, 0 }, LeftElbow = { 60, 0, 0 } })
-- Successful parry: sharp outward deflect.
Poses.Parry = with(SET_FEET, { Root = { 0, -10, 0, 0, -0.1, 0.1 }, Waist = { 8, -28, 0 }, RightShoulder = { 135, -38, 25 }, RightElbow = { 15, 0, 0 }, LeftShoulder = { 40, 0, -50 } })
-- Got parried: arm knocked up and back, body rocked back.
Poses.Recoil = { Root = { 0, -10, 0, 0, 0, 0.35 }, Waist = { 28, -15, 0 }, Neck = { 18, 0, 0 }, RightShoulder = { 155, -30, 40 }, RightElbow = { 30, 0, 0 }, LeftShoulder = { 25, 0, -55 }, RightHip = { 20, 0, 0 }, RightKnee = { -25, 0, 0 } }
-- Took a clean hit: flinch back.
Poses.Flinch = { Root = { 0, 0, 0, 0, 0, 0.25 }, Waist = { 24, 10, 8 }, Neck = { 18, 0, 0 }, RightShoulder = { 25, 0, 40 }, LeftShoulder = { 25, 0, -40 } }
-- Posture broken / stunned: slumped, guard dropped.
Poses.Broken = with(CROUCH, { Root = { 0, 0, 0, 0, -0.35, 0 }, Waist = { -30, 0, 6 }, Neck = { -25, 0, 0 }, RightShoulder = { -10, 0, 12 }, RightElbow = { 15, 0, 0 }, LeftShoulder = { -10, 0, -12 }, LeftElbow = { 15, 0, 0 } })
-- Dash: lean into the move, arms swept back.
Poses.DashForward = { Root = { 0, 0, 0, 0, -0.2, 0 }, Waist = { -28, 0, 0 }, RightShoulder = { -50, 0, 15 }, LeftShoulder = { -50, 0, -15 } }
Poses.DashBack = { Root = { 0, 0, 0, 0, -0.15, 0 }, Waist = { 22, 0, 0 }, RightShoulder = { 40, 0, 25 }, LeftShoulder = { 40, 0, -25 } }

local LIGHTS = { Poses.Attacks.Light1, Poses.Attacks.Light2, Poses.Attacks.Light3, Poses.Attacks.Light4, Poses.Attacks.Light5 }

-- Which poses each server attack uses. Light follows the combo step (1-5).
function Poses.forAttack(attackName: string, combo: number?): AttackPoses
	if attackName == "PlayerLight" then
		return LIGHTS[math.clamp(combo or 1, 1, #LIGHTS)]
	elseif attackName == "PlayerHeavy" or attackName == "NpcHeavy" then
		return Poses.Attacks.Heavy
	elseif attackName == "NpcSweep" then
		return Poses.Attacks.Sweep
	end
	-- NpcLight: cycle through the first four slashes
	return LIGHTS[((combo or 1) - 1) % 4 + 1]
end

return table.freeze(Poses)
