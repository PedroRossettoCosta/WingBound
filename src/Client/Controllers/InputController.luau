--!strict
-- Turns player input into Net.Actions sent to the server. PC, gamepad and touch.
--   Defend (tap = parry, hold = block): F / L2 / big touch button
--   Light attack combo: Left mouse / R2 / touch button
--   Heavy attack: R / R1 / touch button
--   Sprint: hold Left Shift / L3 / touch toggle
--   Dash: Q / B / touch button
-- Dash movement is applied here right away (feels instant); the server grants i-frames and stamina cost.

local ContextActionService = game:GetService("ContextActionService")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local Net = require(Shared:WaitForChild("Modules"):WaitForChild("Net"))
local UISkin = require(Shared:WaitForChild("Modules"):WaitForChild("UISkin"))

local MOVE = Config.Movement
local STAMINA = Config.Stamina
local A = Net.Actions

local InputController = {}

-- Read by AnimController so your own guard comes up instantly (no wait for the server).
InputController.isDefending = false

local _player = Players.LocalPlayer
local _remote: RemoteEvent
local _sprintToggled = false
local _dashReadyAt = 0

local function send(action: string)
	if action ~= A.DefendUp and action ~= A.SprintOff and (_player:GetAttribute("QuestModal") or _player:GetAttribute("Mounted")) then return end
	_remote:FireServer(action)
end

local function getCharacterParts(): (Model?, Humanoid?, BasePart?)
	local character = _player.Character
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local root = character and character:FindFirstChild("HumanoidRootPart")
	if character and humanoid and root and root:IsA("BasePart") and humanoid.Health > 0 then
		return character, humanoid, root
	end
	return nil, nil, nil
end

