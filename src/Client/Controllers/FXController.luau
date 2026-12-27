--!strict
-- World effects for combat events from the server, plus health/posture bars over NPCs.
-- Windup flash = the telegraph: white = parry it, red = unparryable, dodge it.
-- Placeholder visuals (neon parts + highlights) until real animations, VFX and sounds exist.

local CollectionService = game:GetService("CollectionService")
local Debris = game:GetService("Debris")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local Net = require(Shared:WaitForChild("Modules"):WaitForChild("Net"))

local NPC_TAG = "CombatNPC"
local COLORS = {
	Windup = Color3.fromRGB(255, 255, 255),
	Unparryable = Color3.fromRGB(255, 40, 40),
	Swing = Color3.fromRGB(230, 230, 255),
	Hit = Color3.fromRGB(255, 60, 60),
	Block = Color3.fromRGB(120, 170, 255),
	Parry = Color3.fromRGB(255, 225, 70),
	Break = Color3.fromRGB(255, 120, 30),
}

local FXController = {}
local Impact = Config.Impact
local Mocap = require(Shared:WaitForChild("Modules"):WaitForChild("MocapPlayer"))
export type Reaction = {release: number, strong: boolean, down: boolean, side: number}

-- The server owns displacement and the downed interval. These clips only
-- change joint poses, including a short crossfade between prone poses.
function FXController.sampleReaction(hit: Reaction, clock: number): ({[string]: CFrame}?, number)
	local elapsed = clock - hit.release
	local duration = if hit.down then Impact.FallTime + Impact.FloorBlend + Impact.RiseTime
		elseif hit.strong then Impact.StaggerTime else Impact.BodyTime
	if elapsed >= duration then return nil, 0 end
	local weight = math.clamp(math.min(elapsed / Impact.BlendIn, (duration - elapsed) / Impact.BlendOut), 0, 1)
	local name = if hit.down then "HitKnockdown" elseif hit.strong then "HitStagger" else "HitBody"
	local clip = Mocap.get(name)
	if not clip then return nil, 0 end
	local pose
	if hit.down then
		local rise = Mocap.get("HitGetUp")
		if not rise then return nil, 0 end
		local time = elapsed - Impact.FallTime
		if time <= 0 then
			pose = Mocap.sample(clip, clip.length * elapsed / Impact.FallTime)
		elseif time < Impact.FloorBlend then
			pose = Mocap.blend(Mocap.sample(clip, clip.length), Mocap.sample(rise, 0), time / Impact.FloorBlend)
		else
			pose = Mocap.sample(rise, rise.length * (time - Impact.FloorBlend) / Impact.RiseTime)
		end
	else
		if hit.side < 0 then clip = Mocap.mirrored(clip) end
		pose = Mocap.sample(clip, clip.length * elapsed / duration)
		local roll = math.rad(Impact.FlinchRoll) * hit.side * math.sin(math.pi * elapsed / duration)
		pose.Waist = CFrame.Angles(0, 0, roll) * pose.Waist
	end
	return pose, weight
end

local _player = Players.LocalPlayer
local _fxFolder: Folder

local function rootOf(model: Instance?): BasePart?
	if not model or not model:IsA("Model") then
		return nil
	end
	local root = model:FindFirstChild("HumanoidRootPart")
	return if root and root:IsA("BasePart") then root else nil
end

local function flash(model: Instance?, color: Color3, duration: number, startTransparency: number)
	if not model or not model:IsA("Model") then
		return
	end
	local highlight = Instance.new("Highlight")
	highlight.FillColor = color
	highlight.OutlineColor = color
	highlight.FillTransparency = startTransparency
	highlight.OutlineTransparency = 0
	highlight.DepthMode = Enum.HighlightDepthMode.Occluded
	highlight.Adornee = model
	highlight.Parent = _fxFolder
	TweenService:Create(highlight, TweenInfo.new(duration), { FillTransparency = 1, OutlineTransparency = 1 }):Play()
	Debris:AddItem(highlight, duration + 0.05)
end

-- Pooled particle bursts (one emitter per color, moved to the hit point, then :Emit()).
-- Recipe from the roblox-game skill's hit-effect system: omnidirectional, drag, fade, light emission.
local _emitters: { [Color3]: ParticleEmitter } = {}
local _burstAnchor: Attachment

