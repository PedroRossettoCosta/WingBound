--!strict
-- Procedural combat animation for every fighter on screen (you, other players, NPCs).
-- Poses come from Shared/Modules/Poses. Attacks are timed off the SERVER clock
-- (Windup event carries the server start time), so the contact pose lands exactly when
-- the server resolves the hit.
--
-- Attack timeline (W = windup, R = recovery), easing per segment:
--   0 -> 0.5W     ease into ANTIC (out-sine; weight fades in)      readable telegraph
--   -> 0.82W      ANTIC -> COIL (in-out sine, slow)                 held "last chance" moment
--   -> W          COIL -> CONTACT (in-quad, very fast)              the hit
--   -> W+0.18R    CONTACT -> FOLLOW (out-cubic, overshoot)          trail visible coil..follow
--   -> W+0.55R    FOLLOW -> SETTLE (in-out sine)
--   -> W+R        fade back to normal animation
-- Plus: ~60 ms hit-stop on impact, lower body eased off while walking, blade trail.
--
-- Layers on top of the walk/idle animation: Ready -> Block -> Broken -> Action.
-- Written to joint Transforms in PreSimulation (after the Animator), so ours win.

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local Net = require(Shared:WaitForChild("Modules"):WaitForChild("Net"))
local Poses = require(Shared:WaitForChild("Modules"):WaitForChild("Poses"))
local InputController = require(script.Parent:WaitForChild("InputController"))

local NPC_TAG = "CombatNPC"
local KEY_TIMES = { antic = 0.5, coil = 0.82 } -- fractions of windup
local FOLLOW_AT, SETTLE_AT = 0.18, 0.55 -- fractions of recovery
local HITSTOP = 0.06
local BLOCK_BLEND_SPEED = 25
local BROKEN_BLEND_SPEED = 10
local WALKING_LOWER_BODY_WEIGHT = 0.45
local TRAIL_LIFETIME = 0.18
-- Exaggerated clarity: attack poses pushed past the authored values so they read from far away.
local ATTACK_EXAGGERATION = 1.2
-- Overlapping action: these joints chase their target with a slight lag (higher = snappier).
-- The sword arm (RightShoulder/RightElbow) is NOT lagged: its timing is gameplay.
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
type EaseFn = (number) -> number
type Key = { t: number, pose: CFPose, ease: EaseFn }
type Action = {
	kind: "Attack" | "Transient",
	start: number, -- server time for attacks, os.clock() for transients
	duration: number,
	keys: { Key }?,
	trailFrom: number,
	trailTo: number,
	pose: CFPose?,
	fadeIn: number,
	hold: number,
	fadeOut: number,
	frozenAt: number?, -- hit-stop: elapsed time to hold
	frozenUntil: number,
}
type State = {
	model: Model,
	joints: { [string]: Instance },
	lastWritten: { [string]: CFrame },
	action: Action?,
	blockW: number,
	brokenW: number,
	isNpc: boolean,
	trail: Trail?,
	glint: ParticleEmitter?,
	smoothed: { [string]: CFrame },
}

local AnimController = {}

local _player = Players.LocalPlayer
local _states: { [Model]: State } = {}
local _cf: { [any]: CFPose } = {}

-- ===== easing =====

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

-- ===== helpers =====

local _cfScaled: { [any]: CFPose } = {}

local function buildCF(pose: Poses.Pose, scale: number): CFPose
	local out: CFPose = {}
	for joint, v in pose do
		local rot = CFrame.Angles(math.rad(v[1] * scale), math.rad(v[2] * scale), math.rad(v[3] * scale))
		out[joint] = if v[4] then CFrame.new(v[4] * scale, (v[5] or 0) * scale, (v[6] or 0) * scale) * rot else rot
	end
	return out
end

local function toCF(pose: Poses.Pose): CFPose
	local cached = _cf[pose]
	if not cached then
		cached = buildCF(pose, 1)
		_cf[pose] = cached
	end
	return cached
end

-- Attack keys get the exaggeration multiplier.
local function toAttackCF(pose: Poses.Pose): CFPose
	local cached = _cfScaled[pose]
	if not cached then
		cached = buildCF(pose, ATTACK_EXAGGERATION)
		_cfScaled[pose] = cached
	end
	return cached
end

local function blendPoses(a: CFPose, b: CFPose, alpha: number): CFPose
	local out: CFPose = {}
	for joint, cf in a do
		out[joint] = cf:Lerp(b[joint] or CFrame.identity, alpha)
	end
	for joint, cf in b do
		if not a[joint] then
			out[joint] = CFrame.identity:Lerp(cf, alpha)
		end
	end
	return out
