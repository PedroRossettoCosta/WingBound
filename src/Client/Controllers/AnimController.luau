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
local InputController = require(script.Parent:WaitForChild("InputController"))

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
	local half = blade.Size.Y / 2
	local a0 = Instance.new("Attachment")
	a0.Name = "WB_TrailBase"
	a0.Position = Vector3.new(0, half * 0.3, 0)
	a0.Parent = blade
	-- trail tip at the very end of the (curved) blade
	local tip = sword:FindFirstChild("BladeTip")
	local tipPart: BasePart = if tip and tip:IsA("BasePart") then tip else blade
	local a1 = Instance.new("Attachment")
	a1.Name = "WB_TrailTip"
	a1.Position = Vector3.new(0, -tipPart.Size.Y / 2, 0)
	a1.Parent = tipPart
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
