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

type Search = {
	home: CFrame, goal: CFrame, began: number, flight: number, step: number, player: Vector3,
	from: Vector3, fromSpeed: Vector3, fromPush: Vector3, passes: boolean, count: number,
	same: { Vector3 }, byPass: { number }, bySpeed: { number }, byRound: { Vector3 }, -- see begin
	shared: { Vector3 }, group: number, -- see glance
	rough: { [number]: number }, best: { number }, next: number, least: number, chosen: number?, plan: Plan?, opened: boolean?,
}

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
local SAMPLES, GLANCE = 44, 5 -- places looked at on a flight; at a glance only every so many
local function inTrees(home: CFrame, at: Vector3): number -- studs below the tree tops that may stand there
	local away = ((at - home.Position) * FLAT).Magnitude
	return L.TreeTop * math.clamp((away - L.ClearRadius) / L.TreeEdge, 0, 1) - (at.Y - home.Position.Y)
end

local function cost(q: Search, points: { Vector3 }, least: number): number
	local step, player = q.step, q.player
	local turning, rolling, low, fast, push, near = 0, 0, 0, 0, 0, 0
	local ways: { Vector3 }, turns: { number } = {}, {} -- turns: radians per second at each sample
	local last, lastWay = q.from, q.fromSpeed * step
	local lastHeading = heading(lastWay)
	for i = 1, SAMPLES do
		local here = points[i]
		local way = here - last
		ways[i] = way
		local now = heading(way)
		turns[i] = shortest(now - lastHeading) / step
		turning = math.max(turning, math.abs(turns[i]))
		fast = math.max(fast, way.Magnitude / step)
		push = math.max(push, (way - lastWay).Magnitude / (step * step))
		last, lastWay, lastHeading = here, way, now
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
		local body = points[i] + Vector3.yAxis * 3.3
		local flying = CFrame.Angles(0, heading(ways[i]), 0)
		local wing = flying * CFrame.Angles(0, 0, bank) * Vector3.new(L.WingLong, 0, 0)
		-- for the trees each wing counts at its full reach and its lowest, as it may roll a little less or more
		local reach, drop = flying * Vector3.new(L.WingLong, 0, 0), Vector3.yAxis * math.abs(wing.Y)
		low = math.max(low, inTrees(q.home, points[i]),
			inTrees(q.home, body + reach - drop * (if wing.Y < 0 then 1 else 0)), inTrees(q.home, body - reach - drop * (if wing.Y > 0 then 1 else 0)))
		near = math.max(near, L.WingRoom - math.min((body + wing - player).Magnitude, (body - wing - player).Magnitude))
	end
	return turning + rolling * 0.35 + low * 1.5 + near * 0.6 + math.max(0, fast - L.DiveSpeed) * 0.12 + push * 0.012
end

