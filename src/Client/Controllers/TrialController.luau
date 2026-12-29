--!strict
-- Everything the player sees of a bonding trial: timing ring, hearts and progress, task card, big cues, the danger on
-- the ground. It only draws what TrialService sends (remote TrialShow, player attributes Trial...); the server decides.

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local C = require(Shared:WaitForChild("ConfigQuest"))
local ConfigUI = require(Shared:WaitForChild("ConfigUI"))
local DangerSign = require(Shared:WaitForChild("Modules"):WaitForChild("DangerSign"))
local TimingRing = require(Shared:WaitForChild("Modules"):WaitForChild("TimingRing"))
local UISkin = require(Shared:WaitForChild("Modules"):WaitForChild("UISkin"))
local Sounds = require(script.Parent:WaitForChild("SoundController"))
local M = C.Marks

type Strike = { radius: number, hold: number?, attacker: Model?, at: number, lead: number, window: number, dash: boolean, from: Vector3, to: Vector3 }
type Fire = { at: number, lead: number, points: { Vector3 } }
type Result = { result: string, text: string?, ring: boolean }
type Mark = {
	window: number?, hold: number?,
	owner: Player,
	at: number,
	lead: number,
	parts: { BasePart }, -- everything, for fading
	faint: { [BasePart]: number }, -- transparency before the hit
	fill: (share: number, left: number) -> (),
	hit: (() -> ())?,
}

local TrialController = {}

local BLUE = Color3.fromRGB(90, 170, 255) -- Block, same as ConfigUI.Ring
local DASH_RED = ConfigUI.Danger.Color
local FIRE = Color3.fromRGB(255, 70, 0)
local GREEN = Color3.fromRGB(110, 255, 140)
local YELLOW = Color3.fromRGB(255, 225, 80)
local RED = Color3.fromRGB(255, 60, 50)
local WHITE = Color3.new(1, 1, 1)

-- TrialCue -> big words in the middle. edge = coloured screen edge.
local CUES: { [string]: { text: string, color: Color3, edge: boolean? } } = {
	Go = { text = "GO!", color = GREEN },
	Stir = { text = "It stirs...", color = YELLOW },
	Freeze = { text = "FREEZE!", color = RED, edge = true },
	Run = { text = "RUN!", color = YELLOW },
	Watch = { text = "WATCH", color = WHITE },
	Walk = { text = "YOUR TURN", color = GREEN },
	Again = { text = "Try again!", color = YELLOW },
	Real = { text = "NOW FOR REAL!", color = YELLOW },
}

local _player = Players.LocalPlayer
local _ring: TimingRing.Ring
local _strike: Strike? = nil -- the attack the ring belongs to
local danger: Model? = nil
local function hideDanger()
	if danger then DangerSign.hide(danger) end
	danger = nil
end

local _ticks = 0 -- ring ticks played for it: halfway, and when a press starts to count
local _marks: { Mark } = {}
local _message: { text: string, color: Color3, ends: number }? = nil

-- ===== marks on the ground =====

local function newPart(class: string, color: Color3, transparency: number, mark: Mark): BasePart
	local part = Instance.new(class) :: BasePart
	part.Name = "TrialMark"
	part.Anchored, part.CanCollide, part.CanQuery, part.CanTouch, part.CastShadow = true, false, false, false, false
	part.Material = Enum.Material.Neon
	part.Color = color
	part.Transparency = transparency
	part.Parent = Workspace
	table.insert(mark.parts, part)
	mark.faint[part] = transparency
	return part
end

local function rayParams(): RaycastParams
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.RespectCanCollide = true
	local ignore: { Instance } = CollectionService:GetTagged("WingDragon")
	for _, other in Players:GetPlayers() do
		if other.Character then
			table.insert(ignore, other.Character)
		end
	end
	params.FilterDescendantsInstances = ignore
	return params
end

-- One flat height for a whole mark: the highest ground under its sample points, so a bump never hides it.
local function level(points: { Vector3 }): number
	local params = rayParams()
	local top = -math.huge
	for _, point in points do
		local hit = Workspace:Raycast(point + Vector3.yAxis * 6, Vector3.yAxis * -14, params)
		if hit then
			top = math.max(top, hit.Position.Y)
		end
	end
	return (if top > -math.huge then top else points[1].Y) + M.Lift
end

