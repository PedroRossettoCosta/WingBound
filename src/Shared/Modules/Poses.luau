--!strict
-- Combat poses for the procedural animation system (Client/Controllers/AnimController + Shared/Modules/ArmIK).
--
-- A pose has up to three parts:
--   body  = joint -> { rotX, rotY, rotZ [, moveX, moveY, moveZ] } in degrees (character space):
--           X+ = lean back (Waist/Neck), leg forward (Hip)   X- = lean forward, leg back   Knee X- = bend
--           Y+ = turn left, Y- = turn right.   "Root" (LowerTorso) may also move (studs): Y- dip, Z- forward.
--   R     = sword hand, solved with IK: { dir = {x,y,z}, reach = 0..1, blade = {x,y,z}, pole = {x,y,z}? }
--           dir   = direction from the right shoulder to the wrist, relative to the CHARACTER's facing
--                   (+X right, +Y up, -Z forward), independent of torso twist
--           reach = 0 folded .. 1 fully extended
--           blade = where the sword points (same space)
--           pole  = where the elbow points (default: down, out, slightly back)
--   L     = "grip" (left hand joins the handle: two-handed) or nil (left arm uses body joints / animation)
--
-- Swings are authored as hand PATHS + blade directions, so they move in arcs around the shoulder.
-- Every attack has 5 keys (timing + easing in AnimController):
--   antic (readable pull-back) -> coil (held wind-up, glint) -> contact (the hit) -> follow (overshoot) -> settle

export type ArmSpec = { dir: { number }, reach: number, blade: { number }, pole: { number }? }
export type Pose = { body: { [string]: { number } }?, R: ArmSpec?, L: string? }
export type AttackPoses = { antic: Pose, coil: Pose, contact: Pose, follow: Pose, settle: Pose }

local Poses = {}

-- Body joints the poses may drive (the sword arm is driven by IK separately).
Poses.BODY_JOINTS = table.freeze({
	"Root",
	"Waist",
	"Neck",
	"LeftShoulder",
	"LeftElbow",
	"RightHip",
	"RightKnee",
	"LeftHip",
	"LeftKnee",
})
Poses.ARM_JOINTS = table.freeze({ "RightShoulder", "RightElbow", "RightWrist", "LeftShoulder", "LeftElbow", "LeftWrist" })
-- Leg/hip joints get less weight while walking (avoids foot sliding).
Poses.LOWER_BODY = table.freeze({ Root = true, RightHip = true, RightKnee = true, LeftHip = true, LeftKnee = true })

-- ===== stances =====
local LUNGE_L = { LeftHip = { 38, 0, 0 }, LeftKnee = { -40, 0, 0 }, RightHip = { -32, 0, 0 }, RightKnee = { -18, 0, 0 } }
local LUNGE_R = { RightHip = { 38, 0, 0 }, RightKnee = { -40, 0, 0 }, LeftHip = { -32, 0, 0 }, LeftKnee = { -18, 0, 0 } }
local DEEP_LUNGE = { LeftHip = { 60, 0, 0 }, LeftKnee = { -65, 0, 0 }, RightHip = { -50, 0, 0 }, RightKnee = { -10, 0, 0 } }
local SET = { RightHip = { -14, 0, 0 }, RightKnee = { -18, 0, 0 }, LeftHip = { 14, 0, 0 }, LeftKnee = { -18, 0, 0 } }
local CROUCH = { RightHip = { 28, 0, 0 }, RightKnee = { -45, 0, 0 }, LeftHip = { 28, 0, 0 }, LeftKnee = { -45, 0, 0 } }

local function body(base: { [string]: { number } }?, extra: { [string]: { number } }): { [string]: { number } }
	local out = {}
	if base then
		for k, v in base do
			out[k] = v
		end
	end
	for k, v in extra do
		out[k] = v
	end
	return out
end

local function R(dir: { number }, reach: number, blade: { number }, pole: { number }?): ArmSpec
	return { dir = dir, reach = reach, blade = blade, pole = pole }
end