end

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
	local a1 = Instance.new("Attachment")
	a1.Name = "WB_TrailTip"
	a1.Position = Vector3.new(0, -half, 0)
	a1.Parent = blade
	local trail = Instance.new("Trail")
	trail.Name = "WB_Trail"
	trail.Attachment0 = a0
	trail.Attachment1 = a1
	trail.Lifetime = TRAIL_LIFETIME
	trail.MinLength = 0.05
	trail.FaceCamera = false
	trail.LightEmission = 0.7
	trail.Color = ColorSequence.new(Color3.fromRGB(255, 255, 255), Color3.fromRGB(170, 200, 255))
	trail.Transparency = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 0.15),
		NumberSequenceKeypoint.new(1, 1),
	})
	trail.WidthScale = NumberSequence.new(1, 0.4)
	trail.Enabled = false
	trail.Parent = blade

	-- Glint at the blade tip: the "it's coming, parry now" tell at the top of the wind-up.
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
	glint.Transparency = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 0),
		NumberSequenceKeypoint.new(1, 0.6),
	})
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

local function getState(model: Model): State?
	local existing = _states[model]
	if existing then
		return existing
	end
	local joints: { [string]: Instance } = {}
	for _, d in model:GetDescendants() do
		if (d:IsA("Motor6D") or d:IsA("AnimationConstraint")) and table.find(Poses.JOINTS, d.Name) then
			joints[d.Name] = d
		end
	end
	if not joints.RightShoulder then
		return nil
	end
	local state: State = {
		model = model,
		joints = joints,
		lastWritten = {},
		action = nil,
		blockW = 0,
		brokenW = 0,
		isNpc = CollectionService:HasTag(model, NPC_TAG),
		trail = nil,
		glint = nil,
		smoothed = {},
	}
	_states[model] = state
	return state
end

local function asModel(instance: Instance?): Model?
	return if instance and instance:IsA("Model") then instance else nil
end

local function startTransient(model: Model?, pose: Poses.Pose, fadeIn: number, hold: number, fadeOut: number)
	local state = model and getState(model)
	if not state then
		return
	end
	state.action = {
		kind = "Transient",
		start = os.clock(),
		duration = fadeIn + hold + fadeOut,
		keys = nil,
		trailFrom = 0,
		trailTo = 0,
		pose = toCF(pose),
		fadeIn = fadeIn,
		hold = hold,
		fadeOut = fadeOut,
		frozenAt = nil,
		frozenUntil = 0,
	}
end

local function hitStop(model: Model?)
	local state = model and _states[model]
	local action = state and state.action
	if not action or action.kind ~= "Attack" then
		return
	end
	local now = os.clock()
	local elapsed = Workspace:GetServerTimeNow() - action.start
	action.frozenAt = elapsed
	action.frozenUntil = now + HITSTOP
	action.start += HITSTOP -- the rest of the attack plays HITSTOP later
end

