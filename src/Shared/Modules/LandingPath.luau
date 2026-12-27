--!strict
-- The flight of a wild dragon before its trial, as pure maths: up from its resting place, round and round above
-- the clearing, then down to a landing. Every client computes the same flight from the server's times
-- (dragon attributes SkyAt, LandAt, LandCF), so nothing is sent while it flies.
local L = require(script.Parent.Parent:WaitForChild("ConfigDragon")).Landing

local LandingPath = {}

local FLAT = Vector3.new(1, 0, 1)

local function smooth(k: number): number
	k = math.clamp(k, 0, 1)
	return k * k * (3 - 2 * k)
end

local function skyPoint(home: CFrame, t: number): Vector3
	local out = L.Radius * smooth((t - L.TurnOutAfter) / L.TurnOut)
	local up = L.Height * smooth(t / L.Rise)
	local a = math.pi + L.Speed / L.Radius * math.max(0, t - L.TurnOutAfter)
	return home.Position + home:VectorToWorldSpace(Vector3.new(math.sin(a) * out, 0, math.cos(a) * out)) + Vector3.yAxis * up
end

local function skyVelocity(home: CFrame, t: number): Vector3
	return (skyPoint(home, t + 0.05) - skyPoint(home, math.max(0, t - 0.05))) / (if t < 0.05 then 0.05 + t else 0.1)
end

-- Faces along the flight; `calm` is used while it has no speed over the ground.
local function along(position: Vector3, velocity: Vector3, calm: CFrame, bank: number): CFrame
	local flat = velocity * FLAT
	local turned = calm.Rotation
	if flat.Magnitude > 0.5 then
		local pitch = math.clamp(math.atan2(velocity.Y, flat.Magnitude), -L.MaxPitch, L.MaxPitch)
		local face = CFrame.lookAt(Vector3.zero, flat) * CFrame.Angles(pitch, 0, 0) * CFrame.Angles(0, 0, bank)
		turned = calm.Rotation:Lerp(face, smooth(flat.Magnitude / (L.Speed * 0.6)))
	end
	return CFrame.new(position) * turned
end

local function skyBank(t: number): number
	return L.Bank * smooth((t - L.TurnOutAfter) / L.TurnOut)
end

-- t = seconds since take-off
function LandingPath.sky(home: CFrame, t: number): CFrame
	t = math.max(0, t)
	return along(skyPoint(home, t), skyVelocity(home, t), home, skyBank(t))
end

-- left = seconds until the feet touch; began = seconds after take-off at which the dive started
function LandingPath.dive(home: CFrame, goal: CFrame, began: number, left: number): CFrame
	local flight = L.Dive - L.Drop
	local s = math.clamp(L.Dive - left, 0, L.Dive)
	local hover = goal.Position + Vector3.yAxis * L.Hover
	if s >= flight then
		local d = (s - flight) / L.Drop
		return CFrame.new(hover - Vector3.yAxis * L.Hover * d * d) * goal.Rotation * CFrame.Angles(L.Flare * (1 - smooth(d)), 0, 0)
	end
	-- a curve that leaves the circle at its own speed, passes behind the clearing and stops in the hover
	local p0, v0 = skyPoint(home, began), skyVelocity(home, began)
	local p1 = p0 + v0 * flight / (3 * L.Brake)
	local p2 = goal.Position - goal.LookVector * L.ApproachBack + Vector3.yAxis * L.ApproachHeight
	local function point(at: number): Vector3
		local u = 1 - (1 - math.clamp(at / flight, 0, 1)) ^ L.Brake
		local w = 1 - u
		return p0 * w ^ 3 + p1 * 3 * w * w * u + p2 * 3 * w * u * u + hover * u ^ 3
	end
	local k = s / flight
	local velocity = (point(s + 0.04) - point(s - 0.04)) / (if s < 0.04 then 0.04 + s else 0.08)
	local fly = along(point(s), velocity, goal, skyBank(began) * (1 - smooth(k * 1.6)))
	local settle = smooth((k - 0.5) / 0.5)
	return CFrame.new(point(s)) * fly.Rotation:Lerp(goal.Rotation * CFrame.Angles(L.Flare, 0, 0), settle)
end

return table.freeze(LandingPath)
