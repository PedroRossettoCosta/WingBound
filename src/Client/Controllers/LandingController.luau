--!strict
-- Shows wild dragons flying above their clearing and landing for the trial (LandingPath), and plays the landing
-- scene for the player it lands for. The scene only looks: the server decides when the trial starts.
local Players = game:GetService("Players")
local RS = game:GetService("ReplicatedStorage")
local Run = game:GetService("RunService")
local Tags = game:GetService("CollectionService")
local Debris = game:GetService("Debris")
local Tween = game:GetService("TweenService")
local GuiService = game:GetService("GuiService")
local UIS = game:GetService("UserInputService")
local Shared = RS:WaitForChild("Shared")
local C = require(Shared:WaitForChild("ConfigDragon"))
local Quest = require(Shared:WaitForChild("ConfigQuest"))
local UI = require(Shared:WaitForChild("ConfigUI"))
local Impact = require(Shared:WaitForChild("Config")).Impact
local Path = require(Shared:WaitForChild("Modules"):WaitForChild("LandingPath"))
local Shots = require(Shared:WaitForChild("Modules"):WaitForChild("LandingShots"))
local Rig = require(Shared:WaitForChild("Modules"):WaitForChild("DragonRig"))
local Sounds = require(script.Parent:WaitForChild("SoundController")) :: any
local L = C.Landing

local LandingController = {}
local player = Players.LocalPlayer
local SMOKE = "rbxasset://textures/particles/smoke_main.dds"

type Flight = { home: CFrame, ready: number?, -- LandAt of the dive that is worked out
	 landing: number?, shadow: Part?, wind: ParticleEmitter? }
local flights: { [Model]: Flight } = {}
local shakeFrom, shakeSize = -math.huge, 0

local function shake(size: number)
	if Impact.ReducedMotion then return end
	shakeFrom, shakeSize = os.clock(), size
end

local function sizeOf(dragon: Model): number
	return (dragon:GetAttribute("DragonScale") or 1) :: number
end

local function plainPart(size: Vector3, cf: CFrame): Part
	local part = Instance.new("Part")
	part.Size, part.CFrame = size, cf
	part.Anchored, part.CanCollide, part.CanQuery, part.CanTouch, part.CastShadow = true, false, false, false, false
	return part
end

-- Smoke that runs outward over the ground.
local function dust(goal: CFrame, size: number, speed: number, life: number, rate: number): ParticleEmitter
	local base = plainPart(Vector3.new(8, 0.4, 8) * size, CFrame.new(goal.Position + Vector3.yAxis * 0.6))
	base.Transparency = 1
	local e = Instance.new("ParticleEmitter")
	e.Texture = SMOKE
	e.Color = ColorSequence.new(Color3.fromRGB(196, 170, 136), Color3.fromRGB(150, 132, 112))
	e.Transparency = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 0.45), NumberSequenceKeypoint.new(0.5, 0.7), NumberSequenceKeypoint.new(1, 1),
	})
	e.Size = NumberSequence.new(2.5 * size, 9 * size)
	e.Lifetime = NumberRange.new(life * 0.6, life)
	e.Speed = NumberRange.new(speed * 0.5, speed)
	e.Drag = 2.5
	e.Rotation = NumberRange.new(0, 360)
	e.RotSpeed = NumberRange.new(-40, 40)
	e.EmissionDirection = Enum.NormalId.Front
	e.SpreadAngle = Vector2.new(6, 180) -- a flat ring
	e.WindAffectsDrag = false
	e.Rate = rate
	e.Enabled = rate > 0
	e.Parent = base
	base.Parent = workspace
	Debris:AddItem(base, L.Dive + 4)
	return e
end

