--!strict
-- TEST ONLY (branch feat/forge-anim-test, Studio only): switch between our animations and the ForgeGUI ones.
-- P or the button = switch. O or the second button = walk slowly, to see the walk (normal speed is a run).
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")

local SLOW_SPEED = 4 -- studs/s, close to the ForgeGUI walk's own speed
local ForgeTest = {}

function ForgeTest:Start()
	if not RunService:IsStudio() then
		return
	end
	local player = Players.LocalPlayer :: Player
	local gui = Instance.new("ScreenGui")
	gui.Name = "ForgeTest"
	gui.ResetOnSpawn = false
	gui.DisplayOrder = 50
	gui.Parent = player:WaitForChild("PlayerGui")

	local slow = false
	local function button(y: number): TextButton
		local b = Instance.new("TextButton")
		b.AnchorPoint = Vector2.new(0, 0.5)
		b.Position = UDim2.new(0, 12, 0.5, y)
		b.Size = UDim2.fromOffset(190, 44)
		b.BackgroundColor3 = Color3.fromRGB(33, 43, 60)
		b.TextColor3 = Color3.new(1, 1, 1)
		b.Font = Enum.Font.GothamBold
		b.TextSize = 14
		b.Parent = gui
		return b
	end
	local setButton, slowButton = button(-24), button(26)
	local function show()
		local forge = workspace:GetAttribute("ForgeAnims") == true
		setButton.Text = if forge then "Animations: FORGE (P)" else "Animations: OURS (P)"
		slowButton.Text = if slow then "Slow walk: ON (O)" else "Slow walk: OFF (O)"
	end
	local function switchSet()
		workspace:SetAttribute("ForgeAnims", workspace:GetAttribute("ForgeAnims") ~= true)
		show()
	end
	local before: number? = nil
	local function switchSlow()
		slow = not slow
		local character = player.Character
		local humanoid = character and character:FindFirstChildOfClass("Humanoid")
		if humanoid then
			if slow then
				before = humanoid.WalkSpeed
			elseif before then
				humanoid.WalkSpeed = before
			end
		end
		show()
	end
	setButton.Activated:Connect(switchSet)
	slowButton.Activated:Connect(switchSlow)
	UserInputService.InputBegan:Connect(function(input, processed)
		if processed then
			return
		end
		if input.KeyCode == Enum.KeyCode.P then
			switchSet()
		elseif input.KeyCode == Enum.KeyCode.O then
			switchSlow()
		end
	end)
	RunService.Heartbeat:Connect(function()
		local character = player.Character
		local humanoid = character and character:FindFirstChildOfClass("Humanoid")
		if slow and humanoid then
			humanoid.WalkSpeed = SLOW_SPEED
		end
	end)
	show()
end

return ForgeTest
