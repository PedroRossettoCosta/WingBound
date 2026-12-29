--!strict
-- One picture for all timing: a ring closes on a disc and turns green while a press counts. Client only.
-- local ring = TimingRing.new(screenGui)
-- ring:show({ at = serverTime, lead = 1.5, window = 0.5, kind = "Block" })
-- ring:show({ at = serverTime, lead = 2, window = 0.5, kind = "Block", hold = 0.8 })
--   held: lead is the whole windup, hold the seconds the ring waits before it falls
-- TimingRing.share(left, lead, window, hold) gives the same clock to ground marks and poses.
-- ring:result("Early", "Too early") ; ring:hide() ; ring:destroy()
-- It only draws. The server judges the press.

local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")

local ConfigUI = require(script.Parent.Parent:WaitForChild("ConfigUI"))
local UISkin = require(script.Parent:WaitForChild("UISkin"))
local TouchLayout = require(script.Parent:WaitForChild("TouchLayout"))
local DangerSign = require(script.Parent:WaitForChild("DangerSign"))
local R = ConfigUI.Ring

export type Kind = "Jump" | "Block" | "Dash"
export type Outcome = "Good" | "Early" | "Late" | "Wrong"
export type Cue = { at: number, lead: number, window: number, kind: Kind, key: string?, hold: number?, holdAt: number? }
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

-- How far the ring still has to close: 1 at the start, 0 at the hit. left = seconds to the hit.
-- A held ring moves, waits `hold` seconds at `holdAt` before green, then moves on at the same speed.
-- The second result says whether it is waiting right now.
function TimingRing.share(left: number, lead: number, window: number, hold: number?, holdAt: number?): (number, boolean)
	local pause = hold or 0
	local move = math.max(lead - pause, 0.05)
	if pause <= 0 then
		return math.clamp(left / move, 0, 1), false
	end
	local edge = window + (holdAt or R.HoldAt)
	if left > edge + pause then
		return math.clamp((left - pause) / move, 0, 1), false
	elseif left > edge then
		return math.clamp(edge / move, 0, 1), true
	end
	return math.clamp(left / move, 0, 1), false
