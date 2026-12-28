--!strict
-- One picture for all timing: a ring closes on a disc and turns green while a press counts. Client only.
-- local ring = TimingRing.new(screenGui)
-- ring:show({ at = serverTime, lead = 1.5, window = 0.5, kind = "Block" })
-- ring:result("Early", "Too early") ; ring:hide() ; ring:destroy()
-- It only draws. The server judges the press.

local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")

local ConfigUI = require(script.Parent.Parent:WaitForChild("ConfigUI"))
local UISkin = require(script.Parent:WaitForChild("UISkin"))
local R = ConfigUI.Ring

export type Kind = "Jump" | "Block" | "Dash"
export type Outcome = "Good" | "Early" | "Late" | "Wrong"
export type Cue = { at: number, lead: number, window: number, kind: Kind, key: string? }
export type Ring = {
	show: (self: Ring, cue: Cue) -> (),
	result: (self: Ring, outcome: Outcome, text: string?) -> (),
	hide: (self: Ring) -> (),
	destroy: (self: Ring) -> (),
}

local KEYS: { [string]: { touch: string, keyboard: string, gamepad: string } } = {
	Jump = { touch = "JUMP", keyboard = "SPACE", gamepad = "A" },
	Block = { touch = "BLOCK", keyboard = "F", gamepad = "L2" },
	Dash = { touch = "DASH", keyboard = "Q", gamepad = "B" },
}
local RESULTS: { [string]: string } = { Good = "Good!", Early = "Too early!", Late = "Too late!", Wrong = "Wrong move!" }

local TimingRing = {}

local function circle(parent: Instance, diameter: number, z: number): (Frame, UIStroke)
	local frame = Instance.new("Frame")
	frame.AnchorPoint = Vector2.new(0.5, 0.5)
	frame.Position = UDim2.fromScale(0.5, 0.5)
	frame.Size = UDim2.fromOffset(diameter, diameter)
	frame.BackgroundTransparency = 1
	frame.BorderSizePixel = 0
	frame.ZIndex = z
	local corner = Instance.new("UICorner")
	corner.CornerRadius = UDim.new(1, 0)
	corner.Parent = frame
	local stroke = Instance.new("UIStroke")
	stroke.Thickness = R.Thickness
	stroke.Parent = frame
	frame.Parent = parent
	return frame, stroke
end

local function words(parent: Instance, size: number, z: number): TextLabel
	local label = Instance.new("TextLabel")
	label.AnchorPoint = Vector2.new(0.5, 0.5)
	label.BackgroundTransparency = 1
	label.Font = Enum.Font.GothamBlack
	label.TextSize = size
	label.TextColor3 = Color3.new(1, 1, 1)
	label.TextStrokeColor3 = ConfigUI.Colors.Outline
	label.TextStrokeTransparency = 0
	label.ZIndex = z
	label.Parent = parent
	return label
end

