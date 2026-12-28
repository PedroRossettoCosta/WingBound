--!strict
-- Procedural combat animation for every fighter on screen (you, other players, NPCs).
--
-- * Sword arm is driven by IK (Shared/Modules/ArmIK): poses give a hand path + blade direction, and
--   keys are blended in polar form around the shoulder, so the blade travels in real arcs.
-- * Left hand can join the handle ("grip") for two-handed moves.
-- * Body (hips, torso, head, legs, free left arm) uses joint rotations from Shared/Modules/Poses.
-- * Attacks are timed off the SERVER clock (Windup event carries the server start time): the contact
--   key lands exactly when the server resolves the hit.
--
-- Attack timeline (W = windup, R = recovery), easing per segment:
--   0 -> 0.5W antic (out-sine, fades in) | -> 0.82W coil (in-out sine, slow hold + glint tell)
--   -> W contact (in-quad, very fast) | -> W+0.18R follow (out-cubic overshoot, trail on)
--   -> W+0.55R settle (in-out sine) | -> W+R fade back to guard
-- Extras: 60 ms hit-stop, overlap springs on secondary joints, physical lunge for your own attacks.
-- Layers each frame: Ready (low guard) -> Block -> Broken -> Action.
-- Written in PreSimulation (after the Animator), so ours win.

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Modules = Shared:WaitForChild("Modules")
local Config = require(Shared:WaitForChild("Config"))
local Net = require(Modules:WaitForChild("Net"))
local Poses = require(Modules:WaitForChild("Poses"))
local AnimClips = require(Modules:WaitForChild("AnimClips"))

-- Real animation clips (AnimClips) drive the body; the procedural pose system below is the fallback
-- and still provides timing for trail, glint, hit-stop and lunges.
local USE_CLIPS = true
local IDLE_OFFSET_POSE = { body = Poses.IdleStanceOffset } :: any
local ArmIK = require(Modules:WaitForChild("ArmIK"))
local MocapPlayer = require(Modules:WaitForChild("MocapPlayer"))
local SwordSets = require(Modules:WaitForChild("SwordSets"))
local FootLock = require(Modules:WaitForChild("FootLock"))
local InputController = require(script.Parent:WaitForChild("InputController"))

-- TEST (2026-11-29): retargeted mocap (TC Sword pack, via Unreal) drives sword fighters: idle, run and the
-- attack combo (each hit = one strike of the combo clip, timed to the server windup/recovery). Block, hit
-- reactions, parry and dash still use the clip/IK path below. Set false to go back.
local USE_MOCAP = true
-- idle: Cosindra MotionSmith AI clip from the user's idle description (old: "TCSwordIdle")
-- walkFwd / walkLeft: Cosindra AI walks (sword out, not sprinting); right = walkLeft mirrored; sprint = run
local MOCAP_SET = {
	idle = "CosindraIdle",
	run = "TCSwordRun",
	combo = "TCSwordCombo",
	walkFwd = "CosindraWalkFwd",
	walkLeft = "CosindraWalkLeft",
}
local MOCAP_WALK_SPEED = 2.3 -- studs/s the walk clips were captured at (game walk is 16: they play faster, capped)
local MOCAP_WALK_MAX_RATE = 4.0
local MOCAP_WALK_STRIDE = 1.45 -- leg swing at the hips scaled up: R15 legs are short, so the steps cover more ground
-- false: walking keeps the idle stance and the feet step procedurally (FootLock.step), no sliding in any
-- direction. true: the Cosindra walk clips (CosindraWalkFwd/Left) with foot locking.
local USE_WALK_CLIPS = false
local MOCAP_EDGE_MIN_SPEED = 6 -- studs/s of tip motion before the edge starts turning into the swing
local MOCAP_EDGE_FOLLOW = 45 -- how quickly the edge turns to lead the swing
-- travel direction of each walk clip relative to its hips (measured from the clips' root motion, + = right)
local MOCAP_WALK_HEADINGS = { fwd = math.rad(34), left = math.rad(-54) }
-- Presentation only. Phase fractions map to source seconds, with the blade or limb
-- crossing the target at the existing server hit, rather than at peak tip speed.
type Curve = { { number } }
type Timing = { wind: Curve, rec: Curve }
local FIST_TIMING: { [string]: Timing } = {
	UnarmedJabR = { wind = { {0, 0}, {0.55, 0.22}, {0.70, 0.27}, {1, 0.40} }, rec = { {0, 0.40}, {0.15, 0.43}, {0.5, 0.54}, {1, 0.84} } },
	UnarmedCrossL = { wind = { {0, 0}, {0.50, 0.20}, {0.66, 0.27}, {1, 0.47} }, rec = { {0, 0.47}, {0.5, 0.535}, {1, 0.84} } },
	UnarmedKickR = { wind = { {0, 0}, {0.55, 0.20}, {1, 0.37} }, rec = { {0, 0.37}, {0.25, 0.47}, {0.5, 0.73}, {1, 0.89} } },
	UnarmedCharged = { wind = { {0, 0}, {0.22, 0.30}, {0.72, 0.85}, {0.88, 1.00}, {1, 1.13} }, rec = { {0, 1.13}, {0.2, 1.20}, {1, 1.83} } },
}

local _missingClips: { [string]: boolean } = {}

local function curveAt(curve: Curve, u: number, start: number?): number
	for i = 2, #curve do
		local a, b = curve[i - 1], curve[i]
		if u <= b[1] then
			-- a chained start may have drifted past the second key: never play backwards to it
			local t = if i == 2 and start then math.min(start, b[2]) else a[2]
			return t + (b[2] - t) * math.clamp((u - a[1]) / (b[1] - a[1]), 0, 1)
		end
	end
	return curve[#curve][2]
end

local function attackTime(timing: Timing, elapsed: number, w: number, r: number, start: number?): number
	return if elapsed < w then curveAt(timing.wind, elapsed / w, start)
		else curveAt(timing.rec, (elapsed - w) / r, nil)
end

-- Fists (no sword in hand): two clip sets, picked by Config.Combat.FIST_SET.
--   Template: Unreal Third Person template unarmed mocap (MM_Attack_01/02/03, MM_ChargedAttack), the first
--             version; strikes at the speed peak (`retarget.py --unarmed --in-place --strike-at-peak`).
--   Motifect: Motifect Combat Motion Pack (AI-made, Fab), via tools/blender/export_fbx_clips.py.
-- Both share the IK block guard and the Motifect parry / hit reactions below.
local FIST_SETS = {
	Template = {
		light = { "UnarmedJabR", "UnarmedCrossL", "UnarmedKickR" },
		heavy = "UnarmedCharged",
		rate = 1.6, -- real mocap, fast strikes
	},
	Motifect = {
		light = { "MfCrossLeft", "MfCrossRight", "MfHookLeft", "MfRoundhouseKickLeft" },
		heavy = "MfSpinningKick",
		rate = 2.2, -- AI clips with slow strikes: played faster
	},
}
local FIST_CLIPS = FIST_SETS[Config.Combat.FIST_SET] or FIST_SETS.Template
-- Block guard: built by arm IK (the Motifect high block threw both arms over the head). Boxing guard: fists at
-- chin height in front of the face, lead (left) hand a bit further out, thumbs up, elbows down and tucked.
-- UpperTorso space: +X right, +Y up, -Z forward.
local FIST_GUARD = {
	right = Vector3.new(0.3, 1.0, -0.85),
	left = Vector3.new(-0.35, 1.1, -1.1),
	thumb = Vector3.new(0, 1, 0.25).Unit, -- the hand's -Z (where a sword blade would come out of the fist)
	poleRight = Vector3.new(0.35, -1, 0.15).Unit,
	poleLeft = Vector3.new(-0.35, -1, 0.15).Unit,
	lean = math.rad(8), -- upper body tips forward a little behind the fists
}
-- reactions (transient actions by their clip key): play the clip's active window over the transient's duration
local FIST_REACTIONS: { [string]: { clip: string, from: number, to: number } } = {
	Parry = { clip = "MfParryRight", from = 0.40, to = 1.53 },
	Hit = { clip = "MfHitReactFace", from = 0.17, to = 1.2 },
}
-- Unarmed locomotion (no sword in hand): Quaternius Universal Animation Library (CC0), exported with
-- tools/blender/export_fbx_clips.py + retarget.py --in-place. Replaces the default Roblox idle/walk/run.
-- Clip speeds measured from the root-motion version (studs/s at 1x): playback is matched to the real speed.
local LOCO = {
	idle = "QIdle",
	walk = { clip = "QWalk", speed = 2.33 },
	jog = { clip = "QJog", speed = 12.8 },
	sprint = { clip = "QSprint", speed = 19.7 },
	walkBelow = 5, -- studs/s: slower than this uses the walk clip (blocking, stunned)
	fade = 0.15, -- weight fade in/out over the Roblox animations (air, swimming, climbing)
	blendSpeed = 8, -- how fast the idle/walk/jog/sprint weights follow
	maxHipYaw = math.rad(70), -- moving sideways in shift lock: legs turn this far, the torso turns back
	torsoCalm = 0.4, -- the Quaternius jog/sprint hunch hard on R15 proportions: pull the waist/neck this much toward the idle
	minRate = 0.6,
	maxRate = 1.8,
}
local LOCO_STATES: { [Enum.HumanoidStateType]: boolean } = {
	[Enum.HumanoidStateType.Running] = true,
	[Enum.HumanoidStateType.RunningNoPhysics] = true,
	[Enum.HumanoidStateType.Landed] = true,
}
local FIST_PLAY_RATE = FIST_CLIPS.rate -- the clip plays at most this fast into / out of the strike
local FIST_FADE_IN = 0.08 -- seconds, into a punch (and between punches)
local FIST_FADE_OUT = 0.25 -- seconds, back to the normal Roblox idle/walk
local MOCAP_RUN_SPEED = 10 -- studs/s the run clip was captured at (playback speeds up to match)
-- Sword out, not sprinting: above this speed the legs switch from the side-on stepping stance to the mocap
-- sword run as a jog (2026-12-03: sword walk 9 -> 11.25 studs/s is jogging pace; stepping got frantic at ~7 steps/s
-- with the legs at full stretch). In shift lock the legs turn toward the movement (LOCO.maxHipYaw), torso faces forward.
local SWORD_JOG_FROM = 7.5
local MOCAP_FADE_ATTACK = 0.12 -- crossfade into an attack (from idle or from the previous hit)
local MOCAP_FADE_IDLE = 0.4 -- crossfade back to idle/run after the hold
local MOCAP_LINGER = 0.35 -- hold the end pose of a hit this long, so the next click continues from it
-- Idle stance on top of the idle clip: shift lock squares the root to the camera, so turn the hips toward
-- the sword side (right foot forward, left foot back) and counter-turn torso + head to keep looking ahead.
local MOCAP_STANCE_HIP_YAW = math.rad(70)
local MOCAP_STANCE_TORSO_YAW = math.rad(50) -- net torso turn left after the counter-rotation
local MOCAP_STANCE_HEAD_FIX = math.rad(35)
-- Idle sword arm (IK, replaces the clip's right arm): low one-handed guard from the user's description.
-- Hand: from the right shoulder, in UpperTorso space (+X out, -Y down, -Z forward). Close to the body,
-- hip height, a little forward; elbow mostly straight.
local MOCAP_IDLE_HAND = Vector3.new(0.75, -1.1, -1.05) -- direction from the shoulder: out, down, forward
local MOCAP_IDLE_REACH = 0.97 -- fraction of the arm's reach (works for any avatar size): nearly straight
-- Free (left) arm hangs loose at the side: slightly away from the torso, tiny elbow bend.
local MOCAP_IDLE_LEFT_OUT = math.rad(8)
local MOCAP_IDLE_LEFT_ELBOW = math.rad(10)
local MOCAP_IDLE_BLADE_RISE = math.rad(30) -- blade above horizontal
local MOCAP_IDLE_BLADE_RIGHT = math.rad(20) -- blade turned to the right of where the character faces
local MOCAP_IDLE_POLE = Vector3.new(0.6, -0.4, 0.5).Unit -- elbow points out and back
-- Same body turn as the idle (hips, torso, head straight ahead), for any clip. headFix undoes a head turn
-- baked into the clip.
local function applyStanceYaw(pose: { [string]: CFrame }, headFix: number, hipFix: number?): { [string]: CFrame }
	local out = table.clone(pose)
	local hip, torso = MOCAP_STANCE_HIP_YAW, MOCAP_STANCE_TORSO_YAW
	if out.Root then
		-- hipFix: extra turn for a clip whose own average hip angle differs (e.g. a mirrored one)
		out.Root = CFrame.Angles(0, hip + (hipFix or 0), 0) * out.Root
	end
	if out.Waist then
		out.Waist = CFrame.Angles(0, torso - hip, 0) * out.Waist
	end
	if out.Neck then
		out.Neck = CFrame.Angles(0, -torso + headFix, 0) * out.Neck
	end
	return out
end

local function applyIdleStance(pose: { [string]: CFrame }, rigR: ArmIK.Rig?, grip: CFrame?): { [string]: CFrame }
	-- the Cosindra idle also turns the head ~35 deg to the right; MOCAP_STANCE_HEAD_FIX brings it back
	local out = applyStanceYaw(pose, MOCAP_STANCE_HEAD_FIX)
	if rigR and grip and out.Root and out.Waist then
		-- blade direction in character space (facing -Z), then into UpperTorso space
		local rise, right = MOCAP_IDLE_BLADE_RISE, MOCAP_IDLE_BLADE_RIGHT
		local bladeChar = Vector3.new(math.sin(right) * math.cos(rise), math.sin(rise), -math.cos(right) * math.cos(rise))
		local toTorso = (out.Root.Rotation * out.Waist.Rotation):Inverse()
		local target = ArmIK.targetFrom(rigR, MOCAP_IDLE_HAND, MOCAP_IDLE_REACH)
		local sR, eR, wR = ArmIK.solve(rigR, target, toTorso * bladeChar, MOCAP_IDLE_POLE)
		-- ArmIK lays the blade along the hand's -Z; the mocap grip has it along grip -Y instead
		local bladeInHand = (grip.Rotation * Vector3.new(0, -1, 0)).Unit
		local fix = CFrame.fromRotationBetweenVectors(bladeInHand, Vector3.new(0, 0, -1))
		out.RightShoulder, out.RightElbow, out.RightWrist = sR, eR, wR * fix
		-- left arm: rest pose is straight down; swing it a little outward (-X) and soften the elbow
		out.LeftShoulder = CFrame.Angles(0, 0, -MOCAP_IDLE_LEFT_OUT)
		out.LeftElbow = CFrame.Angles(MOCAP_IDLE_LEFT_ELBOW, 0, 0)
		out.LeftWrist = CFrame.identity
	end
	return out
end

local NPC_TAG = "CombatNPC"
local KEY_TIMES = { antic = 0.5, coil = 0.82 } -- fractions of windup
local FOLLOW_AT, SETTLE_AT = 0.18, 0.55 -- fractions of recovery
local Impact = Config.Impact
local CombatFX = require(script.Parent:WaitForChild("FXController"))
local BLOCK_BLEND_SPEED = 25
-- Two-handed sword guard (holding block with the sword out), one for every style and for NPCs: both fists on the handle
-- in front of the chest, blade across the body with the tip above the left shoulder, hips low, right foot forward.
-- Everything is measured on the avatar, so it fits every size. tools/mocap/check_guard.py has the same numbers.
local GUARD = {
	hips = math.rad(40), chest = math.rad(5), -- turned to the left
	lean = math.rad(14), -- chest into the blow
	head = math.rad(2),
	drop = 0.27, -- hips lowered, in leg lengths
	right = { x = 0.42, z = -0.36, toes = math.rad(-24) }, -- feet, in leg lengths
	left = { x = -0.46, z = 0.34, toes = math.rad(48) },
	grip = Vector3.new(0, -0.28, -0.72), -- right fist from the middle between the shoulders, in arm lengths
	arm = 1.7, lift = 0.5, -- arms shorter than this hold the sword higher: its pommel is always as long
	hold = 0.95, -- the left arm never stretches further than this
	along = 0.6, -- studs between the fists
	blade = Vector3.new(-0.62, 0.78, -0.06).Unit, -- character space
	poleRight = Vector3.new(0.6, -1, 0.1).Unit,
	poleLeft = Vector3.new(-0.6, -1, 0.1).Unit,
	breath = math.rad(1),
}
-- How each style holds the sword while standing and moving (SwordSets: carry). The legs of the run stay; the arm that
-- carries is ours, so the blade keeps its place on the body instead of swinging with the stride.
type Carry = {
	hips: number, chest: number, lean: number, head: number, drop: number, right: FootLock.FootSpot, left: FootLock.FootSpot, -- standing, as in GUARD
	fist: Vector3, -- right fist from the right shoulder, in arm lengths (chest space)
	blade: Vector3?, -- where it points (character space); nil = it rests on the shoulder
	pole: Vector3, -- elbow
	both: boolean?, -- the left fist joins the handle
	freeArm: CFrame, freeElbow: CFrame, -- left arm while standing
}
local CARRY: { [string]: Carry } = {
	-- Tempest: resting on the right shoulder, elbow low
	Shoulder = {
		hips = math.rad(38), chest = math.rad(14), lean = math.rad(4), head = math.rad(2), drop = 0.13,
		right = { x = 0.34, z = -0.26, toes = math.rad(-14) }, left = { x = -0.36, z = 0.24, toes = math.rad(48) },
		fist = Vector3.new(-0.08, 0.02, -0.60), pole = Vector3.new(0.5, -1, -0.1).Unit,
		freeArm = CFrame.Angles(math.rad(4), 0, math.rad(-12)), freeElbow = CFrame.Angles(math.rad(18), 0, 0),
	},
	-- Duelist: low, trailing behind on the right, side-on
	Trail = {
		hips = math.rad(58), chest = math.rad(34), lean = math.rad(9), head = math.rad(2), drop = 0.17,
		right = { x = 0.40, z = -0.28, toes = math.rad(-4) }, left = { x = -0.44, z = 0.26, toes = math.rad(70) },
		fist = Vector3.new(0.52, -0.80, 0.10), blade = Vector3.new(0.38, -0.34, 0.86).Unit, pole = Vector3.new(0.7, -0.2, 0.7).Unit,
		freeArm = CFrame.Angles(math.rad(28), 0, math.rad(-14)), freeElbow = CFrame.Angles(math.rad(40), 0, 0),
	},
	-- Heavy Guard: both hands low, blade low across the front, tip to the left
	Front = {
		hips = math.rad(36), chest = math.rad(-14), lean = math.rad(10), head = math.rad(2), drop = 0.20,
		right = { x = 0.40, z = -0.32, toes = math.rad(-20) }, left = { x = -0.42, z = 0.30, toes = math.rad(46) },
		fist = Vector3.new(-0.67, -0.46, -0.68), blade = Vector3.new(-0.85, -0.34, -0.40).Unit, pole = Vector3.new(0.7, -0.2, 0.8).Unit, both = true,
		freeArm = CFrame.Angles(math.rad(20), 0, math.rad(-8)), freeElbow = CFrame.Angles(math.rad(25), 0, 0),
	},
	-- Classic: one hand, arm hanging, tip low to the side
	Side = {
		hips = math.rad(44), chest = math.rad(20), lean = math.rad(5), head = math.rad(2), drop = 0.13,
		right = { x = 0.32, z = -0.26, toes = math.rad(-10) }, left = { x = -0.34, z = 0.24, toes = math.rad(55) },
		fist = Vector3.new(0.66, -0.74, -0.18), blade = Vector3.new(0.54, -0.34, -0.77).Unit, pole = Vector3.new(0.7, -0.3, 0.6).Unit,
		freeArm = CFrame.Angles(0, 0, math.rad(-9)), freeElbow = CFrame.Angles(math.rad(12), 0, 0),
	},
}
local CARRYING = {
	TIP = 5, -- studs from the fist to the tip, with a little to spare
	CLEAR = 0.7, -- studs the tip stays above the ground (the hips sink a little more while walking)
	SWING_FADE = 0.12, -- s from a carry into the first swing: the carries are far from the clips' first frames
	ROLL = math.rad(360), -- how fast the hand may roll around the handle, per second
	HAND = 10, -- how fast the left hand takes and lets go of the handle
}
local HANDOVER = 0.08 -- seconds from the mocap / guard pose into a parry, stagger or hit clip
local ANKLE_SPEED = 14 -- how fast the feet go flat in the guard and back to the animation
local BROKEN_BLEND_SPEED = 10
local WALKING_LOWER_BODY_WEIGHT = 0.45
local STANCE_WALKING_WEIGHT = 0.15 -- legs mostly follow the walk cycle while moving
local function styleTrail(trail: Trail, strong: boolean)
	local width = if strong then Impact.HeavyTrailWidth else Impact.TrailWidth
	local opacity = if strong then Impact.HeavyTrailOpacity else Impact.TrailOpacity
	trail.Lifetime = if strong then Impact.HeavyTrailLifetime else Impact.TrailLifetime
	trail.Color = if strong then Impact.HeavyTrailColor else Impact.TrailColor
	trail.Transparency = NumberSequence.new(1 - opacity, 1)
	trail.WidthScale = NumberSequence.new({
		NumberSequenceKeypoint.new(0, width),
		NumberSequenceKeypoint.new(0.5, Impact.TrailMid * width),
		NumberSequenceKeypoint.new(1, 0),
	})
end
local ATTACK_EXAGGERATION = 1.1 -- body poses of attacks pushed past authored values
local GRIP_HANDLE_OFFSET = 0.5 -- left fist sits this far down the handle from the right fist
local DEFAULT_POLE_R = Vector3.new(0.45, -1, 0.45).Unit
local DEFAULT_POLE_L = Vector3.new(-0.5, -1, 0.3).Unit
local LUNGE_START = 0.6 -- your own lunge runs from 0.6W to W
local LUNGE_STOP_DISTANCE = 3.2 -- don't lunge into someone closer than this
local OVERLAP_SPEED: { [string]: number } = {
	Neck = 16,
	LeftShoulder = 14,
	LeftElbow = 12,
	Waist = 40,
	Root = 30,
	RightHip = 30,
	LeftHip = 30,
	RightKnee = 30,
	LeftKnee = 30,
}
local GLINT_TEXTURE = "rbxasset://textures/particles/sparkles_main.dds"

type CFPose = { [string]: CFrame }
type Arm = { dir: Vector3, reach: number, blade: Vector3, pole: Vector3 }
type Compiled = { body: CFPose, arm: Arm?, grip: number }
type EaseFn = (number) -> number
type Key = { t: number, pose: Compiled, ease: EaseFn }
type Action = {
	kind: "Attack" | "Transient",
	start: number,
	from: Compiled?, -- pose the body was in when this action began (chaining: no snap back to guard)
	fromW: number,
	duration: number,
	keys: { Key }?,
	trailFrom: number,
	trailTo: number,
	pose: Compiled?,
	fadeIn: number,
	hold: number,
	fadeOut: number,
	frozenAt: number?,
	frozenUntil: number,
}
type BalanceLeg = {
	h0: CFrame, h1: CFrame, k0: CFrame, k1: CFrame, a0: CFrame, a1: CFrame,
	thigh: Vector3, shin: Vector3, sole: number, pin: CFrame?,
}
type BalanceGait = {
	r0: CFrame, r1: CFrame, legs: { [string]: BalanceLeg }, ankles: { [string]: Instance },
	last: Vector3, grade: number, baseline: number, cycle: number, air: number, land: number, leading: number,
}

type State = {
	model: Model,
	joints: { [string]: Instance },
	rigR: ArmIK.Rig?,
	rigL: ArmIK.Rig?,
	balanceWeight: number?,
	balanceLean: number?,
	balanceGait: BalanceGait?,
	lastWritten: { [string]: CFrame },
	smoothed: { [string]: CFrame },
	action: Action?,
	blockW: number,
	brokenW: number,
	isNpc: boolean,
	trail: Trail?,
	impact: CombatFX.Reaction?,
	parry: {release: number, attacker: boolean, started: boolean}?,
	lightVariant: number?,
	currentPose: Compiled?, -- last frame's action pose + weight (start point for the next action)
	currentW: number,
	stanceLowerW: number, -- how much the combat stance owns the legs (1 standing, low while walking)
	idleStanceW: number, -- clip mode: angled idle stance on top of the idle clip (standing still only)
}

local AnimController = {}

local _player = Players.LocalPlayer
local _states: { [Model]: State } = {}
local _compiled: { [any]: Compiled } = {}
local _compiledAttack: { [any]: Compiled } = {}

-- ===== math helpers =====

local function clamp01(x: number): number
	return math.clamp(x, 0, 1)
end
local Ease = {
	outSine = function(x: number): number
		return math.sin(clamp01(x) * math.pi / 2)
	end,
	inOutSine = function(x: number): number
		return -(math.cos(math.pi * clamp01(x)) - 1) / 2
	end,
	inQuad = function(x: number): number
		x = clamp01(x)
		return x * x
	end,
	outCubic = function(x: number): number
		x = clamp01(x)
		return 1 - (1 - x) ^ 3
	end,
	smooth = function(x: number): number
		x = clamp01(x)
		return x * x * (3 - 2 * x)
	end,
}

local function vec(t: { number }?): Vector3?
	return if t then Vector3.new(t[1], t[2], t[3]) else nil
end

-- Spherical interpolation between directions (keeps arcs round; handles near-opposite vectors).
local function slerp(a: Vector3, b: Vector3, t: number): Vector3
	local dot = math.clamp(a:Dot(b), -1, 1)
	local angle = math.acos(dot)
	if angle < 1e-3 then
		return a:Lerp(b, t)
	end
	local axis = a:Cross(b)
	if axis.Magnitude < 1e-3 then
		axis = a:Cross(Vector3.yAxis)
		if axis.Magnitude < 1e-3 then
			axis = a:Cross(Vector3.xAxis)
		end
	end
	return CFrame.fromAxisAngle(axis.Unit, angle * t) * a
end

local function blendArm(a: Arm?, b: Arm?, t: number): Arm?
	if not a then
		return if t >= 0.5 then b else nil
	end
	if not b or t <= 0 then
		return a
	end
	return {
		dir = slerp(a.dir, b.dir, t),
		reach = a.reach + (b.reach - a.reach) * t,
		blade = slerp(a.blade, b.blade, t),
		pole = slerp(a.pole, b.pole, t),
	}
end

local function compile(pose: Poses.Pose, scale: number): Compiled
	local bodyCF: CFPose = {}
	if pose.body then
		for joint, v in pose.body do
			local rot = CFrame.Angles(math.rad(v[1] * scale), math.rad(v[2] * scale), math.rad(v[3] * scale))
			bodyCF[joint] = if v[4] then CFrame.new(v[4] * scale, (v[5] or 0) * scale, (v[6] or 0) * scale) * rot else rot
		end
	end
	local arm: Arm? = nil
	if pose.R then
		local spec = pose.R
		arm = {
			dir = (vec(spec.dir) :: Vector3).Unit,
			reach = spec.reach,
			blade = (vec(spec.blade) :: Vector3).Unit,
			pole = (vec(spec.pole) or DEFAULT_POLE_R).Unit,
		}
	end
	return { body = bodyCF, arm = arm, grip = if pose.L == "grip" then 1 else 0 }
end

local function compiled(pose: Poses.Pose): Compiled
	local c = _compiled[pose]
	if not c then
		c = compile(pose, 1)
		_compiled[pose] = c
	end
	return c
end

local function compiledAttack(pose: Poses.Pose): Compiled
	local c = _compiledAttack[pose]
	if not c then
		c = compile(pose, ATTACK_EXAGGERATION)
		_compiledAttack[pose] = c
	end
	return c
end

local function blendCompiled(a: Compiled, b: Compiled, t: number): Compiled
	local body: CFPose = {}
	for joint, cf in a.body do
		body[joint] = cf:Lerp(b.body[joint] or CFrame.identity, t)
	end
	for joint, cf in b.body do
		if not a.body[joint] then
			body[joint] = CFrame.identity:Lerp(cf, t)
		end
	end
	return { body = body, arm = blendArm(a.arm, b.arm, t), grip = a.grip + (b.grip - a.grip) * t }
end

-- ===== sword trail + glint =====

local function setupTrail(model: Model): Trail?
	local sword = model:FindFirstChild("WB_Sword")
	local blade = sword and sword:FindFirstChild("Blade")
	if not blade or not blade:IsA("BasePart") then
		return nil
	end
	local existing = blade:FindFirstChild("WB_Trail")
	if existing and existing:IsA("Trail") then
		return existing
	end
	-- the modelled sword ships its own trail attachments; the placeholder katana gets them made here
	local a0 = blade:FindFirstChild("WB_TrailBase") :: Attachment?
	local a1 = sword:FindFirstChild("WB_TrailTip", true) :: Attachment?
	if not (a0 and a1) then
		local half = blade.Size.Y / 2
		local base = Instance.new("Attachment")
		base.Name = "WB_TrailBase"
		base.Position = Vector3.new(0, half * 0.3, 0)
		base.Parent = blade
		-- trail tip at the very end of the (curved) blade
		local tip = sword:FindFirstChild("BladeTip")
		local tipPart: BasePart = if tip and tip:IsA("BasePart") then tip else blade
		local tipAtt = Instance.new("Attachment")
		tipAtt.Name = "WB_TrailTip"
		tipAtt.Position = Vector3.new(0, -tipPart.Size.Y / 2, 0)
		tipAtt.Parent = tipPart
		a0, a1 = base, tipAtt
	end
	local trail = Instance.new("Trail")
	trail.Name = "WB_Trail"
	trail.Attachment0 = a0
	trail.Attachment1 = a1
	styleTrail(trail, false)
	trail.MinLength = 0.05
	trail.LightEmission = Impact.TrailEmission
	trail.LightInfluence = 0
	trail.Enabled = false
	trail.Parent = blade

	local glint = Instance.new("ParticleEmitter")
	glint.Name = "WB_Glint"
	glint.Texture = GLINT_TEXTURE
	glint.Rate = 0
	glint.Lifetime = NumberRange.new(0.25)
	glint.Speed = NumberRange.new(0)
	glint.Size = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 0.5),
		NumberSequenceKeypoint.new(0.3, Impact.GlintPeak),
		NumberSequenceKeypoint.new(1, 0),
	})
	glint.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0), NumberSequenceKeypoint.new(1, 0.6) })
	glint.Rotation = NumberRange.new(0, 45)
	glint.RotSpeed = NumberRange.new(180)
	glint.LightEmission = Impact.ParryEmission
	glint.LockedToPart = true
	glint.Parent = a1
	return trail
