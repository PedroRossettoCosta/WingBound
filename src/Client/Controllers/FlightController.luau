--!strict
local Players = game:GetService("Players")
local Run = game:GetService("RunService")
local Tags = game:GetService("CollectionService")
local CAS = game:GetService("ContextActionService")
local UIS = game:GetService("UserInputService")
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local C = require(Shared:WaitForChild("ConfigDragon"))
local Rig = require(Shared:WaitForChild("Modules"):WaitForChild("DragonRig"))
local player = Players.LocalPlayer
local Controller = {}

local function flame(origin: Vector3, aim: Vector3)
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
	fire:Emit(60)
	game:GetService("Debris"):AddItem(nozzle, 1)
end

function Controller:Start()
	local remote = Shared:WaitForChild("DragonInput") :: RemoteEvent
	remote.OnClientEvent:Connect(flame)
	local powerRemote = Shared:WaitForChild("DragonPower") :: RemoteEvent
	powerRemote.OnClientEvent:Connect(function(power: string)
		Controller.Power = power
	end)
	local gui = Instance.new("ScreenGui")
	gui.Name = "Flight"
	gui.ResetOnSpawn = false
	gui.Parent = player:WaitForChild("PlayerGui")
	local buttons: {[string]: TextButton} = {}
	local function bind(action: string, index: number, key: Enum.KeyCode, pad: Enum.KeyCode)
		local button = Instance.new("TextButton")
		button.Size = UDim2.fromOffset(88, 46)
		button.AnchorPoint = Vector2.new(1, 0.5)
		button.Position = UDim2.new(1, -14, 0.42, (index-2)*52)
		button.BackgroundColor3 = Color3.fromRGB(22,38,55)
		button.TextColor3 = Color3.fromRGB(255,228,164)
		button.TextSize = 15
		button.TextScaled = true
		button.Font = Enum.Font.GothamBold
		button.Visible = false
		button.Selectable = false
		button.Parent = gui
		Instance.new("UICorner", button)
		buttons[action] = button
		button.Activated:Connect(function() remote:FireServer(action) end)
		CAS:BindAction("Dragon"..action, function(_, state)
			if not button.Visible then return Enum.ContextActionResult.Pass end
			if state == Enum.UserInputState.Begin then remote:FireServer(action) end
			return Enum.ContextActionResult.Sink
		end, false, key, pad)
	end
	bind("Mount", 1, Enum.KeyCode.M, Enum.KeyCode.DPadUp)
	bind("Up", 2, Enum.KeyCode.E, Enum.KeyCode.ButtonX)
	bind("Down", 2, Enum.KeyCode.C, Enum.KeyCode.DPadDown)
	bind("Fire", 3, Enum.KeyCode.G, Enum.KeyCode.DPadRight)

	-- Keep both altitude controls beside the left stick and clear of combat actions.
	buttons.Up.AnchorPoint = Vector2.new(0, 1)
	buttons.Down.AnchorPoint = Vector2.new(0, 1)
	buttons.Up.Position = UDim2.new(0, 154, 1, -84)
	buttons.Down.Position = UDim2.new(0, 154, 1, -30)
	buttons.Fire.Position = UDim2.new(1, -14, 0, 70)
	buttons.Mount.Position = UDim2.new(1, -14, 0, 18)

	local savedMin: number? = nil
	local savedMax = player.CameraMaxZoomDistance
	local hidden: {[GuiButton]: boolean} = {}
	local function refresh()
		local mounted = player:GetAttribute("Mounted") == true
		local mode = player:GetAttribute("FlightMode")
		if mounted and not savedMin then
			savedMin = player.CameraMinZoomDistance
			savedMax = player.CameraMaxZoomDistance
			player.CameraMaxZoomDistance = math.max(savedMax, C.Zoom)
			player.CameraMinZoomDistance = C.Zoom
			if UIS.TouchEnabled then
				for _, name in {"Light","Heavy","Sprint","Dash","Defend","Sheath"} do
					local button = CAS:GetButton("WB_"..name)
					if button then
						hidden[button] = button.Visible
						button.Visible = false
					end
				end
			end
		elseif not mounted and savedMin then
			player.CameraMinZoomDistance = savedMin
			player.CameraMaxZoomDistance = savedMax
			savedMin = nil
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
		buttons.Up.Visible = mounted
		buttons.Down.Visible = mounted and mode ~= "Ground"
		buttons.Up.Text = label("Up", "E", "X")
		buttons.Down.Text = label("Down", "C", "D-Down")
		buttons.Fire.Visible = player:GetAttribute("DragonId") ~= nil
		local left = math.ceil((player:GetAttribute("BreathReadyAt") or 0) - workspace:GetServerTimeNow())
		buttons.Fire.Text = if left > 0 then "Fire "..left.."s" else label("Fire", "G", "D-Right")
	end
	for _, attr in {"Mounted","FlightMode","DragonId","BreathReadyAt"} do
		player:GetAttributeChangedSignal(attr):Connect(refresh)
	end
	UIS.LastInputTypeChanged:Connect(refresh)
	refresh()
	local elapsed = 0
	Run.Heartbeat:Connect(function(dt)
		if not player:GetAttribute("DragonId") then return end
		elapsed += dt
		if elapsed < C.SteerInterval then return end
		elapsed = 0
		refresh()
		local char = player.Character
		local hum = char and char:FindFirstChildOfClass("Humanoid")
		if savedMin and hum and player:GetAttribute("FlightMode") ~= "Ground" then
			local move = hum.MoveDirection
			remote:FireServer("Steer", Vector3.new(move.X, 0, move.Z))
		end
	end)
	Run.PreSimulation:Connect(function()
		local now = workspace:GetServerTimeNow()
		for _, dragon in Tags:GetTagged("WingDragon") do
			if dragon:IsA("Model") and dragon.PrimaryPart and workspace.CurrentCamera
				and (dragon.PrimaryPart.Position - workspace.CurrentCamera.CFrame.Position).Magnitude < C.PoseDistance then
				Rig.pose(dragon, now, dragon:GetAttribute("Airborne") == true)
			end
		end
	end)
end

return Controller
