--!strict
-- Dresses buttons, bars and panels with the shared WingBound look (art ids and colors live in ConfigUI).
-- Looks only: never touches input, position or size of the things it dresses.

local ConfigUI = require(script.Parent.Parent:WaitForChild("ConfigUI"))

local UISkin = {}

local function image(parent: GuiObject, name: string, id: string, z: number): ImageLabel
	local found = parent:FindFirstChild(name)
	if found and found:IsA("ImageLabel") then
		return found
	end
	local label = Instance.new("ImageLabel")
	label.Name = name
	label.BackgroundTransparency = 1
	label.AnchorPoint = Vector2.new(0.5, 0.5)
	label.Image = id
	label.ScaleType = Enum.ScaleType.Fit
	label.ZIndex = z
	label.Parent = parent
	return label
end

-- Round stone button with a gold rim and an icon. Safe to call again on the same button.
-- z is where the art sits: below the button's own text (negative) or above it.
function UISkin.round(button: GuiButton, icon: string, z: number): ImageLabel
	local isNew = button:FindFirstChild("SkinBase") == nil
	local base = image(button, "SkinBase", ConfigUI.Images.ButtonBase, z)
	base.Size = UDim2.fromScale(ConfigUI.BASE_SCALE, ConfigUI.BASE_SCALE)
	base.Position = UDim2.fromScale(0.5, 0.5 + ConfigUI.BASE_SHIFT_Y)
	local art = image(button, "SkinIcon", ConfigUI.Images[icon], z + 1)
	art.Size = UDim2.fromScale(ConfigUI.ICON_SCALE, ConfigUI.ICON_SCALE)
	art.Position = UDim2.fromScale(0.5, ConfigUI.ICON_CENTER_Y)
	button.BackgroundTransparency = 1
	if isNew then
		button.InputBegan:Connect(function(input)
			if input.UserInputType == Enum.UserInputType.Touch or input.UserInputType == Enum.UserInputType.MouseButton1 then
				base.ImageColor3 = ConfigUI.PRESSED
				-- the finger may slide off before lifting, so follow the touch itself
				local lifted: RBXScriptConnection
				lifted = input:GetPropertyChangedSignal("UserInputState"):Connect(function()
					if input.UserInputState == Enum.UserInputState.End or input.UserInputState == Enum.UserInputState.Cancel then
						lifted:Disconnect()
						base.ImageColor3 = Color3.new(1, 1, 1)
					end
				end)
			end
		end)
		button.InputEnded:Connect(function()
			base.ImageColor3 = Color3.new(1, 1, 1)
		end)
	end
	return art
end

-- Small name under a round button's icon.
function UISkin.caption(button: GuiButton, text: string, z: number)
	local label = button:FindFirstChild("SkinCaption") :: TextLabel?
	if not label then
		local new = Instance.new("TextLabel")
		new.Name = "SkinCaption"
		new.BackgroundTransparency = 1
		new.AnchorPoint = Vector2.new(0.5, 1)
		new.Position = UDim2.fromScale(0.5, 1)
		new.Size = UDim2.new(1, 0, 0, 14)
		new.Font = Enum.Font.GothamBold
		new.TextSize = ConfigUI.CAPTION_SIZE
		new.TextColor3 = Color3.new(1, 1, 1)
		new.TextStrokeColor3 = ConfigUI.Colors.Outline
		new.TextStrokeTransparency = 0
		new.ZIndex = z
		new.Parent = button
		label = new
	end
	(label :: TextLabel).Text = text
end

-- Slate plate with a gold edge: panels, bars and wide keyboard buttons.
function UISkin.plate(object: GuiObject, thickness: number)
	object.BackgroundColor3 = ConfigUI.Colors.Slate
	object.BackgroundTransparency = ConfigUI.PLATE_TRANSPARENCY
	local stroke = object:FindFirstChildOfClass("UIStroke") or Instance.new("UIStroke")
	stroke.ApplyStrokeMode = Enum.ApplyStrokeMode.Border
	stroke.Color = ConfigUI.Colors.Gold
	stroke.Transparency = 0
	stroke.Thickness = thickness
	stroke.Parent = object