-- The ways to fly it: past the player on the side of the landing place, some way round, and back at the top to either side.
local function wayOf(q: Search, n: number): (Vector3, Vector3, number)
	local round = if n % 2 == 0 then -1 else 1
	local rest = n // 2
	local way = if rest % 2 == 0 then -1 else 1
	rest //= 2
	local speed = L.PassSpeeds[rest % #L.PassSpeeds + 1]
	local around = (rest // #L.PassSpeeds - L.PassWays) / L.PassWays * L.PassSpread
	local look, up = q.goal.LookVector, Vector3.yAxis
	local out = q.goal.RightVector * math.sin(around) - look * math.cos(around) -- from the player to the pass
	-- straight across: at the pass it is closest
	return q.goal.Position + look * L.PlayerAt + out * L.PassOut + up * L.PassHeight, out:Cross(up) * (way * speed), round
end

local function planOf(q: Search, passAt: Vector3, passSpeed: Vector3, topSpeed: Vector3, share: number): Plan
	-- share = 1: a whole flight. 0: only what the pass and the turn at the top add to one, all else zero
	local goal, look, up = q.goal, q.goal.LookVector, Vector3.yAxis
	local flight, long = q.flight, q.flight + L.FlareTime
	local knots: { Knot } = { { at = 0, p = q.from * share, v = q.fromSpeed * share, a = q.fromPush * share } }
	if q.passes then
		table.insert(knots, { at = long - L.PassAt, p = passAt, v = passSpeed, a = Vector3.zero })
	end
	table.insert(knots, { at = long - L.TopAt, p = (goal.Position - look * L.TopBack + up * L.TopHeight) * share, v = topSpeed, a = Vector3.zero })
	table.insert(knots, { at = flight, p = (goal.Position - look * L.ApproachBack + up * L.ApproachHeight) * share,
		v = (look * L.ApproachSpeed - up * L.ApproachSink) * share, a = Vector3.zero })
	table.insert(knots, { at = long, p = goal.Position * share, v = (look * L.TouchSpeed - up * L.TouchSink) * share, a = Vector3.zero })
	settle(knots)
	return { home = q.home, goal = goal, began = q.began, flight = flight, knots = knots }
end

-- A flight is a sum: one that is the same for all, plus so much of the pass, its speed and the turn at the top.
-- So these four are worked out once, and a place on any of the flights is only a sum.
local function begin(home: CFrame, goal: CFrame, began: number, flight: number): Search
	local function sky(t: number): Vector3
		return skyPoint(home, t)
	end
	local from = sky(began)
	local q: Search = {
		home = home, goal = goal, began = began, flight = flight, step = flight / SAMPLES,
		player = goal.Position + goal.LookVector * L.PlayerAt + Vector3.yAxis * 3,
		from = from, fromSpeed = slope(sky, began, 0.05), fromPush = (sky(began + 0.1) - from * 2 + sky(began - 0.1)) / 0.01,
		passes = flight + L.FlareTime - L.PassAt > L.PassLeast, count = 0,
		same = {}, byPass = {}, bySpeed = {}, byRound = {},
		shared = {}, group = -1,
		rough = {}, best = {}, next = 0, least = math.huge, plan = nil,
	}
	q.count = if q.passes then (2 * L.PassWays + 1) * #L.PassSpeeds * 4 else 2
	local zero, one = Vector3.zero, Vector3.xAxis
	local same, byPass = planOf(q, zero, zero, zero, 1), planOf(q, one, zero, zero, 0)
	local bySpeed, byRound = planOf(q, zero, one, zero, 0), planOf(q, zero, zero, goal.RightVector * L.TopSpeed, 0)
	for i = 1, SAMPLES do
		local s = i * q.step
		q.same[i], q.byRound[i] = plannedPoint(same, s), plannedPoint(byRound, s)
		q.byPass[i], q.bySpeed[i] = plannedPoint(byPass, s).X, plannedPoint(bySpeed, s).X
	end
	return q
end

-- A quick look at one flight with a few of the samples: hard turns, speed and the woods.
local function glance(q: Search, n: number): number
	local passAt, passSpeed, round = wayOf(q, n)
	local group = n // (4 * #L.PassSpeeds) -- these all pass at the same place
	local shared = q.shared
	if q.group ~= group then
		q.group = group
		for i = GLANCE, SAMPLES, GLANCE do
			shared[i] = q.same[i] + passAt * q.byPass[i]
		end
	end
	local step, edge = q.step * GLANCE, L.WingLong * 0.8 - L.ClearRadius
	local last, lastWay = q.from, q.fromSpeed * step
	local turning, fast, push, low = 0, 0, 0, 0
	local middle, treeTop, treeEdge = q.home.Position, L.TreeTop, L.TreeEdge
	local bySpeed, byRound = q.bySpeed, q.byRound
	for i = GLANCE, SAMPLES, GLANCE do
		local here = shared[i] + passSpeed * bySpeed[i] + byRound[i] * round
		local way = here - last
		turning = math.max(turning, math.abs(math.atan2(way:Cross(lastWay).Y, (way * FLAT):Dot(lastWay))))
		fast = math.max(fast, way.Magnitude)
		push = math.max(push, (way - lastWay).Magnitude)
		local off = here - middle
		if off.Y < treeTop then
			low = math.max(low, treeTop * math.min(((off * FLAT).Magnitude + edge) / treeEdge, 1) - off.Y)
		end
		last, lastWay = here, way
	end
	return turning / step + low * 0.15 + math.max(0, fast / step - L.DiveSpeed * 0.9) * 0.12 + push / (step * step) * 0.02
end

-- How far a wing reaches into the player's room. That can only happen at the pass, where place and speed are known, so
-- only the bank is missing. Costs more than a glance: only for flights that would be among the best.
local function brush(q: Search, n: number): number
	if not q.passes then return 0 end
	local passAt, passSpeed, round = wayOf(q, n)
	local wide = math.max(1, math.floor(L.BankLook / q.step + 0.5))
	local middle = math.floor((q.flight + L.FlareTime - L.PassAt) / q.step + 0.5)
	local function way(i: number): Vector3 -- from the sample before to this one
		i = math.clamp(i, 2, SAMPLES)
		local j = i - 1
		return q.same[i] - q.same[j] + passAt * (q.byPass[i] - q.byPass[j]) + passSpeed * (q.bySpeed[i] - q.bySpeed[j]) + (q.byRound[i] - q.byRound[j]) * round
	end
	local rate = shortest(heading(way(middle + wide)) - heading(way(middle - wide))) / (2 * wide * q.step)
	local bank = math.clamp(math.atan(passSpeed.Magnitude * rate / L.BankGravity), -L.Bank, L.Bank)
	local wing = (passSpeed.Unit:Cross(Vector3.yAxis) * math.cos(bank) + Vector3.yAxis * math.sin(bank)) * L.WingLong
	local off = passAt + Vector3.yAxis * 3.3 - q.player
	return math.max(0, L.WingRoom - math.min((off + wing).Magnitude, (off - wing).Magnitude))
end

-- One slice of the search. true = the flight is chosen.
local function work(q: Search): boolean
	if q.plan then return true end
	if q.next < q.count then
		-- all of them at a glance; the best few are kept in order
		for _ = 1, L.GlancesASlice do
			local n = q.next
			if n >= q.count then break end
			q.next += 1
			local c = glance(q, n)
			local best = q.best
			if #best < L.FullChecks or c < q.rough[best[#best]] then c += brush(q, n) * 0.6 end
			if #best < L.FullChecks or c < q.rough[best[#best]] then
				q.rough[n] = c
				local at = math.min(#best + 1, L.FullChecks) -- a full list loses its last one
				while at > 1 and c < q.rough[best[at - 1]] do
					best[at] = best[at - 1]
					at -= 1
				end
				best[at] = n
			end
		end
		return false
	end
	local chosen = q.chosen
	for _ = 1, L.ChecksASlice do
		local n = q.best[q.next - q.count + 1]
		if not n then break end
		q.next += 1
		local passAt, passSpeed, round = wayOf(q, n)
		local points: { Vector3 } = {}
		for i = 1, SAMPLES do
			points[i] = q.same[i] + passAt * q.byPass[i] + passSpeed * q.bySpeed[i] + q.byRound[i] * round
		end
		local c = cost(q, points, q.least)
		if c < q.least then
			q.least, chosen = c, n
		end
	end
	q.chosen = chosen
	if q.next - q.count < #q.best then return false end
	local passAt, passSpeed, round = wayOf(q, chosen or 0)
	q.plan = planOf(q, passAt, passSpeed, q.goal.RightVector * (round * L.TopSpeed), 1)
	return true
end

-- The last few searches: the same dive is asked for every frame, and several dragons may land at once.
local searches: { Search } = {}
local newest = 0
local function searchFor(home: CFrame, goal: CFrame, began: number, flight: number): Search
	for _, q in searches do
		if q.began == began and q.goal == goal and q.home == home then return q end
	end
	local q = begin(home, goal, began, flight)
	newest = newest % L.PlansKept + 1
	searches[newest] = q
	return q
end

local function planFor(home: CFrame, goal: CFrame, began: number, flight: number): Plan
	local q = searchFor(home, goal, began, flight)
	while not work(q) do end
	return q.plan :: Plan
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

-- The pose while it still leaps, t seconds after the take-off, also for a dive that begins that early. From LeapJoin on it changes nothing.
local function leaping(home: CFrame, t: number, position: Vector3, yaw: number, pitch: number, bank: number): CFrame
	local off, rest = smooth((t - L.Crouch) / L.LeapTurn), heading(home.LookVector)
	-- the legs have thrown its chest up already: half of the climb is there at once, the rest when the tail has room
	local lifted = 0.5 * smooth((t - L.Crouch) / 0.3) + 0.5 * smooth((t - L.Crouch) / L.LeapPitch)
	local flying = pose(position, rest + shortest(yaw - rest) * off, pitch * lifted, bank * off)
	-- it leans around its body, not around the ground below it: else the lifting nose throws it backwards
	local middle = Vector3.yAxis * L.LeapMiddle * (1 - smooth((t - L.LeapJoin * 0.4) / (L.LeapJoin * 0.6)))
	-- the sideways part ends early: the search of a dive does not know it
	local upright = flying.Rotation * CFrame.Angles(0, 0, -bank * off * smooth((t - L.LeapRoll) / L.LeapRoll))
	return flying + (middle - upright:VectorToWorldSpace(middle))
end

-- t = seconds since the server's take-off
function LandingPath.sky(home: CFrame, t: number): CFrame
	if t <= L.Crouch then return home end
	local yaw, pitch, bank = attitude(function(at: number): Vector3
		return skyPoint(home, at)
	end, t)
	return leaping(home, t, skyPoint(home, t), yaw, pitch, bank)
end

-- left = seconds until the feet touch; began = seconds after take-off at which the dive started
-- when the dive really begins, and how long it takes until the feet touch
local function shorter(began: number): (number, number)
	local late = math.max(0, L.DiveFrom - began) -- it finishes its leap first
	return began + late, L.Dive - late
end

-- Chooses the flight of a dive before it is flown, a slice each call. true = ready. Not needed for the right answer,
-- but without it the first call of `dive` does the whole search at once.
function LandingPath.prepare(home: CFrame, goal: CFrame, began: number): boolean
	local from, dive = shorter(began)
	local q = searchFor(home, goal, from, dive - L.FlareTime)
	if not q.opened and not q.plan then
		q.opened = true -- laying out the search was this call's slice
		return false
	end
	return work(q)
end

function LandingPath.dive(home: CFrame, goal: CFrame, began: number, left: number): CFrame
	local dive
	began, dive = shorter(began)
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
	return leaping(home, began + s, point(s), yaw, pitch, bank)
end

return table.freeze(LandingPath)
