--!strict
-- The flight of a wild dragon before its trial, as pure maths: a crouch and a leap, a climbing turn inside its
-- clearing, wide uneven circles above the trees, then a dive and a flare onto the ground. Every client computes the
-- same flight from the server's times (dragon attributes SkyAt, LandAt, LandCF), so nothing is sent while it flies.
local L = require(script.Parent.Parent:WaitForChild("ConfigDragon")).Landing

local LandingPath = {}

local FLAT = Vector3.new(1, 0, 1)

local function smooth(k: number): number
	k = math.clamp(k, 0, 1)
	return k * k * (3 - 2 * k)
end

local function skyPoint(home: CFrame, t: number): Vector3
	local since = math.max(0, t - L.Crouch)
	local s = since * since / (since + L.LeapEase) -- the legs push it off, no jerk
	-- quick tight turn at first, then the wide circle
	local turn = L.Speed / L.Radius * s + L.ClimbTurn * (1 - math.exp(-s / L.ClimbTurnTime))
	local settled = smooth((s - L.WidenAfter) / L.Widen)
	-- a living flight, not a ring: it sinks and gains speed, then climbs and slows, on a slightly uneven circle
	local a = math.pi + turn - L.SpeedWave * settled * math.sin(turn)
	local out = L.ClimbRadius * (1 - math.exp(-s / L.ClimbOut)) + (L.Radius * (1 + L.RadiusWave * math.sin(2 * turn + L.RadiusTurn)) - L.ClimbRadius) * settled
	local up = L.Height * (1 - math.exp(-s / L.Rise)) + L.HeightWave * settled * math.cos(turn)
	return home.Position + home:VectorToWorldSpace(Vector3.new(math.sin(a) * out, 0, math.cos(a) * out)) + Vector3.yAxis * up
end

local function slope(point: (number) -> Vector3, t: number, step: number): Vector3
	return (point(t + step) - point(t - step)) / (2 * step)
end

-- Curve from p0 to p1 in `length` seconds with the given speeds and accelerations at both ends.
local function curve(p0: Vector3, v0: Vector3, a0: Vector3, p1: Vector3, v1: Vector3, a1: Vector3, length: number, s: number): Vector3
	local u = s / length
	local u3 = u * u * u
	local u4, u5 = u3 * u, u3 * u * u
	return p0 * (1 - 10 * u3 + 15 * u4 - 6 * u5)
		+ v0 * (length * (u - 6 * u3 + 8 * u4 - 3 * u5))
		+ a0 * (length * length * (u * u - 3 * u3 + 3 * u4 - u5) / 2)
		+ p1 * (10 * u3 - 15 * u4 + 6 * u5)
		+ v1 * (length * (-4 * u3 + 7 * u4 - 3 * u5))
		+ a1 * (length * length * (u3 - 2 * u4 + u5) / 2)
end

type Plan = {
	home: CFrame, goal: CFrame, began: number,
	flight: number, -- seconds from the circle to the flare
	from: Vector3, fromSpeed: Vector3, fromPush: Vector3, -- leaving the circle
	gate: Vector3, gateSpeed: Vector3, gatePush: Vector3, -- where the flare begins
	turn: number, -- what is left to turn in the flare, + = left
	touchSpeed: Vector3,
}
local plans: { [number]: Plan } = {} -- by `began`; only a memory, so it is not worked out again every frame
local planned = 0

local function plannedPoint(p: Plan, s: number): Vector3
	if s < p.flight then
		return curve(p.from, p.fromSpeed, p.fromPush, p.gate, p.gateSpeed, p.gatePush, p.flight, s)
	end
	return curve(p.gate, p.gateSpeed, p.gatePush, p.goal.Position, p.touchSpeed, Vector3.zero, L.FlareTime, math.min(s - p.flight, L.FlareTime))
end

local function heading(v: Vector3): number
	return math.atan2(-v.X, -v.Z)
end

local function shortest(angle: number): number
	return (angle + math.pi) % (2 * math.pi) - math.pi
end

-- How bad an approach is: hard turns, speed, and anything lower than the woods around the clearing.
local SAMPLES = 13
local function cost(p: Plan): number
	local step = p.flight / SAMPLES
	local turning = math.abs(p.turn) * 1.5 / (L.FlareTime * L.FlareTurn) -- radians per second in the flare
	local low, fast = 0, 0
	local last, lastYaw = p.from, heading(p.fromSpeed)
	for i = 1, SAMPLES do
		local here = plannedPoint(p, i * step)
		local yaw = heading(here - last)
		turning = math.max(turning, math.abs(shortest(yaw - lastYaw)) / step)
		fast = math.max(fast, (here - last).Magnitude / step)
		local away = ((here - p.home.Position) * FLAT).Magnitude
		low = math.max(low, L.TreeTop * math.clamp((away - L.ClearRadius) / L.TreeEdge, 0, 1) - (here.Y - p.home.Position.Y))
		last, lastYaw = here, yaw
	end
	return turning + low * 0.4 + math.max(0, fast - L.DiveSpeed) * 0.04 + math.abs(p.turn) * 0.15
end

