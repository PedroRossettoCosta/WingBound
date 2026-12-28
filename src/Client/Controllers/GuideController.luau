--!strict
-- Speech box for the guides. It never blocks the controls: lines turn by themselves, a tap or Enter goes faster.
local Players = game:GetService("Players")
local RS = game:GetService("ReplicatedStorage")
local UIS = game:GetService("UserInputService")
local C = require(RS:WaitForChild("Shared"):WaitForChild("ConfigGuide"))
local UI = require(RS.Shared:WaitForChild("ConfigUI"))
local UISkin = require(RS.Shared:WaitForChild("Modules"):WaitForChild("UISkin"))

local GuideController = {}
local player = Players.LocalPlayer

local function label(parent: Instance, name: string, y: number, height: number, size: number, color: Color3): TextLabel
	local t = Instance.new("TextLabel")
	t.Name = name
	t.BackgroundTransparency = 1
	t.Position, t.Size = UDim2.fromOffset(14, y), UDim2.new(1, -28, 0, height)
	t.Font = Enum.Font.GothamBold
	t.TextSize, t.TextColor3 = size, color
	t.TextStrokeTransparency = 0.5
	t.TextWrapped = true
	t.TextXAlignment, t.TextYAlignment = Enum.TextXAlignment.Left, Enum.TextYAlignment.Top
	t.ZIndex = 3
	t.Parent = parent
	return t
end

function GuideController:Start()
	local remote = RS:WaitForChild("QuestInput") :: RemoteEvent
	local touch = UIS.TouchEnabled
	local gui = Instance.new("ScreenGui")
	gui.Name = "GuideTalk"
	gui.ResetOnSpawn = false
	gui.DisplayOrder = 5
	gui.ScreenInsets = Enum.ScreenInsets.DeviceSafeInsets
	gui.Enabled = false
	gui.Parent = player:WaitForChild("PlayerGui")
	local box = Instance.new("TextButton")
	box.Name = "Box"
	box.Text = ""
	box.AutoButtonColor = false
	box.AnchorPoint = Vector2.new(0.5, 1)
	box.Position = UDim2.new(0.5, 0, 1, if touch then -10 else -96)
	box.Size = UDim2.fromOffset(460, 96)
	box.BorderSizePixel = 0
	box.Parent = gui
	local corner = Instance.new("UICorner")
	corner.CornerRadius = UDim.new(0, 10)
	corner.Parent = box
	UISkin.plate(box, 2)
	local scale = Instance.new("UIScale")
	scale.Parent = box
	local function fit()
		if gui.AbsoluteSize.Y > 0 then scale.Scale = math.clamp(gui.AbsoluteSize.Y / C.BoxFullHeight, C.BoxMinScale, 1) end
	end
	gui:GetPropertyChangedSignal("AbsoluteSize"):Connect(fit)
	fit()
	local who = label(box, "Who", 8, 18, 15, UI.Colors.Gold)
	local words = label(box, "Words", 28, 46, 16, Color3.new(1, 1, 1))
	local hint = label(box, "Hint", 74, 14, 12, Color3.fromRGB(190, 200, 212))
	hint.TextXAlignment = Enum.TextXAlignment.Right
	hint.Text = if touch then "Tap \u{25B6}" else "Enter \u{25B6}"

	local speaking = false
	local function refreshVisibility()
		gui.Enabled = speaking and not player:GetAttribute("Balancing")
	end
	player:GetAttributeChangedSignal("Balancing"):Connect(refreshVisibility)

	local run = 0 -- a new talk ends the loop of the old one
	local tapped = false
	box.Activated:Connect(function() tapped = true end)
	UIS.InputBegan:Connect(function(input, typing)
		if not typing and input.KeyCode == Enum.KeyCode.Return then tapped = true end
	end)

	local function talk()
		run += 1
		local mine = run
		local guide = C.Guides[player:GetAttribute("GuideTalk") or ""]
		speaking = guide ~= nil
		refreshVisibility()
		if not guide then return end
		who.Text = guide.name
		for _, line in guide.lines do
			words.Text = line
			tapped = false
			local start = os.clock()
			local length = utf8.len(line) or #line
			while os.clock() - start < C.LineSeconds do
				-- Orla starts in range at spawn. Show her full line before the first step.
				local shown = if guide == C.Guides.Warden then length else math.floor((os.clock() - start) / C.LetterSeconds)
				words.MaxVisibleGraphemes = if shown >= length then -1 else shown
				if tapped then
					tapped = false
					if shown >= length then break end
					start = os.clock() - length * C.LetterSeconds -- first tap shows the whole line
				end
				task.wait()
				if run ~= mine then return end
			end
		end
		speaking = false
		refreshVisibility()
		remote:FireServer("Heard")
	end
	player:GetAttributeChangedSignal("GuideTalk"):Connect(talk)
	task.spawn(talk)
end

return GuideController