local function getEmitter(color: Color3): ParticleEmitter
	local emitter = _emitters[color]
	if emitter then
		return emitter
	end
	emitter = Instance.new("ParticleEmitter")
	emitter.Rate = 0
	emitter.Texture = "rbxasset://textures/particles/sparkles_main.dds"
	emitter.Lifetime = NumberRange.new(0.15, 0.4)
	emitter.SpreadAngle = Vector2.new(180, 180)
	emitter.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.6), NumberSequenceKeypoint.new(1, 0) })
	emitter.Color = ColorSequence.new(Color3.new(1, 1, 1), color)
	emitter.Transparency = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 0),
		NumberSequenceKeypoint.new(0.7, 0.3),
		NumberSequenceKeypoint.new(1, 1),
	})
	emitter.LightEmission = 1
	emitter.Drag = 6
	emitter.RotSpeed = NumberRange.new(-180, 180)
	emitter.Parent = _burstAnchor
	_emitters[color] = emitter
	return emitter
end

local function spark(position: Vector3, color: Color3, size: number)
	_burstAnchor.WorldPosition = position
	local emitter = getEmitter(color)
	emitter.Speed = NumberRange.new(6 * size, 12 * size)
	emitter:Emit(math.floor(8 * size))
end

local function slash(attacker: Instance?, attackName: string)
	local root = rootOf(attacker)
	local def = (Config.Attacks :: any)[attackName] :: Config.AttackDef?
	if not root or not def then
		return
	end
	local part = Instance.new("Part")
	part.Material = Enum.Material.Neon
	part.Color = if def.unparryable then COLORS.Unparryable else COLORS.Swing
	part.Size = Vector3.new(def.width, 0.15, 0.6)
	part.Anchored = true
	part.CanCollide = false
	part.CanQuery = false
	part.CanTouch = false
	part.CastShadow = false
	part.Transparency = 0.2
	part.CFrame = root.CFrame * CFrame.new(0, 0.5, -def.range * 0.6) * CFrame.Angles(0, 0, math.rad(-20))
	part.Parent = _fxFolder
	TweenService:Create(part, TweenInfo.new(0.15), { Transparency = 1 }):Play()
	Debris:AddItem(part, 0.2)
end

local function between(a: Instance?, b: Instance?): Vector3?
	local ra, rb = rootOf(a), rootOf(b)
	if ra and rb then
		return ra.Position:Lerp(rb.Position, 0.5) + Vector3.new(0, 1, 0)
	end
	local r = ra or rb
	return r and (r.Position + Vector3.new(0, 1, 0))
end

-- Decaying shake (strongest on the first frame, fades to nothing).
local function shakeCamera(intensity: number, duration: number?)
	local camera = Workspace.CurrentCamera
	local length = duration or 0.2
	local elapsed = 0
	local connection: RBXScriptConnection
	connection = RunService.RenderStepped:Connect(function(dt)
		elapsed += dt
		if elapsed >= length then
			connection:Disconnect()
			return
		end
		local decay = 1 - elapsed / length
		camera.CFrame *= CFrame.new((math.random() - 0.5) * 2 * intensity * decay, (math.random() - 0.5) * 2 * intensity * decay, 0)
	end)
end

-- Quick zoom-in punch on a parry (snap in, ease back).
local function fovPunch(amount: number)
	local camera = Workspace.CurrentCamera
	local base = 70
	camera.FieldOfView = base - amount
	TweenService:Create(camera, TweenInfo.new(0.25, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), { FieldOfView = base }):Play()
end

local function onFx(kind: string, a: Instance?, b: Instance?, extra: any)
	local me = _player.Character
	if kind == Net.FX.Windup then
		local def = (Config.Attacks :: any)[extra and extra.attack] :: Config.AttackDef?
		if def and a ~= me then
			flash(a, if def.unparryable then COLORS.Unparryable else COLORS.Windup, def.windup, 0.35)
		end
	elseif kind == Net.FX.Swing then
		-- Sword holders show a blade trail instead (AnimController); flat slash only for unarmed.
		if a and not a:GetAttribute("HasSword") and not (type(extra) == "string" and string.sub(extra, 1, 4) == "Fist") then
			slash(a, extra)
		end
	elseif kind == Net.FX.Hit then
		local strong = type(extra) == "table" and extra.strong
		flash(a, COLORS.Hit, Impact.Flash, 0.12)
		local pos = between(a, b)
		if pos then
			spark(pos, COLORS.Hit, if strong then 3 else 2)
		end
		if a == me then
			shakeCamera(if strong then 0.6 else 0.35, 0.2)
		elseif b == me then
			shakeCamera(if strong then 0.25 else 0.1, 0.12) -- you landed it: small confirm shake
		end
	elseif kind == Net.FX.Block then
		local pos = between(a, b)
		if pos then
			spark(pos, COLORS.Block, 2)
		end
		if a == me then
			shakeCamera(0.2, 0.12)
		end
	elseif kind == Net.FX.Parry then
		local pos = between(a, b)
		if pos then
			spark(pos, COLORS.Parry, 4)
		end
		if a == me then
			fovPunch(6)
			shakeCamera(0.3, 0.15)
		elseif b == me then
			shakeCamera(0.5, 0.25)
		end
	elseif kind == Net.FX.PostureBreak then
		flash(a, COLORS.Break, (extra :: number?) or 1.5, 0.2)
	end