function TimingRing.new(parent: Instance): Ring
	local root = Instance.new("Frame")
	root.Name = "TimingRing"
	root.AnchorPoint = Vector2.new(0.5, 0.5)
	root.Position = UDim2.fromScale(0.5, R.PositionY)
	root.Size = UDim2.fromOffset(R.Target, R.Target)
	root.BackgroundTransparency = 1
	root.Visible = false

	local disc, discStroke = circle(root, R.Target, 1)
	disc.BackgroundColor3 = ConfigUI.Colors.Slate
	disc.BackgroundTransparency = 0.2
	local closing, closingStroke = circle(root, R.Start, 2)

	local icon = Instance.new("ImageLabel")
	icon.AnchorPoint = Vector2.new(0.5, 0.5)
	icon.Position = UDim2.fromScale(0.5, 0.36)
	icon.Size = UDim2.fromScale(0.52, 0.52)
	icon.BackgroundTransparency = 1
	icon.ScaleType = Enum.ScaleType.Fit
	icon.ZIndex = 3
	icon.Parent = root

	local key = words(root, R.KeyText, 4)
	key.Size = UDim2.fromScale(1, 0.3)

	local verdict = words(root, R.ResultText, 5)
	verdict.Position = UDim2.new(0.5, 0, 0, -24)
	verdict.Size = UDim2.fromOffset(R.ResultWidth, 36)
	verdict.TextScaled = true
	local cap = Instance.new("UITextSizeConstraint")
	cap.MaxTextSize = R.ResultText
	cap.Parent = verdict

	local grow = Instance.new("UIScale")
	grow.Parent = root

	root.Parent = parent

	local cue: Cue? = nil
	local token = 0
	local connection: RBXScriptConnection? = nil

	local function stop()
		if connection then
			connection:Disconnect()
			connection = nil
		end
	end

	-- beside the player: left on touch (the buttons are on the right), right otherwise
	local function place(kind: Kind)
		local screen = if parent:IsA("GuiBase2d") then parent.AbsoluteSize else Vector2.new(667, 375)
		local scale = UISkin.cueScale(screen.Y)
		grow.Scale = scale
		local side = if UserInputService.PreferredInput == Enum.PreferredInput.Touch then -1 else 1
		local offset = (if kind == "Jump" then R.JumpSide else R.Side) * scale
		offset = math.min(offset, math.max(0, screen.X / 2 - R.Start * scale / 2 - 8))
		root.Position = UDim2.new(0.5, side * offset, R.PositionY, 0)
	end
	local lastKind: Kind = "Block"

	local function paint(color: Color3)
		discStroke.Color = color
		closingStroke.Color = color
	end

	local function hide()
		token += 1
		cue = nil
		stop()
		root.Visible = false
	end

	local function draw()
		local current = cue
		if not current or not root.Parent then
			stop()
			return
		end
		local left = current.at - Workspace:GetServerTimeNow()
		if left < -R.LateGrace then
			hide()
			return
		end
		local share = math.clamp(left / math.max(current.lead, 0.05), 0, 1)
		local diameter = R.Target + (R.Start - R.Target) * share
		closing.Size = UDim2.fromOffset(diameter, diameter)
		place(current.kind)
		local open = left <= current.window and left >= 0
		paint(if open then R.Go else (R :: any)[current.kind])
		disc.BackgroundColor3 = if open then R.Go else ConfigUI.Colors.Slate

		-- read every frame, so the name follows when the player switches device
		local names = KEYS[current.kind]
		local input = UserInputService.PreferredInput
		key.Text = current.key
			or (if input == Enum.PreferredInput.Touch
				then names.touch
				elseif input == Enum.PreferredInput.Gamepad then names.gamepad
				else names.keyboard)
	end

	local api = {}
	function api.show(_: Ring, newCue: Cue)
		token += 1
		cue = newCue
		lastKind = newCue.kind
		local image = ConfigUI.Images[newCue.kind] -- there is no jump picture: the word fills the disc
		icon.Image = image or ""
		key.Position = UDim2.fromScale(0.5, if image then 0.76 else 0.5)
		verdict.Text = ""
		closing.Visible = true
		root.Visible = true
		draw()
		if not connection then
			connection = RunService.RenderStepped:Connect(draw)
		end
	end
	function api.result(_: Ring, outcome: Outcome, text: string?)
		token += 1
		local mine = token
		cue = nil
		stop()
		local color = if outcome == "Good" then R.Go else R.Bad
		place(lastKind)
		paint(color)
		disc.BackgroundColor3 = color
		closing.Visible = false
		verdict.Text = text or RESULTS[outcome]
		verdict.TextColor3 = color
		root.Visible = true
		task.delay(R.ResultTime, function()
			if mine == token then
				hide()
			end
		end)
	end
	function api.hide(_: Ring)
		hide()
	end
	function api.destroy(_: Ring)
		hide()
		root:Destroy()
	end
	return api
end

return TimingRing