-- Free left arm hanging slightly forward for balance (one-handed swings).
local LEFT_BALANCE = { LeftShoulder = { 20, 0, -18 }, LeftElbow = { 25, 0, 0 } }
local LEFT_FLUNG = { LeftShoulder = { -25, 0, -45 }, LeftElbow = { 10, 0, 0 } }

Poses.Attacks = table.freeze({
	-- 1: flat slash right -> left
	Light1 = {
		antic = { body = body(SET, { Root = { 0, -11, 0 }, Waist = { 0, -28, 0 }, Neck = { 0, 26, 0 }, LeftShoulder = { 35, 0, -25 }, LeftElbow = { 40, 0, 0 } }), R = R({ 0.9, 0.15, 0.3 }, 0.75, { 0.35, 0.15, 1 }) },
		coil = { body = body(SET, { Root = { 0, -16, 0, 0, -0.1, 0.12 }, Waist = { 0, -39, 0 }, Neck = { 0, 36, 0 }, LeftShoulder = { 45, 0, -30 }, LeftElbow = { 45, 0, 0 } }), R = R({ 0.85, 0.2, 0.45 }, 0.7, { 0.15, 0.2, 1 }) },
		contact = { body = body(LUNGE_L, { Root = { 0, 6, 0, 0, -0.22, -0.45 }, Waist = { -6, 8, 0 }, Neck = { 0, -8, 0 }, LeftShoulder = { -10, 0, -35 } }), R = R({ 0.15, 0.0, -1 }, 0.97, { -0.65, 0, -0.75 }) },
		follow = { body = body(LUNGE_L, { Root = { 0, 16, 0, 0, -0.28, -0.55 }, Waist = { -8, 28, 0 }, Neck = { 0, -26, 0 }, LeftShoulder = LEFT_FLUNG.LeftShoulder }), R = R({ -0.75, -0.05, -0.65 }, 0.92, { -0.9, -0.1, 0.45 }) },
		settle = { body = body(SET, { Root = { 0, 6, 0, 0, -0.1, -0.2 }, Waist = { -3, 11, 0 }, Neck = { 0, -9, 0 }, LeftShoulder = LEFT_BALANCE.LeftShoulder }), R = R({ -0.15, -0.45, -0.85 }, 0.75, { -0.35, 0.15, -0.9 }) },
	},
	-- 2: backhand left -> right
	Light2 = {
		antic = { body = body(SET, { Root = { 0, 10, 0 }, Waist = { 0, 28, 0 }, Neck = { 0, -24, 0 }, LeftShoulder = { 10, 0, -40 } }), R = R({ -0.55, 0.35, -0.45 }, 0.55, { -0.45, 0.25, 0.85 }, { 0.6, -0.6, 0.3 }) },
		coil = { body = body(SET, { Root = { 0, 15, 0, 0, -0.1, 0.12 }, Waist = { 0, 39, 0 }, Neck = { 0, -34, 0 }, LeftShoulder = { 0, 0, -50 } }), R = R({ -0.65, 0.4, -0.3 }, 0.5, { -0.25, 0.3, 1 }, { 0.7, -0.5, 0.3 }) },
		contact = { body = body(LUNGE_R, { Root = { 0, -6, 0, 0, -0.22, -0.45 }, Waist = { -6, -6, 0 }, Neck = { 0, 6, 0 }, LeftShoulder = { 30, 0, -25 } }), R = R({ 0.1, 0.05, -1 }, 0.97, { 0.65, 0, -0.75 }) },
		follow = { body = body(LUNGE_R, { Root = { 0, -16, 0, 0, -0.28, -0.55 }, Waist = { -8, -28, 0 }, Neck = { 0, 26, 0 }, LeftShoulder = { 40, 0, -20 } }), R = R({ 0.85, 0.0, -0.45 }, 0.92, { 0.9, -0.1, 0.45 }) },
		settle = { body = body(SET, { Root = { 0, -6, 0, 0, -0.1, -0.2 }, Waist = { -3, -11, 0 }, Neck = { 0, 9, 0 }, LeftShoulder = LEFT_BALANCE.LeftShoulder }), R = R({ 0.35, -0.45, -0.8 }, 0.75, { 0.3, 0.15, -0.95 }) },
	},
	-- 3: overhead diagonal, high right -> low left
	Light3 = {
		antic = { body = body(SET, { Root = { 0, -12, 0 }, Waist = { 10, -25, 0 }, Neck = { -5, 22, 0 }, LeftShoulder = { 30, 0, -30 } }), R = R({ 0.45, 0.85, 0.15 }, 0.8, { 0.25, 0.25, 1 }, { 1, 0, 0.3 }) },
		coil = { body = body(SET, { Root = { 0, -18, 0, 0, 0.06, 0.12 }, Waist = { 16, -35, 0 }, Neck = { -8, 32, 0 }, LeftShoulder = { 40, 0, -35 } }), R = R({ 0.4, 0.9, 0.25 }, 0.8, { 0.25, -0.3, 1 }, { 1, 0, 0.3 }) },
		contact = { body = body(LUNGE_L, { Root = { 0, 8, 0, 0, -0.32, -0.45 }, Waist = { -18, 16, 0 }, Neck = { 5, -12, 0 }, LeftShoulder = { -10, 0, -40 } }), R = R({ 0.05, 0.25, -1 }, 0.97, { -0.45, -0.55, -0.7 }) },
		follow = { body = body(LUNGE_L, { Root = { 0, 18, 0, 0, -0.42, -0.55 }, Waist = { -28, 30, 0 }, Neck = { 10, -25, 0 }, LeftShoulder = LEFT_FLUNG.LeftShoulder }), R = R({ -0.6, -0.55, -0.6 }, 0.92, { -0.6, -0.75, 0.25 }) },
		settle = { body = body(SET, { Root = { 0, 6, 0, 0, -0.15, -0.2 }, Waist = { -10, 12, 0 }, Neck = { 0, -8, 0 }, LeftShoulder = LEFT_BALANCE.LeftShoulder }), R = R({ -0.1, -0.5, -0.85 }, 0.75, { -0.3, 0.1, -0.95 }) },
	},
	-- 4: rising slash from a crouch, low left -> high right
	Light4 = {
		antic = { body = body(CROUCH, { Root = { 0, 18, 0, 0, -0.3, 0 }, Waist = { -15, 38, 0 }, Neck = { 10, -30, 0 }, LeftShoulder = { 20, 0, -45 } }), R = R({ -0.45, -0.75, -0.5 }, 0.8, { -0.6, -0.55, 0.55 }) },
		coil = { body = body(CROUCH, { Root = { 0, 24, 0, 0, -0.42, 0.05 }, Waist = { -22, 48, 0 }, Neck = { 15, -40, 0 }, LeftShoulder = { 10, 0, -50 } }), R = R({ -0.5, -0.8, -0.35 }, 0.8, { -0.5, -0.65, 0.6 }) },
		contact = { body = body(LUNGE_R, { Root = { 0, -5, 0, 0, -0.05, -0.42 }, Waist = { 8, -8, 0 }, Neck = { 0, 8, 0 }, LeftShoulder = { 30, 0, -50 } }), R = R({ 0.15, 0.15, -1 }, 0.97, { 0.5, 0.6, -0.6 }) },
		follow = { body = body(SET, { Root = { 0, -14, 0, 0, 0.15, -0.32 }, Waist = { 20, -28, 0 }, Neck = { 16, 18, 0 }, LeftShoulder = LEFT_FLUNG.LeftShoulder }), R = R({ 0.6, 0.75, -0.3 }, 0.92, { 0.45, 0.85, 0.3 }, { 1, -0.3, 0.3 }) },
		settle = { body = body(SET, { Root = { 0, -5, 0, 0, 0, -0.12 }, Waist = { 6, -12, 0 }, Neck = { 4, 6, 0 }, LeftShoulder = LEFT_BALANCE.LeftShoulder }), R = R({ 0.3, 0.05, -0.9 }, 0.75, { 0.2, 0.55, -0.8 }) },
	},
	-- 5 (finisher): two-handed lunging thrust
	Light5 = {
		antic = { body = body(LUNGE_R, { Root = { 0, -22, 0, 0, -0.18, 0.3 }, Waist = { 6, -40, 0 }, Neck = { 0, 38, 0 } }), R = R({ 0.55, -0.35, 0.45 }, 0.6, { -0.05, 0.1, -1 }), L = "grip" },
		coil = { body = body(LUNGE_R, { Root = { 0, -28, 0, 0, -0.3, 0.42 }, Waist = { 12, -55, 0 }, Neck = { 0, 50, 0 } }), R = R({ 0.6, -0.3, 0.6 }, 0.55, { -0.05, 0.05, -1 }), L = "grip" },
		contact = { body = body(DEEP_LUNGE, { Root = { 0, 6, 0, 0, -0.5, -1.0 }, Waist = { -20, 12, 0 }, Neck = { -5, -12, 0 } }), R = R({ 0, 0, -1 }, 1, { 0, 0, -1 }), L = "grip" },
		follow = { body = body(DEEP_LUNGE, { Root = { 0, 10, 0, 0, -0.55, -1.12 }, Waist = { -26, 16, 0 }, Neck = { -8, -14, 0 } }), R = R({ 0, -0.05, -1 }, 1, { 0, -0.12, -1 }), L = "grip" },
		settle = { body = body(LUNGE_L, { Root = { 0, 6, 0, 0, -0.28, -0.55 }, Waist = { -10, 8, 0 }, Neck = { 0, -6, 0 } }), R = R({ 0.2, -0.4, -0.85 }, 0.75, { 0, 0.15, -1 }), L = "grip" },
	},
	-- Heavy: two-handed rising wind-up, then a diving overhead slam
	Heavy = {
		antic = { body = body(SET, { Root = { 0, 0, 0, 0, 0.1, 0.25 }, Waist = { 15, -10, 0 }, Neck = { 12, 6, 0 } }), R = R({ 0.3, 0.9, 0.25 }, 0.85, { 0, 0.35, 1 }, { 1, 0, 0.2 }), L = "grip" },
		coil = { body = body(SET, { Root = { 0, 0, 0, 0, 0.18, 0.35 }, Waist = { 25, -10, 0 }, Neck = { 18, 6, 0 } }), R = R({ 0.25, 0.95, 0.35 }, 0.85, { 0, -0.25, 1 }, { 1, 0, 0.2 }), L = "grip" },
		contact = { body = body(DEEP_LUNGE, { Root = { 0, 0, 0, 0, -0.6, -0.9 }, Waist = { -35, 0, 0 }, Neck = { -10, 0, 0 } }), R = R({ 0, 0.15, -1 }, 0.95, { 0, -0.55, -0.85 }), L = "grip" },
		follow = { body = body(DEEP_LUNGE, { Root = { 0, 0, 0, 0, -0.72, -1.0 }, Waist = { -50, 0, 0 }, Neck = { -18, 0, 0 } }), R = R({ 0, -0.6, -0.8 }, 0.9, { 0, -0.95, -0.25 }), L = "grip" },
		settle = { body = body(LUNGE_L, { Root = { 0, 0, 0, 0, -0.35, -0.5 }, Waist = { -20, 0, 0 }, Neck = { -6, 0, 0 } }), R = R({ 0.2, -0.4, -0.85 }, 0.8, { 0, -0.35, -0.95 }), L = "grip" },
	},
	-- Sweep (unparryable): crouching spin-slash
	Sweep = {
		antic = { body = body(CROUCH, { Root = { 0, -32, 0, 0, -0.32, 0 }, Waist = { -10, -75, 0 }, Neck = { 0, 65, 0 }, LeftShoulder = { 40, 0, -40 } }), R = R({ 0.9, -0.2, 0.35 }, 0.85, { 0.5, -0.2, 0.85 }) },
		coil = { body = body(CROUCH, { Root = { 0, -42, 0, 0, -0.45, 0 }, Waist = { -15, -95, 0 }, Neck = { 0, 80, 0 }, LeftShoulder = { 50, 0, -45 } }), R = R({ 0.85, -0.25, 0.5 }, 0.85, { 0.3, -0.2, 1 }) },
		contact = { body = body(CROUCH, { Root = { 0, 28, 0, 0, -0.5, 0 }, Waist = { -20, 18, 0 }, Neck = { 0, -28, 0 }, LeftShoulder = { -20, 0, -60 } }), R = R({ 0, -0.2, -1 }, 1, { -0.7, -0.15, -0.7 }) },
		follow = { body = body(CROUCH, { Root = { 0, 55, 0, 0, -0.5, 0 }, Waist = { -20, 88, 0 }, Neck = { 0, -55, 0 }, LeftShoulder = { -30, 0, -70 } }), R = R({ -0.9, -0.2, -0.3 }, 0.95, { -0.8, -0.1, 0.6 }) },
		settle = { body = body(SET, { Root = { 0, 22, 0, 0, -0.18, 0 }, Waist = { -6, 35, 0 }, Neck = { 0, -22, 0 }, LeftShoulder = LEFT_BALANCE.LeftShoulder }), R = R({ -0.3, -0.45, -0.8 }, 0.75, { -0.4, 0.05, -0.9 }) },
	},
})

