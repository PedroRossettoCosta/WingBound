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

-- Seconds of flight behind it. The leap starts slowly and has caught up with the circle's time at LeapJoin.
local function flown(t: number): number
	if t <= L.Crouch then return 0 end
	local since, ease = math.max(t, L.LeapJoin) - L.CircleFrom, L.CircleEase
	local s = since * since / (since + ease)
	if t >= L.LeapJoin then return s end
	local v = 1 - (ease / (since + ease)) ^ 2
	local a = 2 * ease * ease / (since + ease) ^ 3
	local long = L.LeapJoin - L.Crouch
	local u = (t - L.Crouch) / long
	local u3 = u * u * u
	local u4, u5 = u3 * u, u3 * u * u
	return L.LeapSpeed * long * (u - 6 * u3 + 8 * u4 - 3 * u5)
		+ s * (10 * u3 - 15 * u4 + 6 * u5) + v * long * (-4 * u3 + 7 * u4 - 3 * u5) + a * long * long * (u3 - 2 * u4 + u5) / 2
end

local function skyPoint(home: CFrame, t: number): Vector3
	local s = flown(t)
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

-- The scene (docs/animation/landing-scene.md): off the circle, past the player, up over the clearing, down to the feet.
type Knot = { at: number, p: Vector3, v: Vector3, a: Vector3 } -- at = seconds after leaving the circle
type Plan = {
	home: CFrame, goal: CFrame, began: number,
	flight: number, -- seconds from the circle to the flare
	knots: { Knot }, -- circle, pass, top, gate (where the flare begins), feet on the ground
}
local plans: { [number]: Plan } = {} -- by `began`; only a memory, so it is not worked out again every frame
local planned = 0

local function plannedPoint(p: Plan, s: number): Vector3
	local knots = p.knots
	for i = 1, #knots - 1 do
		local from, to = knots[i], knots[i + 1]
		if s < to.at or i == #knots - 1 then
			s = math.min(s, to.at)
			return curve(from.p, from.v, from.a, to.p, to.v, to.a, to.at - from.at, s - from.at)
		end
	end
	return p.goal.Position
end

local function heading(v: Vector3): number
	return math.atan2(-v.X, -v.Z)
end

local function shortest(angle: number): number
	return (angle + math.pi) % (2 * math.pi) - math.pi
end

-- The pushes at the inner knots for the smoothest flight (no jump in how the push changes); those at both ends are given.
local function settle(knots: { Knot })
	local n = #knots
	local weight: { number }, want: { Vector3 }, link: { number } = {}, {}, {}
	for i = 2, n - 1 do
		local from, here, to = knots[i - 1], knots[i], knots[i + 1]
		local h, l = here.at - from.at, to.at - here.at
		local w = 9 / h + 9 / l
		local b = (to.p - here.p) * (60 / l ^ 3) - (here.v * 36 + to.v * 24) / (l * l)
			- (here.p - from.p) * (60 / h ^ 3) + (from.v * 24 + here.v * 36) / (h * h)
		if i == 2 then
			b += from.a * (3 / h)
		else
			local k = 3 / h / weight[i - 1]
			w -= k * link[i - 1]
			b += want[i - 1] * k
		end
		if i == n - 1 then b += to.a * (3 / l) end
		weight[i], want[i], link[i] = w, b, 3 / l
	end
	for i = n - 1, 2, -1 do
		local after = if i < n - 1 then knots[i + 1].a * link[i] else Vector3.zero
		knots[i].a = (want[i] + after) / weight[i]
	end
end

-- How bad a flight is: hard turns and rolls, hard pushes, speed, a wing close to the player, and anything lower than
-- the woods around the clearing.
local SAMPLES = 44
local function inTrees(home: CFrame, at: Vector3): number -- studs below the tree tops that may stand there
	local away = ((at - home.Position) * FLAT).Magnitude
	return L.TreeTop * math.clamp((away - L.ClearRadius) / L.TreeEdge, 0, 1) - (at.Y - home.Position.Y)
