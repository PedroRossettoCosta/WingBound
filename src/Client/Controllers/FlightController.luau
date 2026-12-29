--!strict
local Players = game:GetService("Players")
local Run = game:GetService("RunService")
local Tags = game:GetService("CollectionService")
local CAS = game:GetService("ContextActionService")
local UIS = game:GetService("UserInputService")
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local CombatFX = require(script.Parent:WaitForChild("FXController"))
local Impact = require(Shared:WaitForChild("Config")).Impact
local C = require(Shared:WaitForChild("ConfigDragon"))
local RideTrack = require(Shared:WaitForChild("Modules"):WaitForChild("RideTrack"))
local Rig = require(Shared:WaitForChild("Modules"):WaitForChild("DragonRig"))
local UISkin = require(Shared:WaitForChild("Modules"):WaitForChild("UISkin"))
local TouchLayout = require(Shared:WaitForChild("Modules"):WaitForChild("TouchLayout"))
local player = Players.LocalPlayer
local ICONS: {[string]: string} = {Mount = "Mount", Fly = "Fly", Up = "Arrow", Down = "Arrow", Fire = "Fire"}
local RIDE_STEP = "WB_Ride"
local Controller = {}

-- Sample the same server path for the local rider and every observer.
type Ride = {
	track: RideTrack.Track,
	last: CFrame?,
	drive: Rig.Drive,
	saddle: CFrame?,
	pad: Part?,
	landingY: number?,
}
local tracks: {[Model]: Ride} = {}
local localRoot: BasePart? = nil
local localSeat = CFrame.identity

local function newRide(): Ride
	return {
		track = RideTrack.new(), last = nil, saddle = nil, landingY = nil,
		drive = {velocity = Vector3.zero, turn = 0, left = nil},
	}
end

-- Use the rendered height above the server's landing surface. Descent is
-- capped at Climb until the last few studs, where ClimbEase slows the feet.
local function touchdown(y: number, landingY: number?, scale: number): number?
	if not landingY then return nil end
	local height = math.max(0, y - landingY)
	local ease, fast = C.ClimbEase / scale, C.Climb * scale
	local slow = (fast - 0.5) / ease
	return math.max(0, height - slow) / fast + math.log(1 + ease * math.min(height, slow) / 0.5) / ease
end

local function sampleRide(ride: Ride, dt: number, scale: number): CFrame?
	local play = ride.track.play
	local cf = RideTrack.sample(ride.track, dt)
	if not cf then return nil end
	local last = ride.last
	ride.last = cf
	local drive = ride.drive
	drive.left = touchdown(cf.Position.Y, ride.landingY, scale)
	-- Differentiate the smoothed playback, never the replicated part or the
	-- bobbing saddle. DragonRig filters the result. Ignore playback resets.
	if last and play and dt > 0 and math.abs((ride.track.play or play) - play) < C.Playback.Snap then
		local a, b = last.LookVector, cf.LookVector
		drive.velocity = (cf.Position - last.Position) / dt
		drive.turn = math.atan2(a:Cross(b).Y, a:Dot(b)) / dt
	else
		-- Keep the last speed across a playback reset to avoid a false brake.
		drive.turn = 0
	end
	return cf
end

local function steadySeat(dragon: Model): CFrame
	local height = (dragon:GetAttribute("RiderHeight") or C.Saddle) :: number
	local forward = (dragon:GetAttribute("RiderForward") or 0) :: number
	return CFrame.new(0, height, -forward)
end

-- The root may be outside the viewport while a wing or tail is still visible.
-- Project one dragon length at the root depth. Cache the model-space length,
-- not a pixel margin, so zoom and viewport changes take effect immediately.
local lengths: {[Model]: number} = setmetatable({}, {__mode = "k"}) :: any
local function poseDue(dragon: Model, position: Vector3, camera: Camera?, now: number, riding: boolean): boolean
	if not camera then return false end
	local own = riding or dragon:GetAttribute("LandFor") == player.UserId
	local away = (position - camera.CFrame.Position).Magnitude
	local screen, seen = camera:WorldToViewportPoint(position)
	if not seen and screen.Z > 0 then
		local length = lengths[dragon]
		if not length then
			length = dragon:GetExtentsSize().Z
			lengths[dragon] = length
		end
		local edge = camera:WorldToViewportPoint(position + camera.CFrame.RightVector * length)
		local margin = math.abs(edge.X - screen.X)
		local size = camera.ViewportSize
		seen = screen.X >= -margin and screen.X <= size.X + margin
			and screen.Y >= -margin and screen.Y <= size.Y + margin
	end
	return Rig.due(dragon, now, away, seen, own)