end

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
	root.ZIndex = 2 -- above wind streaks in the same screen

	local disc, discStroke = circle(root, R.Target, 1)
	disc.BackgroundColor3 = ConfigUI.Colors.Slate
	disc.BackgroundTransparency = 0.2
	local closing, closingStroke = circle(root, R.Start, 2)
	-- the signal when a held ring lets go
	local release, releaseStroke = circle(root, R.Start, 2)
	releaseStroke.Color = Color3.new(1, 1, 1)
	release.Visible = false
	-- two pause bars in the middle while it waits
	local pauseBars = Instance.new("Frame")
	pauseBars.AnchorPoint = Vector2.new(0.5, 0.5)
	pauseBars.Position = UDim2.fromScale(0.5, 0.42)
	pauseBars.Size = UDim2.fromOffset(32, 34)
	pauseBars.BackgroundTransparency = 1
	pauseBars.ZIndex = 4
	pauseBars.Visible = false
	for _, x in { 0, 20 } do
		local bar = Instance.new("Frame")
		bar.Position = UDim2.fromOffset(x, 0)
		bar.Size = UDim2.fromOffset(12, 34)
		bar.BackgroundColor3 = Color3.new(1, 1, 1)
		bar.BorderSizePixel = 0
		bar.ZIndex = 4
		local barEdge = Instance.new("UIStroke")
		barEdge.Color = ConfigUI.Colors.Outline
		barEdge.Thickness = 2
		barEdge.Parent = bar
		bar.Parent = pauseBars
	end
	pauseBars.Parent = root

	local icon = Instance.new("ImageLabel")
	icon.AnchorPoint = Vector2.new(0.5, 0.5)
	icon.Position = UDim2.fromScale(0.5, 0.36)
	icon.Size = UDim2.fromScale(0.52, 0.52)
	icon.BackgroundTransparency = 1
	icon.ScaleType = Enum.ScaleType.Fit
	icon.ZIndex = 3
	icon.Parent = root

	-- the dash cue wears the "cannot block" rune instead of a picture
	local rune = DangerSign.rune(root, R.Target * 0.5, 3)
	rune.Position = UDim2.fromScale(0.5, 0.36)
	rune.Visible = false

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

	local startSize, targetSize = R.Start, R.Target

	local function touching(): boolean
		return UserInputService.PreferredInput == Enum.PreferredInput.Touch and parent:IsA("GuiBase2d")
	end

	-- A button near a corner: the wide closing ring leans inward to stay on screen, and lands centred.
	local function lean(diameter: number)
		local x, y = 0, 0
		if touching() then
			local screen = (parent :: GuiBase2d).AbsoluteSize
			local middle = Vector2.new(root.Position.X.Offset, root.Position.Y.Offset)
			local half = diameter / 2 + closingStroke.Thickness + 1 -- the stroke is drawn outside the circle
			x = math.clamp(middle.X, half, math.max(half, screen.X - half)) - middle.X
			y = math.clamp(middle.Y, half, math.max(half, screen.Y - half)) - middle.Y
		end
		closing.Position = UDim2.new(0.5, x, 0.5, y)
	end

	-- Touch: around the real button, where the thumb must go. Mouse and gamepad: beside the player.
	local function place(kind: Kind)
		local screen = if parent:IsA("GuiBase2d") then parent.AbsoluteSize else Vector2.new(667, 375)
		if touching() then
			local middle, size, jumpScale = TouchLayout.spot(parent :: GuiBase2d, kind)
			local scale = math.clamp(jumpScale, 1, R.TouchMaxScale)
			targetSize = math.max(size + R.TouchMargin, R.TouchMinTarget)
			startSize = targetSize * R.TouchStart
			grow.Scale = 1
			root.Position = UDim2.fromOffset(middle.X, middle.Y)
			-- the button itself shows through, with its own picture
			icon.Visible = false
			rune.Visible = false
			disc.BackgroundTransparency = 0.7
			-- the word and the verdict go above the ring at its widest, kept on screen
			local textSize = math.round(R.TouchText * scale)
			local function across(width: number): number
				local half = width / 2
				return math.clamp(middle.X, half + 4, math.max(half + 4, screen.X - half - 4)) - middle.X
			end
			local y = -(startSize / 2 + R.TouchGap)
			key.TextSize = textSize
			key.Size = UDim2.fromOffset(R.TouchWordWidth, textSize + 4)
			key.Position = UDim2.new(0.5, across(R.TouchWordWidth), 0.5, y)
			verdict.Position = UDim2.new(0.5, across(R.ResultWidth), 0.5, y - textSize - 10)
		else
			local scale = UISkin.cueScale(screen.Y)
			targetSize, startSize = R.Target, R.Start
			grow.Scale = scale
			local offset = (if kind == "Jump" then R.JumpSide else R.Side) * scale
			offset = math.min(offset, math.max(0, screen.X / 2 - R.Start * scale / 2 - 8))
			root.Position = UDim2.new(0.5, offset, R.PositionY, 0)
			rune.Visible = kind == "Dash"
			icon.Visible = kind ~= "Dash"
			local picture = kind == "Dash" or icon.Image ~= ""
			disc.BackgroundTransparency = 0.2
			key.TextSize = R.KeyText
			key.Size = UDim2.fromScale(1, 0.3)
			key.Position = UDim2.fromScale(0.5, if picture then 0.76 else 0.5)
			verdict.Position = UDim2.new(0.5, 0, 0, -24)
		end
		root.Size = UDim2.fromOffset(targetSize, targetSize)
		disc.Size = root.Size
	end
	local lastKind: Kind = "Block"

	local function paint(color: Color3)
		discStroke.Color = color
		closingStroke.Color = color
	end

	-- back to a plain ring: no wait, no signal
	local function calm()
		closingStroke.Thickness = R.Thickness
		release.Visible = false
		pauseBars.Visible = false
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
		local share, waiting = TimingRing.share(left, current.lead, current.window, current.hold, current.holdAt)
		place(current.kind)
		local diameter = targetSize + (startSize - targetSize) * share
		closing.Size = UDim2.fromOffset(diameter, diameter)
		closingStroke.Thickness = if waiting
			then R.Thickness * (1 + R.WaitSwell * math.abs(math.sin(left * R.WaitBeat)))
			else R.Thickness
		lean(diameter)
		local open = left <= current.window and left >= 0
		paint(if open then R.Go else (R :: any)[current.kind])
		if waiting then
			closingStroke.Color = Color3.new(1, 1, 1)
			icon.Visible = false
			rune.Visible = false
		end
		pauseBars.Visible = waiting
		verdict.Text = if waiting then R.WaitText else ""
		verdict.TextColor3 = Color3.new(1, 1, 1)

		-- seconds since a held ring let go
		local gone = current.window + (current.holdAt or R.HoldAt) - left
		local signal = (current.hold or 0) > 0 and gone >= 0 and gone < R.ReleaseTime
		release.Visible = signal
		if signal then
			local along = gone / R.ReleaseTime
			local wide = diameter * (1 + (R.ReleaseTo - 1) * along)
			release.Size = UDim2.fromOffset(wide, wide)
			releaseStroke.Transparency = along
		end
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
		calm()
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
		calm()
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