end

local function emitGlint(state: State, unparryable: boolean)
	local trail = state.trail
	local tip = trail and trail.Attachment1
	local glint = tip and tip:FindFirstChild("WB_Glint")
	if glint and glint:IsA("ParticleEmitter") then
		glint.Color = ColorSequence.new(if unparryable then Impact.UnparryableColor else Impact.WindupColor)
		CombatFX.emit(glint, Impact.GlintCount)
	end
end

-- ===== state =====

local function getState(model: Model): State?
	local existing = _states[model]
	if existing then
		return existing
	end
	local joints: { [string]: Instance } = {}
	for _, d in model:GetDescendants() do
		if
			(d:IsA("Motor6D") or d:IsA("AnimationConstraint"))
			and (table.find(Poses.BODY_JOINTS, d.Name) or table.find(Poses.ARM_JOINTS, d.Name))
		then
			joints[d.Name] = d
		end
	end
	if not joints.RightShoulder or not joints.RightElbow or not joints.RightWrist then
		return nil
	end
	local state: State = {
		model = model,
		joints = joints,
		rigR = ArmIK.measure(model, "Right"),
		rigL = ArmIK.measure(model, "Left"),
		lastWritten = {},
		smoothed = {},
		action = nil,
		blockW = 0,
		brokenW = 0,
		isNpc = CollectionService:HasTag(model, NPC_TAG),
		trail = nil,
		currentPose = nil,
		currentW = 0,
		stanceLowerW = 1,
		idleStanceW = 0,
	}
	_states[model] = state
	return state
end

-- ===== real animation clips =====

type ClipPlay = { track: AnimationTrack, data: AnimClips.Clip, action: any }
local _tracks: { [Model]: { [string]: AnimationTrack } } = {}
local _playing: { [Model]: ClipPlay } = {}
local _held: { [Model]: { [string]: { track: AnimationTrack, since: number } } } = {}

local function getTrack(model: Model, key: string, slot: string?): AnimationTrack?
	local cache = _tracks[model]
	if not cache then
		cache = {}
		_tracks[model] = cache
	end
	local cacheKey = key .. (slot or "")
	local existing = cache[cacheKey]
	if existing then
		return existing
	end
	local data = (AnimClips :: any)[key] :: AnimClips.Clip?
	local humanoid = model:FindFirstChildOfClass("Humanoid")
	local animator = humanoid and humanoid:FindFirstChildOfClass("Animator")
	if not data or not animator then
		return nil
	end
	local animation = Instance.new("Animation")
	animation.AnimationId = data.id
	local ok, track = pcall(function()
		return animator:LoadAnimation(animation)
	end)
	if not ok or not track then
		warn(`[AnimController] could not load clip {key}: {track}`)
		return nil
	end
	track.Priority = data.priority or Enum.AnimationPriority.Action4
	track.Looped = data.looped == true
	cache[cacheKey] = track
	return track
end

-- Start a one-shot clip for the model's current action (attack or reaction). Previous one fades out.
local function playClip(model: Model, key: string, action: any)
	if not USE_CLIPS then
		return
	end
	local track = getTrack(model, key)
	local data = (AnimClips :: any)[key] :: AnimClips.Clip?
	if not track or not data then
		return
	end
	local current = _playing[model]
	if current and current.track ~= track then
		current.track:Stop(0.1)
	end
	track:Play(0.06, 1, 0)
	track.TimePosition = data.start
	_playing[model] = { track = track, data = data, action = action }
end

-- Map the action's elapsed time onto the clip: start->strike over the windup, strike->finish over the recovery.
local function updateClip(model: Model, action: any, elapsed: number)
	local play = _playing[model]
	if not play then
		return
	end
	if play.action ~= action then
		play.track:Stop(0.18)
		_playing[model] = nil
		return
	end
	local d = play.data
	local pos
	if action.kind == "Attack" then
		local w, r = action.windup or 0.3, action.recovery or 0.3
		if elapsed < w then
			pos = d.start + (d.strike - d.start) * (elapsed / w)
		else
			pos = d.strike + (d.finish - d.strike) * math.min(1, (elapsed - w) / r)
		end
	else
		pos = d.start + (d.finish - d.start) * math.clamp(elapsed / math.max(action.duration, 0.01), 0, 1)
	end
	play.track.TimePosition = pos
end

-- Held clips (block guard, posture-broken stagger, combat idle): on/off with weight.
local function setHeld(model: Model, key: string, on: boolean, weight: number, time: number?, raiseFrom: number?)
	local held = _held[model]
	if not held then
		held = {}
		_held[model] = held
	end
	local entry = held[key]
	if on then
		if not entry then
			local track = getTrack(model, key, "_held")
			if not track then
				return
			end
			local data = (AnimClips :: any)[key] :: AnimClips.Clip
			track:Play(0.1, weight, if data.looped then 1 else 0)
			entry = { track = track, since = os.clock() }
			held[key] = entry
		end
		entry.track:AdjustWeight(math.max(weight, 0.001), 0.1)
		if time then
			-- raise into the held pose over 0.12 s, then freeze on it
			local k = if raiseFrom then math.min(1, (os.clock() - entry.since) / 0.12) else 1
			entry.track.TimePosition = if raiseFrom then raiseFrom + (time - raiseFrom) * k else time
		end
	elseif entry then
		entry.track:Stop(0.15)
		held[key] = nil
	end
end

local function asModel(instance: Instance?): Model?
	return if instance and instance:IsA("Model") then instance else nil
end

local function startTransient(model: Model?, pose: Poses.Pose, fadeIn: number, hold: number, fadeOut: number, clipKey: string?)
	local state = model and getState(model)
	if not state or not model then
		return
	end
	state.action = {
		kind = "Transient",
		start = os.clock(),
		from = state.currentPose,
		fromW = state.currentW,
		duration = fadeIn + hold + fadeOut,
		keys = nil,
		trailFrom = 0,
		trailTo = 0,
		pose = compiled(pose),
		fadeIn = fadeIn,
		hold = hold,
		fadeOut = fadeOut,
		frozenAt = nil,
		frozenUntil = 0,
	}
	;(state.action :: any).clipKey = clipKey -- fists pick their own reaction clip by this key
	if clipKey then
		playClip(model, clipKey, state.action)
	end
end

local function parryStop(model: Model?, attacker: boolean)
	if not model then return end
	local state = getState(model)
	if not state then return end
	state.impact = nil
	if state.trail then
		state.trail.Enabled = false
		state.trail:Clear()
		local tip = state.trail.Attachment1
		local glint = tip and tip:FindFirstChild("WB_Glint")
		if glint and glint:IsA("ParticleEmitter") then glint:Clear() end
	end
	state.parry = {
		release = os.clock() + (if attacker then Impact.ParryAttackerStop else Impact.ParryDefenderStop),
		attacker = attacker, started = false,
	}
end

local function hitStop(model: Model?, duration: number): number
	local state = model and _states[model]
	local action = state and state.action
	if not action or action.kind ~= "Attack" then return os.clock() + duration end
	-- One clock for all defenders struck by this swing.
	if action.frozenAt then return action.frozenUntil end
	local attack = action :: any
	action.frozenAt = Workspace:GetServerTimeNow() - action.start
	action.frozenUntil = os.clock() + duration
	action.start += duration
	attack.stopDuration = duration
	return action.frozenUntil
end

-- First segment of any action: come from wherever the body already was (chained combo hits flow).
local function fromCurrent(action: Action, target: Compiled, k: number): (Compiled, number)
	local from = action.from
	if from and action.fromW > 0.05 then
		return blendCompiled(from, target, k), action.fromW + (1 - action.fromW) * k
	end
	return target, k
