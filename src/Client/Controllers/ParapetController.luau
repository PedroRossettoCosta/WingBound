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
			local probe = pose:PointToWorldSpace(Vector3.new(rng:NextNumber(-0.85,0.85),2,-rng:NextNumber(1,9)))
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
	local active, danger, pushing = false,false,false
	local gust, balance, target, sent = 0,0,0,0
	local factor, jumpWindow = 1,C.Window
	local span, drift, walking = 1,0,false
	local predicted, lean, correction = 0,0,0
	local history: {{at: number, axis: number, dt: number}} = {}

	-- A snapshot reflects inputs from roughly one round trip ago. Reapply
	-- recent steering, then fade the position error without filtering new input.
	local function reconcile(value: number, serverLean: number, at: number, moving: boolean)
		predicted, lean = value,serverLean
		if moving and walking then
			local now = workspace:GetServerTimeNow()
			local start = now-math.clamp(2*(now-at),0,C.PredictionLimit)
			for _,sample in history do
				if sample.at > start then
					local step = math.min(sample.dt,sample.at-start)
					predicted, lean = Path.integrate(span,predicted,lean,drift,sample.axis,
						slippery,if pushing then gust else 0,step,factor)
				end
			end
			correction = balance-predicted
		else
			table.clear(history)
			correction = 0
		end
		walking = moving
	end
	local pose, goal = CFrame.identity,CFrame.identity
	local cue, wobbleAt, slipAt = 0,0,0
	local function stop()
		active, danger, pushing = false,false,false
		walking = false
		table.clear(history)
		gust, balance, target, cue = 0,0,0,0
		local char = player.Character
		if char then publish(char,nil) end
		shower(false)
		changeWind(0,false)
		gauge:show(false)
		ring:hide()
	end
	player.CharacterRemoving:Connect(stop)

	local function show(at: number, lead: number)
		ring:show({at=at,lead=lead,window=jumpWindow,kind="Jump"})
	end
	remote.OnClientEvent:Connect(function(event: string, a: any, b: any, push: boolean, wet: boolean, cf: CFrame,
		i: number, serverLean: number, direction: number, moving: boolean, at: number,
		serverFactor: number, serverWindow: number)
		if event == "State" then
			if not active then
				active, pose = true,cf
				gauge:show(true)
			end
			local now = os.clock()
			if wet and math.abs(target) < C.Slip and math.abs(a) >= C.Slip and now >= slipAt then
				slipAt = now+C.AudioCooldown
				Sound.play("FootSlip",nil)
			end
			goal, target = cf,a
			if gust ~= b or pushing ~= push then
				gust, pushing = b,push
				changeWind(gust,push)
				if gust ~= 0 then Sound.play(if push then "GustStrong" else "GustWarn",nil) end
			end
			if math.abs(a) >= C.Danger and not danger and now >= wobbleAt then
				wobbleAt = now+C.AudioCooldown
				danger = true
				Sound.play("Wobble",nil)
			elseif math.abs(a) < C.Safe then
				danger = false
			end
			shower(wet)
			factor, jumpWindow = serverFactor,serverWindow
			span, drift = i,direction
			reconcile(a,serverLean,at,moving)
		elseif event == "Stop" and active then
			stop()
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
			stop()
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
		drawRain(dt,pose,slippery,gust)
		if not active then return end
		if message.Visible then placeWarning() end
		local char, camera = player.Character, workspace.CurrentCamera
		local hum = char and char:FindFirstChildOfClass("Humanoid")
		local root = char and char:FindFirstChild("HumanoidRootPart")
		if not char or not hum or not root or not root:IsA("BasePart") or not camera then return end
		hum.Jump = false
		local alpha = 1-math.exp(-dt/C.ReplicateInterval)
		pose = pose:Lerp(goal,alpha)
		if walking then
			local now = workspace:GetServerTimeNow()
			local step = math.min(dt,C.MaxStep)
			local axis = hum.MoveDirection:Dot(pose.RightVector)
			while history[1] and now-history[1].at > C.PredictionLimit do
				table.remove(history,1)
			end
			table.insert(history,{at=now,axis=axis,dt=step})
			predicted, lean = Path.integrate(span,predicted,lean,drift,axis,
				slippery,if pushing then gust else 0,step,factor)
			correction *= math.exp(-step/C.ReconcileTime)
		end
		balance = math.clamp(predicted+correction,-1,1)
		if root.Anchored then root.CFrame = pose end
		state.balance = balance
		publish(char,state)
		gauge:set(balance,gust,slippery)
		if os.clock()-sent >= C.ReplicateInterval then
			sent = os.clock()
			remote:FireServer("Move",hum.MoveDirection)
		end
		camera.CFrame = CFrame.lookAt(pose:PointToWorldSpace(Vector3.new(0,C.CameraUp,C.CameraBack)),
			pose.Position+pose.LookVector*C.LookAhead)*CFrame.Angles(0,0,-balance*C.Roll)
		if gust ~= 0 then drawWind(gust) end
	end)
end

return Controller
