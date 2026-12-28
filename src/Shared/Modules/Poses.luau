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

-- T-053. Positive balance tips right. Opposite shoulder circles widen near the edge.
local function balance(lean: number, phase: number): { [string]: CFrame }
	local roll = math.rad(-10 * lean)
	local radius = math.rad(44) * math.clamp((math.abs(lean) - 0.65) / 0.35, 0, 1)
	local swing = radius * math.sin(phase)
	local lift = radius * math.cos(phase)
	local angles = CFrame.Angles
	local hip = angles(math.rad(9), 0, -roll)
	local knee = angles(math.rad(-18), 0, 0)
	local ankle = angles(math.rad(9), 0, 0)
	local elbow = angles(math.rad(12), 0, 0)
	return {
		Root = CFrame.new(0.09 * lean, -0.06, 0) * angles(0, 0, roll),
		Waist = angles(math.rad(-6), 0, 1.6 * roll),
		Neck = angles(math.rad(5), 0, -1.8 * roll),
		RightShoulder = angles(0, swing, math.rad(82) + lift - roll),
		LeftShoulder = angles(0, swing, math.rad(-82) + lift - roll),
		RightElbow = elbow, LeftElbow = elbow,
		RightHip = hip, LeftHip = hip,
		RightKnee = knee, LeftKnee = knee,
		RightAnkle = ankle, LeftAnkle = ankle,
	}
end

local Poses = { balance = balance }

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

-- Whole-body motion (from studying fluid Roblox sword combat frame by frame):
--   * the WHOLE body pivots on each hit (Root yaw 40-70 deg, legs included), not just the waist
--   * height changes: crouch, hop, dive (Root move Y / pitch)
--   * each combo hit ENDS where the next one begins (no return to guard), so chains flow
local TUCK = { RightHip = { 70, 0, 0 }, RightKnee = { -95, 0, 0 }, LeftHip = { 55, 0, 0 }, LeftKnee = { -85, 0, 0 } }
-- Knee raised to load momentum (wind-up), then stomped down into the lunge on contact.
local KNEE_UP_L = { LeftHip = { 75, 0, -5 }, LeftKnee = { -95, 0, 0 }, RightHip = { -8, 0, 4 }, RightKnee = { -22, 0, 0 } }
local KNEE_UP_R = { RightHip = { 75, 0, 5 }, RightKnee = { -95, 0, 0 }, LeftHip = { -8, 0, -4 }, LeftKnee = { -22, 0, 0 } }

