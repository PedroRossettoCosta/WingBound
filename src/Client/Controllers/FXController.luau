--!strict
-- World effects for combat events from the server, plus health/posture bars over NPCs.
-- Windup flash = the telegraph: white = parry it, red = unparryable, dodge it.
-- Placeholder visuals (neon parts + highlights) until real animations, VFX and sounds exist.

local CollectionService = game:GetService("CollectionService")
local Debris = game:GetService("Debris")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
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

local function spark(position: Vector3, color: Color3, size: number)
	local part = Instance.new("Part")
	part.Shape = Enum.PartType.Ball
	part.Material = Enum.Material.Neon
	part.Color = color
	part.Size = Vector3.one * size * 0.4
	part.Anchored = true
	part.CanCollide = false
	part.CanQuery = false
	part.CanTouch = false
	part.CastShadow = false
	part.Position = position
	part.Parent = _fxFolder
	TweenService:Create(part, TweenInfo.new(0.2, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), {
		Size = Vector3.one * size,
		Transparency = 1,
	}):Play()
	Debris:AddItem(part, 0.25)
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

local function shakeCamera(strength: number)
	local camera = Workspace.CurrentCamera
	task.spawn(function()
		for _ = 1, 5 do
			local offset = Vector3.new(math.random() - 0.5, math.random() - 0.5, 0) * strength
			camera.CFrame *= CFrame.new(offset)
			task.wait()
		end
	end)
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
		if a and not a:GetAttribute("HasSword") then
			slash(a, extra)
		end
	elseif kind == Net.FX.Hit then
		flash(a, COLORS.Hit, 0.2, 0.4)
		local pos = between(a, b)
		if pos then
			spark(pos, COLORS.Hit, if extra then 3 else 2)
		end
		if a == me then
			shakeCamera(0.3)
		end
	elseif kind == Net.FX.Block then
		local pos = between(a, b)
		if pos then
			spark(pos, COLORS.Block, 2.5)
		end
	elseif kind == Net.FX.Parry then
		local pos = between(a, b)
		if pos then
			spark(pos, COLORS.Parry, 5)
		end
		if a == me or b == me then
			shakeCamera(0.5)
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
end

function FXController:Start()
	Net.get("CombatFX").OnClientEvent:Connect(onFx)
	CollectionService:GetInstanceAddedSignal(NPC_TAG):Connect(attachBars)
	for _, model in CollectionService:GetTagged(NPC_TAG) do
		attachBars(model)
	end
end

return FXController