end

local function cost(p: Plan, least: number): number
	local step = p.flight / SAMPLES
	local player = p.goal.Position + p.goal.LookVector * L.PlayerAt + Vector3.yAxis * 3
	local turning, rolling, low, fast, push, near = 0, 0, 0, 0, 0, 0
	local places: { Vector3 }, ways: { Vector3 }, turns: { number } = {}, {}, {} -- turns: radians per second at each sample
	local last, lastWay = p.knots[1].p, p.knots[1].v * step
	for i = 1, SAMPLES do
		local here = plannedPoint(p, i * step)
		local way = here - last
		places[i], ways[i] = here, way
		turns[i] = shortest(heading(way) - heading(lastWay)) / step
		turning = math.max(turning, math.abs(turns[i]))
		fast = math.max(fast, way.Magnitude / step)
		push = math.max(push, (way - lastWay).Magnitude / (step * step))
		last, lastWay = here, way
	end
	-- every part only adds up: worse than the best one already, so the rest is not worth working out
	local known = turning + math.max(0, fast - L.DiveSpeed) * 0.12 + push * 0.012
	if known >= least then return known end
	-- it rolls as softly as in `attitude`, so the wings are where they will really be
	local wide = math.max(1, math.floor(L.BankLook / step + 0.5))
	local lastBank: number? = nil
	for i = 1, SAMPLES do
		local rate = 0
		for j = i - wide, i + wide do
			rate += turns[math.clamp(j, 1, SAMPLES)] / (2 * wide + 1)
		end
		local flat = (ways[i] * FLAT).Magnitude / step
		local bank = math.clamp(math.atan(flat * rate / L.BankGravity), -L.Bank, L.Bank)
		if lastBank then rolling = math.max(rolling, math.abs(bank - lastBank) / step) end
		lastBank = bank
		local body = places[i] + Vector3.yAxis * 3.3
		local flying = CFrame.Angles(0, heading(ways[i]), 0)
		local wing = flying * CFrame.Angles(0, 0, bank) * Vector3.new(L.WingLong, 0, 0)
		-- for the trees each wing counts at its full reach and its lowest, as it may roll a little less or more
		local reach, drop = flying * Vector3.new(L.WingLong, 0, 0), Vector3.yAxis * math.abs(wing.Y)
		low = math.max(low, inTrees(p.home, places[i]),
			inTrees(p.home, body + reach - drop * (if wing.Y < 0 then 1 else 0)), inTrees(p.home, body - reach - drop * (if wing.Y > 0 then 1 else 0)))
		near = math.max(near, L.WingRoom - math.min((body + wing - player).Magnitude, (body - wing - player).Magnitude))
	end
	return turning + rolling * 0.35 + low * 1.5 + near * 0.6 + math.max(0, fast - L.DiveSpeed) * 0.12 + push * 0.012
end