local function impact(dragon: Model, goal: CFrame)
	local size = sizeOf(dragon)
	dust(goal, size, 46, 2.2, 0):Emit(L.DustCount)
	Sounds.play("Slam", goal.Position)
	Sounds.play("SlamStep", goal.Position)
	for i = 1, L.Stones do
		local angle = i / L.Stones * 2 * math.pi + math.random() * 0.5
		local out = Vector3.new(math.cos(angle), 0, math.sin(angle))
		local stone = plainPart(Vector3.new(1, 0.7, 0.9) * (0.4 + math.random() * 0.7), CFrame.new(goal.Position + out * 4 * size + Vector3.yAxis) * CFrame.Angles(angle, angle, 0))
		stone.Material = Enum.Material.Slate
		stone.Color = Color3.fromRGB(110, 98, 86)
		stone.Anchored, stone.CanCollide = false, true
		stone.CollisionGroup = "Default"
		stone.Parent = workspace
		stone.AssemblyLinearVelocity = out * (14 + math.random() * 14) + Vector3.yAxis * (22 + math.random() * 16)
		stone.AssemblyAngularVelocity = Vector3.new(math.random(-12, 12), math.random(-12, 12), math.random(-12, 12))
		task.delay(1.6, function()
			if stone.Parent then Tween:Create(stone, TweenInfo.new(0.5), { Transparency = 1 }):Play() end
		end)
		Debris:AddItem(stone, 2.2)
	end
end

local function clearFlight(dragon: Model)
	local flight = flights[dragon]
	if not flight then return end
	flights[dragon] = nil
	if flight.shadow then flight.shadow:Destroy() end
	if flight.wind then flight.wind.Enabled = false end
end

-- The shadow grows and the wind picks up where the dragon will come down.
local function announce(dragon: Model, flight: Flight, goal: CFrame, left: number)
	if left > L.ShadowTime then return end
	local size = sizeOf(dragon)
	local k = 1 - left / L.ShadowTime
	local shadow = flight.shadow
	if not shadow then
		shadow = plainPart(Vector3.new(0.05, 1, 1), CFrame.new(goal.Position + Vector3.yAxis * 0.12) * CFrame.Angles(0, 0, math.pi / 2))
		shadow.Shape = Enum.PartType.Cylinder
		shadow.Color = Color3.new()
		shadow.Material = Enum.Material.SmoothPlastic
		shadow.Parent = workspace
		flight.shadow = shadow
		flight.wind = dust(goal, size, 30, 1.2, 45)
	end
	local width = (5 + 11 * k) * size
	shadow.Size = Vector3.new(0.05, width, width)
	shadow.Transparency = 1 - 0.5 * k
end

-- From the moment it decides to land until its scene is over, a dragon looks at the player it lands for.
local function look(dragon: Model, now: number)
	local landAt = dragon:GetAttribute("LandAt")
	local id = dragon:GetAttribute("LandFor")
	local who = if type(landAt) == "number" and type(id) == "number" and (now < landAt + L.Settle or dragon:GetAttribute("BackHeight")) then Players:GetPlayerByUserId(id) else nil
	local head = who and who.Character and who.Character:FindFirstChild("Head")
	Rig.gaze(dragon, if head and head:IsA("BasePart") then head.Position else nil)
end

local function fly(dragon: Model, now: number)
	local root = dragon.PrimaryPart
	if not root then return end
	local skyAt, landAt = dragon:GetAttribute("SkyAt"), dragon:GetAttribute("LandAt")
	local home, goal = dragon:GetAttribute("SkyHome"), dragon:GetAttribute("LandCF")
	if type(skyAt) ~= "number" or typeof(home) ~= "CFrame" then
		clearFlight(dragon)
		return
	end
	local scale = dragon:GetAttribute("FlightTimeScale")
	if type(landAt) == "number" and typeof(goal) == "CFrame" then
		local left = landAt - now
		if left <= 0 then
			local flight = flights[dragon]
			if flight then
				root.CFrame = goal
				dragon:SetAttribute("Airborne", false)
				clearFlight(dragon)
				if left > -0.5 then
					impact(dragon, goal)
					if dragon:GetAttribute("LandFor") == player.UserId then shake(L.Shake) end
				end
			end
			return
		end
		local flight: Flight = flights[dragon] or { home = home }
		flights[dragon] = flight
		-- choosing the dive takes some frames; until then it circles on, which is also how the dive begins
		if type(scale) == "number" then
			root.CFrame = Path.giant(home, now - skyAt, scale, left)
		else
			if flight.ready ~= landAt and Path.prepare(home, goal, landAt - L.Dive - skyAt) then flight.ready = landAt end
			root.CFrame = if flight.ready == landAt then Path.dive(home, goal, landAt - L.Dive - skyAt, left) else Path.sky(home, now - skyAt)
		end
		dragon:SetAttribute("Airborne", left > L.LegsOut)
		announce(dragon, flight, goal, left)
	else
		flights[dragon] = flights[dragon] or { home = home }
		root.CFrame = if type(scale) == "number" then Path.giant(home, now - skyAt, scale, nil) else Path.sky(home, now - skyAt)
		dragon:SetAttribute("Airborne", true)
	end
