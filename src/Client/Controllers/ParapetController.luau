--!strict
local Players = game:GetService("Players")
local RS = game:GetService("ReplicatedStorage")
local Run = game:GetService("RunService")
local Input = game:GetService("UserInputService")
local Tags = game:GetService("CollectionService")
local Tween = game:GetService("TweenService")
local Shared = RS:WaitForChild("Shared")
local Modules = Shared:WaitForChild("Modules")
local C = require(Shared:WaitForChild("ConfigParapet"))
local Path = require(Modules:WaitForChild("ParapetPath"))
local ParapetCamera = require(Modules:WaitForChild("ParapetCamera"))
local Step = require(Modules:WaitForChild("ParapetStep"))
local Gauge = require(Modules:WaitForChild("BalanceGauge"))
local Ring = require(Modules:WaitForChild("TimingRing"))
local Sound = require(script.Parent:WaitForChild("SoundController"))
local player = Players.LocalPlayer
local Controller = {}

local function publish(character: Model, state: Step.State?)
	character:SetAttribute("Balance", if state then state.balance else nil)
	character:SetAttribute("ParapetStep", if state then state.step else nil)
	character:SetAttribute("ParapetPose", if state then state.pose else nil)
	character:SetAttribute("ParapetPhase", if state then state.phase else nil)
end

local R = C.Rain

local function emitter(name: string, size: Vector3)
	local part = Instance.new("Part")
	part.Name, part.Size = name, size
	part.Transparency, part.Anchored = 1, true
	part.CanCollide, part.CanQuery, part.CanTouch, part.CastShadow = false,false,false,false
	local drops = Instance.new("ParticleEmitter")
	drops.Enabled = false -- manual batches only, no catch-up bursts on slow frames
	drops.Texture = "rbxasset://textures/particles/sparkles_main.dds"
	drops.Color = ColorSequence.new(Color3.fromRGB(220,239,255))
	drops.LightEmission, drops.LightInfluence = 0.65, 0
	drops.Parent = part
	part.Parent = workspace
	return part, drops
end

local function rainEffects(pg: Instance)
	local cloud, rain = emitter("ParapetRain", Vector3.new(28,1,16))
	rain.Transparency = NumberSequence.new(0.2)
	rain.Size, rain.Squash = NumberSequence.new(0.36), NumberSequence.new(3)
	rain.Orientation = Enum.ParticleOrientation.VelocityParallel
	rain.EmissionDirection = Enum.NormalId.Bottom
	rain.Speed, rain.Lifetime = NumberRange.new(R.DropSpeed), NumberRange.new(R.DropLife)

	local impact, spray = emitter("ParapetSpray", Vector3.one*0.08)
	spray.Size, spray.Transparency = NumberSequence.new(0.24,0.08), NumberSequence.new(0.05,1)
	spray.Speed, spray.Lifetime = NumberRange.new(3,5), NumberRange.new(R.SplashLife)
	spray.Acceleration, spray.SpreadAngle = -Vector3.yAxis*48, Vector2.new(50,50)
	local rng = Random.new()

	-- A fixed pool keeps the downpour legible even at low particle quality.
	-- Behind every HUD layer, with the middle of the camera left clear.
	local layer = Instance.new("ScreenGui")
	layer.Name, layer.ResetOnSpawn, layer.DisplayOrder = "ParapetDrops", false, -1
	layer.ScreenInsets, layer.Enabled = Enum.ScreenInsets.None, false
	local lines: {Frame} = {}
	for j = 1,R.EdgeStreaks do
		local line = Instance.new("Frame")
		line.BorderSizePixel, line.AnchorPoint = 0, Vector2.new(0.5,0.5)
		line.BackgroundColor3 = Color3.fromRGB(223,244,255)
		line.Size = UDim2.new(0,if j%3 == 0 then 2 else 1,0.055+0.012*(j%4),0)
		line.Parent = layer
		lines[j] = line
	end
	layer.Parent = pg

	local weight, slant, elapsed, nextDrop, nextSplash = 0,0,0,0,0
	return function(dt: number, pose: CFrame, wet: boolean, side: number)
		if not wet and weight == 0 then return end
		weight = math.clamp(weight + (if wet then dt/C.WetTime else -dt/C.DryTime),0,1)
		layer.Enabled = weight > 0
		if weight == 0 then return end
		elapsed += dt
		slant += (side*R.Slant-slant)*(1-math.exp(-dt/C.Fade))
		local size = layer.AbsoluteSize
		local aspect = size.Y/math.max(1,size.X)
		local angle = math.deg(math.atan(slant))
		for j,line in lines do
			local cycle = elapsed*(2.2+0.23*(j%5))+j*0.618
			local y = (cycle%1)*1.12-0.06
			local lane = (j*0.381+math.floor(cycle)*0.73)%1
			local x = (if j%2 == 0 then 0.13 else 0.87)+(lane-0.5)*0.2
			line.Position = UDim2.fromScale(x-slant*(y-0.5)*aspect,y)
			line.Rotation = angle
			line.BackgroundTransparency = 1-weight*(0.5+0.08*(j%4))
		end

		if elapsed >= nextDrop then
			nextDrop = elapsed + 1/R.DropHz
			cloud.CFrame = pose*CFrame.new(0,14,-10)
			rain.Acceleration = pose.RightVector*(-side*R.WindAccel)
			local count = math.round(weight*R.DropBatch)
			if count > 0 then rain:Emit(count) end
		end
		if elapsed >= nextSplash then
			nextSplash = elapsed + 1/R.SplashHz
			local count = math.round(weight*R.SplashBatch)
			if count == 0 then return end
			-- A short probe ahead of the feet skips gaps, lamps and unloaded stones.
			local probe = pose:PointToWorldSpace(Vector3.new(rng:NextNumber(-C.Width*0.4,C.Width*0.4),2,-rng:NextNumber(1,9)))
			local hit = workspace:Raycast(probe,-Vector3.yAxis*12)
			if hit and Tags:HasTag(hit.Instance,"ParapetDeck") then
				impact.Position = hit.Position + hit.Normal*0.05
				spray:Emit(count)
			end
		end
	end
