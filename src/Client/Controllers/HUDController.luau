--!strict
-- Player HUD: health, posture and stamina bars, plus big feedback text ("PARRY!", "Blocked", ...).
-- Reads the attributes CombatService mirrors on the character; never decides anything itself.

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local Workspace = game:GetService("Workspace")

local Net = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Modules"):WaitForChild("Net"))
local UISkin = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Modules"):WaitForChild("UISkin"))
local Impact = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config")).Impact
local ConfigUI = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("ConfigUI"))

local touch = game:GetService("UserInputService").TouchEnabled
local SIZE = if touch then ConfigUI.HUD.Phone else ConfigUI.HUD.Desktop
local TEXT = ConfigUI.HUD.TEXT
local BAR_WIDTH = SIZE.BarWidth
local BARS_HEIGHT = SIZE.BarHeights[1] + SIZE.BarHeights[2] + SIZE.BarHeights[3] + SIZE.BarGap * 2
local COLORS = {
	Health = Color3.fromRGB(220, 60, 60),
	Posture = Color3.fromRGB(240, 190, 50),
	PostureBroken = Color3.fromRGB(255, 110, 30),
	Stamina = Color3.fromRGB(70, 200, 110),
}

local HUDController = {}

local _player = Players.LocalPlayer
local _fills: { [string]: Frame } = {}
local _feedback: TextLabel
local _feedbackToken = 0
local _escape: TextLabel
local _inCombat: TextLabel
local _pressured: TextLabel

local function makeBar(parent: Instance, name: string, order: number)
	local back = Instance.new("Frame")
	back.Name = name
	back.LayoutOrder = order
	back.Size = UDim2.fromOffset(BAR_WIDTH, SIZE.BarHeights[order])
	UISkin.plate(back, 1.5)
	back.BorderSizePixel = 0
	back.Parent = parent
	Instance.new("UICorner").Parent = back

	local fill = Instance.new("Frame")
	fill.Name = "Fill"
	fill.Size = UDim2.fromScale(1, 1)
	fill.BackgroundColor3 = (COLORS :: any)[name]
	fill.BorderSizePixel = 0
	fill.Parent = back
	Instance.new("UICorner").Parent = fill
	UISkin.shine(fill)

	local label = Instance.new("TextLabel")
	label.BackgroundTransparency = 1
	label.Size = UDim2.new(0, 70, 1, 0)
	label.Position = UDim2.fromOffset(-76, 0)
	label.Text = name
	label.TextXAlignment = Enum.TextXAlignment.Right
	label.TextColor3 = Color3.new(1, 1, 1)
	label.TextStrokeTransparency = 0.5
	label.Font = Enum.Font.GothamBold
	label.TextSize = TEXT
	label.Visible = not touch
	label.Parent = back

	_fills[name] = fill
end