end

-- ===== the scene =====

type Scene = {
	dragon: Model, landAt: number, goal: CFrame, began: number, fov: number,
	search: Shots.Search?, shots: Shots.Scene?, hidden: boolean, passed: boolean, controls: any, titled: boolean, roared: boolean,
}
local scene: Scene? = nil
local shownFor = 0 -- LandAt of the last scene, so a skipped one does not start again
local gui: ScreenGui
local top: Frame
local bottom: Frame
local title: TextLabel
local subtitle: TextLabel
local hint: TextLabel
local black: Frame

local function bars(open: boolean)
	local size = UDim2.fromScale(1, if open then L.Bars else 0)
	for _, bar in { top, bottom } do
		Tween:Create(bar, TweenInfo.new(0.4, Enum.EasingStyle.Quad), { Size = size }):Play()
	end
end

local function fade(character: Model, amount: number)
	for _, part in character:GetDescendants() do
		if part:IsA("BasePart") then part.LocalTransparencyModifier = amount end
	end
end

local function finish()
	local s = scene
	if not s then return end
	scene = nil
	bars(false)
	if player.Character then fade(player.Character, 0) end
	title.Visible, subtitle.Visible, hint.Visible = false, false, false
	-- the trial card opens a moment later; the buttons stay away until then
	task.delay(L.CardPause + 0.3, function()
		if scene then return end
		if s.controls then s.controls:Enable() end
		GuiService.TouchControlsEnabled = true
		player:SetAttribute("Cutscene", nil)
		player:SetAttribute("QuestModal", player:GetAttribute("TrialWarning") == true)
	end)
	local camera = workspace.CurrentCamera
	if camera then
		camera.FieldOfView = s.fov
		camera.CameraType = Enum.CameraType.Custom
	end
end

local function begin(dragon: Model, landAt: number, goal: CFrame)
	local camera = workspace.CurrentCamera
	if scene or not camera or shownFor == landAt then return end
	shownFor = landAt
	local controls: any = nil
	pcall(function()
		controls = (require :: any)((player :: any).PlayerScripts.PlayerModule):GetControls()
		controls:Disable()
	end)
	GuiService.TouchControlsEnabled = false
	player:SetAttribute("Cutscene", true)
	player:SetAttribute("QuestModal", true) -- hides the buttons and frees the pointer
	scene = {
		dragon = dragon, landAt = landAt, goal = goal, began = os.clock(), fov = camera.FieldOfView,
		search = nil, shots = nil, hidden = false, passed = false, controls = controls, titled = false, roared = false,
	}
	camera.CameraType = Enum.CameraType.Scriptable
	bars(true)
	hint.Visible = true
end

local function skip()
	local s = scene
	if not s or os.clock() - s.began < L.SkipAfter then return end
	local remote = RS:FindFirstChild("QuestInput")
	if remote and remote:IsA("RemoteEvent") then remote:FireServer("SkipLanding") end
	black.BackgroundTransparency = 0
	Tween:Create(black, TweenInfo.new(0.6, Enum.EasingStyle.Quad, Enum.EasingDirection.In), { BackgroundTransparency = 1 }):Play()
	finish()
end

-- Keeps the lens out of the ground, cliffs and trees between it and `subject`.
local function clearView(subject: Vector3, eye: Vector3, ignore: { Instance }): Vector3
	local params = RaycastParams.new()
	params.FilterDescendantsInstances = ignore
	params.RespectCanCollide = true
	local ray = eye - subject
	local hit = workspace:Raycast(subject, ray, params)
	if hit then eye = subject + ray.Unit * math.max(1, hit.Distance - 0.8) end
	local floor = workspace:Raycast(eye + Vector3.yAxis * 4, Vector3.yAxis * -6, params)
	if floor and eye.Y < floor.Position.Y + 1.2 then eye = Vector3.new(eye.X, floor.Position.Y + 1.2, eye.Z) end
	return eye
end

