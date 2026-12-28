--!strict
-- Studio only: small test buttons. P / D-pad left = next sword style. L = switch lighting. O = trials. K = outpost.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local SwordSets = require(Shared:WaitForChild("Modules"):WaitForChild("SwordSets"))

local TestController = {}

function TestController:Start()
	if not RunService:IsStudio() then
		return
	end
	UserInputService.InputBegan:Connect(function(input, processed)
		if not processed and input.KeyCode == Enum.KeyCode.J then
			local remote = ReplicatedStorage:FindFirstChild("ParapetInput")
			if remote and remote:IsA("RemoteEvent") then remote:FireServer("Test") end
		end
	end)
	local gui = Instance.new("ScreenGui")
	gui.Name = "WB_Test"
	gui.ResetOnSpawn = false
	gui.DisplayOrder = 50
	local player = Players.LocalPlayer
	local function refreshVisibility()
		gui.Enabled = not player:GetAttribute("QuestModal") and not player:GetAttribute("Balancing")
			and not player:GetAttribute("TrialWarning") and player:GetAttribute("TrialHearts") == nil
	end
	player:GetAttributeChangedSignal("QuestModal"):Connect(refreshVisibility)
	player:GetAttributeChangedSignal("Balancing"):Connect(refreshVisibility)
	player:GetAttributeChangedSignal("TrialWarning"):Connect(refreshVisibility)
	player:GetAttributeChangedSignal("TrialHearts"):Connect(refreshVisibility)
	refreshVisibility()
	gui.Parent = player:WaitForChild("PlayerGui")
	local b = Instance.new("TextButton")
	b.AnchorPoint = Vector2.new(0, 0.5)
	b.Position = UDim2.new(0, 12, 0.5, 0)
	b.Size = UDim2.fromOffset(190, 36)
	b.BackgroundColor3 = Color3.fromRGB(33, 43, 60)
	b.BackgroundTransparency = 0.2
	b.TextColor3 = Color3.new(1, 1, 1)
	b.Font = Enum.Font.GothamBold
	b.TextSize = 13
	b.Parent = gui

	local lighting = require(Shared:WaitForChild("StudioLighting"))
	local preset: string = require(Shared:WaitForChild("ConfigWorld")).Lighting.ACTIVE_PRESET
	local label = Instance.new("TextButton")
	label.Name = "LightingPreset"
	label.AnchorPoint = b.AnchorPoint
	label.Position = b.Position + UDim2.fromOffset(b.Size.X.Offset + 6, 0)
	label.Size = UDim2.fromOffset(90, 40)
	label.BackgroundColor3 = b.BackgroundColor3
	label.BackgroundTransparency = b.BackgroundTransparency
	label.TextColor3 = b.TextColor3
	label.Font = b.Font
	label.TextSize = b.TextSize
	label.Text = `{preset} (L)`
	label.Parent = gui
	local function toggleLighting()
		preset = if preset == "Epic" then "Bright" else "Epic"
		lighting.apply(preset)
		label.Text = `{preset} (L)`
	end
	label.Activated:Connect(toggleLighting)

	local trial = label:Clone()
	trial.Name = "TrialShortcut"
	trial.Position = b.Position + UDim2.fromOffset(0, 46)
	trial.Size = UDim2.fromOffset(150, 36)
	trial.Text = "Dragon trials (O)"
	trial.Parent = gui
	local function goTrial()
		local remote = ReplicatedStorage:FindFirstChild("QuestInput")
		if remote and remote:IsA("RemoteEvent") then remote:FireServer("TestTrial") end
	end
	trial.Activated:Connect(goTrial)
	local outpost = trial:Clone()
	outpost.Name = "OutpostShortcut"
	outpost.Position = trial.Position + UDim2.fromOffset(156, 0)
	outpost.Size = UDim2.fromOffset(120, 36)
	outpost.Text = "Outpost (K)"
	outpost.Parent = gui
	local function goOutpost()
		local remote = ReplicatedStorage:FindFirstChild("QuestInput")
		if remote and remote:IsA("RemoteEvent") then remote:FireServer("TestOutpost") end
	end
	outpost.Activated:Connect(goOutpost)

	local remote = require(Shared:WaitForChild("Modules"):WaitForChild("Net")).get("SwordStyle")
	local function show()
		b.Text = `Sword: {SwordSets.current(player.Character).label} (P)`
	end
	local function watch(character: Model)
		character:GetAttributeChangedSignal("SwordStyle"):Connect(show)
		show()
	end
	player.CharacterAdded:Connect(watch)
	if player.Character then watch(player.Character) end
	local function nextSet()
		remote:FireServer("Cycle")
	end
	b.Activated:Connect(nextSet)
	UserInputService.InputBegan:Connect(function(input, processed)
		if processed or UserInputService:GetFocusedTextBox() then return end
		if input.KeyCode == Enum.KeyCode.L then
			toggleLighting()
		elseif input.KeyCode == Enum.KeyCode.O then
			goTrial()
		elseif input.KeyCode == Enum.KeyCode.K then
			goOutpost()
		elseif not player:GetAttribute("ChoosingStyle") and (input.KeyCode == Enum.KeyCode.P or input.KeyCode == Enum.KeyCode.DPadLeft) then
			nextSet()
		end
	end)
	show()
end

return TestController