end

-- Light from above on a bar's fill.
function UISkin.shine(fill: GuiObject)
	local gradient = Instance.new("UIGradient")
	gradient.Rotation = 90
	gradient.Color = ColorSequence.new(Color3.new(1, 1, 1), ConfigUI.Colors.Shade)
	gradient.Parent = fill
end

local TRIAL = ConfigUI.Trial
local CUE = ConfigUI.Cue

-- How much bigger than on a phone the trial cues are on a screen this tall.
function UISkin.cueScale(height: number): number
	return math.clamp(height / CUE.BaseHeight, 1, CUE.MaxScale)
end

-- Calls apply(scale) now and whenever the screen changes size, until object is destroyed.
local function follow(parent: Instance, object: Instance, apply: (number) -> ())
	if not parent:IsA("GuiBase2d") then
		apply(1)
		return
	end
	local screen = parent
	local function update()
		apply(UISkin.cueScale(screen.AbsoluteSize.Y))
	end
	local connection = screen:GetPropertyChangedSignal("AbsoluteSize"):Connect(update)
	object.Destroying:Connect(function()
		connection:Disconnect()
	end)
	update()
end

-- Grows a top-anchored plate, its distance from the top included.
local function growFromTop(parent: Instance, object: GuiObject, y: number)
	local grow = Instance.new("UIScale")
	grow.Parent = object
	follow(parent, object, function(scale)
		grow.Scale = scale
		object.Position = UDim2.new(0.5, 0, 0, y * scale)
	end)
end

-- Places and sizes the big cue word (anchor 0.5, 0.5, TextScaled) under the task card.
function UISkin.placeCue(label: GuiObject, parent: Instance)
	follow(parent, label, function(scale)
		label.Position = UDim2.new(0.5, 0, 0, CUE.WordsY * scale)
		label.Size = UDim2.new(0.8, 0, 0, CUE.WordsHeight * scale)
	end)
end

local function text(parent: Instance, content: string, size: number): TextLabel
	local label = Instance.new("TextLabel")
	label.BackgroundTransparency = 1
	label.Font = Enum.Font.GothamBlack
	label.Text = content
	label.TextSize = size
	label.TextColor3 = Color3.new(1, 1, 1)
	label.TextStrokeColor3 = ConfigUI.Colors.Outline
	label.TextStrokeTransparency = 0
	label.Parent = parent
	return label
end

export type TrialRow = {
	set: (self: TrialRow, hearts: number, maxHearts: number, done: number, total: number) -> (),
	show: (self: TrialRow, on: boolean) -> (),
	destroy: (self: TrialRow) -> (),
}

