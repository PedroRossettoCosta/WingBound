--!strict
-- Balance meter over the local character's head on the parapet. Client only.
-- local gauge = BalanceGauge.new(screenGui)
-- gauge:show(true); gauge:set(balance, gust, wet); gauge:show(false); gauge:destroy()
-- balance: -1 (falls left) to 1 (falls right). gust: 0 = no wind, otherwise the sign is the side the
-- wind comes FROM (negative = left, positive = right). The parent should be a ScreenGui.
-- The step it shows comes from the character's ParapetPose, ParapetStep and ParapetPhase attributes.
-- No words: a bead to keep in the green middle, a foot that only comes down when the bead is there,
-- arrows that travel the way the wind pushes, and a soft ring when a step lands clean.

local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local Shared = script.Parent.Parent
local ConfigUI = require(Shared:WaitForChild("ConfigUI"))
local ConfigParapet = require(Shared:WaitForChild("ConfigParapet"))
local G = ConfigUI.Gauge
local SAFE, DANGER = ConfigParapet.Safe, ConfigParapet.Danger

export type Gauge = {
	show: (self: Gauge, on: boolean) -> (),
	set: (self: Gauge, balance: number, gust: number, wet: boolean) -> (),
	destroy: (self: Gauge) -> (),
}

local BalanceGauge = {}

-- a rounded bar or dot with a thin dark edge, so it reads over sky and stone alike
local function pill(parent: Instance, width: number, height: number, x: number, y: number, color: Color3): (Frame, UIStroke)
	local frame = Instance.new("Frame")
	frame.AnchorPoint = Vector2.new(0.5, 0.5)
	frame.Position = UDim2.fromOffset(x, y)
	frame.Size = UDim2.fromOffset(width, height)
	frame.BackgroundColor3 = color
	frame.BorderSizePixel = 0
	frame.ZIndex = 3 -- above wind streaks in the same screen
	local corner = Instance.new("UICorner")
	corner.CornerRadius = UDim.new(1, 0)
	corner.Parent = frame
	local stroke = Instance.new("UIStroke")
	stroke.Color = ConfigUI.Colors.Outline
	stroke.Thickness = 1.5
	stroke.Parent = frame
	frame.Parent = parent
	return frame, stroke
end

local function group(parent: Instance): Frame
	local frame = Instance.new("Frame")
	frame.BackgroundTransparency = 1
	frame.Size = UDim2.fromScale(1, 1)
	frame.ZIndex = 3
	frame.Parent = parent
	return frame
end

type Piece = { frame: Frame, stroke: UIStroke }

local function fade(parts: { Piece }, opacity: number)
	for _, part in parts do
		part.frame.BackgroundTransparency = 1 - opacity
		part.stroke.Transparency = 1 - opacity
	end
end

local function add(list: { Piece }, parent: Instance, width: number, height: number, x: number, y: number, color: Color3): Frame
	local frame, stroke = pill(parent, width, height, x, y, color)
	table.insert(list, { frame = frame, stroke = stroke })
	return frame
end

-- an arrow head made of two bars; way = 1 points right, -1 points left
local function chevron(list: { Piece }, parent: Instance, way: number, color: Color3): Frame
	local holder = Instance.new("Frame")
	holder.AnchorPoint = Vector2.new(0.5, 0.5)
	holder.Size = UDim2.fromOffset(12, 18)
	holder.BackgroundTransparency = 1
	holder.ZIndex = 3
	holder.Parent = parent
	add(list, holder, 13, 5, 6, 5, color).Rotation = 40 * way
	add(list, holder, 13, 5, 6, 13, color).Rotation = -40 * way
	return holder
end

