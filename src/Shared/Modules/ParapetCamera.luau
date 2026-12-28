--!strict
-- Cinematic camera for the parapet: close, low, over the shoulder (T-077).
-- ParapetController calls update every frame while balancing and stop when it ends.
-- The camera always looks along the path within a small angle, so left on the stick stays left on screen.
local GuiService = game:GetService("GuiService")
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")

local Shared = script.Parent.Parent
local C = require(Shared:WaitForChild("ConfigParapetCamera"))
local Impact = require(Shared:WaitForChild("Config")).Impact
local Path = require(script.Parent:WaitForChild("ParapetPath"))
local Step = require(script.Parent:WaitForChild("ParapetStep"))

local ParapetCamera = {}

export type ParapetCamera = {
	update: (self: ParapetCamera, dt: number, pose: CFrame, state: Step.State) -> (),
	stop: (self: ParapetCamera) -> (),
}

local KEYS = { "Back", "Up", "Side", "Ahead", "Lift", "Fov" }
local CAMERA = Enum.RenderPriority.Camera.Value

local function ease(t: number): number
	t = math.clamp(t, 0, 1)
	return t * t * t * (t * (t * 6 - 15) + 10)
end

-- Critically damped: starts and stops softly, never overshoots, the same at any frame rate.
local function approach(value: any, speed: any, goal: any, time: number, dt: number): (any, any)
	local rate = 4 / time
	local fade = math.exp(-rate * dt)
	local change = value - goal
	local push = (speed + change * rate) * dt
	return goal + (change + push) * fade, (speed - push * rate) * fade
end