local function buildGui()
	local gui = Instance.new("ScreenGui")
	_player:GetAttributeChangedSignal("Cutscene"):Connect(function()
		gui.Enabled = _player:GetAttribute("Cutscene") ~= true
	end)
	gui.Name = "WB_HUD"
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true
	gui.ScreenInsets = Enum.ScreenInsets.DeviceSafeInsets
	gui.DisplayOrder = 1
	gui.Parent = _player:WaitForChild("PlayerGui")

	local bars = Instance.new("Frame")
	bars.Name = "Bars"
	bars.AnchorPoint = if touch then Vector2.zero else Vector2.new(0.5, 1)
	bars.Position = if touch then UDim2.fromOffset(SIZE.BarsX, SIZE.BarsY) else UDim2.new(0.5, 30, 1, -24)
	bars.Size = UDim2.fromOffset(BAR_WIDTH, BARS_HEIGHT)
	bars.BackgroundTransparency = 1
	local function refreshBars()
		bars.Visible = _player:GetAttribute("Balancing") ~= true
	end
	_player:GetAttributeChangedSignal("Balancing"):Connect(refreshBars)
	refreshBars()
	bars.Parent = gui
	local layout = Instance.new("UIListLayout")
	layout.Padding = UDim.new(0, SIZE.BarGap)
	layout.SortOrder = Enum.SortOrder.LayoutOrder
	layout.Parent = bars

	makeBar(bars, "Health", 1)
	makeBar(bars, "Posture", 2)
	makeBar(bars, "Stamina", 3)

	-- "IN COMBAT" at the top centre while the combat timer runs (escape cooldown in effect)
	_inCombat = Instance.new("TextLabel")
	_inCombat.Name = "InCombat"
	_inCombat.AnchorPoint = Vector2.new(0.5, 0)
	_inCombat.Position = UDim2.new(0.5, 0, 0, 34)
	_inCombat.Size = UDim2.fromOffset(100, 14)
	_inCombat.BackgroundTransparency = 1
	_inCombat.Font = Enum.Font.GothamBlack
	_inCombat.TextSize = 14
	_inCombat.TextColor3 = Color3.fromRGB(255, 90, 70)
	_inCombat.TextStrokeTransparency = 0.3
	_inCombat.Text = "IN COMBAT"
	_inCombat.Visible = false
	_inCombat.Parent = gui

	_pressured = Instance.new("TextLabel")
	_pressured.Name = "Pressured"
	_pressured.AnchorPoint = Vector2.new(0.5, 0)
	_pressured.Position = UDim2.new(0.5, 0, 0, 50)
	_pressured.Size = UDim2.fromOffset(240, 20)
	_pressured.BackgroundTransparency = 1
	_pressured.Font = Enum.Font.GothamBlack
	_pressured.TextSize = 14
	_pressured.TextColor3 = Color3.fromRGB(255, 150, 70)
	_pressured.TextStrokeTransparency = 0.2
	_pressured.Text = "PRESSURED — DASH TO ESCAPE"
	_pressured.Visible = false
	_pressured.Parent = gui

	_escape = Instance.new("TextLabel")
	_escape.Name = "Escape"
	_escape.AnchorPoint = if touch then Vector2.zero else Vector2.new(0, 1)
	_escape.Position = if touch
		then UDim2.fromOffset(SIZE.BarsX, SIZE.BarsY + BARS_HEIGHT + 2)
		else UDim2.new(0.5, 30 - BAR_WIDTH / 2, 1, -24 - BARS_HEIGHT - 4)
	_escape.Size = UDim2.fromOffset(BAR_WIDTH, 14)
	_escape.BackgroundTransparency = 1
	_escape.Font = Enum.Font.GothamBold
	_escape.TextSize = TEXT
	_escape.TextXAlignment = Enum.TextXAlignment.Left
	_escape.TextStrokeTransparency = 0.5
	_escape.Text = "Escape ready"
	_escape.Visible = false
	_escape.Parent = gui

	_feedback = Instance.new("TextLabel")
	_feedback.Name = "Feedback"
	_feedback.AnchorPoint = Vector2.new(0.5, 0.5)
	_feedback.Position = UDim2.fromScale(0.5, 0.22) -- above the trial cue
	_feedback.Size = UDim2.fromOffset(400, 60)
	_feedback.BackgroundTransparency = 1
	_feedback.Font = Enum.Font.GothamBlack
	_feedback.TextSize = 42
	_feedback.TextStrokeTransparency = 0.3
	_feedback.TextTransparency = 1
	_feedback.TextStrokeColor3 = Color3.new(0, 0, 0)
	_feedback.Text = ""
	_feedback.Parent = gui
end