local function doDash()
	if _player:GetAttribute("QuestModal") or _player:GetAttribute("Mounted") then return end
	local character, humanoid, root = getCharacterParts()
	if not character or not humanoid or not root then
		return
	end
	local t = os.clock()
	local stamina = (character:GetAttribute("Stamina") :: number?) or 0
	if t < _dashReadyAt or stamina < STAMINA.DASH_COST or character:GetAttribute("Stunned") then
		return
	end
	-- Under pressure the dash is an escape with its own cooldown (server decides; mirror it so we don't move alone)
	local escapeReadyAt = (character:GetAttribute("EscapeReadyAt") :: number?) or 0
	if character:GetAttribute("Pressured") and Workspace:GetServerTimeNow() < escapeReadyAt then
		return
	end
	_dashReadyAt = t + MOVE.DASH_COOLDOWN
	send(A.Dash)

	local direction = humanoid.MoveDirection
	if direction.Magnitude < 0.1 then
		-- Not moving: dash backwards, away from where the camera faces.
		local look = Workspace.CurrentCamera.CFrame.LookVector * Vector3.new(1, 0, 1)
		direction = if look.Magnitude > 0.01 then -look.Unit else -root.CFrame.LookVector
	end
	direction = direction.Unit

	local attachment = Instance.new("Attachment")
	attachment.Parent = root
	local velocity = Instance.new("LinearVelocity")
	velocity.Attachment0 = attachment
	velocity.VelocityConstraintMode = Enum.VelocityConstraintMode.Plane
	velocity.PrimaryTangentAxis = Vector3.xAxis
	velocity.SecondaryTangentAxis = Vector3.zAxis
	velocity.PlaneVelocity = Vector2.new(direction.X, direction.Z) * MOVE.DASH_SPEED
	velocity.MaxForce = math.huge
	velocity.RelativeTo = Enum.ActuatorRelativeTo.World
	velocity.Parent = root
	-- burst that bleeds off; let go once it is down to walking speed so the walk carries on smoothly
	local started = os.clock()
	local conn: RBXScriptConnection
	conn = RunService.Heartbeat:Connect(function()
		local k = (os.clock() - started) / MOVE.DASH_DURATION
		local speed = MOVE.DASH_SPEED * (1 - math.min(k, 1)) ^ MOVE.DASH_FALLOFF
		if k >= 1 or speed <= humanoid.WalkSpeed or not velocity.Parent then
			conn:Disconnect()
			velocity:Destroy()
			attachment:Destroy()
			return
		end
		velocity.PlaneVelocity = Vector2.new(direction.X, direction.Z) * speed
	end)
end

-- Public so tests (and future UI) can trigger the same dash as the key.
InputController.dash = doDash

local function onDefend(_: string, state: Enum.UserInputState)
	if state == Enum.UserInputState.Begin then
		InputController.isDefending = true
		send(A.DefendDown)
	elseif state == Enum.UserInputState.End or state == Enum.UserInputState.Cancel then
		InputController.isDefending = false
		send(A.DefendUp)
	end
	return Enum.ContextActionResult.Sink
end

local function onLight(_: string, state: Enum.UserInputState)
	if state == Enum.UserInputState.Begin then
		send(A.Light)
	end
	return Enum.ContextActionResult.Sink
end

local function onHeavy(_: string, state: Enum.UserInputState)
	if state == Enum.UserInputState.Begin then
		send(A.Heavy)
	end
	return Enum.ContextActionResult.Sink
end

local function onSprint(_: string, state: Enum.UserInputState, input: InputObject)
	if input.UserInputType == Enum.UserInputType.Touch then
		-- Touch button toggles sprint.
		if state == Enum.UserInputState.Begin then
			_sprintToggled = not _sprintToggled
			send(if _sprintToggled then A.SprintOn else A.SprintOff)
		end
	elseif state == Enum.UserInputState.Begin then
		send(A.SprintOn)
	elseif state == Enum.UserInputState.End or state == Enum.UserInputState.Cancel then
		send(A.SprintOff)
	end
	return Enum.ContextActionResult.Sink
end

local function onDash(_: string, state: Enum.UserInputState)
	if state == Enum.UserInputState.Begin then
		doDash()
	end
	return Enum.ContextActionResult.Sink
end

local function onSheath(_: string, state: Enum.UserInputState)
	if state == Enum.UserInputState.Begin then
		send(A.ToggleSheath)
	end
	return Enum.ContextActionResult.Sink
end

local TOUCH_LAYOUT = {
	{name = "WB_Defend", title = "Block", right = 130, bottom = 150, size = 95},
	{name = "WB_Light", title = "Attack", right = 230, bottom = 110, size = 75},
	{name = "WB_Heavy", title = "Heavy", right = 230, bottom = 195, size = 60},
	{name = "WB_Dash", title = "Dash", right = 120, bottom = 235, size = 60},
	{name = "WB_Sprint", title = "Run", right = 310, bottom = 150, size = 60},
	{name = "WB_Sheath", title = "Sword", right = 310, bottom = 235, size = 55},
}

local function applyTouchLayout(lift: number)
	for _, spec in TOUCH_LAYOUT do
		local name = spec.name
		local position = UDim2.new(1, -spec.right, 1, -spec.bottom - lift)
		local size = spec.size
		ContextActionService:SetTitle(name, "") -- the skin draws the name under the icon
		ContextActionService:SetPosition(name, position)
		local button = ContextActionService:GetButton(name)
		if button then
			-- CAS can retain the requested position while replacing the actual button.
			button.Position = position
			button.Size = UDim2.fromOffset(size, size)
			button.ImageTransparency = 1
			UISkin.round(button, spec.title, button.ZIndex + 1)
			UISkin.caption(button, spec.title, button.ZIndex + 3)
		end
	end
end

local function watchTouchLayout()
	local gui = _player:WaitForChild("PlayerGui")
	local lift = 0
	local revision = 0
	local viewportConnection: RBXScriptConnection? = nil

	-- Allow CAS to finish parenting and sizing. Invalidate old callbacks on
	-- input switches or rotation. Our own writes never schedule a new pass.
	local function refresh()
		revision += 1
		local token = revision
		if not UserInputService.TouchEnabled then return end
		RunService.RenderStepped:Once(function()
			if token ~= revision then return end
			applyTouchLayout(lift)
			RunService.RenderStepped:Once(function()
				if token ~= revision then return end
				local block = ContextActionService:GetButton("WB_Defend")
				local camera = Workspace.CurrentCamera
				if not block or not camera then return end
				local a, u = block.AbsolutePosition, block.AbsoluteSize
				local viewport = camera.ViewportSize
				if a.X < 0 or a.Y < 0 or a.X + u.X > viewport.X or a.Y + u.Y > viewport.Y then
					warn("[WingBound] Block outside viewport, restoring touch layout once", a, u, viewport)
					applyTouchLayout(lift)
					return
				end
				local touch = gui:FindFirstChild("TouchGui")
				local jump = touch and touch:FindFirstChild("JumpButton", true)
				if not jump or not jump:IsA("GuiObject") then return end
				local b, v = jump.AbsolutePosition, jump.AbsoluteSize
				-- Test the unlifted rectangle so repeated refreshes cannot toggle the lift.
				local top = a.Y + lift
				local overlap = a.X < b.X + v.X and b.X < a.X + u.X and top < b.Y + v.Y and b.Y < top + u.Y
				local wanted = if overlap then 35 else 0
				if wanted ~= lift then
					lift = wanted
					applyTouchLayout(lift)
				end
			end)
		end)
	end

	local function watchCamera()
		if viewportConnection then viewportConnection:Disconnect() end
		local camera = Workspace.CurrentCamera
		if camera then
			viewportConnection = camera:GetPropertyChangedSignal("ViewportSize"):Connect(refresh)
		end
		refresh()
	end

	gui.DescendantAdded:Connect(function(child)
		-- CAS gives its buttons generic names, so don't match action names here.
		if child:IsA("GuiButton") then refresh() end
	end)
	UserInputService:GetPropertyChangedSignal("PreferredInput"):Connect(refresh)
	UserInputService:GetPropertyChangedSignal("TouchEnabled"):Connect(refresh)
	Workspace:GetPropertyChangedSignal("CurrentCamera"):Connect(watchCamera)
	watchCamera()
end

function InputController:Init()
	_remote = Net.get("Action")
end

function InputController:Start()
	ContextActionService:BindAction("WB_Defend", onDefend, true, Enum.KeyCode.F, Enum.KeyCode.ButtonL2)
	ContextActionService:BindAction("WB_Heavy", onHeavy, true, Enum.KeyCode.R, Enum.KeyCode.ButtonR1)
	ContextActionService:BindAction("WB_Sprint", onSprint, true, Enum.KeyCode.LeftShift, Enum.KeyCode.ButtonL3)
	ContextActionService:BindAction("WB_Dash", onDash, true, Enum.KeyCode.Q, Enum.KeyCode.ButtonB)
	ContextActionService:BindAction("WB_Sheath", onSheath, true, Enum.KeyCode.X, Enum.KeyCode.ButtonY)
	-- Light attack: gamepad + touch here; mouse is handled below so clicks on UI don't attack.
	ContextActionService:BindAction("WB_Light", onLight, true, Enum.KeyCode.ButtonR2)

	watchTouchLayout()

	UserInputService.InputBegan:Connect(function(input, gameProcessed)
		if gameProcessed then
			return
		end
		if input.UserInputType == Enum.UserInputType.MouseButton1 then
			send(A.Light)
		end
	end)

	_player.CharacterAdded:Connect(function()
		_sprintToggled = false
	end)
end

return InputController
