--!strict
-- Shift-lock style combat camera: the character always faces where the camera looks,
-- the mouse is locked to the center and the camera sits over the right shoulder.
-- Caps Lock frees the mouse (for menus) and locks it again; an open story card frees it too. (Left Ctrl is "fly down", which swallowed the key.)
-- Roblox's own Shift Lock option is turned off in StarterPlayer (Shift is our sprint key).

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")

local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"))

local fight = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("ConfigDragon")).FightCamera
local savedFov: number? = nil

local RENDER_STEP_NAME = "WB_ShiftLock"
local TOGGLE_KEY = Enum.KeyCode.CapsLock

local CameraController = {}

local _player = Players.LocalPlayer
local _locked = true

local function cardOpen(): boolean
	return _player:GetAttribute("QuestModal") == true
end

local function step()
	-- a story card needs the pointer (also while respawning); the lock returns when it closes
	if cardOpen() and UserInputService.MouseBehavior == Enum.MouseBehavior.LockCenter then
		UserInputService.MouseBehavior = Enum.MouseBehavior.Default
	end
	local character = _player.Character
	local camera = Workspace.CurrentCamera
	local target = _player:GetAttribute("TrialView")
	if camera and savedFov and (not character or typeof(target) ~= "Vector3") then
		camera.FieldOfView = savedFov
		camera.CameraType = Enum.CameraType.Custom
		savedFov = nil
	end
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local root = character and character:FindFirstChild("HumanoidRootPart")
	if not humanoid or not root or not root:IsA("BasePart") or humanoid.Health <= 0 then
		return
	end

	if camera and typeof(target) == "Vector3" then
		local flat = (target - root.Position) * Vector3.new(1, 0, 1)
		if flat.Magnitude > 0.1 then
			savedFov = savedFov or camera.FieldOfView
			camera.CameraType = Enum.CameraType.Scriptable
			camera.FieldOfView = fight.fov
			local focus = root.Position + Vector3.yAxis * 2
			camera.CFrame = CFrame.lookAt(focus - flat.Unit * fight.back, focus) * CFrame.Angles(math.rad(fight.tilt), 0, 0)
			camera.Focus = CFrame.new(focus)
		end
	end

	if _player:GetAttribute("Balancing") then
		humanoid.AutoRotate = false
		humanoid.CameraOffset = Vector3.zero
		UserInputService.MouseBehavior = Enum.MouseBehavior.Default
		return
	end

	if not _locked then
		humanoid.AutoRotate = true
		humanoid.CameraOffset = Vector3.zero
		return
	end

	local mounted = _player:GetAttribute("Mounted") == true
	if not cardOpen() and (not UserInputService.TouchEnabled or UserInputService.MouseEnabled) then
		UserInputService.MouseBehavior = Enum.MouseBehavior.LockCenter
	end
	humanoid.AutoRotate = false
	-- In the saddle the rider faces where the dragon flies (FlightController places both). Turning the rider to the
	-- camera here would fight that every frame, and a shoulder offset would swing the camera around in turns.
	humanoid.CameraOffset = if mounted then Vector3.zero else Config.Camera.SHIFT_LOCK_OFFSET
	if mounted then
		return
	end

	local look = Workspace.CurrentCamera.CFrame.LookVector
	local flat = Vector3.new(look.X, 0, look.Z)
	if flat.Magnitude > 0.01 then
		root.CFrame = CFrame.lookAt(root.Position, root.Position + flat.Unit)
	end
end

function CameraController:Init() end

function CameraController:Start()
	RunService:BindToRenderStep(RENDER_STEP_NAME, Enum.RenderPriority.Camera.Value + 1, step)

	UserInputService.InputBegan:Connect(function(input)
		if _player:GetAttribute("Balancing") or input.KeyCode ~= TOGGLE_KEY or UserInputService:GetFocusedTextBox() or cardOpen() then
			return
		end
		_locked = not _locked
		if not _locked then
			UserInputService.MouseBehavior = Enum.MouseBehavior.Default
		end
	end)
end

return CameraController