-- Owner-only ground line. Sample terrain once when the trial starts.
local boundary: {BasePart} = {}
local function drawBoundary(center: Vector3?, leash: number?)
	for _, part in boundary do part:Destroy() end
	boundary = {}
	if not center or not leash then return end
	local start = center + Vector3.xAxis * leash
	for i = 1, C.BoundarySegments do
		local angle = 2 * math.pi * i / C.BoundarySegments
		local finish = center + Vector3.new(math.cos(angle), 0, math.sin(angle)) * leash
		local mid = (start + finish) * 0.5
		local at = Vector3.new(mid.X, level({start, mid, finish}), mid.Z)
		local line = Instance.new("Part")
		line.Name = "TrialBoundary"
		line.Anchored, line.CanCollide, line.CanQuery, line.CanTouch, line.CastShadow = true, false, false, false, false
		line.Material, line.Color, line.Transparency = Enum.Material.Neon, YELLOW, 0.25
		line.Size = Vector3.new(0.35, 0.16, (finish - start).Magnitude + 0.04)
		line.CFrame = CFrame.lookAt(at, at + (finish - start))
		line.Parent = Workspace
		table.insert(boundary, line)
		start = finish
	end
end

local function newMark(owner: Player, at: number, lead: number): Mark
	local mark: Mark = { owner = owner, at = at, lead = lead, parts = {}, faint = {}, fill = function() end, hit = nil }
	table.insert(_marks, mark)
	return mark
end

local function flat(v: Vector3): Vector3
	return Vector3.new(v.X, 0, v.Z)
end

-- Claw: a lane from the dragon to the player that fills up to the hit. It follows the player, because walking
-- sideways does not dodge the claw: only Block does.
local function lane(owner: Player, strike: Strike)
	local mark = newMark(owner, strike.at, strike.lead)
	mark.window, mark.hold = strike.window, strike.hold
	local y = level({ strike.from, strike.to, (strike.from + strike.to) / 2 })
	local base = newPart("Part", BLUE, 0.8, mark)
	local fill = newPart("Part", BLUE, 0.35, mark)
	local left, right = newPart("Part", WHITE, 0.2, mark), newPart("Part", WHITE, 0.2, mark)
	local to = strike.to
	mark.fill = function(share: number, remaining: number)
		local character = owner.Character
		local root = character and character:FindFirstChild("HumanoidRootPart")
		if remaining > M.LaneFollow and root and root:IsA("BasePart") then
			to = root.Position
		end
		local line = flat(to - strike.from)
		if line.Magnitude < 0.5 then
			line = Vector3.zAxis
		end
		local length = line.Magnitude + M.LanePast
		local start = Vector3.new(strike.from.X, y, strike.from.Z)
		local frame = CFrame.lookAt(start, start + line)
		base.Size = Vector3.new(M.LaneWidth, 0.1, length)
		base.CFrame = frame * CFrame.new(0, 0, -length / 2)
		local filled = math.max(0.05, length * share)
		fill.Size = Vector3.new(M.LaneWidth, 0.16, filled)
		fill.CFrame = frame * CFrame.new(0, 0, -filled / 2)
		for side, edge in { [-1] = left, [1] = right } do
			edge.Size = Vector3.new(0.35, 0.3, length)
			edge.CFrame = frame * CFrame.new(side * M.LaneWidth / 2, 0, -length / 2)
		end
	end
end

-- Lays a right-angled wedge flat: right angle at `corner`, one side to `tip`, the other to `side`.
local function layWedge(wedge: BasePart, corner: Vector3, tip: Vector3, side: Vector3)
	local toTip, toSide = tip - corner, side - corner
	wedge.Size = Vector3.new(0.16, toSide.Magnitude, toTip.Magnitude)
	local up, back = toSide.Unit, -toTip.Unit
	wedge.CFrame = CFrame.fromMatrix(corner + (toTip + toSide) / 2, up:Cross(back), up, back)
end