-- No pine around the lens and nothing in front of what it shows. Branches cannot be found by rays or boxes, their trunks can.
local function roomFor(eye: Vector3, shown: { Vector3 }, ignore: { Instance }): boolean
	local near = OverlapParams.new()
	near.FilterDescendantsInstances = ignore
	for _, part in workspace:GetPartBoundsInRadius(eye, L.Shots.LandRoom, near) do
		if part.CanCollide and string.sub(part.Name, -6) == "_Trunk" then return false end -- WorldParts.pineTree
	end
	if #workspace:GetPartBoundsInRadius(eye, 3, near) > 0 then return false end
	local params = RaycastParams.new()
	params.FilterDescendantsInstances = ignore
	params.RespectCanCollide = true
	for _, point in shown do
		if workspace:Raycast(eye, point - eye, params) then return false end
	end
	return true
end

local function film(dt: number)
	local s = scene
	if not s then return end
	local camera = workspace.CurrentCamera
	local character = player.Character
	local body = character and character:FindFirstChild("HumanoidRootPart")
	local now = workspace:GetServerTimeNow()
	local after = now - s.landAt
	if not camera or not character or not body or not body:IsA("BasePart") or not s.dragon.Parent
		or s.dragon:GetAttribute("LandFor") ~= player.UserId or s.dragon:GetAttribute("LandAt") ~= s.landAt or after >= L.Settle then
		finish()
		return
	end
	local id = tostring(s.dragon:GetAttribute("DragonId"))
	local size = sizeOf(s.dragon)
	local height = s.dragon:GetAttribute("BackHeight")
	local v: Shots.View
	if type(height) == "number" then
		local center = s.dragon:GetAttribute("RingCenter") :: Vector3
		local out = (center - s.goal.Position).Unit
		local eye = center + out * (height * 1.6) + Vector3.yAxis * 7
		local aim = s.dragon:GetPivot().Position + Vector3.yAxis * height * 0.85
		v = {eye = eye, aim = aim, shot = 3, fov = 75}
	else
		local shots = s.shots
		if not shots then
			local home, skyAt = s.dragon:GetAttribute("SkyHome"), s.dragon:GetAttribute("SkyAt")
			if typeof(home) ~= "CFrame" or type(skyAt) ~= "number" then return end
			-- the flight first, then the place to film it from: a little every frame, the camera waits where it is
			local flight = flights[s.dragon]
			if not flight or flight.ready ~= s.landAt then return end
			local search = s.search or Shots.start(s.goal, function(left: number): CFrame
				return if left <= 0 then s.goal else Path.dive(home, s.goal, s.landAt - L.Dive - skyAt, left)
			end)
			s.search = search
			if not Shots.search(search) then return end
			shots = Shots.new(s.goal, body.Position, C.TurnHeight[id] or 5, size, search, function(eye: Vector3): boolean
				return roomFor(eye, { body.Position, s.goal.Position + Vector3.yAxis * 3 }, { character, s.dragon })
			end)
			s.shots = shots
		end
		v = Shots.view(shots, -after, s.dragon:GetPivot(), dt)
	end
	-- the lens stays out of cliffs and trees: seen from the player, in the last shot from the dragon's face
	local ignore: { Instance } = { character, s.dragon }
	local subject = if v.shot == 3 then v.aim else body.Position + Vector3.yAxis * 1.5
	local eye = clearView(subject, v.eye, ignore)
	local near = (eye - body.Position).Magnitude < 3.5
	if near ~= s.hidden then
		s.hidden = near
		fade(character, if near then 1 else 0)
	end
	local view = CFrame.lookAt(eye, v.aim)

	local t = os.clock() - shakeFrom
	if t < L.ShakeTime then
		local power = shakeSize * (1 - t / L.ShakeTime) ^ 2
		view *= CFrame.Angles(math.noise(t * 22, 1) * power, math.noise(t * 22, 2) * power, math.noise(t * 22, 3) * power * 0.7)
	end
	camera.CFrame = view
	camera.FieldOfView = v.fov

	if not s.passed and -after <= L.PassAt * (s.dragon:GetAttribute("FlightTimeScale") or 1) then -- it sweeps by: the air hits the ground around the player
		s.passed = true
		dust(CFrame.new(body.Position.X, s.goal.Position.Y, body.Position.Z), size, 34, 1.3, 0):Emit(L.PassDust)
		shake(L.PassShake)
	end

	if after >= L.TitleAt and not s.titled then
		s.titled = true
		title.Text = string.format("THE %s DRAGON", string.upper(id))
		local trial = (Quest.Trials :: any)[id]
		subtitle.Text = if trial then trial.title else ""
		for _, line in { title, subtitle } do
			line.Visible = true
			line.TextTransparency, line.TextStrokeTransparency = 1, 1
			Tween:Create(line, TweenInfo.new(0.5), { TextTransparency = 0, TextStrokeTransparency = 0.4 }):Play()
		end
	end
	if after >= L.RoarAt and not s.roared then
		s.roared = true
		shake(L.RoarShake)
	end
