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
-- light combo hit -> strike of the combo clip. The clip has 4 strikes and the combo 5 hits: the 5th used to
-- wrap to strike 1, so it and the next combo's 1st hit were the same swing twice in a row.
local MOCAP_COMBO_STRIKES = { 1, 2, 3, 4, 2 }
local MOCAP_RUN_SPEED = 10 -- studs/s the run clip was captured at (playback speeds up to match)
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
local HITSTOP = 0.06
local BLOCK_BLEND_SPEED = 25
local BROKEN_BLEND_SPEED = 10
local WALKING_LOWER_BODY_WEIGHT = 0.45
local STANCE_WALKING_WEIGHT = 0.15 -- legs mostly follow the walk cycle while moving
local TRAIL_LIFETIME = 0.18
local ATTACK_EXAGGERATION = 1.1 -- body poses of attacks pushed past authored values
local GRIP_HANDLE_OFFSET = 0.5 -- left wrist sits this far down the handle from the right wrist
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
type State = {
	model: Model,
	joints: { [string]: Instance },
	rigR: ArmIK.Rig?,
	rigL: ArmIK.Rig?,
	lastWritten: { [string]: CFrame },
	smoothed: { [string]: CFrame },
	action: Action?,
	blockW: number,
	brokenW: number,
	isNpc: boolean,
	trail: Trail?,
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
	trail.Lifetime = TRAIL_LIFETIME
	trail.MinLength = 0.05
	trail.LightEmission = 0.7
	trail.Color = ColorSequence.new(Color3.fromRGB(255, 255, 255), Color3.fromRGB(170, 200, 255))
	trail.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.15), NumberSequenceKeypoint.new(1, 1) })
	trail.WidthScale = NumberSequence.new(1, 0.4)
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
		NumberSequenceKeypoint.new(0.3, 2.6),
		NumberSequenceKeypoint.new(1, 0),
	})
	glint.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0), NumberSequenceKeypoint.new(1, 0.6) })
	glint.Rotation = NumberRange.new(0, 45)
	glint.RotSpeed = NumberRange.new(180)
	glint.LightEmission = 1
	glint.LockedToPart = true
	glint.Parent = a1
	return trail
end

local function emitGlint(state: State, unparryable: boolean)
	local trail = state.trail
	local tip = trail and trail.Attachment1
	local glint = tip and tip:FindFirstChild("WB_Glint")
	if glint and glint:IsA("ParticleEmitter") then
		glint.Color = ColorSequence.new(if unparryable then Color3.fromRGB(255, 60, 60) else Color3.fromRGB(255, 255, 230))
		glint:Emit(2)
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
	if clipKey then
		playClip(model, clipKey, state.action)
	end
end

local function hitStop(model: Model?)
	local state = model and _states[model]
	local action = state and state.action
	if not action or action.kind ~= "Attack" then
		return
	end
	action.frozenAt = Workspace:GetServerTimeNow() - action.start
	action.frozenUntil = os.clock() + HITSTOP
	action.start += HITSTOP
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
		local e = clockNow - action.start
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

local function writeJoint(state: State, name: string, cf: CFrame)
	local joint = state.joints[name]
	if joint then
		(joint :: any).Transform = cf
		state.lastWritten[name] = cf
	end
end

-- Sword grip: mocap clips carry their own grip frame; the IK path uses the server's HandC0.
local function setMocapGrip(model: Model, clip: MocapPlayer.Clip?)
	local sword = model:FindFirstChild("WB_Sword")
	local handle = sword and sword:FindFirstChild("Handle")
	local weld = handle and handle:FindFirstChild("GripWeld")
	if not (sword and weld and weld:IsA("Weld")) or weld.Part0 ~= model:FindFirstChild("RightHand") then
		return
	end
	-- handle centre sits 0.3 toward the pommel (+Y) from the grip point
	weld.C0 = if clip then clip.grip * CFrame.new(0, 0.3, 0) else (sword:GetAttribute("HandC0") :: CFrame?) or weld.C0
end