-- Tail: a wide red arc in front of the dragon that fills from the dragon outwards.
local function tail(owner: Player, strike: Strike)
	local mark = newMark(owner, strike.at, strike.lead)
	mark.window, mark.hold = strike.window, strike.hold
	local line = flat(strike.to - strike.from)
	local forward = if line.Magnitude > 0.5 then line.Unit else Vector3.zAxis
	local radius = strike.radius + M.ArcPast
	local centre = CFrame.lookAt(strike.from, strike.from + forward)
	local function at(share: number, distance: number): Vector3 -- share -1..1 across the arc
		return (centre * CFrame.Angles(0, math.rad(M.ArcAngle / 2) * share, 0) * CFrame.new(0, 0, -distance)).Position
	end
	local y = level({ strike.from, strike.to, at(-1, radius), at(-0.5, radius), at(0, radius), at(0.5, radius), at(1, radius) })
	local lift = Vector3.yAxis * (y - strike.from.Y)
	local pieces: { { a: Vector3, b: Vector3, one: BasePart, two: BasePart } } = {}
	local tip = strike.from + lift
	for i = 1, M.ArcPieces do
		local a, b = at(-1 + 2 * (i - 1) / M.ArcPieces, radius) + lift, at(-1 + 2 * i / M.ArcPieces, radius) + lift
		local rim = newPart("Part", WHITE, 0.2, mark)
		rim.Size = Vector3.new(0.4, 0.3, (b - a).Magnitude)
		rim.CFrame = CFrame.lookAt((a + b) / 2, b)
		table.insert(pieces, {
			a = a, b = b,
			one = newPart("WedgePart", DASH_RED, 0.4, mark),
			two = newPart("WedgePart", DASH_RED, 0.4, mark),
		})
	end
	for _, share in { -1, 1 } do
		local far = at(share, radius) + lift
		local edge = newPart("Part", WHITE, 0.2, mark)
		edge.Size = Vector3.new(0.4, 0.3, radius)
		edge.CFrame = CFrame.lookAt((tip + far) / 2, far)
	end
	mark.fill = function(share: number)
		local k = math.max(share, 0.02)
		for _, piece in pieces do
			local a, b = tip:Lerp(piece.a, k), tip:Lerp(piece.b, k)
			local middle = (a + b) / 2
			layWedge(piece.one, middle, tip, a)
			layWedge(piece.two, middle, tip, b)
		end
	end
end

local function lay(part: BasePart, position: Vector3, radius: number, height: number)
	part.Size = Vector3.new(height, radius * 2, radius * 2)
	part.CFrame = CFrame.new(position) * CFrame.Angles(0, 0, math.rad(90))
end

-- A flame as tall as a house: seen from anywhere in the clearing.
local function flameColumn(point: Vector3)
	local column = Instance.new("Part")
	column.Name = "TrialFlame"
	column.Shape = Enum.PartType.Cylinder
	column.Anchored, column.CanCollide, column.CanQuery, column.CanTouch, column.CastShadow = true, false, false, false, false
	column.Material = Enum.Material.Neon
	column.Color = FIRE
	column.Transparency = 0.3
	lay(column, point, C.FireRadius * 0.8, 1)
	column.Parent = Workspace
	local fire = Instance.new("Fire")
	fire.Size, fire.Heat = 20, 25
	fire.Parent = column
	TweenService:Create(column, TweenInfo.new(M.FlameTime * 0.35, Enum.EasingStyle.Quad, Enum.EasingDirection.Out), {
		Size = Vector3.new(M.FlameHeight, C.FireRadius * 1.5, C.FireRadius * 1.5),
		CFrame = CFrame.new(point + Vector3.yAxis * M.FlameHeight / 2) * CFrame.Angles(0, 0, math.rad(90)),
	}):Play()
	TweenService:Create(column, TweenInfo.new(M.FlameTime * 0.65, Enum.EasingStyle.Quad, Enum.EasingDirection.In, 0, false, M.FlameTime * 0.35), {
		Transparency = 1,
	}):Play()
	task.delay(M.FlameTime, column.Destroy, column)
end

local function circles(owner: Player, fire: Fire)
	for _, point in fire.points do
		local mark = newMark(owner, fire.at, fire.lead)
		local r = C.FireRadius
		local y = level({ point, point + Vector3.xAxis * r, point - Vector3.xAxis * r, point + Vector3.zAxis * r, point - Vector3.zAxis * r })
		local centre = Vector3.new(point.X, y, point.Z)
		local base = newPart("Part", FIRE, 0.7, mark) :: Part
		base.Shape = Enum.PartType.Cylinder
		lay(base, centre, r - 0.5, 0.1)
		local rim = newPart("Part", YELLOW, 0.75, mark) :: Part
		rim.Shape = Enum.PartType.Cylinder
		lay(rim, centre - Vector3.yAxis * 0.05, r, 0.1)
		local fill = newPart("Part", FIRE, 0.25, mark) :: Part
		fill.Shape = Enum.PartType.Cylinder
		mark.fill = function(share: number)
			lay(fill, centre, math.max(0.1, r * share), 0.2)
		end
		mark.hit = function()
			flameColumn(centre)
			Sounds.play("Breath", centre)
		end
	end