local function showFeedback(text: string, color: Color3)
	_feedbackToken += 1
	local token = _feedbackToken
	_feedback.Text = text
	_feedback.TextColor3 = color
	_feedback.TextTransparency = 0
	_feedback.TextStrokeTransparency = 0.3
	_feedback.Size = UDim2.fromOffset(460, 70)
	TweenService:Create(_feedback, TweenInfo.new(0.15), { Size = UDim2.fromOffset(400, 60) }):Play()
	task.delay(0.45, function()
		if token ~= _feedbackToken then
			return
		end
		TweenService:Create(_feedback, TweenInfo.new(0.3), { TextTransparency = 1, TextStrokeTransparency = 1 }):Play()
	end)
end

local function setFill(name: string, ratio: number)
	local fill = _fills[name]
	if fill then
		fill.Size = UDim2.fromScale(math.clamp(ratio, 0, 1), 1)
	end
end

local function update()
	local character = _player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	if not character or not humanoid then
		return
	end
	setFill("Health", humanoid.Health / math.max(humanoid.MaxHealth, 1))
	local posture = (character:GetAttribute("Posture") :: number?) or 100
	local maxPosture = (character:GetAttribute("MaxPosture") :: number?) or 100
	setFill("Posture", posture / maxPosture)
	_fills.Posture.BackgroundColor3 = if character:GetAttribute("Broken") then COLORS.PostureBroken else COLORS.Posture
	local stamina = (character:GetAttribute("Stamina") :: number?) or 100
	local maxStamina = (character:GetAttribute("MaxStamina") :: number?) or 100
	setFill("Stamina", stamina / maxStamina)
	local serverNow = Workspace:GetServerTimeNow()
	_inCombat.Visible = serverNow < ((character:GetAttribute("InCombatUntil") :: number?) or 0)
	_pressured.Visible = character:GetAttribute("Pressured") == true
	-- Escape (dash out of a combo) cooldown
	local left = ((character:GetAttribute("EscapeReadyAt") :: number?) or 0) - Workspace:GetServerTimeNow()
	-- only worth screen space during a fight or while it recharges
	_escape.Visible = _inCombat.Visible or left > 0
	_pressured.Text = if left > 0 then "PRESSURED" else "PRESSURED — DASH TO ESCAPE"
	if left > 0 then
		_escape.Text = string.format("Escape %ds", math.ceil(left))
		_escape.TextColor3 = Color3.fromRGB(170, 170, 170)
	else
		_escape.Text = "Escape ready"
		_escape.TextColor3 = Color3.fromRGB(160, 255, 200)
	end
end

local function onFx(kind: string, a: Instance?, b: Instance?, _extra: any)
	local me = _player.Character
	if not me or _player:GetAttribute("TrialHearts") then
		return -- in a trial the timing ring says it (and this text would cover the hearts)
	end
	if kind == Net.FX.Parry then
		if a == me then
			showFeedback("PARRY!", Impact.ParryGold)
		elseif b == me then
			showFeedback("Parried!", Impact.ParryGold)
		end
	elseif kind == Net.FX.Block and a == me then
		showFeedback("Blocked", Impact.BlockColor)
	elseif kind == Net.FX.PostureBreak then
		if a == me then
			showFeedback("Posture broken!", Color3.fromRGB(255, 110, 30))
		else
			showFeedback("Break! Hit them!", Color3.fromRGB(255, 200, 60))
		end
	elseif kind == Net.FX.Stagger then
		if a == me then
			showFeedback("Staggered!", Color3.fromRGB(255, 120, 80))
		elseif b == me then
			showFeedback("Counter!", Color3.fromRGB(255, 230, 80))
		end
	elseif kind == Net.FX.Escape and a == me then
		showFeedback("Escaped!", Color3.fromRGB(160, 255, 200))
	elseif kind == Net.FX.Dodge and a == me then
		showFeedback("Dodged", Color3.fromRGB(200, 200, 255))
	end
end

function HUDController:Init()
	buildGui()
end

function HUDController:Start()
	Net.get("CombatFX").OnClientEvent:Connect(onFx)
	RunService.RenderStepped:Connect(update)
end

return HUDController
