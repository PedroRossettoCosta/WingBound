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

return UISkin