end

-- A local cosmetic saddle follows the same pose sample as the seated hips.
-- Parenting it to the mount also clears it on dismount or stream-out.
local function fitPad(ride: Ride, dragon: Model, seated: CFrame)
	local pad = ride.pad
	if not pad or not pad.Parent then
		local field = C.Fields[tostring(dragon:GetAttribute("DragonId"))]
		if not field then return end
		pad = Instance.new("Part")
		pad.Name = "RiderPad"
		pad.Anchored, pad.CanCollide, pad.CanTouch, pad.CanQuery = true, false, false, false
		pad.Material = Enum.Material.Fabric
		pad.Color = Color3.fromRGB(89, 48, 29)
		pad.Size = Vector3.new(2.1, field.pad or 0.55, 2.3)
		ride.pad = pad
		pad.Parent = dragon
	end
	pad.CFrame = seated * CFrame.new(0, -C.PadDrop - pad.Size.Y / 2, 0)
end

local function showRides(dt: number)
	local now = workspace:GetServerTimeNow()
	local camera = workspace.CurrentCamera
	for dragon, ride in tracks do
		local root = dragon.PrimaryPart
		if not dragon.Parent or not root then
			tracks[dragon] = nil
			continue
		end
		local cf = sampleRide(ride, dt, dragon:GetAttribute("FlightTimeScale") or 1)
		if not cf then continue end
		root.CFrame = cf
		local id = dragon:GetAttribute("Rider")
		local rider = if type(id) == "number" then Players:GetPlayerByUserId(id) else nil
		if poseDue(dragon, cf.Position, camera, now, rider == player) then
			Rig.pose(dragon, now, dragon:GetAttribute("Airborne") == true, ride.drive)
			ride.saddle = Rig.seat(dragon)
		end
		local seat = rider and rider:GetAttribute("Mounted") == true and rider.Character
			and rider.Character:FindFirstChild("HumanoidRootPart")
		if seat and seat:IsA("BasePart") and seat.Anchored then
			-- Distant dragons keep their last pose and matching saddle.
			local seated = root.CFrame * (ride.saddle or steadySeat(dragon))
			if dragon:GetAttribute("BackHeight") then fitPad(ride, dragon, seated) end
			if rider == player then
				-- Roblox follows the humanoid. Give the camera the unanimated
				-- saddle, then apply the full body transform before rendering.
				localRoot, localSeat = seat, seated
				seat.CFrame = cf * steadySeat(dragon)
			else
				seat.CFrame = seated
			end
		end
	end
end

local function seatLocalRider()
	local root = localRoot
	localRoot = nil
	if root and root.Anchored and root.Parent == player.Character and player:GetAttribute("Mounted") then
		root.CFrame = localSeat
	end
end

-- Wild and ridden meshes have CanQuery off. Clip the sight segment against
-- the other dragon's oriented bounds instead of raycasting its skin.
local function crossesSight(box: CFrame, size: Vector3, focus: Vector3, eye: Vector3): boolean
	local origin = box:PointToObjectSpace(focus)
	local delta = box:VectorToObjectSpace(eye - focus)
	local near, far = 0, 1
	local function clip(x: number, dx: number, width: number): boolean
		local radius = width * 0.5 + 2
		if math.abs(dx) < 0.0001 then return math.abs(x) <= radius end
		local a, b = (-radius - x) / dx, (radius - x) / dx
		near = math.max(near, math.min(a,b))
		far = math.min(far, math.max(a,b))
		return near <= far
	end
	return clip(origin.X, delta.X, size.X) and clip(origin.Y, delta.Y, size.Y)
		and clip(origin.Z, delta.Z, size.Z)
end

