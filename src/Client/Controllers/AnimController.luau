--!strict
-- Procedural combat animation for every fighter on screen (you, other players, NPCs).
-- Poses come from Shared/Modules/Poses. Attacks are timed off the SERVER clock
-- (Windup event carries the server start time), so the strike pose lands exactly when
-- the server resolves the hit: parry on the swing, not on a guess.
--
-- Layers, applied on top of the normal walk/idle animation each frame (upper body only):
--   Ready (sword stance) -> Block (holding defend) -> Broken (posture broken) -> Action
-- Action = an attack (wind -> strike -> recover) or a short reaction (parry, recoil, flinch, dash).
-- We write joint Transforms in PreSimulation, after the Animator, so we win.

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
local ANTICIPATION = 0.72 -- share of the windup spent easing into the wind pose; the rest is the strike
local FOLLOW_THROUGH = 0.3 -- share of recovery held on the strike pose before easing out
local BLOCK_BLEND_SPEED = 25
local BROKEN_BLEND_SPEED = 10

type CFPose = { [string]: CFrame }
type Action = {
	kind: "Attack" | "Transient",
	start: number, -- server time for attacks, os.clock() for transients
	windup: number,
	recovery: number,
	wind: CFPose?,
	strike: CFPose?,
	pose: CFPose?,
	fadeIn: number,
	hold: number,
	fadeOut: number,
}
type State = {
	model: Model,
	joints: { [string]: Instance },
	lastWritten: { [string]: CFrame },
	action: Action?,
	blockW: number,
	brokenW: number,
	isNpc: boolean,
}

local AnimController = {}

local _player = Players.LocalPlayer
local _states: { [Model]: State } = {}
local _cf: { [any]: CFPose } = {} -- Poses.Pose -> CFPose cache

-- ===== helpers =====

local function toCF(pose: Poses.Pose): CFPose
	local cached = _cf[pose]
	if cached then
		return cached
	end
	local out: CFPose = {}
	for joint, deg in pose do
		out[joint] = CFrame.Angles(math.rad(deg.X), math.rad(deg.Y), math.rad(deg.Z))
	end
	_cf[pose] = out
	return out
end

local function easeOut(x: number): number
	x = math.clamp(x, 0, 1)
	return 1 - (1 - x) * (1 - x)
end

local function easeIn(x: number): number
	x = math.clamp(x, 0, 1)
	return x * x * x
end

local function smooth(x: number): number
	x = math.clamp(x, 0, 1)
	return x * x * (3 - 2 * x)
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
		windup = 0,
		recovery = 0,
		pose = toCF(pose),
		fadeIn = fadeIn,
		hold = hold,
		fadeOut = fadeOut,
	}
end

-- Returns the pose to blend toward and its weight, or nil when the action is over.
local function sampleAction(action: Action, serverNow: number, clockNow: number): (CFPose?, CFPose?, number, number)
	if action.kind == "Attack" then
		local e = math.max(0, serverNow - action.start)
		local w, r = action.windup, action.recovery
		local a = w * ANTICIPATION
		if e < a then
			return action.wind, nil, 0, easeOut(e / a)
		elseif e < w then
			return action.wind, action.strike, easeIn((e - a) / (w - a)), 1
		elseif e < w + r * FOLLOW_THROUGH then
			return action.strike, nil, 0, 1
		elseif e < w + r then
			return action.strike, nil, 0, 1 - smooth((e - w - r * FOLLOW_THROUGH) / (r * (1 - FOLLOW_THROUGH)))
		end
		return nil, nil, 0, 0
	end
	local e = clockNow - action.start
	local total = action.fadeIn + action.hold + action.fadeOut
	if e >= total then
		return nil, nil, 0, 0
	end
	local weight = if e < action.fadeIn
		then easeOut(e / action.fadeIn)
		elseif e < action.fadeIn + action.hold then 1
		else 1 - smooth((e - action.fadeIn - action.hold) / action.fadeOut)
	return action.pose, nil, 0, weight
end

local function layer(current: CFrame, pose: CFPose?, joint: string, weight: number): CFrame
	if not pose or weight <= 0 then
		return current
	end
	local target = pose[joint]
	if not target then
		return current
	end
	return current:Lerp(target, weight)
end

-- ===== per frame =====

