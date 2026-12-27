--!strict
-- Studio only: small test buttons. P / D-pad left = next sword style.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local SwordSets = require(Shared:WaitForChild("Modules"):WaitForChild("SwordSets"))

local TestController = {}

function TestController:Start()
	if not RunService:IsStudio() or #SwordSets.order < 2 then
		return
	end
	local gui = Instance.new("ScreenGui")
	gui.Name = "WB_Test"
	gui.ResetOnSpawn = false
	gui.DisplayOrder = 50
	gui.Parent = (Players.LocalPlayer :: Player):WaitForChild("PlayerGui")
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

	local index = 1
	local function show()
		local set = SwordSets.sets[SwordSets.order[index]]
		b.Text = `Sword: {set.label} (P)`
	end
	local function nextSet()
		index = index % #SwordSets.order + 1
		workspace:SetAttribute("SwordSet", SwordSets.order[index])
		show()
	end
	b.Activated:Connect(nextSet)
	UserInputService.InputBegan:Connect(function(input, processed)
		if not processed and (input.KeyCode == Enum.KeyCode.P or input.KeyCode == Enum.KeyCode.DPadLeft) then
			nextSet()
		end
	end)
	show()
end

return TestController
