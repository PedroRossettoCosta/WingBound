--!strict
-- "You cannot block this, dash!" A red WingBound rune slams in above the attacker's head. Client only.
--   local DangerSign = require(Modules:WaitForChild("DangerSign"))
--   DangerSign.show(model, windup)  -- the attacker's model; seconds until the blow lands
--   DangerSign.hide(model)          -- the attack was cancelled
-- The rune is a winged exclamation mark on a diamond: its shape says "danger" without the colour.
-- It stays on screen (at the edge) when the head is out of view. The sound is the caller's to play.

local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local ConfigUI = require(script.Parent.Parent:WaitForChild("ConfigUI"))
local D = ConfigUI.Danger

local DangerSign = {}

-- The rune's strokes on a 100 x 100 board: x, y, width, height, rotation.
local STROKES = {
	{ 50, 39, 14, 36, 0 }, -- the mark
	{ 50, 21, 10, 10, 45 }, -- its point
	{ 50, 57, 10, 10, 45 },
	{ 50, 81, 13, 13, 45 }, -- the dot
	{ 33, 42, 21, 8, 35 }, -- the wings, two feathers a side
	{ 67, 42, 21, 8, -35 },
	{ 34, 57, 16, 7, 35 },
	{ 66, 57, 16, 7, -35 },
}

type Piece = { frame: Frame, stroke: UIStroke?, base: number }

local function square(parent: Instance, width: number, height: number, x: number, y: number, rotation: number, z: number): Frame
	local frame = Instance.new("Frame")
	frame.AnchorPoint = Vector2.new(0.5, 0.5)
	frame.Position = UDim2.fromOffset(x, y)
	frame.Size = UDim2.fromOffset(width, height)
	frame.Rotation = rotation
	frame.BorderSizePixel = 0
	frame.ZIndex = z
	frame.Parent = parent
	return frame
end

local function edge(frame: Frame, color: Color3, thickness: number): UIStroke
	local stroke = Instance.new("UIStroke")
	stroke.Color = color
	stroke.Thickness = thickness
	stroke.LineJoinMode = Enum.LineJoinMode.Miter
	stroke.Parent = frame
	return stroke
end

local function draw(parent: Instance, z: number, pieces: { Piece }): (Frame, UIScale)
	local board = Instance.new("Frame")
	board.Name = "Rune"
	board.AnchorPoint = Vector2.new(0.5, 0.5)
	board.Size = UDim2.fromOffset(100, 100)
	board.BackgroundTransparency = 1
	board.ZIndex = z

	local plate = square(board, 68, 68, 50, 50, 45, z)
	plate.BackgroundColor3 = D.Plate
	table.insert(pieces, { frame = plate, stroke = edge(plate, D.Color, 6), base = 0.08 })
	-- white edges first, then every red fill on top, so joined strokes read as one shape
	for _, s in STROKES do
		local add = if s[5] == 45 then 3.5 else 5 -- a turned square grows along its diagonal
		local under = square(board, s[3] + add, s[4] + (if s[5] == 0 then 0 else add), s[1], s[2], s[5], z) -- the mark ends inside its points
		under.BackgroundColor3 = D.Edge
		table.insert(pieces, { frame = under, base = 0 })
	end
	for _, s in STROKES do
		local fill = square(board, s[3], s[4], s[1], s[2], s[5], z)
		fill.BackgroundColor3 = D.Color
		table.insert(pieces, { frame = fill, base = 0 })
	end

	local scale = Instance.new("UIScale")
	scale.Parent = board
	board.Parent = parent
	return board, scale
end

-- The still rune, for buttons and cues. size is its width in pixels.
function DangerSign.rune(parent: Instance, size: number, z: number): Frame
	local board, scale = draw(parent, z, {})
	scale.Scale = size / 100
	return board
end

type Sign = {
	model: Instance,
	born: number,
	ends: number,
	board: Frame,
	scale: UIScale,
	burst: Frame,
	pieces: { Piece },
}

local signs: { [Instance]: Sign } = {}
local screen: ScreenGui? = nil
local connection: RBXScriptConnection? = nil

local function layer(): ScreenGui
	local found = screen
	if found and found.Parent then
		return found
	end
	local gui = Instance.new("ScreenGui")
	gui.Name = "DangerSign"
	gui.DisplayOrder = 6
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true
	gui.ScreenInsets = Enum.ScreenInsets.DeviceSafeInsets
	gui.Parent = Players.LocalPlayer:WaitForChild("PlayerGui")
	screen = gui
	return gui