local function stepModel(state: State, dt: number, serverNow: number, clockNow: number)
	local model = state.model
	local isMe = model == _player.Character

	local defending = if isMe then InputController.isDefending else model:GetAttribute("Defending") == true
	local broken = model:GetAttribute("Broken") == true
	state.blockW += ((if defending and not broken then 1 else 0) - state.blockW) * math.min(1, dt * BLOCK_BLEND_SPEED)
	state.brokenW += ((if broken then 1 else 0) - state.brokenW) * math.min(1, dt * BROKEN_BLEND_SPEED)

	local poseA, poseB, mix, actionW = nil, nil, 0, 0
	-- Debug/tuning: set attribute DebugPose = "Block" or "Light1.strike" on a model to hold that pose.
	local debugPose = model:GetAttribute("DebugPose")
	if type(debugPose) == "string" and debugPose ~= "" then
		local group, part = string.match(debugPose, "^(%w+)%.?(%w*)$")
		local p = if group and part ~= "" then ((Poses.Attacks :: any)[group] or {})[part] else (Poses :: any)[group or ""]
		if type(p) == "table" then
			poseA, actionW = toCF(p), 1
		end
	elseif state.action then
		poseA, poseB, mix, actionW = sampleAction(state.action, serverNow, clockNow)
		if not poseA then
			state.action = nil
		end
	end

	local ready = if model:GetAttribute("HasSword") then toCF(Poses.Ready) else nil
	local block = toCF(Poses.Block)
	local brokenPose = toCF(Poses.Broken)

	for name, joint in state.joints do
		local j = joint :: any
		local current: CFrame = j.Transform
		-- If nothing (Animator) wrote this joint since our last write, start from rest, not from our own output.
		local last = state.lastWritten[name]
		if last and current == last then
			current = CFrame.identity
		end

		local cf = layer(current, ready, name, 1)
		cf = layer(cf, block, name, state.blockW)
		cf = layer(cf, brokenPose, name, state.brokenW)
		if poseA and actionW > 0 then
			local target = poseA[name]
			if poseB then
				local a = target or CFrame.identity
				local b = poseB[name] or CFrame.identity
				if target or poseB[name] then
					cf = cf:Lerp(a:Lerp(b, mix), actionW)
				end
			elseif target then
				cf = cf:Lerp(target, actionW)
			end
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

local function onFx(kind: string, a: Instance?, b: Instance?, extra: any)
	if kind == Net.FX.Windup then
		local model = asModel(a)
		local state = model and getState(model)
		local def = extra and (Config.Attacks :: any)[extra.attack] :: Config.AttackDef?
		if not state or not def then
			return
		end
		local poses = Poses.forAttack(extra.attack, extra.combo)
		state.action = {
			kind = "Attack",
			start = (extra.t :: number?) or Workspace:GetServerTimeNow(),
			windup = def.windup,
			recovery = def.recovery,
			wind = toCF(poses.wind),
			strike = toCF(poses.strike),
			fadeIn = 0,
			hold = 0,
			fadeOut = 0,
		}
	elseif kind == Net.FX.Parry then
		startTransient(asModel(a), Poses.Parry, 0.05, 0.1, 0.18)
		startTransient(asModel(b), Poses.Recoil, 0.06, Config.Combat.PARRY_STUN - 0.25, 0.2)
	elseif kind == Net.FX.Hit then
		local model = asModel(a)
		local state = model and getState(model)
		-- NPCs keep swinging through hits during their windup (server gives them armor).
		if state and not (state.isNpc and state.action and state.action.kind == "Attack") then
			startTransient(model, Poses.Flinch, 0.05, if extra then 0.2 else 0.08, 0.18)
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
			local velocity = root.AssemblyLinearVelocity
			local backwards = velocity:Dot(root.CFrame.LookVector) < -1
			startTransient(model, if backwards then Poses.DashBack else Poses.DashForward, 0.05, 0.12, 0.15)
		end
	end
end

function AnimController:Init() end

function AnimController:Start()
	Net.get("CombatFX").OnClientEvent:Connect(onFx)
	RunService.PreSimulation:Connect(onStep)
	CollectionService:GetInstanceAddedSignal(NPC_TAG):Connect(function(model)
		if model:IsA("Model") then
			getState(model)
		end
	end)
	for _, model in CollectionService:GetTagged(NPC_TAG) do
		if model:IsA("Model") then
			getState(model)
		end
	end
end

return AnimController