-- Returns the target pose + weight for an action, or nil when it's over. Also the elapsed time.
local function sampleAction(action: Action, serverNow: number, clockNow: number): (CFPose?, number, number)
	if action.kind == "Transient" then
		local e = clockNow - action.start
		if e >= action.duration then
			return nil, 0, e
		end
		local weight = if e < action.fadeIn
			then Ease.outSine(e / action.fadeIn)
			elseif e < action.fadeIn + action.hold then 1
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
		return first.pose, first.ease(e / first.t), e
	end
	for i = 1, #keys - 1 do
		local a, b = keys[i], keys[i + 1]
		if e < b.t then
			return blendPoses(a.pose, b.pose, b.ease((e - a.t) / (b.t - a.t))), 1, e
		end
	end
	local last = keys[#keys]
	return last.pose, 1 - Ease.smooth((e - last.t) / (action.duration - last.t)), e
end

-- ===== per frame =====

local function stepModel(state: State, dt: number, serverNow: number, clockNow: number)
	local model = state.model
	local isMe = model == _player.Character

	local defending = if isMe then InputController.isDefending else model:GetAttribute("Defending") == true
	local broken = model:GetAttribute("Broken") == true
	state.blockW += ((if defending and not broken then 1 else 0) - state.blockW) * math.min(1, dt * BLOCK_BLEND_SPEED)
	state.brokenW += ((if broken then 1 else 0) - state.brokenW) * math.min(1, dt * BROKEN_BLEND_SPEED)

	local actionPose: CFPose?, actionW, elapsed = nil, 0, 0
	local debugPose = model:GetAttribute("DebugPose")
	if type(debugPose) == "string" and debugPose ~= "" then
		-- Tuning aid: "Block", "Light1.contact", ...
		local group, part = string.match(debugPose, "^(%w+)%.?(%w*)$")
		local p = if group and part ~= "" then ((Poses.Attacks :: any)[group] or {})[part] else (Poses :: any)[group or ""]
		if type(p) == "table" then
			actionPose, actionW = toCF(p), 1
		end
	elseif state.action then
		actionPose, actionW, elapsed = sampleAction(state.action, serverNow, clockNow)
		if not actionPose then
			state.action = nil
		end
	end

	-- Blade trail during the swing
	if model:GetAttribute("HasSword") then
		if not state.trail or not state.trail.Parent then
			state.trail = setupTrail(model)
		end
		local action = state.action
		if state.trail then
			state.trail.Enabled = action ~= nil
				and action.kind == "Attack"
				and elapsed >= action.trailFrom
				and elapsed <= action.trailTo
		end
	end

	local root = model:FindFirstChild("HumanoidRootPart")
	local velocity = if root and root:IsA("BasePart") then root.AssemblyLinearVelocity else Vector3.zero
	local walking = Vector3.new(velocity.X, 0, velocity.Z).Magnitude > 3
	local lowerScale = if walking then WALKING_LOWER_BODY_WEIGHT else 1

	local ready = if model:GetAttribute("HasSword") then toCF(Poses.Ready) else nil
	local block = toCF(Poses.Block)
	local brokenPose = toCF(Poses.Broken)

	for name, joint in state.joints do
		local j = joint :: any
		local current: CFrame = j.Transform
		-- If nothing (Animator) wrote this joint since our last write, start from rest, not our own output.
		local last = state.lastWritten[name]
		if last and current == last then
			current = CFrame.identity
		end
		local scale = if Poses.LOWER_BODY[name] then lowerScale else 1

		local cf = current
		if ready and ready[name] then
			cf = cf:Lerp(ready[name], 1)
		end
		if block[name] and state.blockW > 0 then
			cf = cf:Lerp(block[name], state.blockW * scale)
		end
		if brokenPose[name] and state.brokenW > 0 then
			cf = cf:Lerp(brokenPose[name], state.brokenW * scale)
		end
		if actionPose and actionPose[name] and actionW > 0 then
			cf = cf:Lerp(actionPose[name], actionW * scale)
		end

		-- Overlapping action: secondary joints trail behind their target a little.
		local speed = OVERLAP_SPEED[name]
		if speed then
			local prev = state.smoothed[name]
			if prev then
				cf = prev:Lerp(cf, 1 - math.exp(-speed * dt))
			end
			state.smoothed[name] = cf
		end

		j.Transform = cf
		state.lastWritten[name] = cf
	end
end

local function onStep(dt: number)
	local serverNow = Workspace:GetServerTimeNow()
	local clockNow = os.clock()

	-- Track every player character + NPC fighter (they may stream in late).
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

-- ===== combat events =====

local function startAttack(model: Model, attackName: string, combo: number?, serverStart: number)
	local state = getState(model)
	local def = (Config.Attacks :: any)[attackName] :: Config.AttackDef?
	if not state or not def then
		return
	end
	local p = Poses.forAttack(attackName, combo)
	local w, r = def.windup, def.recovery
	local keys: { Key } = {
		{ t = w * KEY_TIMES.antic, pose = toAttackCF(p.antic), ease = Ease.outSine },
		{ t = w * KEY_TIMES.coil, pose = toAttackCF(p.coil), ease = Ease.inOutSine },
		{ t = w, pose = toAttackCF(p.contact), ease = Ease.inQuad },
		{ t = w + r * FOLLOW_AT, pose = toAttackCF(p.follow), ease = Ease.outCubic },
		{ t = w + r * SETTLE_AT, pose = toAttackCF(p.settle), ease = Ease.inOutSine },
	}

	-- Glint at the coil (top of the wind-up) for anyone attacking you; your own swings don't need a tell.
	if model ~= _player.Character then
		local delayToCoil = w * KEY_TIMES.coil - (Workspace:GetServerTimeNow() - serverStart)
		task.delay(math.max(0, delayToCoil), function()
			if state.action and state.action.start == serverStart then
				emitGlint(state, def.unparryable == true)
			end
		end)
	end
	state.action = {
		kind = "Attack",
		start = serverStart,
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
end

local function onFx(kind: string, a: Instance?, b: Instance?, extra: any)
	if kind == Net.FX.Windup then
		local model = asModel(a)
		if model and type(extra) == "table" then
			startAttack(model, extra.attack, extra.combo, (extra.t :: number?) or Workspace:GetServerTimeNow())
		end
	elseif kind == Net.FX.Parry then
		startTransient(asModel(a), Poses.Parry, 0.05, 0.1, 0.2)
		startTransient(asModel(b), Poses.Recoil, 0.06, Config.Combat.PARRY_STUN - 0.25, 0.2)
	elseif kind == Net.FX.Hit or kind == Net.FX.Block then
		hitStop(asModel(b)) -- attacker freezes a beat on impact
		local model = asModel(a)
		local state = model and getState(model)
		if kind == Net.FX.Hit and state then
			-- NPCs keep swinging through hits during their windup (server gives them armor).
			if not (state.isNpc and state.action and state.action.kind == "Attack") then
				startTransient(model, Poses.Flinch, 0.04, if extra then 0.22 else 0.08, 0.18)
			end
		end
	elseif kind == Net.FX.PostureBreak then
		local model = asModel(a)
		local state = model and getState(model)
		if state then
			state.action = nil -- Broken layer takes over
		end
	elseif kind == Net.FX.Dash then
		local model = asModel(a)
		local root = model and model:FindFirstChild("HumanoidRootPart")
		if model and root and root:IsA("BasePart") then
			local backwards = root.AssemblyLinearVelocity:Dot(root.CFrame.LookVector) < -1
			startTransient(model, if backwards then Poses.DashBack else Poses.DashForward, 0.05, 0.12, 0.15)
		end
	end
end

function AnimController:Init() end

function AnimController:Start()
	Net.get("CombatFX").OnClientEvent:Connect(onFx)
	RunService.PreSimulation:Connect(onStep)
end

return AnimController
