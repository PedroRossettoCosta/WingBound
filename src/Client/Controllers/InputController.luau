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

local function styleTouchButton(name: string, title: string, position: UDim2, size: number)
	ContextActionService:SetTitle(name, title)
	ContextActionService:SetPosition(name, position)
	local button = ContextActionService:GetButton(name)
	if button then
		button.Size = UDim2.fromOffset(size, size)
	end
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

	-- Touch layout (right thumb area). Defend is the biggest button.
	styleTouchButton("WB_Defend", "Block", UDim2.new(1, -130, 1, -150), 95)
	styleTouchButton("WB_Light", "Attack", UDim2.new(1, -230, 1, -110), 75)
	styleTouchButton("WB_Heavy", "Heavy", UDim2.new(1, -230, 1, -195), 60)
	styleTouchButton("WB_Dash", "Dash", UDim2.new(1, -120, 1, -235), 60)
	styleTouchButton("WB_Sprint", "Run", UDim2.new(1, -310, 1, -150), 60)
	styleTouchButton("WB_Sheath", "Sword", UDim2.new(1, -310, 1, -235), 55)

	-- CAS uses its own container. Measure rendered bounds, including rotation
	-- and device insets, and apply the phone fallback only on actual overlap.
	if UserInputService.TouchEnabled then
		task.spawn(function()
			local gui = _player:WaitForChild("PlayerGui")
			local touch = gui:WaitForChild("TouchGui", 15)
			local frame = touch and touch:WaitForChild("TouchControlFrame", 15)
			local jump = frame and frame:WaitForChild("JumpButton", 15)
			local block = ContextActionService:GetButton("WB_Defend")
			if not jump or not jump:IsA("GuiObject") or not block then return end
			local lift = 0
			local function measure()
				local a = block.AbsolutePosition + Vector2.new(0, lift)
				local b = jump.AbsolutePosition
				local u, v = block.AbsoluteSize, jump.AbsoluteSize
				local overlap = a.X < b.X + v.X and b.X < a.X + u.X and a.Y < b.Y + v.Y and b.Y < a.Y + u.Y
				local nextLift = if overlap then 35 else 0
				if nextLift == lift then return end
				local delta = UDim2.fromOffset(0, lift - nextLift)
				lift = nextLift
				for _, name in {"WB_Defend","WB_Light","WB_Heavy","WB_Dash","WB_Sprint","WB_Sheath"} do
					local button = ContextActionService:GetButton(name)
					if button then ContextActionService:SetPosition(name, button.Position + delta) end
				end
			end
			for _, element in {jump, block} do
				for _, prop in {"AbsoluteSize", "AbsolutePosition"} do
					element:GetPropertyChangedSignal(prop):Connect(function() task.defer(measure) end)
				end
			end
			measure()
		end)
	end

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