Poses.Attacks = table.freeze({
	-- 1: flat slash right -> left, whole body pivots through; ends turned left (sets up the backhand)
	Light1 = {
		antic = { body = body(SET, { Root = { 0, -35, 0 }, Waist = { 0, -15, 0 }, Neck = { 0, 32, 0 }, LeftShoulder = { 35, 0, -25 }, LeftElbow = { 40, 0, 0 } }), R = R({ 0.85, 0.15, 0.4 }, 0.75, { 0.4, 0.1, 0.95 }) },
		coil = { body = body(KNEE_UP_L, { Root = { 0, -50, 0, 0, 0.1, 0.15 }, Waist = { 0, -20, 0 }, Neck = { 0, 45, 0 }, LeftShoulder = { 45, 0, -30 }, LeftElbow = { 45, 0, 0 } }), R = R({ 0.8, 0.2, 0.55 }, 0.7, { 0.2, 0.15, 1 }) },
		contact = { body = body(LUNGE_L, { Root = { 0, 10, 0, 0, -0.25, -0.5 }, Waist = { -8, 10, 0 }, Neck = { 0, -10, 0 }, LeftShoulder = { -10, 0, -35 } }), R = R({ 0.2, 0.0, -1 }, 0.97, { -0.65, 0, -0.75 }) },
		follow = { body = body(LUNGE_L, { Root = { 0, 55, 0, 0, -0.3, -0.65 }, Waist = { -10, 25, 0 }, Neck = { 0, -45, 0 }, LeftShoulder = LEFT_FLUNG.LeftShoulder }), R = R({ -0.8, -0.05, -0.55 }, 0.95, { -0.85, -0.1, 0.5 }) },
		settle = { body = body(SET, { Root = { 0, 40, 0, 0, -0.2, -0.4 }, Waist = { -5, 15, 0 }, Neck = { 0, -30, 0 }, LeftShoulder = LEFT_BALANCE.LeftShoulder }), R = R({ -0.6, -0.3, -0.7 }, 0.85, { -0.7, 0, 0.3 }) },
	},
	-- 2: backhand left -> right; ends with the sword rising to the high right (sets up the chop)
	Light2 = {
		antic = { body = body(SET, { Root = { 0, 45, 0 }, Waist = { 0, 18, 0 }, Neck = { 0, -35, 0 }, LeftShoulder = { 10, 0, -40 } }), R = R({ -0.6, 0.3, -0.45 }, 0.55, { -0.5, 0.2, 0.85 }, { 0.6, -0.6, 0.3 }) },
		coil = { body = body(KNEE_UP_R, { Root = { 0, 55, 0, 0, 0.1, 0.15 }, Waist = { 0, 22, 0 }, Neck = { 0, -45, 0 }, LeftShoulder = { 0, 0, -50 } }), R = R({ -0.65, 0.35, -0.3 }, 0.5, { -0.3, 0.25, 1 }, { 0.7, -0.5, 0.3 }) },
		contact = { body = body(LUNGE_R, { Root = { 0, -10, 0, 0, -0.25, -0.5 }, Waist = { -8, -10, 0 }, Neck = { 0, 8, 0 }, LeftShoulder = { 30, 0, -25 } }), R = R({ 0.1, 0.05, -1 }, 0.97, { 0.65, 0, -0.75 }) },
		follow = { body = body(LUNGE_R, { Root = { 0, -55, 0, 0, -0.3, -0.65 }, Waist = { -10, -25, 0 }, Neck = { 0, 45, 0 }, LeftShoulder = { 40, 0, -20 } }), R = R({ 0.85, 0.05, -0.45 }, 0.95, { 0.85, -0.05, 0.5 }) },
		settle = { body = body(SET, { Root = { 0, -35, 0, 0, -0.1, -0.35 }, Waist = { -2, -12, 0 }, Neck = { 0, 30, 0 }, LeftShoulder = LEFT_BALANCE.LeftShoulder }), R = R({ 0.65, 0.5, 0.1 }, 0.8, { 0.35, 0.6, 0.65 }, { 1, -0.3, 0.3 }) },
	},
	-- 3: overhead diagonal chop, high right -> low left; ends low left in a crouch (sets up the riser)
	Light3 = {
		antic = { body = body(SET, { Root = { 0, -30, 0, 0, 0.05, 0.1 }, Waist = { 12, -15, 0 }, Neck = { -5, 25, 0 }, LeftShoulder = { 30, 0, -30 } }), R = R({ 0.45, 0.85, 0.15 }, 0.8, { 0.3, 0.3, 0.9 }, { 1, 0, 0.3 }) },
		coil = { body = body(KNEE_UP_L, { Root = { 0, -40, 0, 0, 0.12, 0.15 }, Waist = { 18, -18, 0 }, Neck = { -8, 35, 0 }, LeftShoulder = { 40, 0, -35 } }), R = R({ 0.4, 0.9, 0.25 }, 0.8, { 0.25, -0.3, 1 }, { 1, 0, 0.3 }) },
		contact = { body = body(LUNGE_L, { Root = { 0, 10, 0, 0, -0.35, -0.55 }, Waist = { -22, 8, 0 }, Neck = { 5, -10, 0 }, LeftShoulder = { -10, 0, -40 } }), R = R({ 0.05, 0.25, -1 }, 0.97, { -0.45, -0.55, -0.7 }) },
		follow = { body = body(LUNGE_L, { Root = { 0, 45, 0, 0, -0.5, -0.7 }, Waist = { -32, 15, 0 }, Neck = { 10, -30, 0 }, LeftShoulder = LEFT_FLUNG.LeftShoulder }), R = R({ -0.6, -0.6, -0.5 }, 0.93, { -0.6, -0.75, 0.25 }) },
		settle = { body = body(CROUCH, { Root = { 0, 35, 0, 0, -0.4, -0.5 }, Waist = { -22, 12, 0 }, Neck = { 10, -25, 0 }, LeftShoulder = { 20, 0, -45 } }), R = R({ -0.55, -0.75, -0.35 }, 0.85, { -0.6, -0.6, 0.5 }) },
	},
	-- 4: rising slash from a crouch, springs up off the ground; ends pulled back at the right hip (sets up the thrust)
	Light4 = {
		antic = { body = body(CROUCH, { Root = { 0, 40, 0, 0, -0.42, 0 }, Waist = { -18, 15, 0 }, Neck = { 10, -35, 0 }, LeftShoulder = { 20, 0, -45 } }), R = R({ -0.5, -0.75, -0.45 }, 0.8, { -0.6, -0.6, 0.55 }) },
		coil = { body = body(CROUCH, { Root = { 0, 50, 0, 0, -0.52, 0.05 }, Waist = { -24, 18, 0 }, Neck = { 15, -42, 0 }, LeftShoulder = { 10, 0, -50 } }), R = R({ -0.55, -0.8, -0.3 }, 0.8, { -0.5, -0.65, 0.6 }) },
		contact = { body = body(LUNGE_R, { Root = { 0, -10, 0, 0, 0, -0.5 }, Waist = { 10, -8, 0 }, Neck = { 0, 8, 0 }, LeftShoulder = { 30, 0, -50 } }), R = R({ 0.15, 0.15, -1 }, 0.97, { 0.5, 0.6, -0.6 }) },
		follow = { body = body(TUCK, { Root = { 0, -45, 0, 0, 0.6, -0.5 }, Waist = { 22, -15, 0 }, Neck = { 18, 20, 0 }, LeftShoulder = LEFT_FLUNG.LeftShoulder }), R = R({ 0.6, 0.75, -0.3 }, 0.93, { 0.45, 0.85, 0.3 }, { 1, -0.3, 0.3 }) },
		settle = { body = body(SET, { Root = { 0, -30, 0, 0, 0.05, -0.3 }, Waist = { 8, -8, 0 }, Neck = { 0, 25, 0 }, LeftShoulder = { 60, -20, 0 } }), R = R({ 0.6, -0.2, 0.55 }, 0.65, { -0.1, 0.1, -1 }) },
	},
	-- 5 (finisher): side-on two-handed lunging thrust
	Light5 = {
		antic = { body = body(LUNGE_R, { Root = { 0, -50, 0, 0, -0.2, 0.3 }, Waist = { 5, -10, 0 }, Neck = { 0, 45, 0 } }), R = R({ 0.55, -0.35, 0.45 }, 0.6, { -0.05, 0.1, -1 }), L = "grip" },
		coil = { body = body(KNEE_UP_L, { Root = { 0, -65, 0, 0, 0.05, 0.4 }, Waist = { 10, -15, 0 }, Neck = { 0, 58, 0 } }), R = R({ 0.6, -0.3, 0.6 }, 0.55, { -0.05, 0.05, -1 }), L = "grip" },
		contact = { body = body(DEEP_LUNGE, { Root = { 0, -30, 0, 0, -0.55, -1.2 }, Waist = { -15, 0, 0 }, Neck = { -5, 25, 0 } }), R = R({ 0, 0, -1 }, 1, { 0, 0, -1 }), L = "grip" },
		follow = { body = body(DEEP_LUNGE, { Root = { 0, -25, 0, 0, -0.62, -1.35 }, Waist = { -22, 0, 0 }, Neck = { -8, 22, 0 } }), R = R({ 0, -0.05, -1 }, 1, { 0, -0.12, -1 }), L = "grip" },
		settle = { body = body(LUNGE_L, { Root = { 0, -10, 0, 0, -0.3, -0.6 }, Waist = { -8, 0, 0 }, Neck = { 0, 8, 0 } }), R = R({ 0.2, -0.4, -0.85 }, 0.75, { 0, 0.15, -1 }), L = "grip" },
	},
	-- Heavy: crouch, LEAP up with the sword raised two-handed, then a diving slam
	Heavy = {
		antic = { body = body(CROUCH, { Root = { 0, -20, 0, 0, -0.5, 0.2 }, Waist = { -12, -10, 0 }, Neck = { 10, 10, 0 } }), R = R({ 0.5, -0.3, 0.5 }, 0.7, { 0.2, 0.3, 0.95 }), L = "grip" },
		coil = { body = body(TUCK, { Root = { 0, -10, 0, 0, 1.2, 0 }, Waist = { 20, -5, 0 }, Neck = { 15, 0, 0 } }), R = R({ 0.25, 0.95, 0.3 }, 0.85, { 0, -0.25, 1 }, { 1, 0, 0.2 }), L = "grip" },
		contact = { body = body(DEEP_LUNGE, { Root = { -22, 0, 0, 0, -0.3, -1.0 }, Waist = { -28, 0, 0 }, Neck = { -10, 0, 0 } }), R = R({ 0, 0.1, -1 }, 0.95, { 0, -0.55, -0.85 }), L = "grip" },
		follow = { body = body(DEEP_LUNGE, { Root = { -30, 0, 0, 0, -0.42, -1.2 }, Waist = { -32, 0, 0 }, Neck = { -15, 0, 0 } }), R = R({ 0, -0.45, -0.9 }, 0.9, { 0, -0.85, -0.5 }), L = "grip" },
		settle = { body = body(LUNGE_L, { Root = { -10, 0, 0, 0, -0.35, -0.6 }, Waist = { -15, 0, 0 }, Neck = { -6, 0, 0 } }), R = R({ 0.2, -0.4, -0.85 }, 0.8, { 0, -0.35, -0.95 }), L = "grip" },
	},
	-- Sweep (unparryable): crouching full spin-slash (~180 deg of body rotation)
	Sweep = {
		antic = { body = body(CROUCH, { Root = { 0, -70, 0, 0, -0.35, 0 }, Waist = { -10, -20, 0 }, Neck = { 0, 60, 0 }, LeftShoulder = { 40, 0, -40 } }), R = R({ 0.9, -0.2, 0.35 }, 0.85, { 0.5, -0.2, 0.85 }) },
		coil = { body = body(CROUCH, { Root = { 0, -100, 0, 0, -0.5, 0 }, Waist = { -15, -25, 0 }, Neck = { 0, 80, 0 }, LeftShoulder = { 50, 0, -45 } }), R = R({ 0.85, -0.25, 0.5 }, 0.85, { 0.3, -0.2, 1 }) },
		contact = { body = body(CROUCH, { Root = { 0, 10, 0, 0, -0.55, 0 }, Waist = { -20, 10, 0 }, Neck = { 0, -20, 0 }, LeftShoulder = { -20, 0, -60 } }), R = R({ 0, -0.2, -1 }, 1, { -0.7, -0.15, -0.7 }) },
		follow = { body = body(CROUCH, { Root = { 0, 80, 0, 0, -0.55, 0 }, Waist = { -20, 20, 0 }, Neck = { 0, -55, 0 }, LeftShoulder = { -30, 0, -70 } }), R = R({ -0.9, -0.2, -0.3 }, 0.95, { -0.8, -0.1, 0.6 }) },
		settle = { body = body(SET, { Root = { 0, 45, 0, 0, -0.2, 0 }, Waist = { -6, 10, 0 }, Neck = { 0, -30, 0 }, LeftShoulder = LEFT_BALANCE.LeftShoulder }), R = R({ -0.3, -0.45, -0.8 }, 0.75, { -0.4, 0.05, -0.9 }) },
	},
})