end

local function removeMark(index: number)
	for _, part in _marks[index].parts do
		part:Destroy()
	end
	table.remove(_marks, index)
end

local function clearMarks(owner: Player)
	for i = #_marks, 1, -1 do
		if _marks[i].owner == owner then
			removeMark(i)
		end
	end
end

local function drawMarks(now: number)
	for i = #_marks, 1, -1 do
		local mark = _marks[i]
		local left = mark.at - now
		if left > 0 then
			local share = TimingRing.share(left, mark.lead, mark.window or 0, mark.hold)
			mark.fill(1 - share, left)
			continue
		end
		if mark.hit then
			mark.hit()
			mark.hit = nil
		end
		local fade = -left / M.FlashTime
		if fade >= 1 then
			removeMark(i)
			continue
		end
		mark.fill(1, 0)
		for _, part in mark.parts do
			part.Transparency = mark.faint[part] + (1 - mark.faint[part]) * fade
		end
	end
end

-- ===== screen =====

local function screen(): ScreenGui
	local gui = Instance.new("ScreenGui")
	gui.Name = "Trial"
	gui.DisplayOrder = 4
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true
	gui.ScreenInsets = Enum.ScreenInsets.DeviceSafeInsets
	gui.Parent = _player:WaitForChild("PlayerGui")
	return gui
end

local function bigWords(gui: ScreenGui): TextLabel
	local label = Instance.new("TextLabel")
	label.Name = "Cue"
	label.AnchorPoint = Vector2.new(0.5, 0.5)
	label.BackgroundTransparency = 1
	label.Font = Enum.Font.GothamBlack
	label.TextScaled = true
	label.TextStrokeColor3 = ConfigUI.Colors.Outline
	label.TextStrokeTransparency = 0
	label.Visible = false
	label.Parent = gui
	UISkin.placeCue(label, gui)
	return label
end

local function redEdge(): ScreenGui
	local gui = Instance.new("ScreenGui") -- its own screen: it must reach under the notch
	gui.Name = "TrialEdge"
	gui.DisplayOrder = 3
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true
	gui.ScreenInsets = Enum.ScreenInsets.None
	gui.Enabled = false
	for i = 0, 3 do
		local side = Instance.new("Frame")
		local upright = i % 2 == 0 -- left and right
		side.AnchorPoint = Vector2.new(if i == 2 then 1 else 0, if i == 3 then 1 else 0)
		side.Position = UDim2.fromScale(if i == 2 then 1 else 0, if i == 3 then 1 else 0)
		side.Size = if upright then UDim2.fromScale(0.09, 1) else UDim2.fromScale(1, 0.14)
		side.BackgroundColor3 = RED
		side.BorderSizePixel = 0
		local fade = Instance.new("UIGradient")
		fade.Rotation = i * 90
		fade.Transparency = NumberSequence.new(0.15, 1)
		fade.Parent = side
		side.Parent = gui
	end
	gui.Parent = _player:WaitForChild("PlayerGui")
	return gui
end

local function showRing(strike: Strike)
	_ring:show({
		at = strike.at, lead = strike.lead, window = strike.window, hold = strike.hold,
		kind = if strike.dash then "Dash" else "Block",
	})
end

local function tick(now: number)
	local strike = _strike
	if not strike then
		return
	end
	local left = strike.at - now
	local hold = strike.hold or 0
	local share = TimingRing.share(left, strike.lead, strike.window, hold)
	local move = strike.lead - hold
	if left <= 0 then
		_strike = nil
	elseif _ticks < 2 and left <= strike.window then
		_ticks = 2
		Sounds.play("RingTick", nil)
	elseif _ticks == 0 then
		-- On a held strike the first tick is the release, not the start of the wait.
		local release = if hold > 0 then left <= strike.window + C.Rhythm.HoldAt
			else share * move <= (move + strike.window) / 2
		if release then
			_ticks = 1
			Sounds.play("RingTick", nil)
		end
	end
end