function BalanceGauge.new(parent: Instance): Gauge
	local root = Instance.new("Frame")
	root.Name = "BalanceGauge"
	root.AnchorPoint = Vector2.new(0.5, 1)
	root.Size = UDim2.fromOffset(G.Width, G.Height)
	root.BackgroundTransparency = 1
	root.Visible = false
	root.ZIndex = 2

	-- a dark backing that comes up with the wind, so streaks and hair behind do not cut the arc
	local plate = Instance.new("Frame")
	plate.AnchorPoint = Vector2.new(0.5, 0)
	plate.Position = UDim2.fromOffset(G.Width / 2, 0)
	plate.Size = UDim2.fromOffset(G.Width, G.PlateHeight)
	plate.BackgroundColor3 = ConfigUI.Colors.Outline
	plate.BackgroundTransparency = 1
	plate.BorderSizePixel = 0
	plate.ZIndex = 2
	local plateCorner = Instance.new("UICorner")
	plateCorner.CornerRadius = UDim.new(0, 26)
	plateCorner.Parent = plate
	plate.Parent = root

	local centerX, pivotY = G.Width / 2, G.ArcTop + G.Radius
	local function point(angle: number, radius: number): (number, number)
		return centerX + math.sin(angle) * radius, pivotY - math.cos(angle) * radius
	end

	-- the arc: a green safe middle, thicker than the rest, then pale, then red where the near-fall starts
	local rail: { Piece }, home: { Piece } = {}, {}
	local span = math.rad(G.Span)
	local step = span * 2 / G.Segments
	for i = 1, G.Segments do
		local angle = -span + (i - 0.5) * step
		local at = math.abs(angle) / span
		local safe = at <= SAFE
		local color = if safe then G.Green elseif at >= DANGER then G.Danger else G.Rail
		local x, y = point(angle, G.Radius)
		local thickness = if safe then G.Thickness + 3 else G.Thickness
		local segment = add(if safe then home else rail, root, math.ceil(step * G.Radius) + 2, thickness, x, y, color)
		segment.Rotation = math.deg(angle)
		local stroke = segment:FindFirstChildOfClass("UIStroke")
		if stroke then
			stroke.Thickness = 0.5 -- a full edge would cut the arc into beads
		end
	end
	-- the two posts of the safe middle
	for _, side in { -1, 1 } do
		local angle = side * span * SAFE
		local x, y = point(angle, G.Radius)
		add(home, root, 3, G.Thickness + 12, x, y, Color3.new(1, 1, 1)).Rotation = math.deg(angle)
	end

	local beadParts: { Piece } = {}
	local bead = add(beadParts, root, G.Bead, G.Bead, centerX, G.ArcTop, Color3.new(1, 1, 1))
	bead.ZIndex = 4

	-- "steer this way", beside the bead
	local steerParts: { Piece } = {}
	local steerLeft = chevron(steerParts, root, -1, Color3.new(1, 1, 1))
	local steerRight = chevron(steerParts, root, 1, Color3.new(1, 1, 1))

	-- the stepping foot (sole and toe) over the stone it has to reach
	local footParts: { Piece }, stoneParts: { Piece } = {}, {}
	local foot = group(root)
	foot.AnchorPoint = Vector2.new(0.5, 0.5)
	foot.Size = UDim2.fromOffset(22, 22)
	local sole = add(footParts, foot, 12, 17, 11, 13, Color3.new(1, 1, 1))
	local toe = add(footParts, foot, 6, 6, 11, 1, Color3.new(1, 1, 1))
	add(stoneParts, root, 34, 4, centerX, G.Ground, G.Rail)

	-- soft ring for a clean landing
	local ripple, rippleStroke = pill(root, 20, 20, centerX, G.Ground - 6, G.Green)
	ripple.BackgroundTransparency = 1
	rippleStroke.Color = G.Green
	rippleStroke.Thickness = 3
	ripple.Visible = false

	-- wind: three arrows on the side it comes from, travelling the way it pushes
	local windParts: { Piece } = {}
	local wind: { Frame } = {}
	local function windArrows(way: number)
		table.clear(windParts)
		for _, arrow in wind do
			arrow:Destroy()
		end
		table.clear(wind)
		if way == 0 then
			return
		end
		for i = 1, 3 do
			wind[i] = chevron(windParts, root, way, G.Wind)
		end
	end

	-- wet stone: a drop, a circle with a turned square for its tip
	local dropParts: { Piece } = {}
	local drop = group(root)
	add(dropParts, drop, 8, 8, centerX + 56, 5, G.Water).Rotation = 45
	add(dropParts, drop, 12, 12, centerX + 56, 11, G.Water)

	local grow = Instance.new("UIScale")
	grow.Parent = root
	root.Parent = parent

	local balance, gust, wet = 0, 0, false
	local connection: RBXScriptConnection? = nil
	local windWay = 0
	local attention = 0
	local at: Vector2? = nil -- smoothed screen position
	local lastPose: string? = nil
	local waited = 0 -- seconds this step has hovered
	local footY = G.FootLow
	local cleanAt = -10

	local function stop()
		if connection then
			connection:Disconnect()
			connection = nil
		end
	end

	-- A point above the head, in the parent's own pixels. From the root, so a tipping head does not drag it.
	local function headPoint(screen: Vector2): Vector2
		local character = Players.LocalPlayer.Character
		local body = character and character:FindFirstChild("HumanoidRootPart")
		local camera = Workspace.CurrentCamera
		if body and body:IsA("BasePart") and camera then
			local view = camera:WorldToViewportPoint(body.Position + Vector3.yAxis * G.AboveRoot)
			if view.Z > 0 then
				local inset = GuiService:GetGuiInset()
				local origin = if parent:IsA("GuiBase2d") then parent.AbsolutePosition else Vector2.zero
				return Vector2.new(view.X, view.Y) - inset - origin
			end
		end
		return Vector2.new(screen.X / 2, screen.Y * 0.4)
	end

	-- If the Jump ring ever reaches up into the meter, the meter moves above it.
	local function clearOfRing(x: number, y: number, half: number, height: number): number
		local ring = parent:FindFirstChild("TimingRing")
		if not (ring and ring:IsA("GuiObject") and ring.Visible and parent:IsA("GuiBase2d")) then
			return y
		end
		local middle = ring.AbsolutePosition + ring.AbsoluteSize / 2 - parent.AbsolutePosition
		local reach = ring.AbsoluteSize.X -- the closing ring starts at twice the target
		local top = middle.Y - reach - 50 -- and its word sits above that
		if math.abs(x - middle.X) < half + reach and y > top and y - height < middle.Y + reach then
			return math.max(height + G.TopLimit, top)
		end
		return y
	end

	local function draw(dt: number)
		if not root.Parent then
			stop()
			return
		end
		local character = Players.LocalPlayer.Character
		local pose = character and character:GetAttribute("ParapetPose")
		local phase = character and character:GetAttribute("ParapetPhase")
		local stepNumber = character and character:GetAttribute("ParapetStep")
		-- at the gap the ring is the only thing to watch
		if pose == "Edge" or pose == "Leap" or pose == "Land" then
			root.Visible = false
			at, lastPose, waited = nil, nil, 0
			return
		end
		root.Visible = true

		local value = math.clamp(balance, -1, 1)
		local size = math.abs(value)
		local steady = size <= SAFE
		local hovering = pose == "Hover"
		if pose == "Set" or pose == "Reach" then
			waited = 0
		elseif hovering and type(phase) == "number" then
			waited = math.max(waited, phase) -- Hover's phase counts its first second
		end
		if pose == "Plant" and (lastPose == "Reach" or lastPose == "Hover") and waited < G.CleanHover then
			cleanAt = os.clock()
		end
		lastPose = if type(pose) == "string" then pose else nil

		-- how loudly the meter speaks
		local wanted = math.clamp((size - G.QuietBelow) / (DANGER - G.QuietBelow), 0, 1)
		if hovering and not steady then
			wanted = 1
		elseif gust ~= 0 then
			wanted = math.max(wanted, G.WindAttention)
		end
		local speed = if wanted > attention then G.Rise else G.Settle
		attention += (wanted - attention) * (1 - math.exp(-speed * dt))
		local loud = G.CalmOpacity + (1 - G.CalmOpacity) * attention
		local clean = math.clamp(1 - (os.clock() - cleanAt) / G.CleanTime, 0, 1)

		local backing = if gust ~= 0 then G.PlateOpacity else 0
		plate.BackgroundTransparency = 1 - backing
		fade(rail, loud * 0.8)
		fade(home, math.max(loud, clean))
		local x, y = point(value * span, G.Radius)
		bead.Position = UDim2.fromOffset(x, y)
		bead.BackgroundColor3 = if size >= DANGER then G.Danger elseif steady then Color3.new(1, 1, 1) else G.Amber
		fade(beadParts, math.max(0.75, loud))

		-- which way to push: toward the middle, when the foot is waiting or the fall is near
		local steer = (hovering and not steady) or size >= DANGER
		local beat = math.sin(os.clock() * 10) * 3
		steerLeft.Visible = steer and value > 0
		steerRight.Visible = steer and value < 0
		if steer then
			local arrow = if value > 0 then steerLeft else steerRight
			arrow.Position = UDim2.fromOffset(x - math.sign(value) * (20 + beat), y - 16)
			fade(steerParts, 1)
		end

		-- the foot: up while reaching and waiting, down once the step lands
		local stepping = pose == "Reach" or hovering
		local target = if stepping then G.FootHigh else G.FootLow
		footY += (target - footY) * (1 - math.exp(-18 * dt))
		local odd = type(stepNumber) ~= "number" or stepNumber % 2 == 1 -- odd steps move the right foot
		local bob = if hovering and not steady then math.sin(os.clock() * 8) * 2 else 0
		foot.Position = UDim2.fromOffset(centerX + (if odd then 7 else -7), footY + bob)
		toe.Position = UDim2.fromOffset(if odd then 9 else 13, 1)
		local color = if clean > 0 or (stepping and steady) then G.Green elseif stepping then G.Amber else Color3.new(1, 1, 1)
		sole.BackgroundColor3, toe.BackgroundColor3 = color, color
		local shown = type(pose) == "string"
		fade(footParts, if not shown then 0 elseif stepping then math.max(0.8, loud) else math.max(loud, clean))
		fade(stoneParts, if not shown then 0 else math.max(loud * 0.8, clean))

		ripple.Visible = clean > 0
		if clean > 0 then
			local wide = 20 + 44 * (1 - clean)
			ripple.Size = UDim2.fromOffset(wide, wide * 0.5)
			rippleStroke.Transparency = 1 - clean * 0.8
		end

		local way = -math.sign(gust) -- wind from the left travels right
		if way ~= windWay then
			windWay = way
			windArrows(way)
		end
		if way ~= 0 then
			local travel = (os.clock() * G.ChevronSpeed) % 1
			for i, arrow in wind do
				local along = (travel + i / 3) % 1
				local start = if way > 0 then 8 else G.Width - 48
				arrow.Position = UDim2.fromOffset(start + along * 40 * way + (if way > 0 then 0 else 40), 36)
			end
			fade(windParts, 1)
		end

		drop.Visible = wet
		if wet then
			fade(dropParts, math.max(0.7, loud))
		end

		local camera = Workspace.CurrentCamera
		local screen = if parent:IsA("GuiBase2d")
			then parent.AbsoluteSize
			elseif camera then camera.ViewportSize
			else Vector2.new(667, 375)
		local head = headPoint(screen)
		at = if at then at:Lerp(head, 1 - math.exp(-G.Follow * dt)) else head
		local smooth = at :: Vector2
		local scale = (G.CalmScale + (G.DangerScale - G.CalmScale) * attention)
			* math.clamp(screen.Y / G.GrowFrom, 1, G.MaxGrow)
		grow.Scale = scale
		local half, height = G.Width * scale / 2, G.Height * scale
		local px = math.clamp(smooth.X, half, math.max(half, screen.X - half))
		local py = math.clamp(smooth.Y, height + G.TopLimit, math.max(height + G.TopLimit, screen.Y))
		py = clearOfRing(px, py, half, height)
		if size >= DANGER then
			px += math.random(-G.Shake, G.Shake)
			py += math.random(-G.Shake, G.Shake)
		end
		root.Position = UDim2.fromOffset(px, py)
	end

	local api = {}
	function api.show(_: Gauge, on: boolean)
		if on and not connection then
			balance, gust, wet, attention, at, lastPose, waited, cleanAt = 0, 0, false, 0, nil, nil, 0, -10
			draw(0)
			connection = RunService.RenderStepped:Connect(draw)
		elseif not on then
			stop()
			root.Visible = false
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