local function planFor(home: CFrame, goal: CFrame, began: number, flight: number): Plan
	local known = plans[began]
	if known and known.goal == goal and known.home == home then return known end
	local function sky(t: number): Vector3
		return skyPoint(home, t)
	end
	local from, fromSpeed = sky(began), slope(sky, began, 0.05)
	local fromPush = (sky(began + 0.1) - from * 2 + sky(began - 0.1)) / 0.01
	local look, up = goal.LookVector, Vector3.yAxis
	local side = goal.RightVector
	local player = goal.Position + look * L.PlayerAt
	local touchSpeed = look * L.TouchSpeed - up * L.TouchSink
	local passes = flight + L.FlareTime - L.PassAt -- seconds from the circle to the pass and to the top
	local tops = flight + L.FlareTime - L.TopAt
	local best: Plan? = nil
	local least = math.huge
	-- it passes the player on the side of the landing place, some way round, and turns back at the top to either side
	for i = -L.PassWays, L.PassWays do
		local around = i / L.PassWays * L.PassSpread
		local out = side * math.sin(around) - look * math.cos(around) -- from the player to the pass
		for _, speed in L.PassSpeeds do
			for _, way in { -1, 1 } do
				for _, round in { -1, 1 } do
					local touch: Knot = { at = flight + L.FlareTime, p = goal.Position, v = touchSpeed, a = Vector3.zero }
					local knots: { Knot } = { { at = 0, p = from, v = fromSpeed, a = fromPush } }
					if passes > L.PassLeast then
						table.insert(knots, {
							at = passes, p = player + out * L.PassOut + up * L.PassHeight,
							v = out:Cross(up) * (way * speed), a = Vector3.zero, -- straight across: here it is closest
						})
					end
					table.insert(knots, { at = tops, p = goal.Position - look * L.TopBack + up * L.TopHeight, v = side * (round * L.TopSpeed), a = Vector3.zero })
					table.insert(knots, { at = flight, p = goal.Position - look * L.ApproachBack + up * L.ApproachHeight, v = look * L.ApproachSpeed - up * L.ApproachSink, a = Vector3.zero })
					table.insert(knots, touch)
					settle(knots)
					local plan: Plan = { home = home, goal = goal, began = began, flight = flight, knots = knots }
					local c = cost(plan, least)
					if c < least then
						best, least = plan, c
					end
				end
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
	local before, after = slope(point, t - L.BankLook, 0.05), slope(point, t + L.BankLook, 0.05)
	local bank = 0
	if (before * FLAT).Magnitude > 1 and (after * FLAT).Magnitude > 1 then
		local rate = shortest(heading(after) - heading(before)) / (2 * L.BankLook)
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
	-- the legs have thrown its chest up already: half of the climb is there at once, the rest when the tail has room
	local lifted = 0.5 * smooth((t - L.Crouch) / 0.3) + 0.5 * smooth((t - L.Crouch) / L.LeapPitch)
	local rest = heading(home.LookVector)
	local flying = pose(skyPoint(home, t), rest + shortest(yaw - rest) * off, pitch * lifted, bank * off)
	-- at first it leans around its body, not around the ground below it: else the lifting nose throws it backwards
	local middle = Vector3.yAxis * L.LeapMiddle * (1 - smooth((t - L.LeapJoin * 0.4) / (L.LeapJoin * 0.6)))
	return flying + (middle - flying:VectorToWorldSpace(middle))
end

-- left = seconds until the feet touch; began = seconds after take-off at which the dive started
function LandingPath.dive(home: CFrame, goal: CFrame, began: number, left: number): CFrame
	local late = math.max(0, L.DiveFrom - began) -- it finishes its leap first
	began += late
	local dive = L.Dive - late
	if left > dive then return LandingPath.sky(home, began - (left - dive)) end
	local flight = dive - L.FlareTime
	local p = planFor(home, goal, began, flight)
	local gate = p.knots[#p.knots - 1]
	local s = math.clamp(dive - left, 0, dive)
	local function point(at: number): Vector3
		return if at < 0 then skyPoint(home, began + at) else plannedPoint(p, at)
	end
	-- while it dives it does not know the flare yet: looking ahead goes straight on
	local function diving(at: number): Vector3
		return if at > flight then gate.p + gate.v * (at - flight) else point(at)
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
		-- down from the top it goes straight for the landing place, however steep
		yaw += shortest(rest - yaw) * smooth((L.TopAt - 0.1 - left) / 0.8)
	else
		local _, gatePitch = attitude(diving, flight)
		yaw = rest
		pitch = gatePitch
	end
	-- the flare: chest up, wings against the air, level again as the feet touch
	pitch += (L.Flare - pitch) * smooth((s - flight + L.FlareEarly) / L.FlareRaise)
	pitch *= 1 - smooth((L.LevelTime - left) / L.LevelTime)
	return pose(point(s), yaw, pitch, bank)
end

return table.freeze(LandingPath)