end

local function sampleAction(action: Action, serverNow: number, clockNow: number): (Compiled?, number, number)
	if action.kind == "Transient" then
		local e = math.max(0, clockNow - action.start)
		if e >= action.duration then
			return nil, 0, e
		end
		if e < action.fadeIn then
			local pose, weight = fromCurrent(action, action.pose :: Compiled, Ease.outSine(e / action.fadeIn))
			return pose, weight, e
		end
		local weight = if e < action.fadeIn + action.hold
			then 1
			else 1 - Ease.smooth((e - action.fadeIn - action.hold) / action.fadeOut)
		return action.pose, weight, e
	end
	local e = math.max(0, serverNow - action.start)
	if action.frozenAt and clockNow < action.frozenUntil then
		e = action.frozenAt
	end
	local keys = action.keys :: { Key }
	if e >= action.duration then
		return nil, 0, e
	end
	local first = keys[1]
	if e < first.t then
		local pose, weight = fromCurrent(action, first.pose, first.ease(e / first.t))
		return pose, weight, e
	end
	for i = 1, #keys - 1 do
		local a, b = keys[i], keys[i + 1]
		if e < b.t then
			return blendCompiled(a.pose, b.pose, b.ease((e - a.t) / (b.t - a.t))), 1, e
		end
	end
	local last = keys[#keys]
	return last.pose, 1 - Ease.smooth((e - last.t) / (action.duration - last.t)), e
end

-- ===== per frame =====

local startAttack: (model: Model, attackName: string, combo: number?, serverStart: number) -> ()
local applySwordArms: (state: State, actionPose: Compiled?, actionW: number, toTorso: CFrame) -> ()

local function impactOffset(state: State, dt: number): number
	local action = state.action :: any
	-- Two cycles need at least four samples. Skip the nudge on slower frames.
	if Impact.ReducedMotion or not action or not action.stopDuration or dt * 4 > action.stopDuration then return 0 end
	local u = 1 - (action.frozenUntil - os.clock()) / action.stopDuration
	if u <= 0 or u >= 1 then return 0 end
	return 0.04 * math.sin(4 * math.pi * u) * (1 - u)
end

local function writeJoint(state: State, name: string, cf: CFrame)
	local joint = state.joints[name]
	if joint then
		(joint :: any).Transform = cf
		state.lastWritten[name] = cf
	end
end

local function throwArm(state: State, elapsed: number)
	local remaining = Config.Combat.PARRY_STUN - Impact.ParryAttackerStop - elapsed
	local weight = math.clamp(math.min(elapsed / Impact.ParrySnap, remaining / Impact.ParryFade), 0, 1)
	local function turn(name: string, degrees: Vector3)
		local joint = state.joints[name]
		if not joint then return end
		local target = CFrame.Angles(math.rad(degrees.X), math.rad(degrees.Y), math.rad(degrees.Z))
		writeJoint(state, name, (joint :: any).Transform:Lerp(target, weight))
	end
	turn("RightShoulder", Impact.ParryShoulder)
	turn("RightElbow", Impact.ParryElbow)
end

-- The sword's weld while it is in the hand (the server moves it to the back), and how it sits in the fist (HandC0).
local function handGrip(model: Model): (Weld?, CFrame?)
	local sword = model:FindFirstChild("WB_Sword")
	local handle = sword and sword:FindFirstChild("Handle")
	local weld = handle and handle:FindFirstChild("GripWeld")
	local grip = sword and sword:GetAttribute("HandC0")
	if weld and weld:IsA("Weld") and typeof(grip) == "CFrame" and weld.Part0 == model:FindFirstChild("RightHand") then
		return weld, grip
	end
	return nil, nil
end

-- Middle of a hand, seen from its wrist.
local function handCentre(model: Model, side: string): Vector3
	local hand = model:FindFirstChild(side .. "Hand")
	local wrist = hand and hand:FindFirstChild(side .. "WristRigAttachment")
	return if wrist and wrist:IsA("Attachment") then -wrist.Position else Vector3.new(0, -0.13, 0)
end

-- Left arm that closes the left fist around the handle, along studs behind the right fist.
local function leftOnHandle(state: State, sR: CFrame, eR: CFrame, wR: CFrame, along: number, pole: Vector3): (CFrame, CFrame, CFrame)
	local rigR, rigL = state.rigR :: ArmIK.Rig, state.rigL :: ArmIK.Rig
	local hand = (sR * eR * wR).Rotation
	local fist = rigR.shoulder + sR.Rotation * (rigR.u0 + eR.Rotation * rigR.f0) + hand * handCentre(state.model, "Right")
	local blade = hand * Vector3.new(0, 0, -1)
	local goal, centre = fist - blade * along, handCentre(state.model, "Left")
	local sL, eL, wL = ArmIK.solve(rigL, goal, blade, pole)
	for _ = 1, 2 do -- the wrist sits beside the handle: where depends on how the hand turns
		sL, eL, wL = ArmIK.solve(rigL, goal - (sL * eL * wL).Rotation * centre, blade, pole)
	end
	return sL, eL, wL
end

-- Clips bring the left hand near the handle, not onto it (every avatar is built differently). Close it when it is near:
-- the clip's own arm bends a little more or less and swings over, so nothing flips.
local HOLD_FROM, HOLD_TO = 0.45, 0.8 -- studs behind the right fist where the left hand may hold
local HOLD_NEAR, HOLD_FAR = 0.4, 0.7 -- studs from the handle: fully on it / left alone
local HOLD_SPEED = 14 -- how fast it closes and lets go
local function holdHandle(state: State, pose: { [string]: CFrame }, dt: number): { [string]: CFrame }
	local rigR, rigL = state.rigR, state.rigL
	local sR, eR, wR, sL, eL, wL = pose.RightShoulder, pose.RightElbow, pose.RightWrist, pose.LeftShoulder, pose.LeftElbow, pose.LeftWrist
	if not (rigR and rigL and sR and eR and wR and sL and eL and wL) then
		return pose
	end
	local hand = (sR * eR * wR).Rotation
	local fist = rigR.shoulder + sR.Rotation * (rigR.u0 + eR.Rotation * rigR.f0) + hand * handCentre(state.model, "Right")
	local leftHand, centre = (sL * eL * wL).Rotation, handCentre(state.model, "Left")
	local wrist = rigL.shoulder + sL.Rotation * (rigL.u0 + eL.Rotation * rigL.f0)
	local left = wrist + leftHand * centre
	local back = hand * Vector3.new(0, 0, 1)
	local goal = fist + back * math.clamp((left - fist):Dot(back), HOLD_FROM, HOLD_TO)
	local k = math.clamp((HOLD_FAR - (left - goal).Magnitude) / (HOLD_FAR - HOLD_NEAR), 0, 1)
	local s = state :: any
	s.holdW = (s.holdW or 0) + (k * k * (3 - 2 * k) - (s.holdW or 0)) * math.min(1, dt * HOLD_SPEED)
	k = s.holdW
	if k < 0.01 then
		s.holdSide = nil
		return pose
	end
	-- hand: in line with the handle
	local palm = leftHand * Vector3.new(0, 0, 1)
	s.holdSide = s.holdSide or (if palm:Dot(back) < 0 then -1 else 1) -- never turns over while it holds
	local line = back * s.holdSide
	leftHand = CFrame.identity:Lerp(CFrame.fromRotationBetweenVectors(palm, line), k) * leftHand
	local to = wrist:Lerp(goal - leftHand * centre, k) - rigL.shoulder
	-- elbow: open or close until the wrist is that far away
	local fore = eL.Rotation * rigL.f0
	local axis = rigL.u0:Cross(fore)
	axis = if axis.Magnitude > 1e-3 then axis.Unit else Vector3.xAxis
	local reach = math.clamp((to.Magnitude ^ 2 - rigL.L1 ^ 2 - rigL.L2 ^ 2) / (2 * rigL.L1 * rigL.L2), -0.85, 0.999)
	local bend = math.acos(reach) - rigL.u0:Angle(fore)
	local elbow = CFrame.fromAxisAngle(axis, bend) * eL.Rotation
	-- shoulder: swing the arm over to it
	local shoulder = CFrame.fromRotationBetweenVectors((sL.Rotation * (rigL.u0 + elbow * rigL.f0)).Unit, to.Unit) * sL.Rotation
	local out = table.clone(pose)
	out.LeftShoulder, out.LeftElbow, out.LeftWrist = shoulder, elbow, (shoulder * elbow):Inverse() * leftHand
	return out
end

-- Hips, chest, head and both feet of a low stance (GUARD, CARRY). breath = the chest rises and falls by this much.
local function stance(model: Model, S: any): CFPose
	local hips = CFrame.Angles(0, S.hips, 0)
	local chest = CFrame.Angles(-S.lean, 0, 0) * CFrame.Angles(0, S.chest, 0)
	return FootLock.stand(model, {
		Root = hips, Waist = hips:Inverse() * chest, Neck = chest:Inverse() * CFrame.Angles(-S.head, 0, 0),
	}, S.drop, S.right, S.left)
end

-- UpperTorso as seen from the HumanoidRootPart for a pose.
local function chestFrame(model: Model, pose: CFPose): CFrame?
	local function at(part: string, name: string): CFrame?
		local p = model:FindFirstChild(part)
		local a = p and p:FindFirstChild(name)
		return if a and a:IsA("Attachment") then a.CFrame else nil
	end
	local r0, r1 = at("HumanoidRootPart", "RootRigAttachment"), at("LowerTorso", "RootRigAttachment")
	local w0, w1 = at("LowerTorso", "WaistRigAttachment"), at("UpperTorso", "WaistRigAttachment")
	if not (r0 and r1 and w0 and w1 and pose.Root and pose.Waist) then
		return nil
	end
	return r0 * pose.Root * r1:Inverse() * w0 * pose.Waist * w1:Inverse()
end

local Route = {} -- one name: a script may have 200 locals at its top level, and this one is close

-- Turns a hand the shortest way until its blade points there; the hand does not roll around the handle.
function Route.carryHandTo(hand: CFrame, blade: Vector3): CFrame
	return CFrame.fromRotationBetweenVectors(-hand.ZVector, blade) * hand
end

-- How far hand b is rolled around the handle, seen from hand a (both with the same blade).
function Route.rollBetween(a: CFrame, b: CFrame): number
	local x = a:VectorToObjectSpace(b.XVector)
	return math.atan2(x.Y, x.X)
end

-- Puts the sword where the style carries it, on whatever the body does (standing, stepping, running).
local function carrySword(state: State, pose: CFPose, C: Carry, dt: number): CFPose
	local model, rigR, rigL = state.model, state.rigR, state.rigL
	local chest = chestFrame(model, pose)
	local humanoid = model:FindFirstChildOfClass("Humanoid")
	local root, torso = model:FindFirstChild("HumanoidRootPart"), model:FindFirstChild("UpperTorso")
	if not (rigR and rigL and chest and humanoid and root and root:IsA("BasePart") and torso and torso:IsA("BasePart")) then
		return pose
	end
	local fist = rigR.shoulder + C.fist * rigR.reach
	local blade: Vector3
	if C.blade then
		-- in character space, so it does not swing with the shoulders; lifted if the tip would touch the ground
		local ground = -(humanoid.HipHeight + root.Size.Y / 2)
		local lowest = (ground + CARRYING.CLEAR - (chest * fist).Y) / CARRYING.TIP
		local want = C.blade
		local flatPart = Vector3.new(want.X, 0, want.Z).Unit
		local rise = math.clamp(math.max(want.Y, lowest), -0.95, 0.5)
		blade = chest.Rotation:Inverse() * (flatPart * math.sqrt(1 - rise * rise) + Vector3.yAxis * rise)
	else
		-- on the front edge of the shoulder, beside the neck, and up behind it
		blade = (Vector3.new(rigR.shoulder.X * 0.85, torso.Size.Y / 2 + 0.2, -torso.Size.Z / 2) - fist).Unit
	end
	local centre = handCentre(model, "Right")
	local sR, eR, wR = ArmIK.solve(rigR, fist, blade, C.pole)
	for _ = 1, 2 do
		sR, eR, wR = ArmIK.solve(rigR, fist - (sR * eR * wR).Rotation * centre, blade, C.pole)
	end
	-- the solver turns the hand over when the forearm swings past the line of the blade: roll it there slowly instead
	local s = state :: any
	local hand = (sR * eR * wR).Rotation
	if s.carryGrip then
		local kept = Route.carryHandTo(s.carryGrip, blade)
		local most = CARRYING.ROLL * dt
		hand = kept * CFrame.Angles(0, 0, math.clamp(Route.rollBetween(kept, hand), -most, most))
		sR, eR = ArmIK.solve(rigR, fist - hand * centre, blade, C.pole)
		wR = (sR * eR).Rotation:Inverse() * hand
	end
	s.carryGrip = hand
	local out = table.clone(pose)
	out.RightShoulder, out.RightElbow, out.RightWrist = sR, eR, wR
	local both = if C.both and not s.sheathAction then 1 else 0
	s.carryHand = (s.carryHand or both) + (both - (s.carryHand or both)) * math.min(1, dt * CARRYING.HAND)
	if s.carryHand > 0.01 then
		local sL, eL, wL = leftOnHandle(state, sR, eR, wR, GUARD.along, GUARD.poleLeft)
		local k = s.carryHand
		out.LeftShoulder = (out.LeftShoulder or CFrame.identity):Lerp(sL, k)
		out.LeftElbow = (out.LeftElbow or CFrame.identity):Lerp(eL, k)
		out.LeftWrist = (out.LeftWrist or CFrame.identity):Lerp(wL, k)
	end
	return out
end

-- ===== the way the sword takes from one hold to another =====
-- Blending joint angles sweeps the blade through the head or the legs when two holds are far apart (low behind -> on the
-- shoulder). Instead the fist and the blade move, bent around the body: the first way that touches nothing is taken.
type ArmHold = { fist: Vector3, blade: Vector3, to: Vector3, pole: Vector3, shoulder: CFrame, elbow: CFrame, hand: CFrame }
type Route = { from: ArmHold, goal: Vector3, via: { fist: Vector3, blade: Vector3 }?, turn: number?, elbowTurn: number?, hand: CFrame?, u: number?, quick: boolean? }
type Way = { fist: Vector3, blade: Vector3 }
do
	local ROUTE_VIAS: { Way } = { -- fist from the right shoulder in arm lengths, blade; both in chest space
		{ fist = Vector3.new(0.35, -0.15, -0.95), blade = Vector3.new(0.3, 0.8, -0.5).Unit }, -- up in front
		{ fist = Vector3.new(0.2, -0.4, -1), blade = Vector3.new(0.1, 0.2, -1).Unit }, -- ahead
		{ fist = Vector3.new(0.2, -0.3, -1), blade = Vector3.new(0.1, 0.5, -0.9).Unit }, -- ahead, half up
		{ fist = Vector3.new(0.5, -0.6, -0.7), blade = Vector3.new(0.6, -0.25, -0.75).Unit }, -- low in front
		{ fist = Vector3.new(1, -0.3, -0.3), blade = Vector3.new(1, 0.1, -0.3).Unit }, -- out to the right
		{ fist = Vector3.new(1, -0.2, 0), blade = Vector3.new(0.8, 0.6, 0.2).Unit }, -- up on the right
		{ fist = Vector3.new(0.9, -0.5, 0.2), blade = Vector3.new(0.8, -0.1, 0.6).Unit }, -- back on the right
		{ fist = Vector3.new(0.5, 0.8, -0.4), blade = Vector3.new(0.3, 0.9, 0.1).Unit }, -- over the shoulder
		{ fist = Vector3.new(-0.4, -0.3, -0.9), blade = Vector3.new(-0.8, 0.4, -0.5).Unit }, -- up on the left
		{ fist = Vector3.new(1, -0.7, -0.2), blade = Vector3.new(1, -0.2, 0).Unit }, -- low on the right
		{ fist = Vector3.new(0.6, -0.6, -0.9), blade = Vector3.new(1, 0, -0.6).Unit }, -- level across the front
		{ fist = Vector3.new(-0.3, 0.2, -1.1), blade = Vector3.new(-0.3, 0.7, -0.8).Unit }, -- off the left shoulder, forward
	}
	local ROUTE_STEPS = 12
	local ROUTE_BODY = { -- part, the part it hangs on, joint, attachment
		{ "LowerTorso", "HumanoidRootPart", "Root", "RootRigAttachment" }, { "UpperTorso", "LowerTorso", "Waist", "WaistRigAttachment" },
		{ "Head", "UpperTorso", "Neck", "NeckRigAttachment" }, { "LeftUpperArm", "UpperTorso", "LeftShoulder", "LeftShoulderRigAttachment" },
		{ "RightUpperLeg", "LowerTorso", "RightHip", "RightHipRigAttachment" }, { "LeftUpperLeg", "LowerTorso", "LeftHip", "LeftHipRigAttachment" },
		{ "RightLowerLeg", "RightUpperLeg", "RightKnee", "RightKneeRigAttachment" }, { "LeftLowerLeg", "LeftUpperLeg", "LeftKnee", "LeftKneeRigAttachment" },
	}

	-- A right arm as fist, blade and elbow, plus what the solver leaves out (how the clip twists the arm).
	function Route.readHold(rig: ArmIK.Rig, centre: Vector3, pose: CFPose): ArmHold?
		local sR, eR, wR = pose.RightShoulder, pose.RightElbow, pose.RightWrist
		if not (sR and eR and wR) then
			return nil
		end
		local hand = (sR * eR * wR).Rotation
		local elbow = sR.Rotation * rig.u0
		local wrist = elbow + sR.Rotation * (eR.Rotation * rig.f0)
		local along = wrist.Unit
		local pole = elbow - along * elbow:Dot(along)
		pole = if pole.Magnitude > 0.02 then pole.Unit else Vector3.new(0.6, -0.4, 0.5).Unit
		local fist, blade = rig.shoulder + wrist + hand * centre, -hand.ZVector
		local s0, e0 = ArmIK.solve(rig, rig.shoulder + wrist, blade, pole)
		return {
			fist = fist, blade = blade, to = along, pole = pole, hand = hand,
			shoulder = s0.Rotation:Inverse() * sR.Rotation, elbow = e0.Rotation:Inverse() * eR.Rotation,
		}
	end

	local function along(a: Way, b: Way, via: Way?, u: number): (Vector3, Vector3)
		if not via then
			return a.fist:Lerp(b.fist, u), slerp(a.blade, b.blade, u)
		end
		return a.fist:Lerp(via.fist, u):Lerp(via.fist:Lerp(b.fist, u), u), slerp(slerp(a.blade, via.blade, u), slerp(via.blade, b.blade, u), u)
	end

	-- The right arm at fraction u of the way.
	function Route.followRoute(state: State, pose: CFPose, route: Route, target: CFPose, u: number): CFPose
		local rig, centre = state.rigR :: ArmIK.Rig, handCentre(state.model, "Right")
		local a, b = route.from, Route.readHold(rig, centre, target)
		if not b then
			return pose
		end
		-- the blade's path is fixed when the change starts; what the goal moves since then (the run turns the chest) comes on
		-- top, more and more. A path to a moving goal can switch sides halfway.
		local fist = along(a, b, route.via, u)
		local _, path = along(a, { fist = b.fist, blade = route.goal }, route.via, u)
		local blade = CFrame.identity:Lerp(CFrame.fromRotationBetweenVectors(route.goal, b.blade), u) * path
		local hand: CFrame
		if route.quick and pose.RightShoulder and pose.RightElbow and pose.RightWrist then
			-- most of the way in one frame: the hand turns with the arm, so the wrist does not spin
			hand = Route.carryHandTo((pose.RightShoulder * pose.RightElbow * pose.RightWrist).Rotation, blade)
		else
			hand = Route.carryHandTo(route.hand or a.hand, blade) -- from frame to frame: never a half turn at once
			route.hand = hand
			local turn = Route.rollBetween(hand, Route.carryHandTo(b.hand, blade))
			local last = route.turn or turn
			-- keeps the way round it started with; a goal that turns quickly is caught up with over the rest of the way
			local off = (turn - last + math.pi) % (2 * math.pi) - math.pi
			local before = route.u or 0
			turn = last + off * math.clamp((u - before) / math.max(1 - before, 1e-3), 0, 1)
			route.turn, route.u = turn, u
			hand *= CFrame.Angles(0, 0, turn * u)
		end
		-- the elbow swings around the line from shoulder to wrist, one way round
		local wrist = fist - hand * centre
		local line = (wrist - rig.shoulder).Unit
		local p0 = CFrame.fromRotationBetweenVectors(a.to, line) * a.pole
		local p1 = CFrame.fromRotationBetweenVectors(b.to, line) * b.pole
		local swing = math.atan2(p0:Cross(p1):Dot(line), p0:Dot(p1))
		local before = route.elbowTurn or swing
		swing = before + (swing - before + math.pi) % (2 * math.pi) - math.pi
		route.elbowTurn = swing
		local s0, e0 = ArmIK.solve(rig, wrist, blade, CFrame.fromAxisAngle(line, swing * u) * p0)
		local out = table.clone(pose)
		out.RightShoulder = s0 * a.shoulder:Lerp(b.shoulder, u)
		out.RightElbow = e0 * a.elbow:Lerp(b.elbow, u)
		out.RightWrist = (out.RightShoulder * out.RightElbow).Rotation:Inverse() * hand
		return out
	end

	-- The fades start and end slowly, so most frames are near the ends: look there more closely.
	local function routeTime(i: number): number
		local u = i / ROUTE_STEPS
		return u * u * (3 - 2 * u)
	end

	-- The cheapest way from one hold to the other: nil = straight.
	function Route.findRoute(state: State, rig: ArmIK.Rig, a: ArmHold, b: ArmHold, from: CFPose, to: CFPose, quick: boolean?): Way?
		local model = state.model
		local humanoid, root = model:FindFirstChildOfClass("Humanoid"), model:FindFirstChild("HumanoidRootPart")
		if not (humanoid and root and root:IsA("BasePart")) then
			return nil
		end
		local ground = -(humanoid.HipHeight + root.Size.Y / 2)
		-- the body on the way, as boxes seen from the chest
		local steps: { { chest: CFrame, boxes: { { at: CFrame, half: Vector3 } } } } = {}
		for i = 1, ROUTE_STEPS - 1 do
			local pose = MocapPlayer.blend(from, to, routeTime(i))
			local at: { [string]: CFrame } = { HumanoidRootPart = CFrame.identity }
			local sizes: { [string]: Vector3 } = {}
			for _, link in ROUTE_BODY do
				local part, parent = model:FindFirstChild(link[1]), model:FindFirstChild(link[2])
				local a0, a1 = parent and parent:FindFirstChild(link[4]), part and part:FindFirstChild(link[4])
				if part and part:IsA("BasePart") and at[link[2]] and a0 and a0:IsA("Attachment") and a1 and a1:IsA("Attachment") then
					at[link[1]] = at[link[2]] * a0.CFrame * (pose[link[3]] or CFrame.identity) * a1.CFrame:Inverse()
					sizes[link[1]] = part.Size / 2 + Vector3.one * 0.06 -- a little room
				end
			end
			local chest = at.UpperTorso
			if not chest then
				return nil
			end
			local boxes = {}
			for name, half in sizes do
				table.insert(boxes, { at = at[name]:Inverse() * chest, half = half })
			end
			steps[i] = { chest = chest, boxes = boxes }
		end
		local function cost(via: Way?): number
			local sum, last = 0, a.fist + a.blade * CARRYING.TIP
			for i, step in steps do
				local fist, blade = along(a, b, via, routeTime(i))
				for d = -0.8, CARRYING.TIP, 0.45 do -- pommel to tip
					local p = fist + blade * d
					if math.abs(d) > 0.3 then
						for _, box in step.boxes do
							local q = box.at * p
							if math.abs(q.X) < box.half.X and math.abs(q.Y) < box.half.Y and math.abs(q.Z) < box.half.Z then
								sum += if d < 0 then 2 else 10
							end
						end
					end
				end
				local tip = fist + blade * CARRYING.TIP
				sum += math.max(0, ground + 0.6 - (step.chest * tip).Y) * 20 + (tip - last).Magnitude * 0.1
				last = tip
			end
			if quick then
				-- the block goes up almost at once: not a way that spins the wrist
				local u, wrist = 0, from.RightWrist
				for _ = 1, 4 do
					u += (1 - u) * math.min(1, BLOCK_BLEND_SPEED / 60)
					local pose = Route.followRoute(state, MocapPlayer.blend(from, to, u), { from = a, goal = b.blade, via = via, quick = true }, to, u)
					local _, spin = (wrist:Inverse() * pose.RightWrist):ToAxisAngle()
					sum += math.max(0, math.deg(spin) - 60) * 0.5
					wrist = pose.RightWrist
				end
			end
			return sum + (b.fist + b.blade * CARRYING.TIP - last).Magnitude * 0.1
		end
		local best, least = nil :: Way?, cost(nil)
		if least < 1.2 then
			return nil
		end
		for _, v in ROUTE_VIAS do
			local via = { fist = rig.shoulder + v.fist * rig.reach, blade = v.blade }
			local c = cost(via)
			if c < least then
				best, least = via, c
			end
		end
		return best
	end
end

-- The held guard for this avatar (see GUARD).
local function guardPose(state: State): CFPose?
	local model = state.model
	-- measured again each time the guard goes up: the avatar may have been resized
	local rigR, rigL = ArmIK.measure(model, "Right"), ArmIK.measure(model, "Left")
	if not (rigR and rigL) then
		return nil
	end
	state.rigR, state.rigL = rigR, rigL
	local G = GUARD
	local out = stance(model, G)
	local blade = (out.Root.Rotation * out.Waist):Inverse() * G.blade
	local fist = (rigR.shoulder + rigL.shoulder) / 2 + G.grip * rigL.reach
		+ Vector3.new(0, G.lift * math.max(G.arm - rigL.reach, 0), 0)
	-- the left arm has to cross the body: broad shoulders bring both fists in until it reaches
	local far = fist - blade * G.along - rigL.shoulder
	fist -= far.Unit * math.max(far.Magnitude - rigL.reach * G.hold, 0)
	local centre = handCentre(model, "Right")
	local sR, eR, wR = ArmIK.solve(rigR, fist, blade, G.poleRight)
	for _ = 1, 2 do
		sR, eR, wR = ArmIK.solve(rigR, fist - (sR * eR * wR).Rotation * centre, blade, G.poleRight)
	end
	local sL, eL, wL = leftOnHandle(state, sR, eR, wR, G.along, G.poleLeft)
	out.RightShoulder, out.RightElbow, out.RightWrist = sR, eR, wR
	out.LeftShoulder, out.LeftElbow, out.LeftWrist = sL, eL, wL
	return out
end

-- The ankles normally belong to the Animator. In the low guard they would tilt with the shins, so there the feet are
-- held flat (pose = this frame's pose, nil when another layer has the body), and given back slowly.
local function easeAnkles(state: State, pose: CFPose?, on: boolean, dt: number)
	local s = state :: any
	if not on and not s.ankles then
		return
	end
	s.ankles = s.ankles or { w = 0, goal = {}, written = {} }
	local a = s.ankles
	a.w += ((if on then 1 else 0) - a.w) * math.min(1, dt * ANKLE_SPEED)
	for _, name in { "RightAnkle", "LeftAnkle" } do
		local joint = state.model:FindFirstChild(name, true) :: any
		a.goal[name] = pose and pose[name] or a.goal[name]
		if joint and a.goal[name] and (joint:IsA("Motor6D") or joint:IsA("AnimationConstraint")) then
			local current: CFrame = joint.Transform
			if current == a.written[name] then
				current = CFrame.identity -- no animation wrote it since
			end
			local result = if not on and a.w < 0.01 then current else current:Lerp(a.goal[name], a.w)
			joint.Transform = result
			a.written[name] = joint.Transform
		end
	end
	if not on and a.w < 0.01 then
		s.ankles = nil
	end
end

-- Cutting edge first: during an attack, roll the sword around its own blade axis so the edge (the blade's
-- width, along the handle's Z) leads the swing instead of slapping with the flat. Eases back afterwards.
local function updateEdgeRoll(state: State, attacking: boolean, dt: number)
	local model = state.model
	local weld, grip = handGrip(model)
	local handle = weld and weld.Part1
	local sword = model:FindFirstChild("WB_Sword")
	local blade = sword and sword:FindFirstChild("Blade")
	local tipAtt = blade and blade:FindFirstChild("WB_TrailTip")
	if not (weld and grip and handle and tipAtt and tipAtt:IsA("Attachment")) then
		(state :: any).edgeRoll = nil
		return
	end
	local s = state :: any
	local tip = tipAtt.WorldPosition
	local roll = s.edgeRoll or 0
	if attacking and s.edgePrevTip and dt > 0 then
		local v = (tip - s.edgePrevTip) / dt
		local axis = handle.CFrame.UpVector -- blade runs along the handle's -Y
		local vPerp = v - axis * v:Dot(axis)
		if vPerp.Magnitude > MOCAP_EDGE_MIN_SPEED then
			local l = handle.CFrame:VectorToObjectSpace(vPerp)
			local residual = math.atan2(l.X, l.Z) -- turn about Y that brings the edge (Z) onto the motion
			-- double-edged: either edge may lead, take the shorter turn
			if residual > math.pi / 2 then
				residual -= math.pi
			elseif residual < -math.pi / 2 then
				residual += math.pi
			end
			roll += residual * math.min(1, dt * MOCAP_EDGE_FOLLOW)
		end
	elseif not attacking then
		-- double-edged: half a turn looks the same, so rest at the nearest one
		roll += (math.round(roll / math.pi) * math.pi - roll) * math.min(1, dt * 6)
	end
	s.edgeRoll, s.edgePrevTip = roll, tip
	weld.C0 = grip * CFrame.Angles(0, roll, 0)
end

-- Combo finisher thrust (IK sword arm on top of the idle stance), timed to the server windup/recovery:
-- coil (hand pulled back by the hip, blade level and pointing at the target, chest turned away) ->
-- thrust (arm fully extended, blade straight ahead, chest turned into it, leaning in) -> hold -> back to guard.
local THRUST_FORWARD = Vector3.new(0, -0.06, -1).Unit
local THRUST_ARM_BLEND = 0.15 -- seconds to ease the sword arm from the previous swing into the thrust -- blade direction at full extension (character space)
local function thrustPose(state: State, base: { [string]: CFrame }, elapsed: number, w: number, r: number, from: any): (CFPose, number)
	local rig = state.rigR
	if not rig or not base.Root or not base.Waist then
		return base, 0
	end
	local out = table.clone(base)
	-- 0 at guard, 1 fully coiled, then 2 fully extended
	local phase: number
	if elapsed < w * 0.55 then
		local u = elapsed / (w * 0.55)
		phase = u * u * (3 - 2 * u)
	elseif elapsed < w then
		local u = (elapsed - w * 0.55) / (w * 0.45)
		phase = 1 + u * u * u -- accelerate into the thrust
	elseif elapsed < w + r * 0.45 then
		phase = 2
	else
		local u = math.clamp((elapsed - w - r * 0.45) / (r * 0.55), 0, 1)
		phase = 2 * (1 - u * u * (3 - 2 * u)) -- back toward guard (the crossfade does the rest)
	end
	local coil = math.min(phase, 1)
	local ext = math.max(phase - 1, 0)
	local relax = if phase > 1 then 1 - ext else coil -- body twist follows coil, then reverses on the thrust
	-- torso: turn back on the coil, square up and lean in on the thrust
	local u = math.clamp((elapsed - w) / (r * 0.45), 0, 1)
	local drift = (1 - (1 - u)^2) * ext
	local twist = math.rad(-20) * relax + math.rad(18) * ext
	local lean = math.rad(12) * ext + math.rad(2) * drift
	-- Turn in character space even when the stance has the hips side-on.
	local hips = out.Root.Rotation
	out.Waist = hips:Inverse() * CFrame.Angles(-lean, twist, 0) * hips * base.Waist
	if base.Neck then
		out.Neck = CFrame.Angles(0, -0.8 * twist, 0) * base.Neck
	end
	local drop = 0.10 * relax + 0.25 * ext
	out.Root = CFrame.new(0, -drop, 0.12 * relax - 0.40 * ext - 0.08 * drift) * out.Root
	local toTorso = (out.Root.Rotation * out.Waist.Rotation):Inverse()
	-- hand: from the guard to the hip (coil) to full reach straight ahead (thrust)
	local coilDir = toTorso * Vector3.new(0.35, -0.75, 0.55)
	local thrustDir = toTorso * Vector3.new(-0.15, -0.2, -1)
	-- the arm starts from wherever the previous swing left it (no detour through the guard)
	local startTarget = if from and from.wrist then from.wrist else ArmIK.targetFrom(rig, MOCAP_IDLE_HAND, MOCAP_IDLE_REACH)
	local coilTarget = ArmIK.targetFrom(rig, coilDir, 0.45)
	local thrustTarget = ArmIK.targetFrom(rig, thrustDir, 1)
	local target = if phase <= 1 then startTarget:Lerp(coilTarget, coil) else coilTarget:Lerp(thrustTarget, ext)
	local blade = toTorso * THRUST_FORWARD
	if from and from.blade and phase <= 1 then
		blade = slerp(from.blade, blade, coil) -- the blade turns from where it was to pointing at the target
	end
	local sR, eR, wR = ArmIK.solve(rig, target, blade, Vector3.new(0.6, -0.6, 0.4).Unit)
	local grip = (MocapPlayer.get(MOCAP_SET.combo) :: MocapPlayer.Clip).grip
	local bladeInHand = (grip.Rotation * Vector3.new(0, -1, 0)).Unit
	out.RightShoulder, out.RightElbow = sR, eR
	out.RightWrist = wR * CFrame.fromRotationBetweenVectors(bladeInHand, Vector3.new(0, 0, -1))
	-- the IK arm is rebuilt a little differently from how the previous swing left it: ease the joints over
	-- from their exact previous values during the first moments, so there is no pop
	if from and from.pose then
		local k = math.clamp((from.localT or elapsed) / THRUST_ARM_BLEND, 0, 1)
		k = k * k * (3 - 2 * k)
		for _, name in { "RightShoulder", "RightElbow", "RightWrist" } do
			local prev = from.pose[name]
			if prev and k < 1 then
				out[name] = prev:Lerp(out[name], k)
			end
		end
	end
	-- free arm swings back for balance on the thrust
	out.LeftShoulder = CFrame.Angles(math.rad(-35) * ext, 0, math.rad(-20) * ext) * (base.LeftShoulder or CFrame.identity)
	return out, drop
end

-- Difference in world space so turning in shift lock cannot invent acceleration.
local function accelerationLean(layer: any, root: BasePart, dt: number): CFrame
	local velocity = root.AssemblyLinearVelocity * Vector3.new(1, 0, 1)
	local change = velocity - (layer.worldVelocity or velocity)
	layer.worldVelocity = velocity
	local accel = root.CFrame:VectorToObjectSpace(change) / math.max(dt, 1 / 240)
	if accel.Magnitude > 60 then accel = accel.Unit * 60 end
	layer.accel = (layer.accel or Vector3.zero):Lerp(accel, math.min(1, dt * 8))
	local tilt = layer.accel * (math.rad(5) / 60)
	return CFrame.Angles(tilt.Z, 0, -tilt.X)
end

-- For a style with clipFeet: how FootLock should judge the clip's own steps at this moment of the swing.
local function clipSwing(action: any, elapsed: number): FootLock.ClipSwing
	local C = Config.ClipFeet
	local w = action.windup or 0.3
	local def = (Config.Attacks :: any)[action.attackName or ""] :: Config.AttackDef?
	local distance = if def then def.lunge or 0 else 0
	if action.attackName == "PlayerLight" and action.combo == Config.Combat.LIGHT_ATTACK_CHAIN then
		distance *= 2 -- the finisher lunges twice as far (lungeSelf)
	end
	if elapsed < w * LUNGE_START then
		return { limit = C.MAX_ERROR, lunge = false }
	elseif elapsed <= w + 2 * C.LAG then
		return { limit = C.MAX_ERROR + C.LAG * distance / (w * (1 - LUNGE_START)), lunge = true }
	end
	return { limit = C.MAX_ERROR, lunge = false }
end

-- Returns true when mocap drove this frame.
local function stepMocap(state: State, dt: number, elapsed: number, moving: boolean, speed: number): boolean
	local action = state.action :: any
	-- (blockW only rises once the posture is back, so holding block takes over from the stagger at once)
	if (state.brokenW > 0.3 and state.blockW <= 0.3) or (action and action.kind ~= "Attack") then
		local s = state :: any
		s.mocapKey = nil -- coming back will crossfade from whatever the other layers showed
		s.mocapPrevAction = nil
		s.mocapLingerUntil, s.lastStrike = nil, nil
		return false
	end
	local idle = MocapPlayer.get(MOCAP_SET.idle)
	local run = MocapPlayer.get(MOCAP_SET.run)
	local combo = MocapPlayer.get(MOCAP_SET.combo)
	if not (idle and run and combo) then
		return false
	end
	local s = state :: any
	local was = s.mocapKey
	s.mocapClock = (s.mocapClock or 0) + dt
	local now = s.mocapClock
	-- direction relative to the facing (shift lock): legs turn toward it, backwards plays the run in reverse
	local rootPart = state.model:FindFirstChild("HumanoidRootPart")
	local lv = if rootPart and rootPart:IsA("BasePart")
		then rootPart.CFrame:VectorToObjectSpace(rootPart.AssemblyLinearVelocity) * Vector3.new(1, 0, 1)
		else Vector3.zero
	local heading = if moving and lv.Magnitude > 1 then math.atan2(lv.X, -lv.Z) else 0
	local backwards = math.abs(heading) > math.rad(110)
	local legYaw = math.clamp(if backwards then heading - math.sign(heading) * math.pi else heading, -LOCO.maxHipYaw, LOCO.maxHipYaw)
	s.mocapLegYaw = (s.mocapLegYaw or 0) + (legYaw - (s.mocapLegYaw or 0)) * math.min(1, dt * 8)
	s.swordMotion = s.swordMotion or {}
	local lean = if rootPart and rootPart:IsA("BasePart") then accelerationLean(s.swordMotion, rootPart, dt) else CFrame.identity
	local sprint = if state.model:GetAttribute("Sprinting") == true then 1 else 0
	s.mocapSprintW = (s.mocapSprintW or 0) + (sprint - (s.mocapSprintW or 0)) * math.min(1, dt * 6)
	local stride = 1 + 0.2 * s.mocapSprintW
	s.mocapRunPhase = ((s.mocapRunPhase or 0) + dt * math.clamp(speed / (MOCAP_RUN_SPEED * stride), 0.6, 2.4) * (if backwards then -1 else 1)) % run.length
	s.mocapMoveW = (s.mocapMoveW or 0) + ((if moving then 1 else 0) - (s.mocapMoveW or 0)) * math.min(1, dt * 8)

	-- The server lets you guard from the recovery on, never during the windup: the swing is cut off there.
	local guarding = state.blockW > 0.3 and not (action and elapsed < (action.windup or 0.3))
	if guarding and action then
		state.action, action = nil, nil
	end
	if guarding and s.mocapKey ~= "guard" then
		s.guardHeld, s.guardW = guardPose(state), 0
	end
	guarding = guarding and s.guardHeld ~= nil

	-- An attack just ended: hold its last pose for a moment (the next hit of the combo starts from exactly
	-- that pose, so quick clicks chain seamlessly), then relax into idle.
	if not action and s.mocapPrevAction then
		if s.mocapPrevAction.thrustFrom then
			s.mocapLingerUntil = nil -- after the thrust: straight back to the stance, no extra pose
		else
			s.mocapLingerT = s.mocapPrevFinish
			s.mocapLingerStart = now
			s.mocapLingerUntil = now + MOCAP_LINGER
		end
	end
	local thrustDrop = 0
	local previous = s.mocapPrevAction
	s.mocapPrevAction = action

	local key: any, target: { [string]: CFrame }, fade: number
	local clipFeet: FootLock.ClipSwing? = nil
	-- a swing keeps the style it started with, so switching styles (P) cannot make it jump
	if action and not action.swordSet then action.swordSet = SwordSets.current(state.model) end
	local set: SwordSets.SwordSet = if action then action.swordSet else SwordSets.current(state.model)
	local swing = MocapPlayer.get(set.clip) or combo
	if guarding then
		s.mocapLingerUntil, s.lastStrike = nil, nil
		s.guardW += (1 - s.guardW) * math.min(1, dt * BLOCK_BLEND_SPEED)
		key, fade = "guard", 0.01
		target = table.clone(s.guardHeld)
		target.Waist *= CFrame.Angles(GUARD.breath * math.sin(now * 2), 0, 0)
	elseif action and not set.finisherStrike and action.attackName == "PlayerLight" and action.combo == Config.Combat.LIGHT_ATTACK_CHAIN then
		s.lastStrike = nil
		-- combo finisher: a straight thrust (the mocap combo has no thrust), built on the idle stance
		local w, r = action.windup or 0.3, action.recovery or 0.3
		local stance = applyIdleStance(MocapPlayer.sample(idle, now, true), state.rigR, combo.grip)
		if not action.thrustFrom then
			-- remember where the previous swing left the body and the sword arm (UpperTorso space)
			local from: any = { pose = table.clone(state.lastWritten) }
			local ut = state.model:FindFirstChild("UpperTorso")
			local la = state.model:FindFirstChild("RightLowerArm")
			local wristAtt = la and la:FindFirstChild("RightWristRigAttachment")
			local sword = state.model:FindFirstChild("WB_Sword")
			local blade = sword and sword:FindFirstChild("Blade")
			local tipAtt = blade and blade:FindFirstChild("WB_TrailTip")
			local handle = sword and sword:FindFirstChild("Handle")
			if ut and ut:IsA("BasePart") and wristAtt and wristAtt:IsA("Attachment") then
				from.wrist = ut.CFrame:PointToObjectSpace(wristAtt.WorldPosition)
				if tipAtt and tipAtt:IsA("Attachment") and handle and handle:IsA("BasePart") then
					from.blade = ut.CFrame:VectorToObjectSpace((tipAtt.WorldPosition - handle.Position).Unit)
				end
			end
			from.clock = now -- local time the thrust appeared here (the server's start reaches us late)
			action.thrustFrom = from
		end
		-- body: from the previous swing's pose into the stance (local time, so a late start doesn't pop)
		local k = math.clamp((now - action.thrustFrom.clock) / (w * 0.5), 0, 1)
		local base = MocapPlayer.blend(action.thrustFrom.pose, stance, k * k * (3 - 2 * k))
		-- no extra crossfade: the thrust already starts from the current pose
		action.thrustFrom.localT = now - action.thrustFrom.clock
		key, fade = action, 0.01
		target, thrustDrop = thrustPose(state, base, elapsed, w, r, action.thrustFrom)
	elseif action then
		-- (NPC light counters keep counting up, so wrap them onto the table too)
		local hit = SwordSets.strikeFor(set, action.attackName, action.combo)
		if swing.name ~= set.clip and not _missingClips[set.clip] then
			_missingClips[set.clip] = true
			warn(`[AnimController] sword style {set.label}: clip {set.clip} is missing in Shared/Mocap, showing {swing.name} instead`)
		end
		local w, r = action.windup or 0.3, action.recovery or 0.3
		if action ~= previous then
			local chained = set.chains[hit] == true and s.lastStrike == hit - 1 and s.mocapSwing == swing
				and (action.combo or 0) > 1 and (previous or (s.mocapLingerUntil and now < s.mocapLingerUntil))
			action.swingStart = if chained then s.mocapPrevFinish else nil
			s.mocapLingerUntil = nil
		end
		local t = attackTime(set.timing[hit], elapsed, w, r, action.swingStart)
		s.lastStrike, s.mocapPrevFinish, s.mocapSwing = hit, t, swing
		clipFeet = if set.clipFeet then clipSwing(action, elapsed) else nil
		s.mocapClipId = if clipFeet then action else nil
		key, target = action, MocapPlayer.sample(swing, t)
		fade = if action.swingStart then set.chainFade else set.attackFade
	elseif s.mocapLingerUntil and now < s.mocapLingerUntil then
		-- keep the swing drifting on (half speed) instead of freezing while it waits for the next click
		local lt = s.mocapLingerT + (now - (s.mocapLingerStart or now)) * 0.5
		s.mocapPrevFinish = lt
		if s.mocapClipId then
			clipFeet = { limit = Config.ClipFeet.MAX_ERROR, lunge = false }
		end
		key, target, fade = "linger", MocapPlayer.sample(s.mocapSwing or combo, lt), MOCAP_FADE_ATTACK
	else
		key = "loco"
		local movePose = MocapPlayer.sample(run, s.mocapRunPhase, true)
		local walkF, walkL = MocapPlayer.get(MOCAP_SET.walkFwd), MocapPlayer.get(MOCAP_SET.walkLeft)
		local s2 = state :: any
		if stride > 1.001 then
			for _, name in { "RightHip", "LeftHip" } do
				local hip = movePose[name]
				if hip then
					local axis, angle = hip:ToAxisAngle()
					movePose[name] = CFrame.fromAxisAngle(axis, angle * stride) + hip.Position
				end
			end
		end
		if USE_WALK_CLIPS and walkF and walkL and s2.mocapSprintW < 0.99 then
			-- Walking (sword out, not sprinting): pick the clip by movement direction relative to the facing.
			-- forward = walkFwd, left = walkLeft, right = walkLeft mirrored (sword stays in the right hand),
			-- backward = walkFwd played in reverse. One shared, normalized phase keeps the feet in step.
			local root = state.model:FindFirstChild("HumanoidRootPart") :: BasePart?
			local lv = if root then root.CFrame:VectorToObjectSpace(root.AssemblyLinearVelocity) else Vector3.zero
			-- Pick walks by where the LEGS are going: the stance turns the hips MOCAP_STANCE_HIP_YAW to the left,
			-- so moving straight ahead is a step to the hips' right. Each clip is weighted by how close its own
			-- travel direction (measured from the clip, + = right of the hips) is to that, so the feet step the
			-- way the body moves instead of sliding sideways.
			local heading = math.atan2(lv.X, -lv.Z) + MOCAP_STANCE_HIP_YAW
			local function w(clipHeading: number): number
				local d = math.cos(heading - clipHeading)
				return if d > 0 then d ^ 4 else 0
			end
			-- phase in gait cycles: walkFwd holds 2 cycles, walkLeft 1 (both ~1.5 s per cycle)
			s2.mocapWalkCycles = ((s2.mocapWalkCycles or 0) + dt * math.clamp(speed / MOCAP_WALK_SPEED, 0.8, MOCAP_WALK_MAX_RATE) / 1.5) % 2
			local c = s2.mocapWalkCycles
			local tF, tL = (c / 2) * walkF.length, (c % 1) * walkL.length
			local walkR = MocapPlayer.mirrored(walkL, true)
			-- the Cosindra walks turn the head ~35 deg right (left in the mirrored one): straighten it per clip
			local fix = MOCAP_STANCE_HEAD_FIX
			local H = MOCAP_WALK_HEADINGS
			local walkPose = MocapPlayer.blendMany({
				{ applyStanceYaw(MocapPlayer.sample(walkF, tF), fix), w(H.fwd) },
				{ applyStanceYaw(MocapPlayer.sample(walkF, walkF.length - tF), fix), w(H.fwd + math.pi) },
				{ applyStanceYaw(MocapPlayer.sample(walkL, tL), fix), w(H.left) },
				{ applyStanceYaw(MocapPlayer.sample(walkR, tL), -fix), w(-H.left) },
				{ applyStanceYaw(MocapPlayer.sample(walkL, walkL.length - tL), fix), w(H.left + math.pi) },
				{ applyStanceYaw(MocapPlayer.sample(walkR, walkL.length - tL), -fix), w(-H.left + math.pi) },
			})
			if walkPose then
				-- longer stride: scale each hip joint's rotation (axis-angle) so the feet keep up with the body
				for _, hipName in { "RightHip", "LeftHip" } do
					local hipCf = walkPose[hipName]
					if hipCf then
						local axis, angle = hipCf:ToAxisAngle()
						walkPose[hipName] = CFrame.fromAxisAngle(axis, angle * MOCAP_WALK_STRIDE) + hipCf.Position
					end
				end
				movePose = MocapPlayer.blend(walkPose, movePose, s2.mocapSprintW)
			end
		end
		-- Walking without clips: the body keeps the idle stance and FootLock.step moves the feet (below);
		-- jogging (sword walk speed) and sprinting blend to the run clip.
		local jogging = state.model:GetAttribute("Sprinting") ~= true and lv.Magnitude > SWORD_JOG_FROM
		s2.mocapJogW = (s2.mocapJogW or 0) + ((if jogging then 1 else 0) - (s2.mocapJogW or 0)) * math.min(1, dt * 8)
		s2.mocapRunW = math.max(s2.mocapSprintW, s2.mocapJogW)
		if math.abs(s.mocapLegYaw) > 1e-3 then
			movePose = table.clone(movePose)
			local yaw = s.mocapLegYaw
			if movePose.Root then
				movePose.Root = CFrame.Angles(0, -yaw, 0) * movePose.Root
			end
			if movePose.Waist then
				movePose.Waist = CFrame.Angles(0, yaw * 0.8, 0) * movePose.Waist
			end
			if movePose.Neck then
				movePose.Neck = CFrame.Angles(0, yaw * 0.2, 0) * movePose.Neck
			end
		end
		local humanoid = state.model:FindFirstChildOfClass("Humanoid")
		if movePose.Root and humanoid and humanoid.FloorMaterial ~= Enum.Material.Air then
			movePose.Root = lean * movePose.Root
		end
		local moveW = if USE_WALK_CLIPS then s.mocapMoveW else s.mocapMoveW * s2.mocapRunW
		-- standing in the style's stance; its feet also lead the steps while walking
		local C = CARRY[set.carry] or CARRY.Side
		if s.mocapKey ~= "loco" or s.carry ~= set.carry then
			s.carryGrip = nil
			s.mocapKey, s.carry = nil, set.carry -- another style: ease over from the old carry
			s.carryStand = stance(state.model, C)
			s.carryStand.LeftShoulder, s.carryStand.LeftElbow, s.carryStand.LeftWrist = C.freeArm, C.freeElbow, CFrame.identity
			s.carryStand.RightShoulder, s.carryStand.RightElbow, s.carryStand.RightWrist = CFrame.identity, CFrame.identity, CFrame.identity
		end
		local stand = table.clone(s.carryStand)
		stand.Waist *= CFrame.Angles(GUARD.breath * math.sin(now * 2), 0, 0)
		target = carrySword(state, MocapPlayer.blend(stand, movePose, moveW), C, dt)
		fade = MOCAP_FADE_IDLE
	end

	-- Crossfade from whatever is on screen (the last written pose, from any layer) whenever the source changes.
	if key ~= s.mocapKey then
		s.mocapKey = key
		s.mocapFrom = table.clone(state.lastWritten)
		s.mocapFadeStart = now
		if action and was == "loco" then fade = math.max(fade, CARRYING.SWING_FADE) end
		s.mocapFadeDur = fade
		s.mocapTurn, s.armTurn = {}, {}
		-- into a carry, or from a carry into a swing or the block: the sword goes around the body
		s.route = nil
		if state.rigR and (key == "loco" or was == "loco") then
			local rig, centre = state.rigR, handCentre(state.model, "Right")
			local goal = target
			if action and key == action then -- where the swing will be when the fade ends
				goal = MocapPlayer.sample(swing, attackTime(set.timing[s.lastStrike or 1], elapsed + fade, action.windup or 0.3, action.recovery or 0.3, nil))
			end
			local a, b = Route.readHold(rig, centre, s.mocapFrom), Route.readHold(rig, centre, goal)
			if a and b then
				s.route = { from = a, goal = b.blade, via = Route.findRoute(state, rig, a, b, s.mocapFrom, goal, guarding), quick = guarding }
			end
		end
		s.mocapTurnSpin = if math.abs(s.mocapSpin or 0) > Config.ClipFeet.SPIN_SPEED then s.mocapSpin else 0
	end
	local k = math.clamp((now - (s.mocapFadeStart or 0)) / math.max(s.mocapFadeDur or fade, 1e-3), 0, 1)
	k = k * k * (3 - 2 * k) -- smoothstep
	if guarding then
		k = if s.guardW > 0.999 then 1 else s.guardW -- the guard goes up at the speed of the block, from any pose
	end
	local pose = if s.mocapFrom and k < 1 then MocapPlayer.blend(s.mocapFrom, target, k) else target
	if k < 1 and s.mocapFrom and s.mocapFrom.Root and target.Root then
		pose = table.clone(pose)
		pose.Root = MocapPlayer.blendTurn(s.mocapFrom.Root, target.Root, k, s.mocapTurnSpin, s.mocapTurn)
		if key == "loco" then
			-- the free arm's goal moves when the run starts during the fade: keep the way round it started with
			for _, name in { "LeftShoulder", "LeftElbow", "LeftWrist" } do
				if s.mocapFrom[name] and target[name] then
					s.armTurn[name] = s.armTurn[name] or {}
					pose[name] = MocapPlayer.blendTurn(s.mocapFrom[name], target[name], k, 0, s.armTurn[name])
				end
			end
		end
	end
	if k < 1 and s.sheathAction and s.sheathAction.draw and target.RightShoulder then
		-- the draw moves this arm itself and ends in the carry
		pose = table.clone(pose)
		pose.RightShoulder, pose.RightElbow, pose.RightWrist = target.RightShoulder, target.RightElbow, target.RightWrist
	elseif k < 1 and s.route then
		pose = Route.followRoute(state, pose, s.route, target, k)
	end
	local bothHands = key == "loco" and (s.carryHand or 0) > 0.99
	if bothHands and k < 1 and s.mocapFrom.LeftShoulder then
		-- the left fist closes on the handle where the handle is now
		local sL, eL, wL = leftOnHandle(state, pose.RightShoulder, pose.RightElbow, pose.RightWrist, GUARD.along, GUARD.poleLeft)
		pose.LeftShoulder, pose.LeftElbow, pose.LeftWrist =
			s.mocapFrom.LeftShoulder:Lerp(sL, k), s.mocapFrom.LeftElbow:Lerp(eL, k), s.mocapFrom.LeftWrist:Lerp(wL, k)
	end
	-- how fast the hips turn right now, for the next crossfade
	if pose.Root and dt > 0 then
		local look = pose.Root.LookVector
		local yaw = math.atan2(-look.X, -look.Z)
		local last = s.mocapYaw or yaw
		s.mocapSpin = math.deg((yaw - last + math.pi) % (2 * math.pi) - math.pi) / dt
		s.mocapYaw = yaw
	end

	-- Feet: pin planted feet to the ground while standing/walking on the ground (not attacking, sprinting
	-- or in the air), so the walk doesn't glide.
	local humanoid = state.model:FindFirstChildOfClass("Humanoid")
	local grounded = humanoid ~= nil and humanoid.FloorMaterial ~= Enum.Material.Air
	if key == "loco" and USE_WALK_CLIPS and grounded and (s.mocapSprintW or 0) < 0.5 then
		pose = FootLock.apply(state.model, pose, dt)
	elseif grounded and (key ~= "loco" or (s.mocapRunW or 0) < 0.5) then
		-- walking AND attacking: planted feet + procedural steps, so lunges and moving swings don't glide
		pose = FootLock.step(state.model, pose, dt, nil, key == "loco" or guarding, thrustDrop, clipFeet)
	else
		FootLock.reset(state.model)
	end

	if guarding or bothHands then
		s.holdW, s.holdSide = 1, 1 -- letting go of the guard starts with the left fist on the handle
	else
		pose = holdHandle(state, pose, dt)
	end
	easeAnkles(state, pose, guarding or (key == "loco" and (s.mocapRunW or 0) < 0.5), dt)
	for name, cf in target do
		local jointPose = pose[name] or cf
		if name == "Root" then jointPose += Vector3.xAxis * impactOffset(state, dt) end
		writeJoint(state, name, jointPose)
	end
	updateEdgeRoll(state, action ~= nil, dt)
	return true
end


-- ===== unarmed locomotion =====
local function stepUnarmedLoco(state: State, dt: number)
	local s = state :: any
	local model = state.model
	local humanoid = model:FindFirstChildOfClass("Humanoid")
	local root = model:FindFirstChild("HumanoidRootPart")
	if not humanoid or not root or not root:IsA("BasePart") then
		return
	end
	local idle = MocapPlayer.get(LOCO.idle)
	local walk, jog, sprint = MocapPlayer.get(LOCO.walk.clip), MocapPlayer.get(LOCO.jog.clip), MocapPlayer.get(LOCO.sprint.clip)
	if not (idle and walk and jog and sprint) then
		return
	end
	local on = LOCO_STATES[humanoid:GetState()] == true
	s.locoW = math.clamp((s.locoW or 0) + (if on then dt else -dt) / LOCO.fade, 0, 1)
	if s.locoW <= 0 then
		return
	end
	local lv = root.CFrame:VectorToObjectSpace(root.AssemblyLinearVelocity) * Vector3.new(1, 0, 1)
	local speed = lv.Magnitude
	local k = math.min(1, dt * LOCO.blendSpeed)
	local moving = speed > 1
	local sprinting = model:GetAttribute("Sprinting") == true and speed > LOCO.jog.speed
	s.locoMoveW = (s.locoMoveW or 0) + ((if moving then 1 else 0) - (s.locoMoveW or 0)) * k
	s.locoSprintW = (s.locoSprintW or 0) + ((if sprinting then 1 else 0) - (s.locoSprintW or 0)) * k
	s.locoWalkW = (s.locoWalkW or 0) + ((if speed < LOCO.walkBelow then 1 else 0) - (s.locoWalkW or 0)) * k

	-- direction relative to the facing (shift lock: sideways / backwards). 0 = forward, + = right.
	local heading = if moving then math.atan2(lv.X, -lv.Z) else 0
	local backwards = math.abs(heading) > math.rad(110)
	local legYaw = if backwards then heading - math.sign(heading) * math.pi else heading
	legYaw = math.clamp(legYaw, -LOCO.maxHipYaw, LOCO.maxHipYaw)
	s.locoYaw = (s.locoYaw or 0) + (legYaw - (s.locoYaw or 0)) * k
	local dir = if backwards then -1 else 1

	-- clip phases advance with the real speed, so the feet keep up with the ground
	local function advance(key: string, clip: MocapPlayer.Clip, clipSpeed: number): number
		local rate = math.clamp(speed / clipSpeed, LOCO.minRate, LOCO.maxRate)
		s[key] = ((s[key] or 0) + dt * rate * dir) % clip.length
		return s[key]
	end
	local tWalk = advance("locoTWalk", walk, LOCO.walk.speed)
	local tJog = advance("locoTJog", jog, LOCO.jog.speed)
	local tSprint = advance("locoTSprint", sprint, LOCO.sprint.speed)
	s.locoTIdle = ((s.locoTIdle or 0) + dt) % idle.length

	local run = MocapPlayer.blend(MocapPlayer.sample(jog, tJog, true), MocapPlayer.sample(sprint, tSprint, true), s.locoSprintW)
	local move = MocapPlayer.blend(run, MocapPlayer.sample(walk, tWalk, true), s.locoWalkW * (1 - s.locoSprintW))
	local idlePose = MocapPlayer.sample(idle, s.locoTIdle, true)
	move = table.clone(move)
	for _, name in { "Waist", "Neck" } do
		if move[name] and idlePose[name] then
			move[name] = move[name]:Lerp(idlePose[name], LOCO.torsoCalm)
		end
	end
	-- Counter-turn the waist so the head and guard keep their clip heading.
	local tau = 2 * math.pi
	local walkYaw = math.rad(5) * math.cos(tau * tWalk / walk.length + 2.89)
	local jogYaw = math.rad(7) * math.cos(tau * tJog / jog.length - 2.42)
	local sprintYaw = math.rad(8) * math.cos(tau * tSprint / sprint.length - 2.55)
	local runYaw = jogYaw + (sprintYaw - jogYaw) * s.locoSprintW
	local swing = runYaw + (walkYaw - runYaw) * s.locoWalkW * (1 - s.locoSprintW)
	s.unarmedMotion = s.unarmedMotion or {}
	local lean = accelerationLean(s.unarmedMotion, root, dt)
	if move.Root and move.Waist then
		move.Root = lean * CFrame.Angles(0, swing, 0) * move.Root
		move.Waist = CFrame.Angles(0, -swing, 0) * move.Waist
	end
	local pose = MocapPlayer.blend(idlePose, move, s.locoMoveW)
	-- legs turn toward the movement, the upper body turns back to keep facing forward
	if math.abs(s.locoYaw) > 1e-3 then
		pose = table.clone(pose)
		local yaw = s.locoYaw * s.locoMoveW
		if pose.Root then
			pose.Root = CFrame.Angles(0, -yaw, 0) * pose.Root
		end
		if pose.Waist then
			pose.Waist = CFrame.Angles(0, yaw * 0.8, 0) * pose.Waist
		end
		if pose.Neck then
			pose.Neck = CFrame.Angles(0, yaw * 0.2, 0) * pose.Neck
		end
	end

	local w = s.locoW * s.locoW * (3 - 2 * s.locoW)
	if model:GetAttribute("DebugLoco") then
		model:SetAttribute("LocoDbg", string.format("w %.2f move %.2f sprint %.2f walk %.2f speed %.1f yaw %.0f state %s tJog %.2f",
			w, s.locoMoveW, s.locoSprintW, s.locoWalkW, speed, math.deg(s.locoYaw), humanoid:GetState().Name, s.locoTJog))
	end
	for name, cf in pose do
		local joint = state.joints[name]
		if joint then
			local current: CFrame = (joint :: any).Transform
			writeJoint(state, name, if w >= 1 then cf else current:Lerp(cf, w))
		end
	end
end

-- ===== fists (sword sheathed) =====
-- Punches/kicks are mocap clips timed like the sword: clip start -> strike over the windup, strike -> end over
-- the recovery (both capped at FIST_PLAY_RATE x real speed). Block = a held guard pose. Everything is layered
-- over the normal Roblox animations with a weight that fades in/out, so idle/walk stay untouched otherwise.
local function isFistAttack(action: any): boolean
	return action ~= nil and action.kind == "Attack" and type(action.attackName) == "string"
		and string.sub(action.attackName, 1, 4) == "Fist"
end

local FREE_RIGHT = { Right = true }
local FREE_LEFT = { Left = true }
local function stepFists(state: State, dt: number, elapsed: number)
	local s = state :: any
	local action = state.action :: any
	local key: any, target: { [string]: CFrame }? = nil, nil
	local punch: string? = nil
	if isFistAttack(action) then
		local light = FIST_CLIPS.light
		local name = if action.attackName == "FistHeavy" then FIST_CLIPS.heavy else light[((action.combo or 1) - 1) % #light + 1]
		local clip = MocapPlayer.get(name)
		if clip then
			punch = name
			local timing = FIST_TIMING[name]
			local strike = clip.strikes[1] or clip.length * 0.4
			local w, r = action.windup or 0.2, action.recovery or 0.2
			local a = math.max(0, strike - w * FIST_PLAY_RATE)
			local b = math.min(clip.length, strike + r * FIST_PLAY_RATE)
			local t = if timing then attackTime(timing, elapsed, w, r, nil)
				elseif elapsed < w then a + (strike - a) * (elapsed / w) else strike + (b - strike) * math.min(1, (elapsed - w) / r)
			s.fistClip, s.fistTime = clip, t
			key, target = action, MocapPlayer.sample(clip, t)
		end
	elseif action and action.kind == "Transient" and FIST_REACTIONS[action.clipKey or ""] then
		local r = FIST_REACTIONS[action.clipKey]
		local clip = MocapPlayer.get(r.clip)
		if clip then
			local k = math.clamp((os.clock() - action.start) / math.max(action.duration, 0.01), 0, 1)
			key, target = action, MocapPlayer.sample(clip, r.from + (r.to - r.from) * k)
		end
	elseif state.blockW > 0.3 and not action and state.rigR and state.rigL then
		local G = FIST_GUARD
		local sR, eR, wR = ArmIK.solve(state.rigR, G.right, G.thumb, G.poleRight)
		local sL, eL, wL = ArmIK.solve(state.rigL, G.left, G.thumb, G.poleLeft)
		key, target = "guard", {
			RightShoulder = sR, RightElbow = eR, RightWrist = wR,
			LeftShoulder = sL, LeftElbow = eL, LeftWrist = wL,
			Waist = CFrame.Angles(-G.lean, 0, 0),
		}
	end

	-- weight over the Roblox animations
	local goal = if target then 1 else 0
	local rate = if goal > (s.fistW or 0) then 1 / FIST_FADE_IN else 1 / FIST_FADE_OUT
	s.fistW = math.clamp((s.fistW or 0) + math.sign(goal - (s.fistW or 0)) * dt * rate, 0, 1)
	if target then
		if key ~= s.fistKey then
			-- crossfade from what is on screen (previous punch's end pose, or the walk) into the new one
			s.fistFadeDuration = if punch == "UnarmedJabR" and s.lastPunch == "UnarmedKickR" then 0.14 else FIST_FADE_IN
			s.lastPunch = punch
			s.fistKey = key
			s.fistFrom = if (s.fistW or 0) > 0.05 then table.clone(state.lastWritten) else nil
			s.fistFadeStart = os.clock()
		end
		local k = math.clamp((os.clock() - (s.fistFadeStart or 0)) / (s.fistFadeDuration or FIST_FADE_IN), 0, 1)
		k = k * k * (3 - 2 * k)
		if s.fistFrom and k < 1 then
			target = MocapPlayer.blend(s.fistFrom, target, k)
		end
		s.fistLast = target
		if not punch then s.fistClip = nil end
	else
		s.fistKey = nil
		if s.fistClip and s.fistW > 0 then
			s.fistTime = math.min(s.fistClip.length, s.fistTime + dt * 0.5)
			s.fistLast = MocapPlayer.sample(s.fistClip, s.fistTime)
		end
	end
	local pose = target or s.fistLast
	local w = s.fistW
	if not pose or w <= 0 then
		s.fistLast, s.fistClip = nil, nil
		s.lastPunch = nil
		FootLock.reset(state.model)
		return
	end
	w = w * w * (3 - 2 * w)
	for name, cf in pose do
		local joint = state.joints[name]
		if joint then
			local current: CFrame = (joint :: any).Transform -- the Roblox animation (Animator wrote it this frame)
			local last = state.lastWritten[name]
			if last and current == last then
				current = CFrame.identity
			end
			writeJoint(state, name, current:Lerp(cf, w))
		end
	end
	-- planted feet while punching on the move (the clips are in place; the lunge moves the body)
	local humanoid = state.model:FindFirstChildOfClass("Humanoid")
	if target and humanoid and humanoid.FloorMaterial ~= Enum.Material.Air and w > 0.9 then
		local free = nil
		if punch and FIST_TIMING[punch] and elapsed <= action.windup + 0.5 * action.recovery then
			free = if punch == "UnarmedCrossL" then FREE_LEFT else FREE_RIGHT
		end
		local stepped = FootLock.step(state.model, table.clone(state.lastWritten), dt, free, false, 0)
		for _, name in { "RightHip", "RightKnee", "RightAnkle", "LeftHip", "LeftKnee", "LeftAnkle", "Root" } do
			if stepped[name] then
				local jointPose = stepped[name]
				if name == "Root" then jointPose += Vector3.xAxis * impactOffset(state, dt) end
				writeJoint(state, name, jointPose)
			end
		end
	else
		FootLock.reset(state.model)
	end
end

-- ===== dash =====
-- Procedural, direction-aware dash pose layered over whatever the body is doing (mocap, fists, Roblox walk):
-- body drops low and leans into the move, the leg on that side reaches out, the other trails bent (a skid),
-- free arms trail behind. The direction is read from the body's own velocity, so it works for everyone.
local DASH_ANIM_IN = 0.05
local DASH_ANIM_HOLD = 0.22
local DASH_ANIM_OUT = 0.16
local DASH_DROP = 0.45 -- studs the hips drop (the lead leg must still reach: cos(lead) <= 1 - drop / leg)
local DASH_LEAN = math.rad(24) -- whole-body lean into the move
local DASH_TORSO_LEAN = math.rad(10) -- extra upper-body lean
local DASH_LEAD_LEG = math.rad(52) -- lead leg swings out toward the move
local DASH_TRAIL_LEG = math.rad(-28) -- trailing leg swings away from it
local DASH_TRAIL_KNEE = math.rad(-65) -- ...bent
local DASH_LEAD_KNEE = math.rad(-18)
local DASH_ARM_TRAIL = math.rad(25) -- free arm swings back (40 threw the sword-stance arm above the shoulder)

local function applyDashOverlay(state: State)
	local s = state :: any
	-- Debug: attribute DebugDash = "x,z" (root space, e.g. "0,-1" forward, "1,0" right) holds the full dash pose
	local debugDash = state.model:GetAttribute("DebugDash")
	if type(debugDash) == "string" then
		local x, z = string.match(debugDash, "^([%-%d%.]+),([%-%d%.]+)$")
		if x and z then
			local lift = if s.dash then s.dash.lift else nil
			s.dash = { start = os.clock() - DASH_ANIM_IN - 0.01, dir = Vector3.new(tonumber(x) :: number, 0, tonumber(z) :: number).Unit, lift = lift }
		end
	end
	local dash = s.dash
	if not dash then
		return
	end
	local e = os.clock() - dash.start
	local total = DASH_ANIM_IN + DASH_ANIM_HOLD + DASH_ANIM_OUT
	if e >= total then
		s.dash = nil
		FootLock.reset(state.model) -- feet re-plant where they landed
		return
	end
	local root = state.model:FindFirstChild("HumanoidRootPart")
	if not root or not root:IsA("BasePart") then
		return
	end
	-- latch the direction from the first frames with real speed (root space: +X right, -Z forward)
	if not dash.dir then
		local lv = root.CFrame:VectorToObjectSpace(root.AssemblyLinearVelocity) * Vector3.new(1, 0, 1)
		if lv.Magnitude > 20 then
			dash.dir = lv.Unit
		elseif e > 0.08 then
			dash.dir = Vector3.new(0, 0, 1) -- no speed seen: assume the standing back-hop
		else
			return
		end
	end
	local w = if e < DASH_ANIM_IN then e / DASH_ANIM_IN
		elseif e < DASH_ANIM_IN + DASH_ANIM_HOLD then 1
		else 1 - (e - DASH_ANIM_IN - DASH_ANIM_HOLD) / DASH_ANIM_OUT
	w = w * w * (3 - 2 * w)
	local fwd, side = -dash.dir.Z, dash.dir.X -- +fwd = forward, +side = right
	-- rotations (root space): -X pitches the torso forward / +X swings a hanging limb forward;
	-- -Z rolls the torso toward +X / +Z swings a hanging limb toward +X
	-- Everything is aimed in ROOT space (where the move direction is known) and converted into each joint's
	-- parent frame, so it works on top of any stance (the sword stance turns the hips 70 deg, the torso 50).
	local function jointT(name: string): CFrame?
		local joint = state.joints[name]
		return if joint then (joint :: any).Transform else nil
	end
	local function rotateInRoot(name: string, parentRot: CFrame, delta: CFrame)
		-- turn the child part about its joint by `delta` (root space): T' = P^-1 * delta * P * T
		local t = jointT(name)
		if t then
			writeJoint(state, name, (parentRot:Inverse() * CFrame.identity:Lerp(delta, w) * parentRot) * t)
		end
	end
	local lean = CFrame.Angles(-fwd * DASH_LEAN, 0, -side * DASH_LEAN)
	-- hips: drop + lean on top of the current pose (keeps the stance's hip turn)
	local rootCur = jointT("Root") or CFrame.identity
	-- keep both feet above the ground: measure last frame's lowest foot and lift the hips by that much
	local humanoid = state.model:FindFirstChildOfClass("Humanoid")
	if humanoid then
		local ground = -(humanoid.HipHeight + root.Size.Y / 2)
		local lowest = math.huge
		for _, footName in { "RightFoot", "LeftFoot" } do
			local foot = state.model:FindFirstChild(footName)
			if foot and foot:IsA("BasePart") then
				lowest = math.min(lowest, root.CFrame:PointToObjectSpace(foot.Position).Y - foot.Size.Y / 2)
			end
		end
		if lowest < math.huge then
			dash.lift = math.clamp((dash.lift or 0) + (ground - lowest), 0, DASH_DROP + 0.6) -- the sword stance already sits low
		end
	end
	local rootNew = rootCur:Lerp(CFrame.new(0, -DASH_DROP + (dash.lift or 0), 0) * lean * rootCur, w)
	writeJoint(state, "Root", rootNew)
	local L = rootNew.Rotation -- LowerTorso orientation in root space
	-- legs: lead leg reaches toward the move, the other trails bent (aimed in root space, so no stance twist)
	local leadRight = side > 0.2 or (math.abs(side) <= 0.2)
	local function legTarget(amount: number): CFrame
		return L:Inverse() * CFrame.Angles(fwd * amount, 0, side * amount)
	end
	local legs: { [string]: CFrame } = {
		RightHip = legTarget(if leadRight then DASH_LEAD_LEG else DASH_TRAIL_LEG),
		LeftHip = legTarget(if leadRight then DASH_TRAIL_LEG else DASH_LEAD_LEG),
		RightKnee = CFrame.Angles(if leadRight then DASH_LEAD_KNEE else DASH_TRAIL_KNEE, 0, 0),
		LeftKnee = CFrame.Angles(if leadRight then DASH_TRAIL_KNEE else DASH_LEAD_KNEE, 0, 0),
	}
	for name, target in legs do
		local t = jointT(name)
		if t then
			writeJoint(state, name, t:Lerp(target, w))
		end
	end
	-- upper body: extra lean; free arms swing back against the move (the sword arm keeps its guard)
	rotateInRoot("Waist", L, CFrame.Angles(-fwd * DASH_TORSO_LEAN, 0, -side * DASH_TORSO_LEAN * 0.5))
	local U = L * (jointT("Waist") or CFrame.identity).Rotation -- UpperTorso orientation in root space
	local trail = CFrame.Angles(-fwd * DASH_ARM_TRAIL, 0, -side * DASH_ARM_TRAIL)
	rotateInRoot("LeftShoulder", U, trail)
	if state.model:GetAttribute("HasSword") ~= true then
		rotateInRoot("RightShoulder", U, trail)
	end
end

-- ===== draw / sheathe (sword on the back) =====
-- Right arm by IK through keyframes in UpperTorso space (+X right, +Y up, -Z forward, +Z back), timed on the
-- server clock so the hand is on the hilt exactly when the server moves the sword between back and hand.
-- Blade swings through the back plane and over the shoulder, so it stays clear of the body.
-- "wrist" in the keys is the point of the handle inside the fist; applySheathOverlay finds the wrist from it.
type SheathKey = { t: number, wrist: Vector3, blade: Vector3 }
local SW = Config.Sword
local _sheathKeys: { draw: { SheathKey }, sheathe: { SheathKey } }? = nil
local function sheathKeys(rig: ArmIK.Rig)
	if _sheathKeys then
		return _sheathKeys
	end
	local fist = (SW.BACK_SHEATH_C0 * CFrame.new(0, -0.3, 0)).Position -- where the hand holds the hilt
	local d = SW.BACK_BLADE_DIR
	local sh = rig.shoulder
	local raise = sh + Vector3.new(0.3, 0.5, -0.3)
	local behind = fist + Vector3.new(0.1, 0.3, 0)
	local over = sh + Vector3.new(0.4, 1.0, -0.2)
	local left = Vector3.new(-0.8, 0.4, 0.8).Unit -- behind the head, also when the chest is turned
	local up = Vector3.new(0, 1, 0.2).Unit
	_sheathKeys = {
		draw = {
			{ t = 0.18, wrist = raise, blade = Vector3.new(0, -1, 0) },
			{ t = SW.DRAW_GRAB / SW.DRAW_TIME, wrist = fist, blade = d }, -- grab
			{ t = 0.62, wrist = behind, blade = left }, -- blade sweeps up behind the back
			{ t = 0.8, wrist = over, blade = up }, -- over the shoulder, then into guard
		},
		sheathe = {
			{ t = 0.25, wrist = over, blade = up },
			{ t = 0.45, wrist = behind, blade = left },
			{ t = SW.SHEATHE_INSERT / SW.SHEATHE_TIME, wrist = fist, blade = d }, -- blade in, let go
			{ t = 0.8, wrist = raise, blade = Vector3.new(0, -1, 0) },
		},
	}
	return _sheathKeys
end

local function applySheathOverlay(state: State, serverNow: number)
	local s = state :: any
	local act = s.sheathAction
	local rig = state.rigR
	if not act or not rig then
		return
	end
	local dur = if act.draw then SW.DRAW_TIME else SW.SHEATHE_TIME
	local k = (serverNow - act.start) / dur
	if k >= 1 or k < 0 then
		if k >= 1 then
			s.sheathAction = nil
		end
		return
	end
	local keys = if act.draw then sheathKeys(rig).draw else sheathKeys(rig).sheathe
	-- before the first key: the arm starts from wherever it is (weight ramps in)
	local wrist, blade = keys[1].wrist, keys[1].blade
	for i = 1, #keys - 1 do
		local a, b = keys[i], keys[i + 1]
		if k >= a.t and k < b.t then
			local u = (k - a.t) / (b.t - a.t)
			u = u * u * (3 - 2 * u)
			wrist = a.wrist:Lerp(b.wrist, u)
			blade = slerp(a.blade, b.blade, u)
			break
		elseif k >= b.t then
			wrist, blade = b.wrist, b.blade
		end
	end
	local w = math.min(1, k / keys[1].t) -- ramp in
	if k > keys[#keys].t then
		w = 1 - (k - keys[#keys].t) / (1 - keys[#keys].t) -- ramp out into whatever pose follows
	end
	w = math.clamp(w, 0, 1)
	local pole = Vector3.new(1, 0.3, 0.3).Unit
	local sword = state.model:FindFirstChild("WB_Sword")
	local held = sword and sword:GetAttribute("HandC0")
	local grip = if typeof(held) == "CFrame" then held else CFrame.Angles(math.rad(90), 0, 0)
	local centre = handCentre(state.model, "Right")
	local inFist = centre + (grip * CFrame.new(0, -0.3, 0)).Position
	local sR, eR, wR = ArmIK.solve(rig, wrist, blade, pole)
	for _ = 1, 2 do
		sR, eR, wR = ArmIK.solve(rig, wrist - (sR * eR * wR).Rotation * inFist, blade, pole)
	end
	-- the solver's hand turns over when the forearm passes the line of the blade: roll it there in small steps instead
	local hand = (sR * eR * wR).Rotation
	if act.hand then
		local kept = Route.carryHandTo(act.hand, blade)
		local most = math.rad(900) --[[ rad/s around the handle ]] * math.max(0, serverNow - act.at)
		hand = kept * CFrame.Angles(0, 0, math.clamp(Route.rollBetween(kept, hand), -most, most))
		sR, eR = ArmIK.solve(rig, wrist - hand * inFist, blade, pole)
		wR = (sR * eR).Rotation:Inverse() * hand
	end
	act.hand, act.at = hand, serverNow
	-- between the carry and the keys, with the sword in the hand: around the body
	local toCarry = act.draw and k > keys[#keys].t
	if toCarry or (not act.draw and k < keys[1].t) then
		local carry = table.clone(state.lastWritten)
		local over = table.clone(carry)
		over.RightShoulder, over.RightElbow, over.RightWrist = sR, eR, wR
		local from, to = if toCarry then over else carry, if toCarry then carry else over
		local a, b = Route.readHold(rig, centre, from), Route.readHold(rig, centre, to)
		if a and b then
			act.route = act.route or { from = a, goal = b.blade, via = Route.findRoute(state, rig, a, b, from, to) }
			local u = if toCarry then 1 - w else w
			local out = Route.followRoute(state, from, act.route, to, u * u * (3 - 2 * u))
			sR, eR, wR, w = out.RightShoulder, out.RightElbow, out.RightWrist, 1
		end
	end
	-- On the back the sword lies flat, in the fist its edge follows the forearm: roll from one to the other while it moves,
	-- so it does not jump when it changes hands.
	local weld = handGrip(state.model)
	if weld then
		local inHand = (sR * eR * wR).Rotation * grip.Rotation
		local flat = inHand:VectorToObjectSpace(SW.BACK_SHEATH_C0.ZVector)
		local roll = math.atan2(flat.X, flat.Z)
		roll -= math.round(roll / math.pi) * math.pi -- double-edged
		if act.draw then
			act.roll = act.roll or roll
			local from = SW.DRAW_GRAB / SW.DRAW_TIME
			local u = math.clamp((k - from) / (keys[#keys].t - from), 0, 1)
			roll = act.roll * (1 - u * u * (3 - 2 * u))
		else
			local u = math.clamp(k / (SW.SHEATHE_INSERT / SW.SHEATHE_TIME), 0, 1)
			roll *= u * u * (3 - 2 * u)
		end
		weld.C0 = grip * CFrame.Angles(0, roll, 0)
	end
	for name, ik in { RightShoulder = sR, RightElbow = eR, RightWrist = wR } do
		local joint = state.joints[name]
		if joint then
			local current: CFrame = (joint :: any).Transform
			writeJoint(state, name, current:Lerp(ik, w))
		end
	end
end

-- From the mocap / guard layer into the clip + IK layer: ease over from what was on screen instead of jumping.
local function handOver(state: State, shown: CFPose?, dt: number)
	local s = state :: any
	if not s.handover then
		return
	end
	s.handFrom = if s.handover == 0 then shown else s.handFrom
	s.handover += dt / HANDOVER
	if s.handover >= 1 or not s.handFrom then
		s.handover, s.handFrom = nil, nil
		return
	end
	local k = Ease.smooth(s.handover)
	for name, from in s.handFrom do
		local joint = state.joints[name]
		if joint then
			writeJoint(state, name, from:Lerp((joint :: any).Transform, k))
		end
	end
end

local function stepModel(state: State, dt: number, serverNow: number, clockNow: number)
	local model = state.model
	local isMe = model == _player.Character
	local hasSword = model:GetAttribute("HasSword") == true

	local defending = if isMe then InputController.isDefending else model:GetAttribute("Defending") == true
	if defending and state.impact and Players:GetPlayerFromCharacter(model) then state.impact = nil end
	local broken = model:GetAttribute("Broken") == true
	state.blockW += ((if defending and not broken then 1 else 0) - state.blockW) * math.min(1, dt * BLOCK_BLEND_SPEED)
	state.brokenW += ((if broken then 1 else 0) - state.brokenW) * math.min(1, dt * BROKEN_BLEND_SPEED)

	-- Action layer (or a frozen debug pose)
	local actionPose: Compiled?, actionW, elapsed = nil, 0, 0
	local debugPose = model:GetAttribute("DebugPose")
	local debugAttack = model:GetAttribute("DebugAttack") -- "PlayerLight|combo|seconds": freeze an attack at a moment (filmstrips)
	if type(debugAttack) == "string" and debugAttack ~= "" then
		local name, combo, t = string.match(debugAttack, "^(%w+)|(%d+)|([%d%.]+)$")
		local key = name and (name .. combo)
		if name and (not state.action or (state.action :: any).debugKey ~= key) then
			startAttack(model, name, tonumber(combo), 0)
			if state.action then
				(state.action :: any).debugKey = key
			end
		end
		if state.action and t then
			actionPose, actionW, elapsed = sampleAction(state.action, tonumber(t) :: number, clockNow)
			actionPose = actionPose or state.action.keys and (state.action.keys :: any)[5].pose
		end
	elseif type(debugPose) == "string" and debugPose ~= "" then
		local group, part = string.match(debugPose, "^(%w+)%.?(%w*)$")
		local p = if group and part ~= "" then ((Poses.Attacks :: any)[group] or {})[part] else (Poses :: any)[group or ""]
		if type(p) == "table" then
			actionPose, actionW = compiledAttack(p), 1
		end
	elseif state.action then
		actionPose, actionW, elapsed = sampleAction(state.action, serverNow, clockNow)
		if not actionPose then
			state.action = nil
		end
	end
	state.currentPose = actionPose
	state.currentW = if actionPose then actionW else 0

	-- Trail during the swing
	if hasSword then
		if not state.trail or not state.trail.Parent then
			state.trail = setupTrail(model)
		end
		local action = state.action
		if state.trail then
			local active = action ~= nil and action.kind == "Attack" and elapsed >= action.trailFrom and elapsed <= action.trailTo
			if active and not state.trail.Enabled then
				local swing = action :: any
				styleTrail(state.trail, swing.attackName == "PlayerHeavy" or swing.attackName == "NpcHeavy"
					or swing.attackName == "NpcSweep"
					or (swing.attackName == "PlayerLight" and swing.combo == Config.Combat.LIGHT_ATTACK_CHAIN))
			end
			state.trail.Enabled = active
		end
	end

	if USE_CLIPS then
		-- Real clips own the body: action clip timed by the server clock, held block / stagger, combat idle.
		updateClip(model, state.action, elapsed)
		local rootPart = model:FindFirstChild("HumanoidRootPart")
		local v = if rootPart and rootPart:IsA("BasePart") then rootPart.AssemblyLinearVelocity else Vector3.zero
		local moving = Vector3.new(v.X, 0, v.Z).Magnitude > 3
		local blockData = AnimClips.Block
		setHeld(model, "Hit", broken and not state.action, 1, 1.45)
		if hasSword and USE_MOCAP then
			if stepMocap(state, dt, elapsed, moving, Vector3.new(v.X, 0, v.Z).Magnitude) then
				setHeld(model, "Idle", false, 0)
				;(state :: any).handover = 0
				return
			end
			updateEdgeRoll(state, false, dt) -- parry, stagger: the last swing's roll eases out
		end
		-- (the guard above replaced this clip; it is left for when the sword clips are missing)
		setHeld(model, "Block", hasSword and state.blockW > 0.5 and not state.action, 1, blockData.hold, blockData.start)
		easeAnkles(state, nil, false, dt)
		local shown = if (state :: any).handover == 0 then table.clone(state.lastWritten) else nil
		if hasSword then
			setHeld(model, "Idle", true, if moving or state.action then 0.05 else 1)
			-- Angled idle stance (shift lock keeps the root squared to the camera; the body turns toward the sword side)
			local still = not moving and not state.action and state.blockW < 0.1
			state.idleStanceW += ((if still then 1 else 0) - state.idleStanceW) * math.min(1, dt * 6)
			if state.idleStanceW > 0.01 then
				local offset = compiled(IDLE_OFFSET_POSE)
				for name, off in offset.body do
					local joint = state.joints[name]
					if joint then
						writeJoint(state, name, (joint :: any).Transform * CFrame.identity:Lerp(off, state.idleStanceW))
					end
				end
			end
			-- Hybrid: the clip moves the body; the sword arms are ours (real grip, blade in arcs, timed to the hit).
			local torso = model:FindFirstChild("UpperTorso")
			if torso and torso:IsA("BasePart") and rootPart and rootPart:IsA("BasePart") then
				applySwordArms(state, actionPose, actionW, torso.CFrame.Rotation:Inverse() * rootPart.CFrame.Rotation)
				handOver(state, shown, dt)
			end
		else
			-- No sword in hand: mocap idle/walk/jog/sprint (Quaternius) over the Roblox animations, fists on top
			setHeld(model, "Idle", false, 0)
			state.idleStanceW = 0
			stepUnarmedLoco(state, dt)
			stepFists(state, dt, elapsed)
		end
		return
	end

	local root = model:FindFirstChild("HumanoidRootPart")
	local velocity = if root and root:IsA("BasePart") then root.AssemblyLinearVelocity else Vector3.zero
	local walking = Vector3.new(velocity.X, 0, velocity.Z).Magnitude > 3
	local lowerScale = if walking then WALKING_LOWER_BODY_WEIGHT else 1
	state.stanceLowerW += ((if walking then STANCE_WALKING_WEIGHT else 1) - state.stanceLowerW) * math.min(1, dt * 8)

	local ready = compiled(Poses.Ready)
	local block = compiled(Poses.Block)
	local brokenPose = compiled(Poses.Broken)

	-- ----- body joints -----
	for _, name in Poses.BODY_JOINTS do
		local joint = state.joints[name]
		if not joint then
			continue
		end
		local current: CFrame = (joint :: any).Transform
		local last = state.lastWritten[name]
		if last and current == last then
			current = CFrame.identity -- nothing else wrote it since us: start from rest
		end
		local scale = if Poses.LOWER_BODY[name] then lowerScale else 1
		local cf = current
		-- Combat stance under everything (sword holders only)
		if hasSword and ready.body[name] then
			cf = cf:Lerp(ready.body[name], if Poses.LOWER_BODY[name] then state.stanceLowerW else 1)
		end
		if block.body[name] and state.blockW > 0 then
			cf = cf:Lerp(block.body[name], state.blockW * scale)
		end
		if brokenPose.body[name] and state.brokenW > 0 then
			cf = cf:Lerp(brokenPose.body[name], state.brokenW * scale)
		end
		if actionPose and actionPose.body[name] and actionW > 0 then
			cf = cf:Lerp(actionPose.body[name], actionW * scale)
		end
		local speed = OVERLAP_SPEED[name]
		if speed then
			local prev = state.smoothed[name]
			if prev then
				cf = prev:Lerp(cf, 1 - math.exp(-speed * dt))
			end
			state.smoothed[name] = cf
		end
		writeJoint(state, name, cf)
	end

	-- ----- sword arm (IK) -----
	if not hasSword then
		return
	end
	-- Poses give arm directions relative to the CHARACTER's facing; IK works in UpperTorso space.
	-- Undo the hip + waist twist we just wrote, so the blade goes where the pose says however the torso turns.
	local rootT = state.lastWritten.Root or CFrame.identity
	local waistT = state.lastWritten.Waist or CFrame.identity
	applySwordArms(state, actionPose, actionW, (rootT.Rotation * waistT.Rotation):Inverse())
end

-- Sword arm by IK (+ left hand on the handle), layered Ready -> Block -> Broken -> Action.
-- toTorso converts character-space directions into UpperTorso space.
function applySwordArms(state: State, actionPose: Compiled?, actionW: number, toTorso: CFrame)
	local rigR = state.rigR
	if not rigR then
		return
	end
	local ready = compiled(Poses.Ready)
	local block = compiled(Poses.Block)
	local brokenPose = compiled(Poses.Broken)
	local arm = ready.arm :: Arm
	local grip = 0
	if state.blockW > 0.001 then
		arm = blendArm(arm, block.arm, state.blockW) :: Arm
		grip += (block.grip - grip) * state.blockW
	end
	if state.brokenW > 0.001 then
		arm = blendArm(arm, brokenPose.arm, state.brokenW) :: Arm
		grip += (brokenPose.grip - grip) * state.brokenW
	end
	if actionPose and actionW > 0 then
		if actionPose.arm then
			arm = blendArm(arm, actionPose.arm, actionW) :: Arm
		end
		grip += (actionPose.grip - grip) * actionW
	end

	local dirT = toTorso * arm.dir
	local bladeT = toTorso * arm.blade
	local poleT = toTorso * arm.pole

	local target = ArmIK.targetFrom(rigR, dirT, arm.reach)
	local sR, eR, wR = ArmIK.solve(rigR, target, bladeT, poleT)
	writeJoint(state, "RightShoulder", sR)
	writeJoint(state, "RightElbow", eR)
	writeJoint(state, "RightWrist", wR)

	-- ----- left hand joins the handle -----
	local rigL = state.rigL
	if grip > 0.01 and rigL then
		local sL, eL, wL = leftOnHandle(state, sR, eR, wR, GRIP_HANDLE_OFFSET, toTorso * DEFAULT_POLE_L)
		local function mix(name: string, ik: CFrame)
			local joint = state.joints[name]
			if joint then
				local base: CFrame = (joint :: any).Transform -- body pass already wrote shoulders/elbow
				if name == "LeftWrist" then
					local last = state.lastWritten[name]
					if last and base == last then
						base = CFrame.identity
					end
				end
				writeJoint(state, name, base:Lerp(ik, grip))
			end
		end
		mix("LeftShoulder", sL)
		mix("LeftElbow", eL)
		mix("LeftWrist", wL)
	end
end

-- On a dragon: sit astride with the hands on the reins. The walking and sword layers would make the rider stand
-- and step in the saddle. Angles in degrees: +X swings a hanging limb forward, +Z toward the right.
local SADDLE_POSE: { [string]: Vector3 } = {
	Root = Vector3.zero,
	Waist = Vector3.new(-8, 0, 0),
	Neck = Vector3.new(5, 0, 0),
	RightHip = Vector3.new(62, 0, 32),
	LeftHip = Vector3.new(62, 0, -32),
	RightKnee = Vector3.new(-65, 0, 0),
	LeftKnee = Vector3.new(-65, 0, 0),
	RightAnkle = Vector3.zero,
	LeftAnkle = Vector3.zero,
	RightShoulder = Vector3.new(32, 0, -6),
	LeftShoulder = Vector3.new(32, 0, 6),
	RightElbow = Vector3.new(45, 0, 0),
	LeftElbow = Vector3.new(45, 0, 0),
	RightWrist = Vector3.zero,
	LeftWrist = Vector3.zero,
}
local SADDLE_EASE = 10 -- how quickly the rider settles into the pose (per second)

local function sitInSaddle(state: State, dt: number)
	local k = 1 - math.exp(-SADDLE_EASE * dt)
	state.action, state.impact, state.parry = nil, nil, nil
	if state.trail then
		state.trail.Enabled = false
	end
	for name, angles in SADDLE_POSE do
		local goal = CFrame.Angles(math.rad(angles.X), math.rad(angles.Y), math.rad(angles.Z))
		writeJoint(state, name, (state.lastWritten[name] or CFrame.identity):Lerp(goal, k))
	end
	FootLock.reset(state.model)
	local s = state :: any
	s.mocapKey, s.mocapPrevAction, s.mocapLingerUntil, s.lastStrike = nil, nil, nil, nil -- blend from the seat afterwards
end

-- T-053b. The parapet drives an anchored root. Measure the rendered path, not velocity.
local ParapetPath = require(Modules:WaitForChild("ParapetPath"))
local STRIDE = 5.6 -- studs between successive contacts of the same foot
local CONTACT = 0.35 -- fraction of a stride in stance

local function newGait(state: State, root: BasePart): BalanceGait?
	local frames: { [string]: CFrame } = {}
	local ankles: { [string]: Instance } = {}
	for _, item in state.model:GetDescendants() do
		if item:IsA("Attachment") and item.Parent then
			frames[item.Parent.Name .. item.Name] = item.CFrame
		elseif (item.Name == "LeftAnkle" or item.Name == "RightAnkle")
			and (item:IsA("Motor6D") or item:IsA("AnimationConstraint")) then
			ankles[item.Name] = item
		end
	end
	local r0 = frames.HumanoidRootPartRootRigAttachment
	local r1 = frames.LowerTorsoRootRigAttachment
	if not r0 or not r1 then return nil end
	local legs: { [string]: BalanceLeg } = {}
	for _, side in { "Left", "Right" } do
		local hip = side .. "HipRigAttachment"
		local knee = side .. "KneeRigAttachment"
		local ankle = side .. "AnkleRigAttachment"
		local h0, h1 = frames["LowerTorso" .. hip], frames[side .. "UpperLeg" .. hip]
		local k0, k1 = frames[side .. "UpperLeg" .. knee], frames[side .. "LowerLeg" .. knee]
		local a0, a1 = frames[side .. "LowerLeg" .. ankle], frames[side .. "Foot" .. ankle]
		if not (h0 and h1 and k0 and k1 and a0 and a1) then return nil end
		local thigh, shin = h1.Position - k0.Position, k1.Position - a0.Position
		if math.min(thigh.Magnitude, shin.Magnitude) < 0.05 then return nil end
		local foot = state.model:FindFirstChild(side .. "Foot")
		if not foot or not foot:IsA("BasePart") then return nil end
		legs[side] = {
			h0 = h0, h1 = h1, k0 = k0, k1 = k1, a0 = a0, a1 = a1,
			thigh = thigh, shin = shin, sole = foot.Size.Y / 2 + a1.Y,
		}
	end
	-- Each wall has a small constant grade along Z. Remove it before detecting flight.
	local grade = 0
	for i = 1, 4 do
		local a, b = ParapetPath.bounds(i)
		if root.Position.Z >= b.Z then
			grade = (b.Y - a.Y) / (b.Z - a.Z)
			break
		end
	end
	return {
		r0 = r0, r1 = r1, legs = legs, ankles = ankles, last = root.Position,
		grade = grade, baseline = root.Position.Y - grade * root.Position.Z,
		cycle = 0.16, air = 0, land = 0, leading = 1,
	}
end

-- Align the actual attachment axis, including any rest offsets on a scaled R15 rig.
local function legBasis(up: Vector3): CFrame
	local right = (Vector3.xAxis - up * up.X).Unit
	return CFrame.fromMatrix(Vector3.zero, right, up)
end

local function placeFoot(pose: { [string]: CFrame }, side: string, leg: BalanceLeg,
	torso: CFrame, target: CFrame)
	local hip = torso * leg.h0
	local delta = target.Position - hip.Position
	local a, b = leg.thigh.Magnitude, leg.shin.Magnitude
	local d = math.clamp(delta.Magnitude, math.abs(a - b) + 0.001, a + b - 0.001)
	local axis = delta.Unit
	local pole = -Vector3.zAxis
	local forward = (pole - axis * pole:Dot(axis)).Unit
	local along = (a*a - b*b + d*d) / (2*d)
	local upper = axis * along + forward * math.sqrt(math.max(0, a*a - along*along))
	local lower = axis * d - upper
	local thigh = legBasis(-upper.Unit) * legBasis(leg.thigh.Unit):Inverse()
	local shin = legBasis(-lower.Unit) * legBasis(leg.shin.Unit):Inverse()
	pose[side .. "Hip"] = hip.Rotation:Inverse() * thigh * leg.h1.Rotation
	pose[side .. "Knee"] = (thigh * leg.k0.Rotation):Inverse() * shin * leg.k1.Rotation
	pose[side .. "Ankle"] = (shin * leg.a0.Rotation):Inverse() * target.Rotation * leg.a1.Rotation
end

local function balanceWalk(g: BalanceGait, root: BasePart, humanoid: Humanoid,
	pose: { [string]: CFrame }, dt: number)
	local cf = root.CFrame
	local delta = cf.Position - g.last
	g.last = cf.Position
	local distance = Vector3.new(delta.X, 0, delta.Z).Magnitude
	local height = cf.Y - g.grade * cf.Z - g.baseline
	local air = math.clamp((height - 0.04) / 1.1, 0, 1)
	if g.air == 0 and air > 0 then
		g.leading = if g.cycle < 0.5 then -1 else 1
	end
	if g.air == 1 and air < 1 then
		-- Bring the raised leg forward for first contact.
		g.cycle = if g.leading == 1 then 0 else 0.5
	end
	if g.air > 0 and air == 0 then g.land = 1 end
	g.air = air
	if air == 0 then
		g.cycle = (g.cycle + distance / STRIDE) % 1
	end
	local compression = math.sin(math.pi * g.land) * g.land
	g.land = math.max(0, g.land - dt / 0.32)
	local angle = 2 * math.pi * g.cycle
	local turn = math.rad(11) * math.cos(angle + 0.45) * (1 - air)
	local bob = 0.075 * math.cos(2 * (angle - math.pi * CONTACT))
	local sink = (0.30 - bob + 0.48 * compression) * (1 - air)
	pose.Root = CFrame.new(0, -sink, 0) * CFrame.Angles(0, turn, 0) * pose.Root
	pose.Waist *= CFrame.Angles(-0.22 * compression - 0.12 * air, -1.9 * turn, 0)
	pose.Neck *= CFrame.Angles(0, 0.9 * turn, 0)
	local torso = g.r0 * pose.Root * g.r1:Inverse()
	for side, leg in g.legs do
		local sign = if side == "Right" then 1 else -1
		local phase = (g.cycle + (if sign == 1 then 0 else 0.5)) % 1
		local t = math.clamp((phase - CONTACT) / (1 - CONTACT), 0, 1)
		-- During support local Z retreats exactly one stud per stud traveled.
		local z = STRIDE * (phase - CONTACT/2 - t*t*(3 - 2*t))
		local lift = math.sin(math.pi * t)
		local floorY = -humanoid.HipHeight - root.Size.Y/2 + leg.sole
		local foot = CFrame.new(sign * (0.19 + 0.12 * lift), floorY + 0.56 * lift, z)
			* CFrame.Angles(-0.36 * math.sin(2 * math.pi * t), 0, 0)
		if t == 0 and air == 0 then
			if not leg.pin then leg.pin = cf * foot end
			foot = cf:ToObjectSpace(leg.pin :: CFrame)
		else
			leg.pin = nil
		end
		local lead = sign == g.leading
		local leap = CFrame.new(sign * 0.32, floorY + (if lead then 1.22 else 0.68),
			if lead then -0.76 else 1.12) * CFrame.Angles(if lead then -0.2 else -0.78, 0, 0)
		placeFoot(pose, side, leg, torso, foot:Lerp(leap, air))
		local shoulder = side .. "Shoulder"
		pose[shoulder] = pose[shoulder]:Lerp(CFrame.Angles(0, 0, sign * math.rad(106)), air)
	end
end

local function stepBalance(state: State, humanoid: Humanoid, dt: number): boolean
	local value = state.model:GetAttribute("Balance")
	local active = typeof(value) == "number" and value == value
	if not active and not state.balanceWeight then return false end
	if state.model:GetAttribute("HasSword") == true then
		state.balanceWeight, state.balanceLean, state.balanceGait = nil, nil, nil
		return false
	end
	local k = 1 - math.exp(-16 * dt)
	local weight = state.balanceWeight or 0
	weight += ((if active then 1 else 0) - weight) * k
	local lean = state.balanceLean or 0
	if active then
		lean += (math.clamp(value :: number, -1, 1) - lean) * k
	end
	local done = not active and weight < 0.005
	state.balanceWeight = if done then nil else weight
	state.balanceLean = if done then nil else lean
	if state.trail then state.trail.Enabled = false end
	FootLock.reset(state.model)
	local pose = Poses.balance(lean, os.clock() * 10)
	local root = humanoid.RootPart
	if root and active then
		state.balanceGait = state.balanceGait or newGait(state, root)
	end
	local gait = state.balanceGait
	if gait and root then
		balanceWalk(gait, root, humanoid, pose, dt)
	end
	if done then state.balanceGait = nil end
	for name, target in pose do
		local joint = state.joints[name] or (gait and gait.ankles[name])
		if joint then
			local walk: CFrame = (joint :: any).Transform
			if walk == state.lastWritten[name] then walk = CFrame.identity end
			local result = if done then walk else walk:Lerp(target, weight)
			local motor = joint :: any
			motor.Transform = result
			state.lastWritten[name] = result
		end
	end
	return not done
end

local function onStep(dt: number)
	local serverNow = Workspace:GetServerTimeNow()
	local clockNow = os.clock()
	for _, player in Players:GetPlayers() do
		local character = player.Character
		if character then
			getState(character)
		end
	end
	for _, model in CollectionService:GetTagged(NPC_TAG) do
		if model:IsA("Model") and not _states[model] then
			getState(model)
		end
	end
	for model, state in _states do
		local humanoid = model.Parent and model:FindFirstChildOfClass("Humanoid")
		if not humanoid or humanoid.Health <= 0 then
			if state.trail then state.trail.Enabled = false end
			_tracks[model] = nil
			_playing[model] = nil
			_held[model] = nil
			_states[model] = nil
			continue
		end
		local rider = Players:GetPlayerFromCharacter(model)
		if rider and rider:GetAttribute("Mounted") == true then
			sitInSaddle(state, dt)
			continue
		end
		if stepBalance(state, humanoid, dt) then continue end
		local reaction = state.impact
		local parry = state.parry
		if (parry and clockNow < parry.release) or (reaction and clockNow < reaction.release) then
			for name, cf in state.lastWritten do writeJoint(state, name, cf) end
			continue
		end
		if parry and not parry.started then
			parry.started = true
			if parry.attacker then
				local hold = Config.Combat.PARRY_STUN - Impact.ParryAttackerStop - Impact.ParrySnap - Impact.ParryFade
				startTransient(model, Poses.Recoil, Impact.ParrySnap, hold, Impact.ParryFade, "Hit")
			else
				startTransient(model, Poses.Parry, Impact.ParrySnap, Impact.ParryHold, Impact.ParryFade, "Parry")
				state.parry = nil
			end
		end
		stepModel(state, dt, serverNow, clockNow)
		if parry and parry.attacker then
			local elapsed = clockNow - parry.release
			if elapsed >= Config.Combat.PARRY_STUN - Impact.ParryAttackerStop then
				state.parry = nil
			else
				throwArm(state, elapsed)
			end
		end
		applySheathOverlay(state, serverNow)
		applyDashOverlay(state)
		if reaction then
			local pose, weight = CombatFX.sampleReaction(reaction, clockNow)
			if pose then
				for name, cf in pose do
					local base = state.lastWritten[name] or CFrame.identity
					writeJoint(state, name, base:Lerp(cf, weight))
				end
			else
				state.impact = nil
			end
		end
	end
end

-- ===== your own lunge =====

local function nearestOtherFighter(root: BasePart): number
	local best = math.huge
	local function check(model: Instance)
		if model:IsA("Model") and model ~= _player.Character then
			local r = model:FindFirstChild("HumanoidRootPart")
			if r and r:IsA("BasePart") then
				local offset = r.Position - root.Position
				-- only people roughly in front of us
				if offset:Dot(root.CFrame.LookVector) > 0 then
					best = math.min(best, offset.Magnitude)
				end
			end
		end
	end
	for _, npc in CollectionService:GetTagged(NPC_TAG) do
		check(npc)
	end
	for _, player in Players:GetPlayers() do
		if player.Character then
			check(player.Character)
		end
	end
	return best
end

local function lungeSelf(def: Config.AttackDef, serverStart: number, finisher: boolean)
	local distance = def.lunge or 0
	if finisher then
		distance *= 2
	end
	if distance <= 0 then
		return
	end
	local startIn = def.windup * LUNGE_START - (Workspace:GetServerTimeNow() - serverStart)
	local duration = def.windup * (1 - LUNGE_START)
	task.delay(math.max(0, startIn), function()
		local character = _player.Character
		local root = character and character:FindFirstChild("HumanoidRootPart")
		if not root or not root:IsA("BasePart") or character:GetAttribute("Stunned") or character:GetAttribute("AttackLocked") then
			return
		end
		local room = nearestOtherFighter(root) - LUNGE_STOP_DISTANCE
		local travel = math.clamp(math.min(distance, room), 0, distance)
		if travel < 0.3 then
			return
		end
		local look = root.CFrame.LookVector * Vector3.new(1, 0, 1)
		local attachment = Instance.new("Attachment")
		attachment.Parent = root
		local velocity = Instance.new("LinearVelocity")
		velocity.Attachment0 = attachment
		velocity.VelocityConstraintMode = Enum.VelocityConstraintMode.Plane
		velocity.PrimaryTangentAxis = Vector3.xAxis
		velocity.SecondaryTangentAxis = Vector3.zAxis
		local speed = travel / duration
		velocity.PlaneVelocity = Vector2.new(look.Unit.X, look.Unit.Z) * speed
		velocity.MaxForce = math.huge
		velocity.RelativeTo = Enum.ActuatorRelativeTo.World
		velocity.Parent = root
		task.delay(duration, function()
			velocity:Destroy()
			attachment:Destroy()
		end)
	end)
end

-- ===== combat events =====

function startAttack(model: Model, attackName: string, combo: number?, serverStart: number)
	local state = getState(model)
	local def = (Config.Attacks :: any)[attackName] :: Config.AttackDef?
	if not state or not def then
		return
	end
	local p = Poses.forAttack(attackName, combo)
	local w, r = def.windup, def.recovery
	local keys: { Key } = {
		{ t = w * KEY_TIMES.antic, pose = compiledAttack(p.antic), ease = Ease.outSine },
		{ t = w * KEY_TIMES.coil, pose = compiledAttack(p.coil), ease = Ease.inOutSine },
		{ t = w, pose = compiledAttack(p.contact), ease = Ease.inQuad },
		{ t = w + r * FOLLOW_AT, pose = compiledAttack(p.follow), ease = Ease.outCubic },
		{ t = w + r * SETTLE_AT, pose = compiledAttack(p.settle), ease = Ease.inOutSine },
	}
	state.action = {
		kind = "Attack",
		start = serverStart,
		from = state.currentPose,
		fromW = state.currentW,
		duration = w + r,
		keys = keys,
		trailFrom = w * 0.70,
		trailTo = w + r * 0.35,
		pose = nil,
		fadeIn = 0,
		hold = 0,
		fadeOut = 0,
		frozenAt = nil,
		frozenUntil = 0,
	}
	;(state.action :: any).windup = w
	;(state.action :: any).recovery = r
	;(state.action :: any).combo = combo or 1 -- mocap: which strike of the combo clip
	;(state.action :: any).attackName = attackName
	if not isFistAttack(state.action) then
		playClip(model, AnimClips.forAttack(attackName, combo), state.action)
	end

	if model == _player.Character then
		local finisher = (attackName == "PlayerLight" and combo == Config.Combat.LIGHT_ATTACK_CHAIN)
			or (attackName == "FistLight" and combo == Config.Combat.FIST_ATTACK_CHAIN)
		lungeSelf(def, serverStart, finisher)
	else
		-- Glint at the coil: the "parry now" tell (red = unparryable, dodge it).
		local delayToCoil = w * KEY_TIMES.coil - (Workspace:GetServerTimeNow() - serverStart)
		task.delay(math.max(0, delayToCoil), function()
			if not state.parry and state.action and state.action.keys == keys then
				emitGlint(state, def.unparryable == true)
			end
		end)
	end
end

local function onFx(kind: string, a: Instance?, b: Instance?, extra: any)
	if kind == Net.FX.Dash then
		local model = asModel(a)
		local state = model and _states[model]
		if model and state and Players:GetPlayerFromCharacter(model) then state.impact, state.parry = nil, nil end
	end
	if kind == Net.FX.Sheath then
		local model = asModel(a)
		local state = model and getState(model)
		if state and type(extra) == "table" then
			(state :: any).sheathAction = { draw = extra.draw == true, start = (extra.t :: number?) or Workspace:GetServerTimeNow() }
		end
		return
	end
	if kind == Net.FX.Windup then
		local model = asModel(a)
		if model and type(extra) == "table" then
			local state = _states[model]
			if state then state.impact, state.parry = nil, nil end
			startAttack(model, extra.attack, extra.combo, (extra.t :: number?) or Workspace:GetServerTimeNow())
		end
	elseif kind == Net.FX.Parry then
		parryStop(asModel(a), false)
		parryStop(asModel(b), true)
	elseif kind == Net.FX.Hit or kind == Net.FX.Block then
		local strong = kind == Net.FX.Hit and type(extra) == "table" and extra.strong
		local duration = if kind == Net.FX.Block then Impact.BlockStop elseif strong then Impact.HeavyStop else Impact.LightStop
		local release = hitStop(asModel(b), duration) + (if strong then Impact.HeavyVictimExtra else Impact.LightVictimExtra)
		local model = asModel(a)
		local state = model and getState(model)
		if kind == Net.FX.Hit and state and type(extra) == "table" and extra.interrupt ~= false then
			state.parry = nil
			local prior = state.impact
			if not prior or not prior.down or extra.down then
				local root = state.model:FindFirstChild("HumanoidRootPart")
				local cut = CombatFX.direction(b, extra)
				local side = if root and root:IsA("BasePart") and cut:Dot(root.CFrame.RightVector) > 0 then -1 else 1
				if not strong then
					state.lightVariant = (state.lightVariant or 0) % #Impact.LightFlinches + 1
				end
				state.impact = {
					release = release, down = extra.down, strong = strong, side = side,
					variant = state.lightVariant,
				}
			end
		end
	elseif kind == Net.FX.Stagger then
		-- counter hit during the windup: attack animation cut, big recoil for the stagger time
		local model = asModel(a)
		local state = model and getState(model)
		if state then
			state.action = nil
		end
		local seconds = if type(extra) == "number" then extra else Config.Combat.WINDUP_STAGGER
		startTransient(model, Poses.Recoil, 0.05, math.max(0.05, seconds - 0.2), 0.2, "Hit")
	elseif kind == Net.FX.PostureBreak then
		local model = asModel(a)
		local state = model and getState(model)
		if state then
			state.action = nil
		end
	elseif kind == Net.FX.Dash then
		-- procedural directional dash (applyDashOverlay); the old AI "Dash" clip + lean pose are no longer used
		local model = asModel(a)
		local state = model and getState(model)
		if state then
			(state :: any).dash = { start = os.clock(), dir = nil }
		end
	end
end

function AnimController:Init() end

function AnimController:Start()
	Net.get("CombatFX").OnClientEvent:Connect(onFx)
	RunService.PreSimulation:Connect(onStep)
	-- the sword clips are ready before the first draw; other styles load the same way when they are picked
	task.spawn(MocapPlayer.prepare, { MOCAP_SET.idle, MOCAP_SET.run, SwordSets.current(nil).clip, MOCAP_SET.combo, MOCAP_SET.walkFwd, MOCAP_SET.walkLeft })
end

return AnimController