end

local function build()
	gui = Instance.new("ScreenGui")
	gui.Name = "LandingScene"
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true
	gui.DisplayOrder = 9
	local function frame(anchor: Vector2, position: UDim2, size: UDim2): Frame
		local f = Instance.new("Frame")
		f.AnchorPoint, f.Position, f.Size = anchor, position, size
		f.BackgroundColor3 = Color3.new()
		f.BorderSizePixel = 0
		f.Parent = gui
		return f
	end
	top = frame(Vector2.zero, UDim2.new(), UDim2.fromScale(1, 0))
	bottom = frame(Vector2.new(0, 1), UDim2.fromScale(0, 1), UDim2.fromScale(1, 0))
	black = frame(Vector2.zero, UDim2.new(), UDim2.fromScale(1, 1))
	black.BackgroundTransparency = 1
	black.ZIndex = 5
	local function text(y: number, height: number, most: number, color: Color3, font: Enum.Font): TextLabel
		local t = Instance.new("TextLabel")
		t.AnchorPoint = Vector2.new(0.5, 0)
		t.Position, t.Size = UDim2.fromScale(0.5, y), UDim2.fromScale(0.8, height)
		t.BackgroundTransparency = 1
		t.Font, t.TextColor3, t.TextScaled = font, color, true
		t.TextStrokeColor3 = Color3.new()
		t.Visible = false
		t.ZIndex = 3
		local limit = Instance.new("UITextSizeConstraint")
		limit.MaxTextSize = most
		limit.Parent = t
		t.Parent = gui
		return t
	end
	title = text(0.68, 0.11, 54, UI.Colors.Gold, Enum.Font.GothamBlack)
	subtitle = text(0.79, 0.055, 24, Color3.new(1, 1, 1), Enum.Font.GothamBold)
	for _, line in { title, subtitle } do -- left of the dragon
		line.AnchorPoint = Vector2.zero
		line.Position = UDim2.fromScale(0.05, line.Position.Y.Scale)
		line.Size = UDim2.fromScale(0.42, line.Size.Y.Scale)
		line.TextXAlignment = Enum.TextXAlignment.Left
	end
	hint = text(0.93, 0.04, 16, Color3.fromRGB(200, 208, 218), Enum.Font.GothamBold)
	hint.Text = if UIS.TouchEnabled then "Tap to skip" else "Enter to skip"
	gui.Parent = player:WaitForChild("PlayerGui")
end

function LandingController:Start()
	build()
	Run:BindToRenderStep("WB_WildDragons", Enum.RenderPriority.Camera.Value - 1, function()
		local now = workspace:GetServerTimeNow()
		for dragon in flights do
			if not dragon:IsDescendantOf(workspace) then clearFlight(dragon) end
		end
		for _, dragon in Tags:GetTagged("WingDragon") do
			if not dragon:IsA("Model") or not dragon:GetAttribute("SkyAt") then continue end
			local landAt, goal = dragon:GetAttribute("LandAt"), dragon:GetAttribute("LandCF")
			if not scene and dragon:GetAttribute("LandFor") == player.UserId and type(landAt) == "number"
				and typeof(goal) == "CFrame" and landAt > now then
				begin(dragon, landAt, goal)
			end
			look(dragon, now)
			fly(dragon, now)
		end
	end)
	-- after the shoulder camera (+1) and the parry punch (+2)
	Run:BindToRenderStep("WB_LandingScene", Enum.RenderPriority.Camera.Value + 3, film)
	UIS.InputBegan:Connect(function(input)
		local kind, key = input.UserInputType, input.KeyCode
		if kind == Enum.UserInputType.Touch or key == Enum.KeyCode.Return or key == Enum.KeyCode.ButtonA then skip() end
	end)
end

return LandingController