local function planFor(home: CFrame, goal: CFrame, began: number, flight: number): Plan
	local known = plans[began]
	if known and known.goal == goal and known.home == home then return known end
	local function sky(t: number): Vector3
		return skyPoint(home, t)
	end
	local from, fromSpeed = sky(began), slope(sky, began, 0.05)
	local fromPush = (sky(began + 0.1) - from * 2 + sky(began - 0.1)) / 0.01
	local goalYaw = heading(goal.LookVector)
	local best: Plan? = nil
	local least = math.huge
	-- it keeps turning the way it circles and spirals in: try the flare from all around the landing place,
	-- flying straight at it or still partly past it
	for i = 1, L.Sides do
		local inward = CFrame.Angles(0, 2 * math.pi * i / L.Sides, 0)
		for past = 0, 3 do
			local yaw = heading(inward.LookVector) - past * L.SpiralStep
			local along = CFrame.Angles(0, yaw, 0).LookVector
			local plan: Plan = {
				home = home, goal = goal, began = began, flight = flight, from = from, fromSpeed = fromSpeed, fromPush = fromPush,
				gate = goal.Position - inward.LookVector * L.ApproachBack + Vector3.yAxis * L.ApproachHeight,
				gateSpeed = along * L.ApproachSpeed - Vector3.yAxis * L.ApproachSink,
				gatePush = Vector3.yAxis * L.PullUp,
				turn = shortest(goalYaw - yaw),
				touchSpeed = goal.LookVector * L.TouchSpeed - Vector3.yAxis * L.TouchSink,
			}
			local c = cost(plan)
			if c < least then
				best, least = plan, c
			end
		end
	end
	if planned > 20 then
		plans, planned = {}, 0
	end
	planned += 1
	plans[began] = best :: Plan
	return best :: Plan
end

-- Where the body points: along its way, leaning into the turn as hard as the turn asks for.
local function attitude(point: (number) -> Vector3, t: number): (number, number, number)
	local v = slope(point, t, 0.05)
	local flat = (v * FLAT).Magnitude
	local before, after = slope(point, t - 0.18, 0.05), slope(point, t + 0.18, 0.05)
	local bank = 0
	if (before * FLAT).Magnitude > 1 and (after * FLAT).Magnitude > 1 then
		local rate = shortest(heading(after) - heading(before)) / 0.36
		bank = math.clamp(math.atan(flat * rate / L.BankGravity), -L.Bank, L.Bank) * smooth(flat / (L.Speed * 0.6))
	end
	return heading(v), math.clamp(math.atan2(v.Y, math.max(flat, 0.01)) * L.PitchShare, -L.MaxPitch, L.MaxPitch), bank
end

local function pose(position: Vector3, yaw: number, pitch: number, bank: number): CFrame
	return CFrame.new(position) * CFrame.Angles(0, yaw, 0) * CFrame.Angles(pitch, 0, 0) * CFrame.Angles(0, 0, bank)
end

-- t = seconds since the server's take-off
function LandingPath.sky(home: CFrame, t: number): CFrame
	if t <= L.Crouch then return home end
	local yaw, pitch, bank = attitude(function(at: number): Vector3
		return skyPoint(home, at)
	end, t)
	local off = smooth((t - L.Crouch) / L.LeapTurn)
	local rest = heading(home.LookVector)
	return pose(skyPoint(home, t), rest + shortest(yaw - rest) * off, pitch * off, bank * off)
end

-- left = seconds until the feet touch; began = seconds after take-off at which the dive started
function LandingPath.dive(home: CFrame, goal: CFrame, began: number, left: number): CFrame
	local late = math.max(0, L.DiveFrom - began) -- it finishes its leap first
	began += late
	local dive = L.Dive - late
	if left > dive then return LandingPath.sky(home, began - (left - dive)) end
	local flight = dive - L.FlareTime
	local p = planFor(home, goal, began, flight)
	local s = math.clamp(dive - left, 0, dive)
	local function point(at: number): Vector3
		return if at < 0 then skyPoint(home, began + at) else plannedPoint(p, at)
	end
	-- while it dives it does not know the flare yet: looking ahead goes straight on
	local function diving(at: number): Vector3
		return if at > flight then p.gate + p.gateSpeed * (at - flight) else point(at)
	end
	local rest = heading(goal.LookVector)
	local yaw, pitch, bank = 0, 0, 0
	if s < flight then
		yaw, pitch, bank = attitude(diving, s)
		if s < L.RollIn then -- the circle's bank becomes the dive's
			local _, _, circling = attitude(function(at: number): Vector3
				return skyPoint(home, began + at)
			end, s)
			bank = circling + (bank - circling) * smooth(s / L.RollIn)
		end
		bank *= 1 - smooth((s - flight + L.RollOut) / L.RollOut) -- wings level before the flare
	else
		local flare = s - flight
		local _, gatePitch = attitude(diving, flight)
		yaw = rest - p.turn * (1 - smooth(flare / (L.FlareTime * L.FlareTurn)))
		pitch = gatePitch
	end
	-- the flare: chest up, wings against the air, level again as the feet touch
	pitch += (L.Flare - pitch) * smooth((s - flight + L.FlareEarly) / L.FlareRaise)
	pitch *= 1 - smooth((L.LevelTime - left) / L.LevelTime)
	return pose(point(s), yaw, pitch, bank)
end

return table.freeze(LandingPath)
