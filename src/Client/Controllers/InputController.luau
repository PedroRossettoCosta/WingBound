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
local TouchLayout = require(Shared:WaitForChild("Modules"):WaitForChild("TouchLayout"))

local MOVE = Config.Movement
local STAMINA = Config.Stamina
local A = Net.Actions

local InputController = {}

-- Visual only. Damage, parries and delayed blocks are decided by CombatService.
InputController.isDefending = false

local _player = Players.LocalPlayer
local _remote: RemoteEvent
local _sprintToggled = false
local _dashReadyAt = 0

local combat = Config.Combat
local pressId = 0
local held, predicting = false, false
local swingUntil, recoveryUntil, staggerUntil, parryReady = 0, 0, 0, 0
local comboAt, queuedUntil, earlyQueueUntil = 0, 0, 0
local guardConnections: {RBXScriptConnection} = {}

local function guardLocked(character: Model): boolean
	return character:GetAttribute("Stunned") == true or character:GetAttribute("Broken") == true
		or character:GetAttribute("SheathBusy") == true
end

local function refreshGuard()
	local character = _player.Character
	if _player:GetAttribute("Mounted") or _player:GetAttribute("Balancing") then held = false end
	if not held or not character or guardLocked(character) then
		predicting, InputController.isDefending = false, false
		return
	end
	local reply = character:GetAttribute("GuardReply")
	local confirmed = reply == pressId and character:GetAttribute("Defending") == true
	-- Keep prediction through either replication order. Never accept an earlier tap.
	if confirmed or reply == -pressId then predicting = false end
	InputController.isDefending = predicting or confirmed
end

local function watchGuard(character: Model?)
	for _, connection in guardConnections do connection:Disconnect() end
	table.clear(guardConnections)
	comboAt, queuedUntil, earlyQueueUntil = 0, 0, 0
	held, predicting, InputController.isDefending = false, false, false
	swingUntil, recoveryUntil, staggerUntil, parryReady = 0, 0, 0, 0
	if not character then return end
	for _, name in {"Mounted", "Balancing"} do
		table.insert(guardConnections, _player:GetAttributeChangedSignal(name):Connect(refreshGuard))
	end
	for _, name in {"Defending", "GuardReply", "Stunned", "Broken", "SheathBusy"} do
		table.insert(guardConnections, character:GetAttributeChangedSignal(name):Connect(refreshGuard))
	end
end

local function guardFX(kind: string, actor: Model?, _other: Model?, extra: any)
	if not actor or actor ~= _player.Character then return end
	local t = Workspace:GetServerTimeNow()
	if kind == Net.FX.Windup then
		local attack = (Config.Attacks :: any)[extra.attack]
		swingUntil = extra.t + attack.windup
		recoveryUntil = swingUntil + attack.recovery
		local light = extra.attack == "PlayerLight" or extra.attack == "FistLight"
		comboAt = if light then swingUntil + attack.recovery * combat.COMBO_CANCEL else recoveryUntil
		-- A second tap may already be in flight when the first Windup arrives.
		queuedUntil, earlyQueueUntil = earlyQueueUntil, 0
		if predicting and t < swingUntil then
			predicting = false
			refreshGuard()
		end
	elseif kind == Net.FX.Parry then
		parryReady = t + combat.PARRY_SUCCESS_COOLDOWN
	elseif kind == Net.FX.Hit or kind == Net.FX.Stagger or kind == Net.FX.PostureBreak then
		if kind ~= Net.FX.Hit then staggerUntil = math.max(staggerUntil, t + extra) end
		predicting = false
		refreshGuard()
	end
end

local function pressGuard()
	if held then return end
	held = true
	pressId = pressId % combat.GUARD_REQUEST_MAX + 1
	local id = pressId
	local character = _player.Character
	local t = Workspace:GetServerTimeNow()
	if character and not guardLocked(character) and t >= swingUntil and t >= staggerUntil then
		-- The local deadline covers taps sent before T-043's server deadline arrives.
		-- A buffered attack can start before this press reaches the server.
		-- Without a follow-up, recovery still permits immediate guard.
		local queued = t < queuedUntil and t + _player:GetNetworkPing() >= comboAt
		predicting = not queued and t >= parryReady and t >= (character:GetAttribute("GuardReadyAt") or 0)
		parryReady = t + combat.PARRY_COOLDOWN
	end
	refreshGuard()
	_remote:FireServer(A.DefendDown, id)
	if predicting then
		task.delay(combat.GUARD_CONFIRM_TIMEOUT + _player:GetNetworkPing(), function()
			if id == pressId and predicting then
				predicting = false
				refreshGuard()
			end
		end)
	end