-- Big hearts and progress pips at the top of the screen. Hidden until show(true).
-- The parent should be a ScreenGui with IgnoreGuiInset = true.
function UISkin.trialRow(parent: Instance): TrialRow
	local row = Instance.new("Frame")
	row.Name = "TrialRow"
	row.AnchorPoint = Vector2.new(0.5, 0)
	row.Position = UDim2.new(0.5, 0, 0, TRIAL.RowY)
	row.Size = UDim2.fromOffset(0, TRIAL.RowHeight)
	row.AutomaticSize = Enum.AutomaticSize.X
	row.Visible = false
	UISkin.plate(row, 2)
	Instance.new("UICorner").Parent = row
	local padding = Instance.new("UIPadding")
	padding.PaddingLeft, padding.PaddingRight = UDim.new(0, 10), UDim.new(0, 10)
	padding.Parent = row
	local layout = Instance.new("UIListLayout")
	layout.FillDirection = Enum.FillDirection.Horizontal
	layout.VerticalAlignment = Enum.VerticalAlignment.Center
	layout.Padding = UDim.new(0, 4)
	layout.SortOrder = Enum.SortOrder.LayoutOrder
	layout.Parent = row
	row.Parent = parent
	growFromTop(parent, row, TRIAL.RowY)

	local hearts: { TextLabel } = {}
	local pips: { Frame } = {}
	local gap = Instance.new("Frame")
	gap.BackgroundTransparency = 1
	gap.Size = UDim2.fromOffset(14, 1)
	gap.LayoutOrder = 100
	gap.Parent = row

	local api = {}
	function api.set(_: TrialRow, have: number, maxHearts: number, done: number, total: number)
		for i = 1, math.max(maxHearts, #hearts) do
			local heart = hearts[i]
			if not heart then
				heart = text(row, "♥", TRIAL.HeartSize)
				heart.Size = UDim2.fromOffset(TRIAL.HeartSize, TRIAL.RowHeight)
				heart.LayoutOrder = i
				hearts[i] = heart
			end
			heart.Visible = i <= maxHearts
			heart.TextColor3 = if i <= have then TRIAL.Heart else TRIAL.Empty
		end
		gap.Visible = total > 0
		for i = 1, math.max(total, #pips) do
			local pip = pips[i]
			if not pip then
				pip = Instance.new("Frame")
				pip.Size = UDim2.fromOffset(TRIAL.PipSize, TRIAL.PipSize)
				pip.LayoutOrder = 100 + i
				pip.BorderSizePixel = 0
				local corner = Instance.new("UICorner")
				corner.CornerRadius = UDim.new(1, 0)
				corner.Parent = pip
				pip.Parent = row
				pips[i] = pip
			end
			pip.Visible = i <= total
			pip.BackgroundColor3 = if i <= done then ConfigUI.Colors.Gold else TRIAL.Empty
		end
	end
	function api.show(_: TrialRow, on: boolean)
		row.Visible = on
	end
	function api.destroy(_: TrialRow)
		row:Destroy()
	end
	return api
end

export type TaskCard = {
	show: (self: TaskCard, icon: string, words: string) -> (),
	hide: (self: TaskCard) -> (),
	destroy: (self: TaskCard) -> (),
}

-- What to do, in at most six words. icon is a name in ConfigUI.Images ("Block", "Dash", ...),
-- or any short symbol, which is shown as text. Does not block input.
function UISkin.taskCard(parent: Instance): TaskCard
	local card = Instance.new("Frame")
	card.Name = "TaskCard"
	card.AnchorPoint = Vector2.new(0.5, 0)
	card.Position = UDim2.new(0.5, 0, 0, TRIAL.CardY)
	card.Size = UDim2.fromOffset(TRIAL.CardWidth, TRIAL.CardHeight)
	card.Visible = false
	UISkin.plate(card, 2)
	Instance.new("UICorner").Parent = card
	local side = TRIAL.CardHeight - 8

	local picture = Instance.new("ImageLabel")
	picture.BackgroundTransparency = 1
	picture.Position = UDim2.fromOffset(6, 4)
	picture.Size = UDim2.fromOffset(side, side)
	picture.ScaleType = Enum.ScaleType.Fit
	picture.Parent = card
	local symbol = text(card, "", TRIAL.CardText + 8)
	symbol.Position = picture.Position
	symbol.Size = picture.Size

	local label = text(card, "", TRIAL.CardText)
	label.Position = UDim2.fromOffset(side + 12, 2)
	label.Size = UDim2.new(1, -side - 18, 1, -4)
	label.TextWrapped = true
	card.Parent = parent
	growFromTop(parent, card, TRIAL.CardY)

	local api = {}
	function api.show(_: TaskCard, icon: string, words: string)
		local id = ConfigUI.Images[icon]
		picture.Image = id or ""
		symbol.Text = if id then "" else icon
		label.Text = words
		card.Visible = true
	end
	function api.hide(_: TaskCard)
		card.Visible = false
	end
	function api.destroy(_: TaskCard)
		card:Destroy()
	end
	return api
end

return UISkin