end

local function streaks(gui: ScreenGui)
	local lines: {Frame} = {}
	for j = 1,C.Streaks do
		local line = Instance.new("Frame")
		line.BorderSizePixel = 0
		line.BackgroundColor3 = Color3.new(1,1,1)
		line.Size = UDim2.new(0.18+0.17*(j%5)/4,0,0,2)
		line.BackgroundTransparency = 1
		line.Parent = gui
		lines[j] = line
	end
	return function(side: number, push: boolean)
		for j,line in lines do
			local visible = side ~= 0 and j <= (if push then C.Streaks else C.WarningLines)
			local alpha = if not visible then 1 elseif push then 0.35 else 0.55
			Tween:Create(line,TweenInfo.new(C.Fade),{BackgroundTransparency=alpha}):Play()
		end
	end, function(side: number)
		for j,line in lines do
			local t = (os.clock()/(0.35+0.03*(j%6))+j*0.37)%1
			local x = if side < 0 then t else 1-t
			line.Position = UDim2.fromScale(x*1.4-0.4,(j%2)*0.67+(j%7)*0.05)
		end
	end
end

function Controller:Start()
	local remote = RS:WaitForChild("ParapetInput") :: RemoteEvent
	local pg = player:WaitForChild("PlayerGui")
	local gui = Instance.new("ScreenGui")
	gui.Name, gui.ResetOnSpawn = "Parapet", false
	gui.Parent = pg
	local gauge, ring = Gauge.new(gui), Ring.new(gui)
	local drawRain = rainEffects(pg)
	local slippery = false -- server state changes immediately, independent of the visual fade
	local tint = Instance.new("ColorCorrectionEffect")
	tint.Parent = game:GetService("Lighting")
	local message = Instance.new("TextLabel")
	message.Size = UDim2.fromScale(0.24,0.07)
	local limit = Instance.new("UISizeConstraint")
	limit.MaxSize = Vector2.new(320,32)
	limit.Parent = message
	local function placeWarning()
		-- Quest ignores the top bar. Convert its actual bottom to Parapet coordinates.
		local quest = pg:FindFirstChild("Quest")
		local panel = quest and quest:FindFirstChild("Tasks")
		local bottom = if panel and panel:IsA("GuiObject") and panel.Visible
			then panel.AbsolutePosition.Y + panel.AbsoluteSize.Y - gui.AbsolutePosition.Y else 0
		message.Position = UDim2.new(0.02,0,0,math.max(0,bottom)+10)
	end
	message.BackgroundTransparency, message.TextStrokeTransparency = 1,0
	message.TextColor3, message.Font = Color3.new(1,1,1), Enum.Font.GothamBold
	message.TextScaled, message.Visible = true,false
	message.Text = "Rain! Slippery stone"
	message.Parent = gui
	local changeWind, drawWind = streaks(gui)
	local dry: {[BasePart]: {color: Color3, shine: number}} = {}
	local function stone(part: Instance)
		if not part:IsA("BasePart") then return end
		local original = dry[part] or {color = part.Color, shine = part.Reflectance}
		dry[part] = original
		Tween:Create(part,TweenInfo.new(if slippery then C.WetTime else C.DryTime),{
			Color = if slippery then original.color:Lerp(Color3.new(),R.Darken) else original.color,
			Reflectance = if slippery then R.Shine else original.shine,
		}):Play()
	end
	Tags:GetInstanceAddedSignal("ParapetDeck"):Connect(function(part)
		if slippery then stone(part) end
	end)
	Tags:GetInstanceRemovedSignal("ParapetDeck"):Connect(function(part)
		if part:IsA("BasePart") then dry[part] = nil end
	end)
	local function shower(on: boolean)
		if slippery == on then return end
		Sound.setRain(on)
		slippery = on
		if on then placeWarning() end
		message.Visible = on
		if on then task.delay(C.MessageTime,function() message.Visible = false end) end
		for _,part in Tags:GetTagged("ParapetDeck") do stone(part) end
		Tween:Create(tint,TweenInfo.new(if on then C.WetTime else C.DryTime),{
			Brightness = if on then R.Brightness else 0,
			Saturation = if on then -0.15 else 0,
			TintColor = if on then Color3.fromRGB(220,228,240) else Color3.new(1,1,1),
		}):Play()
	end

	local state = Step.new(1)
	local active, danger = false,false
	local hip, sent, jumpWindow = 0,-math.huge,C.Window
	local cue, wobbleAt, slipAt = 0,0,0
	local pose = CFrame.identity
	local director: ParapetCamera.ParapetCamera? = nil
	local history: {Step.Sample} = {}
	local sequence, ack = 0, 0
	local stamp, receivedAt, transit = 0, 0, 0
	local rendered: Step.State? = nil
	local correction = 0

	local function stop(removing: Model?)
		active, danger, cue = false,false,0
		-- Keep sequence monotonic across runs so a late Move cannot mask new input.
		sent, correction, ack = -math.huge,0,0
		rendered = nil
		table.clear(history)
		if director then director:stop() end
		local char = removing or player.Character
		if char then publish(char,nil) end
		shower(false)
		changeWind(0,false)
		gauge:show(false)
		ring:hide()
	end
	player.CharacterRemoving:Connect(stop)

	local function meter(now: number): number
		return Step.predict(state,stamp,now,history,ack,transit)
	end

	local function reconcile(snapshot: Step.State, at: number, used: number, appliedAt: number)
		local now = workspace:GetServerTimeNow()
		local old = if active then meter(now)+correction else nil
		state, stamp, receivedAt, ack = snapshot, at, now, used
		-- Keep the last used axis as the starting value, plus every pending sample.
		while history[1] and history[1].seq < ack do table.remove(history,1) end
		local first = history[1]
		local lag = if first and first.seq == ack then appliedAt-first.at else now-at
		transit = math.clamp(lag,-C.MaxFrame,C.PredictionLimit)
		correction = if old then old-meter(now) else 0
	end

	local function show(at: number, lead: number)
		ring:show({at=at,lead=lead,window=jumpWindow,kind="Jump"})
	end
	remote.OnClientEvent:Connect(function(event: string, a: any, b: any, height: number, window: number, used: number, appliedAt: number)
		if event == "State" then
			local s: Step.State = a
			local now = os.clock()
			if s.pose == "Plant" and state.pose ~= "Plant" and s.slide ~= 0 and now >= slipAt then
				slipAt = now+C.AudioCooldown
				Sound.play("FootSlip",nil)
			end
			if not active or state.gust ~= s.gust or state.pushing ~= s.pushing then
				changeWind(s.gust,s.pushing)
				if s.gust ~= 0 then Sound.play(if s.pushing then "GustStrong" else "GustWarn",nil) end
			end
			if math.abs(s.balance) >= C.Danger and not danger and now >= wobbleAt then
				wobbleAt = now+C.AudioCooldown
				danger = true
				Sound.play("Wobble",nil)
			elseif math.abs(s.balance) <= C.Safe then
				danger = false
			end
			shower(s.wet)
			hip, jumpWindow = height,window
			reconcile(s,b,used,appliedAt)
			if not active then
				active = true
				gauge:show(true)
			end
		elseif event == "Stop" and active then
			stop(nil)
		elseif event == "Ring" then
			cue = a
			Sound.play("RingTick",nil)
			show(a,b)
			task.delay(math.max(0,a-jumpWindow-workspace:GetServerTimeNow()),function()
				if cue == a then Sound.play("RingTick",nil) end
			end)
		elseif event == "Early" then
			ring:result("Early","Too early!")
			Sound.play("BadPress",nil)
			task.delay(C.Lock,function()
				local remaining = a-workspace:GetServerTimeNow()
				if cue == a and remaining > 0 then show(a,remaining) end
			end)
		elseif event == "Good" then
			cue = 0
			ring:result("Good")
			Sound.play("GoodPress",nil)
		elseif event == "Leap" then
			Sound.play("LeapWhoosh",player.Character)
		elseif event == "Late" then
			stop(nil)
			ring:result("Late","Too late!")
			Sound.play("BadPress",nil)
		elseif event == "Slip" and os.clock() >= slipAt then
			Sound.play("FootSlip",nil)
		end
	end)

	-- One input edge per press. JumpRequest repeats while held on some devices.
	Input.InputBegan:Connect(function(key)
		if not active or Input:GetFocusedTextBox() then return end
		if key.KeyCode == Enum.KeyCode.Space or key.KeyCode == Enum.KeyCode.ButtonA then
			remote:FireServer("Jump")
		elseif key.UserInputType == Enum.UserInputType.Touch then
			for _,object in pg:GetGuiObjectsAtPosition(key.Position.X,key.Position.Y) do
				if object.Name == "JumpButton" then
					remote:FireServer("Jump")
					break
				end
			end
		end
	end)

	Run:BindToRenderStep("ParapetChase",Enum.RenderPriority.Camera.Value+2,function(dt)
		drawRain(dt,pose,slippery,if active then state.gust else 0)
		if not active then return end
		if message.Visible then placeWarning() end
		local char, camera = player.Character, workspace.CurrentCamera
		local hum = char and char:FindFirstChildOfClass("Humanoid")
		local root = char and char:FindFirstChild("HumanoidRootPart")
		if not char or not hum or not root or not root:IsA("BasePart") or not camera then return end
		hum.Jump = false

		-- Roblox has already transformed the stick into world space. Undo only
		-- camera yaw, never the beam's yaw. Screen right always increases Balance.
		local look = camera.CFrame.LookVector
		local right = Vector3.new(-look.Z,0,look.X)
		local axis = if right.Magnitude > 0 then math.clamp(hum.MoveDirection:Dot(right.Unit),-1,1) else 0
		local now = workspace:GetServerTimeNow()
		if now-sent >= C.ReplicateInterval then
			sent, sequence = now, sequence+1
			while history[1] and now-history[1].at > 2*C.PredictionLimit+C.InputTimeout do
				table.remove(history,1)
			end
			table.insert(history,{seq=sequence,at=now,axis=axis})
			remote:FireServer("Move",axis,sequence)
		end
		local frame = math.min(dt,C.MaxFrame)
		correction *= math.exp(-frame/C.ReconcileTime)
		local visible = Step.present(rendered,state,now-receivedAt,frame)
		rendered = visible
		visible.balance = math.clamp(meter(now)+correction,-1,1)
		pose = Path.root(visible,hip)
		if root.Anchored then root.CFrame = pose end
		publish(char,visible)
		gauge:set(visible.balance,state.gust,state.wet)
		if state.gust ~= 0 then drawWind(state.gust) end
		-- Keep the camera's shot history across piers and failed attempts.
		if not director then director = ParapetCamera.new(camera) end
		director:update(dt,pose,visible)
	end)
end

return Controller
