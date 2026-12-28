--!strict
-- Curved balance meter over the local character's head, as in skating games. Client only.
-- local gauge = BalanceGauge.new(screenGui)
-- gauge:show(true); gauge:set(balance, gust, wet); gauge:show(false); gauge:destroy()
-- balance: -1 (falls left) to 1 (falls right). gust: 0 = no wind, otherwise the sign is the side the
-- wind comes FROM (negative = left, positive = right). The parent should be a ScreenGui.

local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local ConfigUI = require(script.Parent.Parent:WaitForChild("ConfigUI"))
local G = ConfigUI.Gauge

export type Gauge = {
	show: (self: Gauge, on: boolean) -> (),
	set: (self: Gauge, balance: number, gust: number, wet: boolean) -> (),
	destroy: (self: Gauge) -> (),
}

local BalanceGauge = {}

local function box(parent: Instance, width: number, height: number, x: number, y: number, color: Color3): Frame
	local frame = Instance.new("Frame")
	frame.AnchorPoint = Vector2.new(0.5, 0.5)
	frame.Position = UDim2.fromOffset(x, y)
	frame.Size = UDim2.fromOffset(width, height)
	frame.BackgroundColor3 = color
	frame.BorderSizePixel = 0
	frame.Parent = parent
	return frame
end

local function round(frame: Frame)
	local corner = Instance.new("UICorner")
	corner.CornerRadius = UDim.new(1, 0)
	corner.Parent = frame
end

local function outline(object: GuiObject, thickness: number)
	local stroke = Instance.new("UIStroke")
	stroke.Color = ConfigUI.Colors.Outline
	stroke.Thickness = thickness
	stroke.Parent = object
end

local function words(parent: Instance, text: string, x: number, y: number, color: Color3): TextLabel
	local label = Instance.new("TextLabel")
	label.AnchorPoint = Vector2.new(0.5, 0.5)
	label.Position = UDim2.fromOffset(x, y)
	label.Size = UDim2.fromOffset(72, 20)
	label.BackgroundTransparency = 1
	label.Font = Enum.Font.GothamBlack
	label.Text = text
	label.TextSize = G.Text
	label.TextColor3 = color
	label.TextStrokeColor3 = ConfigUI.Colors.Outline
	label.TextStrokeTransparency = 0
	label.Parent = parent
	return label
end

function BalanceGauge.new(parent: Instance): Gauge
	local root = Instance.new("Frame")
	root.Name = "BalanceGauge"
	root.AnchorPoint = Vector2.new(0.5, 1)
	root.Size = UDim2.fromOffset(G.Width, G.Height)
	root.BackgroundTransparency = 1
	root.Visible = false

	local centerX, centerY = G.Width / 2, G.CenterY
	local function point(angle: number, radius: number): (number, number)
		return centerX + math.sin(angle) * radius, centerY - math.cos(angle) * radius
	end

	local span = math.rad(G.Span)
	local step = span * 2 / G.Segments
	for i = 1, G.Segments do
		local angle = -span + (i - 0.5) * step
		local at = math.abs(angle) / span
		local color = if at >= G.Red then G.Danger elseif at >= G.Yellow then G.Amber else G.Green
		local x, y = point(angle, G.Radius)
		local segment = box(root, math.ceil(step * G.Radius) + 1, G.Thickness, x, y, color)
		segment.Rotation = math.deg(angle)
	end

	local needle = box(root, 7, G.Radius + 12 - G.NeedleFoot, centerX, centerY, Color3.new(1, 1, 1))
	needle.ZIndex = 3
	outline(needle, 2)

	local windLeft = words(root, "WIND ▶", 36, 10, G.Water)
	local windRight = words(root, "◀ WIND", G.Width - 36, 10, G.Water)

	-- a drop: a circle with a turned square for its tip
	local drop = Instance.new("Frame")
	drop.BackgroundTransparency = 1
	drop.Size = UDim2.fromScale(1, 1)
	drop.Parent = root
	local tip = box(drop, 9, 9, centerX - 20, 6, G.Water)
	tip.Rotation = 45
	round(box(drop, 13, 13, centerX - 20, 12, G.Water))
	words(drop, "WET", centerX + 6, 10, G.Water).Size = UDim2.fromOffset(40, 20)

	local grow = Instance.new("UIScale")
	grow.Parent = root
	root.Parent = parent

	local balance, gust, wet = 0, 0, false
	local connection: RBXScriptConnection? = nil

	local function stop()
		if connection then
			connection:Disconnect()
			connection = nil
		end
	end

	-- Where the head is on screen, in the parent's own pixels.
	local function headPoint(screen: Vector2): Vector2
		local character = Players.LocalPlayer.Character
		local head = character and character:FindFirstChild("Head")
		local camera = Workspace.CurrentCamera
		if head and head:IsA("BasePart") and camera then
			local view = camera:WorldToViewportPoint(head.Position + Vector3.yAxis * (head.Size.Y / 2 + G.HeadGap))
			if view.Z > 0 then
				local inset = GuiService:GetGuiInset()
				local origin = if parent:IsA("GuiBase2d") then parent.AbsolutePosition else Vector2.zero
				return Vector2.new(view.X, view.Y) - inset - origin
			end
		end
		return Vector2.new(screen.X / 2, screen.Y * 0.4)
	end

	local function draw()
		if not root.Parent then
			stop()
			return
		end
		local value = math.clamp(balance, -1, 1)
		local angle = value * span
		local x, y = point(angle, (G.Radius + 12 + G.NeedleFoot) / 2)
		needle.Position = UDim2.fromOffset(x, y)
		needle.Rotation = math.deg(angle)
		needle.BackgroundColor3 = if math.abs(value) >= G.Red then G.Danger else Color3.new(1, 1, 1)
		windLeft.Visible = gust < 0
		windRight.Visible = gust > 0
		drop.Visible = wet

		local camera = Workspace.CurrentCamera
		local screen = if parent:IsA("GuiBase2d")
			then parent.AbsoluteSize
			elseif camera then camera.ViewportSize
			else Vector2.new(667, 375)
		local head = headPoint(screen)
		local scale = G.Scale * math.clamp(screen.Y / G.GrowFrom, 1, G.MaxGrow)
		grow.Scale = scale
		local half, top = G.Width * scale / 2, G.Height * scale + G.TopLimit
		local px = math.clamp(head.X, half, math.max(half, screen.X - half))
		local py = math.clamp(head.Y, top, math.max(top, screen.Y))
		if math.abs(value) >= G.Red then
			px += math.random(-G.Shake, G.Shake)
			py += math.random(-G.Shake, G.Shake)
		end
		root.Position = UDim2.fromOffset(px, py)
	end

	local api = {}
	function api.show(_: Gauge, on: boolean)
		root.Visible = on
		if on and not connection then
			draw()
			connection = RunService.RenderStepped:Connect(draw)
		elseif not on then
			stop()
		end
	end
	function api.set(_: Gauge, newBalance: number, newGust: number, newWet: boolean)
		balance, gust, wet = newBalance, newGust, newWet
	end
	function api.destroy(_: Gauge)
		stop()
		root:Destroy()
	end
	return api
end

return BalanceGauge