local function clearDistance(wanted: number, hit: number?, previous: number?, dt: number): number
	local limit = if hit then math.min(wanted, math.max(0, hit - 0.5)) else wanted
	-- Move inside the obstruction immediately, ease back out after the ridge.
	return if previous then math.min(limit, previous + dt * 55) else limit
end

local terrain = RaycastParams.new()
terrain.FilterType = Enum.RaycastFilterType.Include
terrain.FilterDescendantsInstances = {workspace.Terrain}
terrain.IgnoreWater = true
local distance: number? = nil
local faded: {[Model]: {[BasePart]: number}} = {}

local function clearRideView(dt: number)
	local camera = workspace.CurrentCamera
	local blocked: {[Model]: boolean} = {}
	if camera and camera.CameraType == Enum.CameraType.Custom and player:GetAttribute("Mounted") then
		local focus = camera.Focus.Position
		local offset = camera.CFrame.Position - focus
		local eye = camera.CFrame.Position
		if offset.Magnitude > 0.01 then
			local hit = workspace:Spherecast(focus, 1.5, offset, terrain)
			local length = clearDistance(offset.Magnitude, if hit then hit.Distance else nil, distance, dt)
			distance = if length < offset.Magnitude then length else nil
			eye = focus + offset.Unit * length
			camera.CFrame = camera.CFrame.Rotation + eye
		end
		for _, model in Tags:GetTagged("WingDragon") do
			if not model:IsA("Model") or not model.PrimaryPart or model:GetAttribute("Rider") == player.UserId then continue end
			local box, size = model:GetBoundingBox()
			if not crossesSight(box, size, focus, eye) then continue end
			blocked[model] = true
			if faded[model] then continue end
			local saved: {[BasePart]: number} = {}
			for _, part in model:GetDescendants() do
				if part:IsA("BasePart") then
					saved[part] = part.LocalTransparencyModifier
					part.LocalTransparencyModifier = math.max(0.9, part.LocalTransparencyModifier)
				end
			end
			faded[model] = saved
		end
	else
		distance = nil
	end
	for model, saved in faded do
		if blocked[model] then continue end
		for part, original in saved do
			if part.Parent then part.LocalTransparencyModifier = original end
		end
		faded[model] = nil
	end
end

local function flame(origin: Vector3, aim: Vector3, dragon: Model?)
	-- a flying dragon is shown a moment behind the server: start the fire where it is seen
	local shown = dragon and tracks[dragon] and dragon.PrimaryPart
	if dragon and shown then
		origin = shown.Position + Vector3.yAxis * ((dragon:GetAttribute("RiderHeight") or C.Saddle) :: number)
	end
	local nozzle = Instance.new("Part")
	nozzle.Anchored = true
	nozzle.Transparency = 1
	nozzle.CanCollide = false
	nozzle.CanQuery = false
	nozzle.CanTouch = false
	nozzle.Size = Vector3.one
	nozzle.CFrame = CFrame.lookAt(origin, origin + aim) * CFrame.new(0,0,-3)
	local fire = Instance.new("ParticleEmitter")
	fire.Texture = "rbxasset://textures/particles/fire_main.dds"
	fire.Color = ColorSequence.new(Color3.fromRGB(255,239,120), Color3.fromRGB(255,74,12))
	fire.LightEmission = 1
	fire.Speed = NumberRange.new(C.BreathRange * 1.6, C.BreathRange * 2)
	fire.Lifetime = NumberRange.new(0.45,0.5)
	fire.Size = NumberSequence.new(2,9)
	fire.EmissionDirection = Enum.NormalId.Front
	fire.SpreadAngle = Vector2.new(30,30)
	fire.Enabled = false
	fire.Parent = nozzle
	nozzle.Parent = workspace
	CombatFX.emit(fire, Impact.BreathCount)
	game:GetService("Debris"):AddItem(nozzle, 1)
end