end

-- ===== bars over NPCs =====

local function attachBars(model: Instance)
	if not model:IsA("Model") or model:FindFirstChild("WB_Bars") then
		return
	end
	local head = model:FindFirstChild("Head") or model:FindFirstChild("HumanoidRootPart")
	local humanoid = model:FindFirstChildOfClass("Humanoid")
	if not head or not head:IsA("BasePart") or not humanoid then
		return
	end
	humanoid.DisplayDistanceType = Enum.HumanoidDisplayDistanceType.None

	local gui = Instance.new("BillboardGui")
	gui.Name = "WB_Bars"
	gui.Adornee = head
	gui.Size = UDim2.fromOffset(110, 26)
	gui.StudsOffset = Vector3.new(0, 2.6, 0)
	gui.AlwaysOnTop = true
	gui.MaxDistance = 60

	local nameLabel = Instance.new("TextLabel")
	nameLabel.BackgroundTransparency = 1
	nameLabel.Size = UDim2.new(1, 0, 0, 12)
	nameLabel.Font = Enum.Font.GothamBold
	nameLabel.TextSize = 12
	nameLabel.TextColor3 = Color3.new(1, 1, 1)
	nameLabel.TextStrokeTransparency = 0.4
	nameLabel.Text = model.Name
	nameLabel.Parent = gui

	local function bar(y: number, color: Color3): Frame
		local back = Instance.new("Frame")
		back.Position = UDim2.fromOffset(0, y)
		back.Size = UDim2.new(1, 0, 0, 5)
		back.BackgroundColor3 = Color3.fromRGB(25, 25, 30)
		back.BorderSizePixel = 0
		back.Parent = gui
		local fill = Instance.new("Frame")
		fill.Size = UDim2.fromScale(1, 1)
		fill.BackgroundColor3 = color
		fill.BorderSizePixel = 0
		fill.Parent = back
		return fill
	end
	local healthFill = bar(14, Color3.fromRGB(220, 60, 60))
	local postureFill = bar(21, Color3.fromRGB(240, 190, 50))

	local function refresh()
		healthFill.Size = UDim2.fromScale(math.clamp(humanoid.Health / math.max(humanoid.MaxHealth, 1), 0, 1), 1)
		local posture = (model:GetAttribute("Posture") :: number?) or 100
		local maxPosture = (model:GetAttribute("MaxPosture") :: number?) or 100
		postureFill.Size = UDim2.fromScale(math.clamp(posture / maxPosture, 0, 1), 1)
		postureFill.BackgroundColor3 = if model:GetAttribute("Broken")
			then Color3.fromRGB(255, 110, 30)
			else Color3.fromRGB(240, 190, 50)
	end
	humanoid.HealthChanged:Connect(refresh)
	model:GetAttributeChangedSignal("Posture"):Connect(refresh)
	model:GetAttributeChangedSignal("Broken"):Connect(refresh)
	refresh()
	gui.Parent = model
end

function FXController:Init()
	_fxFolder = Instance.new("Folder")
	_fxFolder.Name = "WB_FX"
	_fxFolder.Parent = Workspace
	_burstAnchor = Instance.new("Attachment")
	_burstAnchor.Name = "WB_BurstAnchor"
	_burstAnchor.Parent = Workspace.Terrain
end

function FXController:Start()
	Net.get("CombatFX").OnClientEvent:Connect(onFx)
	CollectionService:GetInstanceAddedSignal(NPC_TAG):Connect(attachBars)
	for _, model in CollectionService:GetTagged(NPC_TAG) do
		attachBars(model)
	end
end

return FXController