-- Cutting edge first: during an attack, roll the sword around its own blade axis so the edge (the blade's
-- width, along the handle's Z) leads the swing instead of slapping with the flat. Eases back afterwards.
local function updateEdgeRoll(state: State, clip: MocapPlayer.Clip, attacking: boolean, dt: number)
	local model = state.model
	local sword = model:FindFirstChild("WB_Sword")
	local handle = sword and sword:FindFirstChild("Handle")
	local weld = handle and handle:FindFirstChild("GripWeld")
	local blade = sword and sword:FindFirstChild("Blade")
	local tipAtt = blade and blade:FindFirstChild("WB_TrailTip")
	if not (handle and handle:IsA("BasePart") and weld and weld:IsA("Weld") and tipAtt and tipAtt:IsA("Attachment")) then
		return
	end
	if weld.Part0 ~= model:FindFirstChild("RightHand") then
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
		roll += (0 - roll) * math.min(1, dt * 6)
	end
	s.edgeRoll, s.edgePrevTip = roll, tip
	weld.C0 = clip.grip * CFrame.new(0, 0.3, 0) * CFrame.Angles(0, roll, 0)
end

-- Combo finisher thrust (IK sword arm on top of the idle stance), timed to the server windup/recovery:
-- coil (hand pulled back by the hip, blade level and pointing at the target, chest turned away) ->
-- thrust (arm fully extended, blade straight ahead, chest turned into it, leaning in) -> hold -> back to guard.
local THRUST_FORWARD = Vector3.new(0, -0.06, -1).Unit
local THRUST_ARM_BLEND = 0.15 -- seconds to ease the sword arm from the previous swing into the thrust -- blade direction at full extension (character space)
local function thrustPose(state: State, base: { [string]: CFrame }, elapsed: number, w: number, r: number, from: any): { [string]: CFrame }
	local rig = state.rigR
	if not rig or not base.Root or not base.Waist then
		return base
	end
	local out = table.clone(base)
	-- 0 at guard, 1 fully coiled, then 2 fully extended
	local phase: number
	if elapsed < w * 0.6 then
		local u = elapsed / (w * 0.6)
		phase = u * u * (3 - 2 * u)
	elseif elapsed < w then
		local u = (elapsed - w * 0.6) / (w * 0.4)
		phase = 1 + u * u -- accelerate into the thrust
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
	local twist = math.rad(20) * relax - math.rad(35) * ext
	local lean = math.rad(12) * ext
	out.Waist = CFrame.Angles(-lean, twist, 0) * base.Waist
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
	return out
end

-- Returns true when mocap drove this frame.
local function stepMocap(state: State, dt: number, elapsed: number, moving: boolean, speed: number): boolean
	local action = state.action :: any
	if state.blockW > 0.3 or state.brokenW > 0.3 or (action and action.kind ~= "Attack") then
		local s = state :: any
		s.mocapKey = nil -- coming back will crossfade from whatever the other layers showed
		s.mocapPrevAction = nil
		return false
	end
	local idle = MocapPlayer.get(MOCAP_SET.idle)
	local run = MocapPlayer.get(MOCAP_SET.run)
	local combo = MocapPlayer.get(MOCAP_SET.combo)
	if not (idle and run and combo) then
		return false
	end
	local s = state :: any
	s.mocapClock = (s.mocapClock or 0) + dt
	local now = s.mocapClock
	s.mocapRunPhase = (s.mocapRunPhase or 0) + dt * math.clamp(speed / MOCAP_RUN_SPEED, 0.6, 2.4)
	s.mocapMoveW = (s.mocapMoveW or 0) + ((if moving then 1 else 0) - (s.mocapMoveW or 0)) * math.min(1, dt * 8)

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
	s.mocapPrevAction = action

	local key: any, target: { [string]: CFrame }, fade: number
	if action and action.attackName == "PlayerLight" and action.combo == Config.Combat.LIGHT_ATTACK_CHAIN then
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
		local k = math.clamp((now - action.thrustFrom.clock) / math.max(w * 0.8, 0.15), 0, 1)
		local base = MocapPlayer.blend(action.thrustFrom.pose, stance, k * k * (3 - 2 * k))
		-- no extra crossfade: the thrust already starts from the current pose
		action.thrustFrom.localT = now - action.thrustFrom.clock
		key, target, fade = action, thrustPose(state, base, elapsed, w, r, action.thrustFrom), 0.01
	elseif action then
		-- (NPC light counters keep counting up, so wrap them onto the table too)
		local hit = MOCAP_COMBO_STRIKES[((action.combo or 1) - 1) % #MOCAP_COMBO_STRIKES + 1]
		local a, strike, b = MocapPlayer.segment(combo, hit)
		local w, r = action.windup or 0.3, action.recovery or 0.3
		local t = if elapsed < w then a + (strike - a) * (elapsed / w) else strike + (b - strike) * math.min(1, (elapsed - w) / r)
		s.mocapPrevFinish = b
		key, target, fade = action, MocapPlayer.sample(combo, t), MOCAP_FADE_ATTACK
	elseif s.mocapLingerUntil and now < s.mocapLingerUntil then
		-- keep the swing drifting on (half speed) instead of freezing while it waits for the next click
		local lt = s.mocapLingerT + (now - (s.mocapLingerStart or now)) * 0.5
		key, target, fade = "linger", MocapPlayer.sample(combo, lt), MOCAP_FADE_ATTACK
	else
		key = "loco"
		local movePose = MocapPlayer.sample(run, s.mocapRunPhase, true)
		local walkF, walkL = MocapPlayer.get(MOCAP_SET.walkFwd), MocapPlayer.get(MOCAP_SET.walkLeft)
		local s2 = state :: any
		s2.mocapSprintW = (s2.mocapSprintW or 0)
			+ ((if state.model:GetAttribute("Sprinting") == true then 1 else 0) - (s2.mocapSprintW or 0)) * math.min(1, dt * 6)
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
		-- only sprinting blends to the run clip.
		local moveW = if USE_WALK_CLIPS then s.mocapMoveW else s.mocapMoveW * s2.mocapSprintW
		target = MocapPlayer.blend(
			applyIdleStance(MocapPlayer.sample(idle, now, true), state.rigR, combo.grip),
			movePose,
			moveW
		)
		fade = MOCAP_FADE_IDLE
	end

	-- Crossfade from whatever is on screen (the last written pose, from any layer) whenever the source changes.
	if key ~= s.mocapKey then
		s.mocapKey = key
		s.mocapFrom = table.clone(state.lastWritten)
		s.mocapFadeStart = now
		s.mocapFadeDur = fade
	end
	local k = math.clamp((now - (s.mocapFadeStart or 0)) / math.max(s.mocapFadeDur or fade, 1e-3), 0, 1)
	k = k * k * (3 - 2 * k) -- smoothstep
	local pose = if s.mocapFrom and k < 1 then MocapPlayer.blend(s.mocapFrom, target, k) else target

	-- Feet: pin planted feet to the ground while standing/walking on the ground (not attacking, sprinting
	-- or in the air), so the walk doesn't glide.
	local humanoid = state.model:FindFirstChildOfClass("Humanoid")
	local grounded = humanoid ~= nil and humanoid.FloorMaterial ~= Enum.Material.Air
	if key == "loco" and USE_WALK_CLIPS and grounded and (s.mocapSprintW or 0) < 0.5 then
		pose = FootLock.apply(state.model, pose, dt)
	elseif grounded and (key ~= "loco" or (s.mocapSprintW or 0) < 0.5) then
		-- walking AND attacking: planted feet + procedural steps, so lunges and moving swings don't glide
		pose = FootLock.step(state.model, pose, dt)
	else
		FootLock.reset(state.model)
	end

	for name, cf in target do
		writeJoint(state, name, pose[name] or cf)
	end
	if not s.mocapGrip then
		setMocapGrip(state.model, combo)
		s.mocapGrip = true
	end
	updateEdgeRoll(state, combo, action ~= nil, dt)
	return true
end


-- ===== draw / sheathe (sword on the back) =====
-- Right arm by IK through keyframes in UpperTorso space (+X right, +Y up, -Z forward, +Z back), timed on the
-- server clock so the hand is on the hilt exactly when the server moves the sword between back and hand.
-- Blade swings through the back plane and over the shoulder, so it stays clear of the body.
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
	local left = Vector3.new(-0.9, 0.4, 0).Unit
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
	local sR, eR, wR = ArmIK.solve(rig, wrist, blade, Vector3.new(1, 0.3, 0.3).Unit)
	-- if the sword is in the hand, aim the actual blade (its axis in hand space comes from the grip weld)
	local sword = state.model:FindFirstChild("WB_Sword")
	local handle = sword and sword:FindFirstChild("Handle")
	local weld = handle and handle:FindFirstChild("GripWeld")
	if weld and weld:IsA("Weld") and weld.Part0 == state.model:FindFirstChild("RightHand") then
		local bladeInHand = (weld.C0.Rotation * Vector3.new(0, -1, 0)).Unit
		wR = wR * CFrame.fromRotationBetweenVectors(bladeInHand, Vector3.new(0, 0, -1))
	end
	for name, ik in { RightShoulder = sR, RightElbow = eR, RightWrist = wR } do
		local joint = state.joints[name]
		if joint then
			local current: CFrame = (joint :: any).Transform
			writeJoint(state, name, current:Lerp(ik, w))
		end
	end
end

local function stepModel(state: State, dt: number, serverNow: number, clockNow: number)
	local model = state.model
	local isMe = model == _player.Character
	local hasSword = model:GetAttribute("HasSword") == true

	local defending = if isMe then InputController.isDefending else model:GetAttribute("Defending") == true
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
			state.trail.Enabled = action ~= nil and action.kind == "Attack" and elapsed >= action.trailFrom and elapsed <= action.trailTo
		end
	end

	if USE_CLIPS then
		-- Real clips own the body: action clip timed by the server clock, held block / stagger, combat idle.
		updateClip(model, state.action, elapsed)
		local rootPart = model:FindFirstChild("HumanoidRootPart")
		local v = if rootPart and rootPart:IsA("BasePart") then rootPart.AssemblyLinearVelocity else Vector3.zero
		local moving = Vector3.new(v.X, 0, v.Z).Magnitude > 3
		local blockData = AnimClips.Block
		setHeld(model, "Block", hasSword and state.blockW > 0.5 and not state.action, 1, blockData.hold, blockData.start)
		setHeld(model, "Hit", broken and not state.action, 1, 1.45)
		if hasSword and USE_MOCAP then
			if stepMocap(state, dt, elapsed, moving, Vector3.new(v.X, 0, v.Z).Magnitude) then
				setHeld(model, "Idle", false, 0)
				return
			end
			if (state :: any).mocapGrip then
				setMocapGrip(model, nil)
				;(state :: any).mocapGrip = false
			end
		elseif (state :: any).mocapGrip then
			(state :: any).mocapGrip = false
		end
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
			end
		else
			-- Sheathed (or unarmed): normal Roblox idle/walk animations only
			setHeld(model, "Idle", false, 0)
			state.idleStanceW = 0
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
		local wristPos = rigR.shoulder + sR * (rigR.u0 + eR * rigR.f0)
		local handle = wristPos - bladeT * GRIP_HANDLE_OFFSET
		local sL, eL, wL = ArmIK.solve(rigL, handle, bladeT, toTorso * DEFAULT_POLE_L)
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
			_states[model] = nil
			continue
		end
		stepModel(state, dt, serverNow, clockNow)
		applySheathOverlay(state, serverNow)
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
		if not root or not root:IsA("BasePart") or character:GetAttribute("Stunned") then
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
		trailFrom = w * (KEY_TIMES.coil + 1) / 2,
		trailTo = w + r * FOLLOW_AT,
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
	playClip(model, AnimClips.forAttack(attackName, combo), state.action)

	if model == _player.Character then
		local finisher = attackName == "PlayerLight" and combo == Config.Combat.LIGHT_ATTACK_CHAIN
		lungeSelf(def, serverStart, finisher)
	else
		-- Glint at the coil: the "parry now" tell (red = unparryable, dodge it).
		local delayToCoil = w * KEY_TIMES.coil - (Workspace:GetServerTimeNow() - serverStart)
		task.delay(math.max(0, delayToCoil), function()
			if state.action and state.action.keys == keys then
				emitGlint(state, def.unparryable == true)
			end
		end)
	end
end

local function onFx(kind: string, a: Instance?, b: Instance?, extra: any)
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
			startAttack(model, extra.attack, extra.combo, (extra.t :: number?) or Workspace:GetServerTimeNow())
		end
	elseif kind == Net.FX.Parry then
		startTransient(asModel(a), Poses.Parry, 0.05, 0.1, 0.2, "Parry")
		startTransient(asModel(b), Poses.Recoil, 0.06, Config.Combat.PARRY_STUN - 0.25, 0.2, "Hit")
	elseif kind == Net.FX.Hit or kind == Net.FX.Block then
		hitStop(asModel(b))
		local model = asModel(a)
		local state = model and getState(model)
		if kind == Net.FX.Hit and state then
			if not (state.isNpc and state.action and state.action.kind == "Attack") then
				startTransient(model, Poses.Flinch, 0.04, if extra then 0.22 else 0.08, 0.18, "Hit")
			end
		end
	elseif kind == Net.FX.PostureBreak then
		local model = asModel(a)
		local state = model and getState(model)
		if state then
			state.action = nil
		end
	elseif kind == Net.FX.Dash then
		local model = asModel(a)
		local root = model and model:FindFirstChild("HumanoidRootPart")
		if model and root and root:IsA("BasePart") then
			local backwards = root.AssemblyLinearVelocity:Dot(root.CFrame.LookVector) < -1
			startTransient(model, if backwards then Poses.DashBack else Poses.DashForward, 0.05, 0.12, 0.15, "Dash")
		end
	end
end

function AnimController:Init() end

function AnimController:Start()
	Net.get("CombatFX").OnClientEvent:Connect(onFx)
	RunService.PreSimulation:Connect(onStep)
end

return AnimController