local function onResult(data: Result)
	local good = data.result == "Good"
	Sounds.play(if good then "GoodPress" else "BadPress", nil)
	if good and data.ring then
		hideDanger()
		_strike = nil -- done with this attack
	end
	if not data.ring then
		if data.text then
			_ring:hide() -- on a phone the words and the ring share some space, so only one shows
			_message = { text = data.text, color = if good then GREEN else RED, ends = os.clock() + 1.4 }
		end
		return
	end
	_ring:result(data.result :: TimingRing.Outcome, data.text)
	local strike = _strike
	if good or not strike then
		return
	end
	-- After a press that did not count there may be time for another one: bring the ring back.
	task.delay(0.35, function()
		if _strike == strike and strike.at - Workspace:GetServerTimeNow() > 0.3 then
			showRing(strike)
		end
	end)
end

function TrialController:Start()
	local gui = screen()
	_ring = TimingRing.new(gui)
	local row = UISkin.trialRow(gui)
	local card = UISkin.taskCard(gui)
	local cue = bigWords(gui)
	local edge = redEdge()

	local function number(name: string): number?
		local value = _player:GetAttribute(name)
		return if type(value) == "number" then value else nil
	end

	local most = 0
	local function refreshRow()
		local hearts = number("TrialHearts")
		row:show(hearts ~= nil)
		if hearts then
			most = math.max(most, hearts)
			row:set(hearts, most, number("TrialDone") or 0, number("TrialGoal") or 0)
		else
			most = 0
		end
	end
	for _, name in { "TrialHearts", "TrialDone", "TrialGoal" } do
		_player:GetAttributeChangedSignal(name):Connect(refreshRow)
	end
	refreshRow()

	local function refreshCard()
		local key = _player:GetAttribute("TrialCard")
		local entry = if type(key) == "string" then C.Cards[key] else nil
		if entry then
			card:show(entry.icon, entry.text)
		elseif _player:GetAttribute("TrialPractice") == true then
			card:show("!", "Practice: no hearts lost")
		else
			card:hide()
		end
	end
	_player:GetAttributeChangedSignal("TrialCard"):Connect(refreshCard)
	_player:GetAttributeChangedSignal("TrialPractice"):Connect(refreshCard)
	refreshCard()

	local remote = ReplicatedStorage:WaitForChild("TrialShow") :: RemoteEvent
	remote.OnClientEvent:Connect(function(owner: Player?, kind: string, data: any)
		if not owner then
			return
		end
		local mine = owner == _player
		if kind == "Boundary" and mine then
			drawBoundary(data.center, data.leash)
		elseif kind == "Strike" then
			local strike = data :: Strike
			if strike.dash then
				tail(owner, strike)
			else
				lane(owner, strike)
			end
			if mine then
				_strike, _ticks = strike, 0
				_message = nil
				hideDanger()
				local left = strike.at - Workspace:GetServerTimeNow()
				if strike.dash and left > 0 then
					local attacker = strike.attacker
					if attacker then
						danger = attacker
						DangerSign.show(attacker, left)
					end
					Sounds.play("Danger", nil)
				elseif not strike.dash then
					Sounds.play("GroundWarn", strike.from)
				end
				showRing(strike)
			end
		elseif kind == "Fire" then
			circles(owner, data :: Fire)
			if mine then
				Sounds.play("GroundWarn", (data :: Fire).points[1])
			end
		elseif kind == "Result" then
			onResult(data :: Result)
		elseif kind == "Stop" or kind == "Clear" then
			clearMarks(owner)
			if mine then
				hideDanger()
				_strike = nil
				_ring:hide()
				if kind == "Clear" then
					drawBoundary(nil, nil)
					_message = nil
				end
			end
		end
	end)

	RunService.RenderStepped:Connect(function()
		local now = Workspace:GetServerTimeNow()
		drawMarks(now)
		tick(now)
		local deadline = number("TrialReturnAt")
		if deadline then
			edge.Enabled, cue.Visible = true, true
			cue.TextColor3 = YELLOW
			cue.Text = "Come back to the dragon! " .. math.max(0, -math.floor(now - deadline))
			return
		end
		local name = _player:GetAttribute("TrialCue")
		local entry = if type(name) == "string" then CUES[name] else nil
		edge.Enabled = entry ~= nil and entry.edge == true
		local message = _message
		if message and os.clock() >= message.ends then
			message, _message = nil, nil
		end
		local shown = message or entry
		cue.Visible = shown ~= nil
		if shown then
			cue.Text, cue.TextColor3 = shown.text, shown.color
		end
	end)
end

return TrialController