function Controller:Start()
	local remote = Shared:WaitForChild("DragonInput") :: RemoteEvent
	remote.OnClientEvent:Connect(flame)
	local moveRemote = Shared:WaitForChild("DragonMove") :: UnreliableRemoteEvent
	moveRemote.OnClientEvent:Connect(function(dragon: Model?, t: number, pos: Vector3, yaw: number, landingY: number?)
		if not dragon or not dragon.Parent then return end -- not streamed in here
		local ride = tracks[dragon]
		if not ride then
			ride = newRide()
			tracks[dragon] = ride
		end
		-- Reject stale landing targets along with stale movement packets.
		local samples = ride.track.samples
		local last = samples[#samples]
		if last and t <= last.t then return end
		RideTrack.push(ride.track, t, pos, yaw)
		ride.landingY = landingY
	end)
	Run:BindToRenderStep("WB_RideView", Enum.RenderPriority.Camera.Value + 2, clearRideView)
	Run:BindToRenderStep(RIDE_STEP, Enum.RenderPriority.Camera.Value - 1, showRides)
	Run:BindToRenderStep("WB_RiderSeat", Enum.RenderPriority.Camera.Value + 1, seatLocalRider)
	local powerRemote = Shared:WaitForChild("DragonPower") :: RemoteEvent
	powerRemote.OnClientEvent:Connect(function(power: string?)
		Controller.Power = power
	end)
	local gui = Instance.new("ScreenGui")
	gui.Name = "Flight"
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true
	gui.ScreenInsets = Enum.ScreenInsets.DeviceSafeInsets
	gui.DisplayOrder = 2
	local held: {[string]: boolean} = {}
	local function modal(): boolean
		return player:GetAttribute("QuestModal") == true
	end
	gui.Parent = player:WaitForChild("PlayerGui")
	local buttons: {[string]: TextButton} = {}
	local function bind(action: string, index: number, key: Enum.KeyCode, pad: Enum.KeyCode)
		local button = Instance.new("TextButton")
		button.Name = action
		button.Size = UDim2.fromOffset(112, 30)
		button.AnchorPoint = Vector2.new(1, 1)
		button.Position = UDim2.new(1, -14, 1, -18 - (4-index)*37)
		UISkin.plate(button, 2)
		button.TextStrokeTransparency = 0.5
		button.TextColor3 = Color3.fromRGB(255,228,164)
		button.TextSize = 13
		button.TextScaled = false
		button.Font = Enum.Font.GothamBold
		button.Visible = false
		button.Selectable = false
		button.Parent = gui
		Instance.new("UICorner", button)
		buttons[action] = button
		local vertical = action == "Up" or action == "Down"
		if vertical then
			button.InputBegan:Connect(function(input)
				if modal() then return end
				if input.UserInputType ~= Enum.UserInputType.Touch and input.UserInputType ~= Enum.UserInputType.MouseButton1 then return end
				held[action] = true
				input:GetPropertyChangedSignal("UserInputState"):Connect(function()
					if input.UserInputState == Enum.UserInputState.End or input.UserInputState == Enum.UserInputState.Cancel then
						held[action] = false
					end
				end)
			end)
		else
			button.Activated:Connect(function()
				if not modal() then remote:FireServer(action) end
			end)
		end
		CAS:BindActionAtPriority("Dragon"..action, function(_, state)
			if modal() or not button.Visible then return Enum.ContextActionResult.Pass end
			if vertical then
				held[action] = state == Enum.UserInputState.Begin or state == Enum.UserInputState.Change
			elseif state == Enum.UserInputState.Begin then
				remote:FireServer(action)
			end
			return Enum.ContextActionResult.Sink
		end, false, 3001, key, pad)
	end
	bind("Mount", 1, Enum.KeyCode.M, Enum.KeyCode.DPadUp)
	bind("Up", 1, Enum.KeyCode.Space, Enum.KeyCode.ButtonR2)
	bind("Fly", 2, Enum.KeyCode.E, Enum.KeyCode.ButtonX)
	bind("Fire", 3, Enum.KeyCode.G, Enum.KeyCode.DPadRight)
	bind("Down", 4, Enum.KeyCode.LeftControl, Enum.KeyCode.ButtonL2)
	local function touch(action: string, spot: string)
		local button = buttons[action]
		button.AnchorPoint = Vector2.zero
		button.Position, button.Size = TouchLayout.get(button, spot)
		local stroke = button:FindFirstChildOfClass("UIStroke")
		if stroke then stroke.Enabled = false end
		local art = UISkin.round(button, ICONS[action], -2)
		art.Rotation = if action == "Down" then 180 else 0
		button.TextYAlignment = Enum.TextYAlignment.Bottom
		button.TextSize = 10
		button.TextStrokeTransparency = 0
	end
	local overlay = Instance.new("Frame",buttons.Fire)
	overlay.AnchorPoint = Vector2.new(0,1)
	overlay.Position = UDim2.fromScale(0,1)
	overlay.BackgroundColor3 = Color3.new()
	overlay.BackgroundTransparency = 0.35
	overlay.BorderSizePixel = 0
	overlay.Visible = false
	local scale = Instance.new("UIScale",buttons.Fire)
	local openingZoom: number? = nil
	local openingTime = 0
	local savedMin: number? = nil
	local savedMax = player.CameraMaxZoomDistance
	local hidden: {[GuiButton]: boolean} = {}
	-- GetButton may wait indefinitely after a desktop-to-touch switch.
	-- Keep one outstanding lookup per action until a new button appears.
	local pending: {[string]: number} = {}
	local generation = 0
	local function combatHidden(): boolean
		return player:GetAttribute("Mounted") == true or player:GetAttribute("Balancing") == true
	end
	local function hideCombatButton(name: string, revision: number)
		local ok, button = pcall(function() return CAS:GetButton("WB_"..name) end)
		if pending[name] ~= revision then return end
		pending[name] = nil
		if not ok or not combatHidden() or not UIS.TouchEnabled then return end
		if button and button:IsA("GuiButton") and button.Visible then
			hidden[button] = true
			button.Visible = false
		end
	end

	local function refresh()
		gui.Enabled = not modal()
		if modal() then table.clear(held) end
		if not player:GetAttribute("DragonId") then Controller.Power = nil end
		local mounted = player:GetAttribute("Mounted") == true
		local mode = player:GetAttribute("FlightMode")
		if mounted and not savedMin then
			savedMin = player.CameraMinZoomDistance
			savedMax = player.CameraMaxZoomDistance
			local field = C.Fields[tostring(player:GetAttribute("DragonId"))]
			local zoom = field and field.zoom
			player.CameraMaxZoomDistance = math.max(savedMax, if zoom then C.GiantZoomMax else C.Zoom)
			openingZoom, openingTime = zoom, 0
			player.CameraMinZoomDistance = if zoom then C.GiantZoomMin else C.Zoom
		elseif not mounted and savedMin then
			openingZoom = nil
			player.CameraMinZoomDistance = savedMin
			player.CameraMaxZoomDistance = savedMax
			savedMin = nil
		end
		if not combatHidden() then
			for button, visible in hidden do button.Visible = visible end
			table.clear(hidden)
		end
		local pad = UIS:GetLastInputType().Name:match("Gamepad") ~= nil
		local function label(title: string, key: string, gamepad: string): string
			if pad then return title.." "..gamepad end
			return if UIS.TouchEnabled then title else title.." ["..key.."]"
		end
		buttons.Mount.Visible = player:GetAttribute("DragonId") ~= nil and (not mounted or mode == "Ground")
		buttons.Mount.Text = label(if mounted then "Off" else "Mount", "M", "D-Up")
		buttons.Fly.Visible = mounted
		buttons.Fly.Text = label(if mode == "Fly" then "Land" else "Fly","E","X")
		buttons.Up.Visible = mounted and mode ~= "Ground"
		buttons.Down.Visible = buttons.Up.Visible
		if not buttons.Up.Visible then table.clear(held) end
		buttons.Up.Text = label("Up", "Space", "R2")
		buttons.Down.Text = label("Down", "Ctrl", "L2")
		buttons.Fire.Visible = player:GetAttribute("DragonId") ~= nil
		buttons.Fire.Text = label("Fire", "G", "D-Right")
		if UIS.TouchEnabled then
			touch("Mount", if mounted then "Off" else "Call")
			touch("Fire", if mounted then "Fire" else "Breath")
			touch("Up", "Up")
			touch("Down", "Down")
			touch("Fly", "Fly")
			if combatHidden() then
				for _, name in {"Light","Heavy","Sprint","Dash","Defend","Sheath"} do
					if not pending[name] then
						pending[name] = generation
						task.defer(hideCombatButton, name, generation)
					end
				end
			end
		end
	end
	UIS.WindowFocusReleased:Connect(function() table.clear(held) end)
	for _, attr in {"Mounted","Balancing","FlightMode","DragonId","BreathReadyAt","QuestModal"} do
		player:GetAttributeChangedSignal(attr):Connect(refresh)
	end
	player.CharacterAdded:Connect(refresh)
	UIS.LastInputTypeChanged:Connect(refresh)
	UIS:GetPropertyChangedSignal("TouchEnabled"):Connect(refresh)
	-- Rotation or resize moves Jump; follow it once Roblox has placed it again.
	local queued = false
	local function refreshSoon()
		if queued then return end
		queued = true
		task.delay(0.1, function()
			queued = false
			refresh()
		end)
	end
	local viewport: RBXScriptConnection? = nil
	local function watchCamera()
		if viewport then viewport:Disconnect() end
		local camera = workspace.CurrentCamera
		if camera then viewport = camera:GetPropertyChangedSignal("ViewportSize"):Connect(refreshSoon) end
		refreshSoon()
	end
	workspace:GetPropertyChangedSignal("CurrentCamera"):Connect(watchCamera)
	watchCamera()
	-- Jump or the combat buttons appeared late or were recreated.
	player:WaitForChild("PlayerGui").DescendantAdded:Connect(function(child)
		if child:IsA("GuiButton") then
			generation += 1
			table.clear(pending)
			refreshSoon()
		end
	end)
	refresh()
	local elapsed = 0
	Run.Heartbeat:Connect(function(dt)
		if not player:GetAttribute("DragonId") then return end
		local zoom = openingZoom
		if zoom and player:GetAttribute("FlightMode") == "Fly" then
			openingTime += dt
			local alpha = math.clamp((openingTime - C.RiderCloseTime) / C.RiderPullback, 0, 1)
			player.CameraMinZoomDistance = C.GiantZoomMin + (zoom - C.GiantZoomMin) * alpha * alpha * (3 - 2 * alpha)
			if openingTime > C.RiderCloseTime + C.RiderPullback + 0.1 then
				openingZoom = nil
				player.CameraMinZoomDistance = C.GiantZoomMin
			end
		end
		local left = (player:GetAttribute("BreathReadyAt") or 0) - workspace:GetServerTimeNow()
		if left > 0 then
			overlay.Visible = true
			overlay.Size = UDim2.fromScale(1, math.min(1,left/C.BreathCooldown))
			buttons.Fire.Text = tostring(math.ceil(left))
			buttons.Fire.TextSize = 20
			local art = buttons.Fire:FindFirstChild("SkinIcon") :: ImageLabel?
			if art then
				-- round touch button: dim the flame instead of the square shade
				overlay.BackgroundTransparency = 1
				art.ImageTransparency = 0.65
				buttons.Fire.TextYAlignment = Enum.TextYAlignment.Center
			end
		elseif overlay.Visible then
			overlay.Visible = false
			buttons.Fire.TextSize = 13
			local art = buttons.Fire:FindFirstChild("SkinIcon") :: ImageLabel?
			if art then art.ImageTransparency = 0 end
			scale.Scale = 1.15
			game:GetService("TweenService"):Create(scale,TweenInfo.new(0.15),{Scale=1}):Play()
			refresh()
		end
		elapsed += dt
		if elapsed < C.SteerInterval then return end
		elapsed = 0
		local char = player.Character
		local hum = char and char:FindFirstChildOfClass("Humanoid")
		if not modal() and savedMin and hum and player:GetAttribute("FlightMode") ~= "Ground" then
			local move = hum.MoveDirection
			remote:FireServer("Steer", Vector3.new(move.X, (if held.Up then 1 else 0) - (if held.Down then 1 else 0), move.Z))
		end
	end)
	Run.PreSimulation:Connect(function()
		local now = workspace:GetServerTimeNow()
		for _, dragon in Tags:GetTagged("WingDragon") do
			if dragon:IsA("Model") and not tracks[dragon] and dragon.PrimaryPart
				and poseDue(dragon, dragon.PrimaryPart.Position, workspace.CurrentCamera, now, false) then
				Rig.pose(dragon, now, dragon:GetAttribute("Airborne") == true)
			end
		end
	end)
end

return Controller