function ParapetCamera.new(camera: Camera): ParapetCamera
	local player = Players.LocalPlayer
	local active, leaving = false, false
	local homeFov, homeZoom = camera.FieldOfView, 0
	local from, fromFov = CFrame.identity, 0
	local shot: { [string]: number }, speed: { [string]: number } = {}, {}
	local body, bodySpeed = Vector3.zero, Vector3.zero
	local forward, forwardSpeed = -Vector3.zAxis, Vector3.zero
	local tilt, tiltSpeed = 0, 0
	local clock = 0
	local seen: { [number]: boolean } = {}
	local opening: C.Opening? = nil

	local function endLeave()
		leaving = false
		RunService:UnbindFromRenderStep("ParapetCameraAim")
		RunService:UnbindFromRenderStep("ParapetCameraLeave")
		camera.FieldOfView = homeFov
	end

	local function start(pose: CFrame, state: Step.State, calm: boolean)
		-- A quick restart keeps the player's own view as the one to go back to.
		if leaving then
			from, fromFov = camera.CFrame, camera.FieldOfView
			endLeave()
		else
			from, fromFov = camera.CFrame, camera.FieldOfView
			homeFov = camera.FieldOfView
		end
		homeZoom = player.CameraMinZoomDistance
		player.CameraMinZoomDistance = math.min(math.max(homeZoom, C.MinZoom), player.CameraMaxZoomDistance)
		active, clock = true, 0
		for _, key in KEYS do
			shot[key], speed[key] = (C.Walk :: any)[key], 0
		end
		body, bodySpeed = pose.Position, Vector3.zero
		forward, forwardSpeed = pose.LookVector * Vector3.new(1, 0, 1), Vector3.zero
		tilt, tiltSpeed = 0, 0
		if state.span == 1 and seen[2] then
			table.clear(seen) -- a new crossing
		end
		opening = if seen[state.span] or calm then nil else C.Openings[state.span]
		seen[state.span] = true
	end

	local api = {}

	function api.update(_: ParapetCamera, dt: number, pose: CFrame, state: Step.State)
		local calm = Impact.ReducedMotion or GuiService.ReducedMotionEnabled
		if not active then
			start(pose, state, calm)
		end
		clock += dt
		if (pose.Position - body).Magnitude > C.Jump then
			body, bodySpeed = pose.Position, Vector3.zero
		end
		body, bodySpeed = approach(body, bodySpeed, pose.Position, C.Follow, dt)
		forward, forwardSpeed = approach(forward, forwardSpeed, pose.LookVector * Vector3.new(1, 0, 1), C.Turn, dt)
		tilt, tiltSpeed = approach(tilt, tiltSpeed, if calm then 0 else state.balance, C.RollTime, dt)

		-- Which shot this pose asks for. A short hover barely leans in, a long one leans all the way.
		local goal: C.Shot = C.Walk
		local amount = 1
		if state.pose == "Hover" then
			goal, amount = C.Hover, ease(state.phase)
		elseif state.pose == "Edge" then
			goal = C.Edge
		elseif state.pose == "Leap" then
			goal = C.Leap
		elseif state.pose == "Land" then
			goal, amount = C.Land, 1 - ease(state.phase)
		end
		local time = (C.Smooth :: any)[state.pose]
		local first = opening
		local weight = if first then 1 - ease((clock - first.Hold) / first.Ease) else 0
		local now: { [string]: number } = {}
		for _, key in KEYS do
			local walk = (C.Walk :: any)[key]
			local want = walk + ((goal :: any)[key] - walk) * amount
			shot[key], speed[key] = approach(shot[key], speed[key], want, time, dt)
			now[key] = shot[key] + (if first then ((first :: any)[key] - shot[key]) * weight else 0)
		end
		if not calm then
			now.Up += C.Breath.Up * math.sin(clock * 2 * math.pi / C.Breath.UpEvery)
			now.Side += C.Breath.Side * math.sin(clock * 2 * math.pi / C.Breath.SideEvery)
		end

		local frame = CFrame.lookAlong(body, forward)
		local eye = frame * Vector3.new(now.Side * C.Shoulder[state.span], now.Up, now.Back)
		-- Keep to the clear space around the path, narrower between the pillars of a stand.
		local south, north = Path.bounds(state.span)
		local along = south.Z - eye.Z
		local open = math.clamp((math.min(along, south.Z - north.Z - along) - C.Clear.From) / C.Clear.Over, 0, 1)
		local reach = C.Clear.Stand + (C.Clear.Open - C.Clear.Stand) * open
		local middle = Path.frame(state.span, along).Position.X
		eye = Vector3.new(math.clamp(eye.X, middle - reach, middle + reach), eye.Y, eye.Z)

		local target = frame * Vector3.new(0, now.Lift, -now.Ahead)
		local view = CFrame.lookAt(eye, target) * CFrame.Angles(0, 0, -tilt * C.Roll)
		local enter = ease(clock / C.Enter)
		camera.CFrame = if enter < 1 then from:Lerp(view, enter) else view
		camera.FieldOfView = fromFov + (now.Fov - fromFov) * enter
	end

	-- Glides back to the normal camera, which keeps following the player underneath.
	function api.stop(_: ParapetCamera)
		if not active then
			return
		end
		active, leaving = false, true
		player.CameraMinZoomDistance = homeZoom
		local start, startFov, t = camera.CFrame, camera.FieldOfView, 0
		local flat = forward.Unit
		local look = flat * math.cos(C.LeavePitch) - Vector3.yAxis * math.sin(C.LeavePitch)
		local last: Vector3? = nil

		-- The normal camera reads its direction from camera.CFrame. Give it the straight view, so neither it
		-- nor the shoulder lock (which turns the body with it) ever sees the sideways angle.
		RunService:BindToRenderStep("ParapetCameraAim", CAMERA - 1, function()
			camera.CFrame = CFrame.lookAlong(camera.CFrame.Position, look)
		end)
		RunService:BindToRenderStep("ParapetCameraLeave", CAMERA + 2, function(dt: number)
			t += dt
			local normal = camera.CFrame
			look = normal.LookVector -- includes what the player just turned
			local jumped = last ~= nil and (normal.Position - last).Magnitude > C.Jump
			last = normal.Position
			if t >= C.Leave or jumped or camera.CameraType ~= Enum.CameraType.Custom then
				endLeave()
				return
			end
			local k = ease(t / C.Leave)
			camera.CFrame = start:Lerp(normal, k)
			camera.FieldOfView = startFov + (homeFov - startFov) * k
		end)
	end

	return api
end

return ParapetCamera