end

local function remove(model: Instance)
	local sign = signs[model]
	if not sign then
		return
	end
	signs[model] = nil
	sign.board:Destroy()
	sign.burst:Destroy()
	if not next(signs) and connection then
		connection:Disconnect()
		connection = nil
	end
end

local function headTop(model: Instance): Vector3?
	local head = model:FindFirstChild("Head", true)
	if head and head:IsA("BasePart") then
		return head.Position + Vector3.yAxis * (head.Size.Y / 2 + D.Gap)
	end
	if head and head:IsA("Attachment") then
		return head.TransformedWorldCFrame.Position + Vector3.yAxis * D.Gap
	end
	if model:IsA("Model") then
		local box, size = model:GetBoundingBox()
		return box.Position + Vector3.yAxis * (size.Y / 2 + D.Gap)
	end
	return nil
end

-- Middle of the rune in the layer's pixels. Out of view, it waits at the edge on that side.
local function place(gui: ScreenGui, world: Vector3, size: number): Vector2
	local area = gui.AbsoluteSize
	local camera = Workspace.CurrentCamera
	if not camera then
		return Vector2.new(area.X / 2, area.Y * 0.25)
	end
	local inset = GuiService:GetGuiInset()
	local view = camera:WorldToViewportPoint(world)
	local point = Vector2.new(view.X, view.Y) - inset - gui.AbsolutePosition
	point = Vector2.new(point.X, point.Y - size / 2)
	if view.Z <= 0 then -- behind the camera
		local side = camera.CFrame:PointToObjectSpace(world).X
		point = Vector2.new(if side < 0 then 0 else area.X, area.Y * 0.4)
	end
	local margin = size / 2 + 6
	local top = inset.Y + size / 2
	return Vector2.new(
		math.clamp(point.X, margin, math.max(margin, area.X - margin)),
		math.clamp(point.Y, top, math.max(top, area.Y - margin))
	)
end

local function step()
	local now = os.clock()
	local gui = layer()
	for model, sign in signs do
		local world = model.Parent and headTop(model)
		if not world or now > sign.ends + D.FadeTime then
			remove(model)
			continue
		end
		local age = now - sign.born
		local size = math.clamp(gui.AbsoluteSize.Y * D.Share, D.MinSize, D.MaxSize)
		local slam = math.clamp(age / D.SlamTime, 0, 1)
		local swell = if slam < 1
			then D.SlamFrom + (1 - D.SlamFrom) * slam * slam
			else 1 + math.sin((age - D.SlamTime) * D.PulseSpeed) * D.Pulse
		sign.scale.Scale = size / 100 * swell
		local middle = place(gui, world, size)
		sign.board.Position = UDim2.fromOffset(middle.X, middle.Y)

		local flash = math.clamp((age - D.SlamTime) / D.FlashTime, 0, 1)
		local wide = size * 0.7 * (1 + (D.FlashTo - 1) * flash)
		sign.burst.Visible = age >= D.SlamTime and flash < 1
		sign.burst.Position = sign.board.Position
		sign.burst.Size = UDim2.fromOffset(wide, wide)
		sign.burst.BackgroundTransparency = 0.25 + 0.75 * flash

		local gone = math.clamp((now - sign.ends) / D.FadeTime, 0, 1)
		for _, piece in sign.pieces do
			piece.frame.BackgroundTransparency = piece.base + (1 - piece.base) * gone
			if piece.stroke then
				piece.stroke.Transparency = gone
			end
		end
	end
end

function DangerSign.show(model: Instance, seconds: number)
	remove(model)
	local gui = layer()
	local burst = square(gui, 10, 10, 0, 0, 45, 1)
	burst.BackgroundColor3 = D.Color
	burst.Visible = false
	local pieces: { Piece } = {}
	local board, scale = draw(gui, 2, pieces)
	local now = os.clock()
	signs[model] = {
		model = model,
		born = now,
		ends = now + math.max(seconds, D.MinTime),
		board = board,
		scale = scale,
		burst = burst,
		pieces = pieces,
	}
	if not connection then
		connection = RunService.RenderStepped:Connect(step)
	end
	step()
end

function DangerSign.hide(model: Instance)
	remove(model)
end

return DangerSign