-- Low relaxed guard (always on for sword holders): hand by the right hip, blade forward and slightly up.
Poses.Ready = { R = R({ 0.3, -0.8, -0.5 }, 0.72, { -0.15, 0.3, -1 }) } :: Pose
-- Holding defend: two-handed guard, blade across in front of the face.
Poses.Block = { body = body(SET, { Root = { 0, 8, 0, 0, -0.15, 0 }, Waist = { -4, 12, 0 } }), R = R({ 0.3, 0.35, -0.85 }, 0.62, { -1, 0.2, -0.15 }, { 1, -0.5, 0.2 }), L = "grip" } :: Pose
-- Successful parry: sharp outward deflect up and to the left.
Poses.Parry = { body = body(SET, { Root = { 0, -10, 0, 0, -0.1, 0.1 }, Waist = { 8, -25, 0 }, LeftShoulder = { 40, 0, -50 } }), R = R({ 0.2, 0.8, -0.55 }, 0.85, { -0.6, 0.75, -0.25 }) } :: Pose
-- Got parried: sword knocked up and back, body rocked back.
Poses.Recoil = { body = { Root = { 0, -10, 0, 0, 0, 0.35 }, Waist = { 28, -15, 0 }, Neck = { 18, 0, 0 }, LeftShoulder = { 25, 0, -55 }, RightHip = { 20, 0, 0 }, RightKnee = { -25, 0, 0 } }, R = R({ 0.45, 0.85, 0.3 }, 0.85, { 0.3, 0.6, 0.75 }) } :: Pose
-- Took a clean hit: flinch back.
Poses.Flinch = { body = { Root = { 0, 0, 0, 0, 0, 0.25 }, Waist = { 24, 10, 8 }, Neck = { 18, 0, 0 }, LeftShoulder = { 25, 0, -40 } } } :: Pose
-- Posture broken: slumped, sword point dropping to the ground.
Poses.Broken = { body = body(CROUCH, { Root = { 0, 0, 0, 0, -0.35, 0 }, Waist = { -30, 0, 6 }, Neck = { -25, 0, 0 }, LeftShoulder = { -10, 0, -12 }, LeftElbow = { 15, 0, 0 } }), R = R({ 0.3, -0.95, -0.1 }, 0.9, { 0.1, -0.85, -0.5 }) } :: Pose
-- Dash: lean into the move.
Poses.DashForward = { body = { Root = { 0, 0, 0, 0, -0.2, 0 }, Waist = { -28, 0, 0 }, LeftShoulder = { -50, 0, -15 } } } :: Pose
Poses.DashBack = { body = { Root = { 0, 0, 0, 0, -0.15, 0 }, Waist = { 22, 0, 0 }, LeftShoulder = { 40, 0, -25 } } } :: Pose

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
	return LIGHTS[((combo or 1) - 1) % 4 + 1]
end

return Poses