end

local function send(action: string)
	if action == A.DefendUp then
		held = false
		refreshGuard()
	elseif action ~= A.SprintOff and (_player:GetAttribute("Balancing") or _player:GetAttribute("ChoosingStyle")
		or _player:GetAttribute("QuestModal") or _player:GetAttribute("Mounted")) then
		return
	end
	if action == A.DefendDown then
		pressGuard()
		return
	elseif action == A.Light or action == A.Heavy then
		-- A refused or buffered attack must not extend the current swing.
		-- Recovery allows instant block. A new Windup replaces this estimate.
		local character = _player.Character
		local t = Workspace:GetServerTimeNow()
		if character and not held and not guardLocked(character) and not character:GetAttribute("Defending")
			and not character:GetAttribute("AttackLocked") and t >= staggerUntil then
			local weapon = if character:GetAttribute("HasSword") then "Player" else "Fist"
			local attack = (Config.Attacks :: any)[weapon .. action]
			if (character:GetAttribute("Stamina") or 0) >= (attack.stamina or 0) then
				local waitForFX = combat.WINDUP_CONFIRM_TIMEOUT + _player:GetNetworkPing()
				if t < recoveryUntil then
					queuedUntil = math.min(recoveryUntil, t + combat.ATTACK_INPUT_BUFFER) + waitForFX
				elseif t < swingUntil then
					earlyQueueUntil = t + combat.ATTACK_INPUT_BUFFER + waitForFX
				else
					earlyQueueUntil = 0
					swingUntil = t + math.min(attack.windup, waitForFX)
				end
			end
		end
	end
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
	if _player:GetAttribute("Balancing") then return end
	if _player:GetAttribute("ChoosingStyle") or _player:GetAttribute("QuestModal") or _player:GetAttribute("Mounted") then return end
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
		if _player:GetAttribute("ChoosingStyle") then return Enum.ContextActionResult.Sink end
		send(A.DefendDown)
	elseif state == Enum.UserInputState.End or state == Enum.UserInputState.Cancel then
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

-- action -> spot in ConfigUI.Touch (also the icon and the name under it)
local TOUCH_BUTTONS = {
	WB_Defend = "Block",
	WB_Light = "Attack",
	WB_Heavy = "Heavy",
	WB_Dash = "Dash",
	WB_Sprint = "Run",
	WB_Sheath = "Sword",
}

local function applyTouchLayout()
	for name, spot in TOUCH_BUTTONS do
		ContextActionService:SetTitle(name, "") -- the skin draws the name under the icon
		local button = ContextActionService:GetButton(name)
		if button and button:IsA("ImageButton") then
			local position, size = TouchLayout.get(button, spot)
			ContextActionService:SetPosition(name, position)
			-- CAS can retain the requested position while replacing the actual button.
			button.Position = position
			button.Size = size
			button.ImageTransparency = 1
			UISkin.round(button, spot, button.ZIndex + 1)
			UISkin.caption(button, spot, button.ZIndex + 3)
		end
	end
end

local function watchTouchLayout()
	local gui = _player:WaitForChild("PlayerGui")
	local revision = 0
	local viewportConnection: RBXScriptConnection? = nil

	-- Allow CAS and Jump to finish parenting and sizing: lay out now and once more a
	-- frame later. Invalidate old callbacks on input switches or rotation. Our own
	-- writes never schedule a new pass.
	local function refresh()
		revision += 1
		local token = revision
		if not UserInputService.TouchEnabled then return end
		RunService.RenderStepped:Once(function()
			if token ~= revision then return end
			applyTouchLayout()
			RunService.RenderStepped:Once(function()
				if token == revision then applyTouchLayout() end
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

	Net.get("CombatFX").OnClientEvent:Connect(guardFX)
	_player.CharacterRemoving:Connect(function() watchGuard(nil) end)
	_player.CharacterAdded:Connect(function(character)
		_sprintToggled = false
		watchGuard(character)
	end)
	watchGuard(_player.Character)
end

return InputController