-- Combat stance (always on for sword holders, under everything): side-on, feet wide and staggered
-- (left foot forward), knees bent, hips low, chest turned back toward the target, free hand up.
-- Sword hand low by the right hip, long blade angled forward-right and down (relaxed low guard).
-- Idle stance offsets layered ON TOP of the idle clip while standing still (clip mode). Shift lock keeps the
-- root facing the camera; this turns the body ~25 deg toward the sword side with a staggered, slightly wide stance.
-- Applied multiplicatively (joint-local), so keep values small-ish.
Poses.IdleStanceOffset = {
	Root = { 0, -25, 0, 0, -0.08, 0 },
	LeftHip = { 14, 0, -11 }, -- feet about shoulder width apart
	RightHip = { -14, 0, 13 },
	LeftKnee = { -8, 0, 0 },
	RightKnee = { -6, 0, 0 },
	LeftShoulder = { 0, 0, -10 },
}

Poses.Ready = {
	body = {
		Root = { 0, -28, 0, 0, -0.38, 0 },
		Waist = { 6, 16, 0 },
		Neck = { 0, 12, 0 },
		LeftHip = { 32, 0, -10 },
		LeftKnee = { -38, 0, 0 },
		RightHip = { -22, 0, 12 },
		RightKnee = { -32, 0, 0 },
		LeftShoulder = { 30, 0, -22 },
		LeftElbow = { 40, 0, 0 },
	},
	-- one-handed low guard: hand at hip height held out from the leg, elbow nearly straight,
	-- blade pointing forward-right and RISING ~30 deg so the tip sits out in front around chest/head height
	R = R({ 0.38, -0.88, -0.22 }, 0.9, { 0.35, 0.5, -0.8 }),
} :: Pose
-- Holding defend: the arms of the two-handed guard (GUARD in AnimController), where a parry or a stagger starts from.
Poses.Block = { body = body(CROUCH, { Root = { 0, 40, 0, 0, -0.4, 0 }, Waist = { -14, -35, 0 } }), R = R({ -0.87, -0.24, -0.43 }, 0.81, { -0.62, 0.78, -0.06 }, { 0.52, -0.82, 0.25 }), L = "grip" } :: Pose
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
