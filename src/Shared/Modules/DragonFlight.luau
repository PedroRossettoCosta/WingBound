--!strict
-- T-084. How a whole dragon moves in the air, wild or ridden (48-bone skeleton, docs/dragon-v3-plan.md). Owner: Rook.
-- DragonRig measures the flight, this module answers with joint turns. What the numbers are based on: docs/animation/dragon-flight.md.
--
-- A turn is given around the dragon's own axes (X right, Y up, -Z forward), on top of the RESTING pose, in the frame
-- of the joint before it. L and R are the dragon's own left and right. Leave out what stays at rest.
--
-- Inside, every segment first gets its whole turn against its anchor (root, chest or hips). The turn of a joint is the
-- difference to the segment before it. Elevations are wanted angles above the horizon, so one table fits all bodies.

local ConfigDragon = require(script.Parent.Parent:WaitForChild("ConfigDragon"))
local FLY = ConfigDragon.Fly
local DragonFlight = {}

export type Body = {
	id: string, -- "Red", ...
	size: number, -- DragonScale: about 0.85 to 1.24
	at: { [string]: Vector3 }, -- resting place of every joint, measured from the root on the ground between the feet
	grow: number?, -- giants: how many times larger than the dragon this flight was made on
}
export type Air = {
	time: number, dt: number,
	since: number, -- seconds since it left the ground
	left: number, -- seconds until the touch-down, math.huge when nobody knows
	velocity: Vector3, -- of the root in the world, smoothed, studs per second
	speed: number, climb: number, -- length of it, and its upward part
	turn: number, -- radians per second, + = to its left
	push: number, -- how fast the speed grows, studs per second per second
	yaw: number, pitch: number, roll: number, -- how the root itself is turned now (+ nose up, + right side up)
	gaze: Vector3?, -- the point it looks at, measured from the root and turned with it (-Z ahead); nil = nothing special
}
type Soft = { x: number, v: number } -- a value that follows its goal without a jolt
type Finger = { base: string, tip: string, close: CFrame, closeAxis: Vector3, closeBy: number, liftAxis: Vector3, late: number, share: number }
type Wing = { side: number, name: string, arm: number, fore: number, hand: number, fingers: { Finger } }
type Leg = { name: string, front: boolean, late: number }
export type State = {
	body: Body, beats: number,
	phase: number, -- 0 = wings up, half a turn (pi) = wings down
	hz: number, deep: number, -- beats per second and depth of this body
	flown: boolean, -- its root pitches and banks by itself (a wild dragon); a ridden root stays level
	diving: number, -- seconds since a ridden dive began, 0 = none
	sailing: boolean, turnover: number, -- beats or seconds left before it changes between beating and sailing
	high: number, -- studs climbed since the leap
	soft: { [string]: Soft },
	left: number, shown: { [string]: number }, ground: number, -- see carried; ground: last known, seen from the root
	trailYaw: { number }, trailPitch: { number }, -- where each tail segment still points
	wings: { Wing }, legs: { Leg },
	neck: { string }, neckUp: { number }, neckLong: { number },
	tail: { string }, tailDown: { number }, tailEnd: Vector3, -- tailEnd: from the last joint to the tip
}

local rad, sin, cos = math.rad, math.sin, math.cos
local TAU = 2 * math.pi

local function smooth(k: number): number
	k = math.clamp(k, 0, 1)
	return k * k * (3 - 2 * k)
end

local function mix(a: number, b: number, k: number): number
	return a + (b - a) * k
end

local function wrap(angle: number): number
	return (angle + math.pi) % TAU - math.pi
end

-- Critically damped spring, exact for any dt: fast is about 2 / seconds it takes.
local function follow(state: State, name: string, goal: number, fast: number, dt: number): number
	local s = state.soft[name]
	if not s then
		s = { x = goal, v = 0 }
		state.soft[name] = s
	end
	local off = s.x - goal
	local k = (s.v + fast * off) * dt
	local fade = math.exp(-fast * dt)
	s.x = goal + (off + k) * fade
	s.v = (s.v - fast * k) * fade
	return s.x
end

-- A value that hangs on the seconds left until the touch-down. Those may jump, when a landing is asked for close to
-- the ground or broken off: then it goes on from where it was and the difference dies away. Without a jump it is `goal`.
local function carried(state: State, name: string, goal: number, jumped: boolean, dt: number): number
	local s = state.soft[name]
	if not s then
		s = { x = 0, v = 0 } -- x: how far it still is from the goal
		state.soft[name] = s
	end
	if jumped then
		s.x, s.v = (state.shown[name] or goal) - goal, 0
	elseif s.x ~= 0 then
		local k = (s.v + FLY.CarryOver * s.x) * dt
		local fade = math.exp(-FLY.CarryOver * dt)
		s.x, s.v = (s.x + k) * fade, (s.v - FLY.CarryOver * k) * fade
		if math.abs(s.x) < 1e-4 then s.x, s.v = 0, 0 end
	end
	state.shown[name] = goal + s.x
	return goal + s.x
end

-- never much more than `top`, reached softly
local function under(angle: number, top: number): number
	local over = angle - top
	return if over > 0 then top + rad(12) * (1 - math.exp(-over / rad(12))) else angle
end

local function about(axis: Vector3, angle: number): CFrame
	local s = sin(angle / 2)
	return CFrame.new(0, 0, 0, axis.X * s, axis.Y * s, axis.Z * s, cos(angle / 2))
end

-- turn to the side (+ left), up (+), and roll (+ right side up)
local function turned(yaw: number, pitch: number, roll: number): CFrame
	return CFrame.Angles(0, yaw, 0) * CFrame.Angles(pitch, 0, 0) * CFrame.Angles(0, 0, roll)
end

function DragonFlight.new(body: Body): State
	local at = body.at
	local state: State = {
		body = body, beats = 0, phase = 0,
		hz = FLY.Beat * body.size ^ -FLY.BeatBySize, deep = body.size ^ FLY.DepthBySize,
		flown = false, diving = 0, sailing = false, turnover = FLY.BeatsInRow, high = 0, soft = {},
		left = math.huge, shown = {}, ground = 0,
		trailYaw = {}, trailPitch = {}, wings = {}, legs = {},
		neck = {}, neckUp = {}, neckLong = {}, tail = {}, tailDown = {}, tailEnd = Vector3.zAxis,
	}
	for _, side in { -1, 1 } do
		local name = if side < 0 then "WingL" else "WingR"
		local shoulder, elbow, wrist = at[name .. "_Shoulder"], at[name .. "_Forearm"], at[name .. "_Outer"]
		local lead = at[name .. "_Finger1_Tip"]
		if shoulder and elbow and wrist and lead then
			local function up(from: Vector3, to: Vector3): number
				local d = to - from
				return math.atan2(d.Y, math.max(d.X * side, 0.01))
			end
			local first, last = (lead - wrist).Unit, at[name .. "_Finger4_Tip"]
			-- upper side of the skin, for the billow
			local over = if last then first:Cross((last - wrist).Unit) else Vector3.yAxis
			over = if over.Magnitude > 0.01 then over.Unit else Vector3.yAxis
			if over.Y < 0 then over = -over end
			local fingers: { Finger } = {}
			for i = 1, 4 do
				local base, tip = name .. "_Finger" .. i, name .. "_Finger" .. i .. "_Tip"
				if at[base] and at[tip] then
					local along = (at[tip] - at[base]).Unit
					local close = along:Cross(first)
					local lift = along:Cross(over)
					table.insert(fingers, {
						base = base, tip = tip, close = CFrame.identity,
						closeAxis = if close.Magnitude > 0.01 then close.Unit else Vector3.yAxis,
						closeBy = math.atan2(close.Magnitude, along:Dot(first)),
						liftAxis = lift.Unit, late = 0.1 * (i - 1), share = 0.55 + 0.15 * i,
					})
				end
			end
			table.insert(state.wings, { side = side, name = name, arm = up(shoulder, elbow), fore = up(elbow, wrist), hand = up(wrist, lead), fingers = fingers })
		end
	end
	for i, name in { "LegFL", "LegFR", "LegBL", "LegBR" } do
		if at[name] then table.insert(state.legs, { name = name, front = i <= 2, late = if i % 2 == 0 then 0.25 else 0 }) end
	end
	local chain = { "Neck", "Neck2", "Neck3", "Head" }
	for i = 1, 3 do
		local from, to = at[chain[i]], at[chain[i + 1]]
		if from and to then
			local d = to - from
			table.insert(state.neck, chain[i])
			table.insert(state.neckUp, math.atan2(d.Y, -d.Z))
			table.insert(state.neckLong, d.Magnitude)
		end
	end
	local down = 0
	for i = 1, 6 do
		local from, to = at["Tail" .. i], at["Tail" .. (i + 1)]
		if from then
			if to then down = math.atan2(from.Y - to.Y, math.max(to.Z - from.Z, 0.01)) end
			table.insert(state.tail, "Tail" .. i)
			table.insert(state.tailDown, down)
		end
	end
	local last = #state.tail
	if last > 1 then state.tailEnd = (at["Tail" .. last] - at["Tail" .. (last - 1)]) * FLY.TailEnd end
	return state
end

-- 0 .. pi on the way down, pi .. 2 pi on the way up: down takes longer
local function stroke(phase: number): number
	local p = phase % TAU
	local down = TAU * FLY.DownShare
	return if p < down then math.pi * p / down else math.pi + math.pi * (p - down) / (TAU - down)
end

-- How far the wing is folded on its way up: closes at once, opens again before the top.
local function folding(phase: number): number
	local s = stroke(phase) - math.pi
	return if s > 0 then sin(math.min(s / 0.94, math.pi)) ^ 2 else 0
end

-- Height of a ridden dragon this long before its feet touch: the server lets it sink fast, then slower and slower.
local function riddenHeight(left: number, grow: number?): number
	local scale = if grow then math.sqrt(grow) else 1
	left *= scale
	local fast, ease = ConfigDragon.Climb * scale, ConfigDragon.ClimbEase / scale
	local slow = (fast - 0.5) / ease
	local late = math.log(1 + ease * slow / 0.5) / ease
	local height = if left > late then slow + fast * (left - late) else 0.5 * (math.exp(ease * left) - 1) / ease
	return height / (grow or 1)
end

function DragonFlight.pose(state: State, air: Air): { [string]: CFrame }
	local at, dt, first = state.body.at, air.dt, state.soft.brake == nil
	local turns: { [string]: CFrame } = {}
	local left = air.left
	state.high = math.max(0, state.high + air.climb * dt)
	local known = state.left
	local jumped = not first and left ~= known and (left == math.huge or known == math.huge or math.abs(known - dt - left) > FLY.CarryFrom)
	state.left = left
	local heaving = carried(state, "heaving", smooth(left / 0.35), jumped, dt)

	-- What kind of flight is this?
	if math.abs(air.pitch) > 0.04 or math.abs(air.roll) > 0.04 then state.flown = true end
	local level = follow(state, "level", if state.flown then 0 else 1, 6, dt) -- 1 = the body has to do all the leaning
	local slope = air.climb / math.max(air.speed, 10)
	local flare = smooth((FLY.FlareFrom - left) / FLY.FlareOver)
	local brake = follow(state, "brake", math.max(flare, smooth((-air.push - FLY.BrakeFrom) / FLY.BrakeOver) * smooth(air.speed / 12) * level), if flare > 0 then FLY.SnapOpen else 6, dt)
	local hover = follow(state, "hover", 1 - smooth((mix(air.speed, Vector3.new(air.velocity.X, 0, air.velocity.Z).Magnitude, level) - 4) / 16), 4, dt)
	-- a ridden dragon that sinks slowly is about to land, that is no dive
	local rushing = mix(1, smooth((air.speed - FLY.DiveSpeed[1]) / (FLY.DiveSpeed[2] - FLY.DiveSpeed[1])), level)
	-- A ridden root stays level and sinks at less than 25 degrees, so its dive is all pose: one short lift of the wings,
	-- then the tuck; they snap open when it levels out.
	local ridden = if state.flown then 0 else 1
	local stoop = smooth((-slope - FLY.StoopFrom) / FLY.StoopOver) * (1 - flare) * rushing
	if ridden == 1 and stoop > (if state.diving > 0 then 0.5 else 0.6) then state.diving += dt else state.diving = 0 end
	local diveGoal = smooth((-slope - FLY.DiveFrom) / FLY.DiveOver) * (1 - flare) * rushing
	if ridden == 1 then diveGoal = if state.diving > FLY.LiftTime * 0.6 then 1 else 0 end
	local dive = follow(state, "dive", diveGoal, if flare > 0 or (ridden == 1 and diveGoal == 0) then FLY.SnapOpen else FLY.TuckIn, dt)
	local tuck = dive * ridden
	local lift = follow(state, "lift", if state.diving > 0 and state.diving < FLY.LiftTime then 1 else 0, 14, dt)
	local climb = follow(state, "climb", smooth((slope - 0.08) / 0.35), 4, dt)
	local effort = follow(state, "effort", smooth(air.push / 25), 4, dt)
	local calm = slope < 0.12 and hover < 0.3 and brake < 0.3 and effort < 0.4 and air.since > 2.5
	local gliding = level > 0.5 and slope < -FLY.GlideFrom -- a ridden dragon that sinks a little just holds its wings out
	if state.sailing and (not calm or (state.turnover <= 0 and not gliding)) then
		state.sailing, state.turnover = false, FLY.BeatsInRow
	elseif not state.sailing and calm and (state.turnover <= 0 or gliding) then
		state.sailing, state.turnover = true, FLY.SailTime
	end
	local power = follow(state, "power", if (state.sailing or dive > 0.35 or state.diving > 0) and brake < 0.5 then 0 else 1, if brake > 0.3 then 7 else 3.5, dt)
	power = math.clamp(power, 0, 1)
	if first then state.phase = if air.since < 0.3 then 0 else FLY.DownShare * math.pi end -- the leap starts with the wings up

	-- the beat: a phase that only ever grows
	local step = dt * state.hz * (1 + FLY.HoverBeat * math.max(hover, brake) + FLY.ClimbBeat * climb) * mix(0.3, 1, power)
	state.phase += TAU * step
	state.beats += step * power
	state.turnover -= if state.sailing then dt else step
	local phase = state.phase
	local deep = state.deep * power
	-- a wave runs back through the body: every place does the same a little later
	local function wave(late: number): number
		return sin(stroke(phase - late))
	end

	-- Turning: the head goes first, the neck follows, then the trunk, the tail last.
	local turn = math.clamp(air.turn, -2.5, 2.5)
	local look = follow(state, "look", turn, 9, dt)
	local bend = follow(state, "bend", turn, 4.5, dt)
	local wantBank = math.clamp(math.atan(turn * math.max(air.speed, 6) / FLY.BankGravity), -rad(FLY.Bank), rad(FLY.Bank))
	local bank = follow(state, "bank", wantBank * (1 - brake) * smooth(left / 0.6), 4, dt)
	local bankSpeed = (state.soft.bank :: Soft).v
	-- a root that is already banked and pitched needs only what is missing
	bank = mix(air.roll, bank, level)
	local missingRoll = bank - air.roll
	local path = math.asin(math.clamp(slope, -0.95, 0.95))
	if path < 0 then path *= rushing end
	local trunkGoal = path * FLY.PathShare + rad(FLY.CruiseUp) * (1 - dive)
	trunkGoal = mix(trunkGoal, -rad(FLY.StoopDown), if state.diving > FLY.LiftTime * 0.6 then 1 else 0) + rad(FLY.LiftTrunk) * lift
	trunkGoal = mix(trunkGoal, rad(FLY.HoverUp), hover * (1 - flare))
	trunkGoal = mix(trunkGoal, rad(FLY.BrakeUp), brake)
	local trunk = follow(state, "trunk", trunkGoal, 5, dt)
	local missingPitch = mix(rad(FLY.CruiseUp) * (1 - dive), trunk - air.pitch, level) * carried(state, "pitching", smooth(left / 0.5), jumped, dt)
	trunk = air.pitch + missingPitch
	-- the rider leans with Body, so chest, hips and tail take a part of it
	local bodyPitch = missingPitch * mix(FLY.BodyShare, FLY.StoopBody, tuck)
	local restPitch = missingPitch - bodyPitch

	-- Trunk. The wings pull the chest up, the hips answer later.
	local rise = -cos(stroke(phase - FLY.LiftLate)) * deep
	-- it turns around a point close to the saddle, so the rider is hardly carried about
	local mid = Vector3.new(0, at.Body.Y, (at.Chest.Z + at.Hips.Z) / 2)
	mid = mid:Lerp(Vector3.new(0, ConfigDragon.TurnHeight[state.body.id] or mid.Y, -ConfigDragon.SeatForward), FLY.SeatHold) - at.Body
	local function trunkTurns(beat: number): (CFrame, CFrame)
		local whole = turned(0, bodyPitch + rad(FLY.BodyBeat) * wave(FLY.LiftLate) * deep * beat, missingRoll * FLY.BodyRoll)
		local shift = mid - whole * mid + Vector3.new(0, FLY.BodyHeave * heaving * rise * beat, 0)
		local chest = turned(rad(FLY.ChestTurn) * bend, restPitch + rad(FLY.ChestBeat) * wave(FLY.LiftLate) * deep * beat
			+ rad(mix(mix(0, FLY.ChestDive, dive * (1 - ridden)), FLY.ChestBrake, brake)), missingRoll * (1 - FLY.BodyRoll))
		return CFrame.new(shift) * whole, CFrame.new(0, FLY.ChestHeave * rise * beat, 0) * chest
	end
	local bodyTurn, chestTurn = trunkTurns(1)
	turns.Body, turns.Chest = bodyTurn, chestTurn
	local hips = turned(-rad(FLY.ChestTurn) * follow(state, "hips", turn, 3, dt), restPitch * 0.5 + rad(FLY.HipsBeat) * wave(FLY.LiftLate + FLY.WaveLate) * deep
		+ rad(mix(mix(FLY.HipsCruise, 0, dive), FLY.HipsBrake, brake)), 0)
	turns.Hips = CFrame.new(0, FLY.ChestHeave * 0.6 * -cos(stroke(phase - FLY.LiftLate - FLY.WaveLate)) * deep, 0) * hips

	-- Neck and head: the neck takes up what the chest does, so the head stays almost level.
	-- With something to look at, neck and head share the turn towards it.
	local count = #state.neck
	if count > 0 then
		local gaze = air.gaze
		local seen = follow(state, "seen", if gaze then 1 else 0, 5, dt)
		local gazeYaw, gazeUp = 0, 0
		if gaze then
			local d = gaze - at.Head
			gazeYaw = math.clamp(math.atan2(-d.X, -d.Z), -rad(FLY.GazeSide), rad(FLY.GazeSide))
			gazeUp = math.clamp(math.atan2(d.Y, math.max(Vector3.new(d.X, 0, d.Z).Magnitude, 1)), -rad(FLY.GazeDown), rad(FLY.GazeUp))
		end
		gazeYaw, gazeUp = follow(state, "gazeYaw", gazeYaw, 5, dt), follow(state, "gazeUp", gazeUp, 5, dt)
		local function neckRoot(body: CFrame, chest: CFrame): number
			return (body * CFrame.new(at.Chest - at.Body) * chest * (at[state.neck[1]] - at.Chest)).Y
		end
		local calmBody, calmChest = trunkTurns(0)
		local lifted = neckRoot(bodyTurn, chestTurn) - neckRoot(calmBody, calmChest)
		local ups: { number } = {}
		local flat = 0
		for i = 1, count do
			local k = if count > 1 then (i - 1) / (count - 1) else 0.5
			local function curve(from: number, to: number): number
				return rad(mix(from, to, k))
			end
			local up = mix(curve(FLY.SailNeck[1], FLY.SailNeck[2]), curve(FLY.BeatNeck[1], FLY.BeatNeck[2]), power)
			up = mix(up, curve(FLY.DiveNeck[1], FLY.DiveNeck[2]), dive)
			up = mix(up, curve(FLY.BrakeNeck[1], FLY.BrakeNeck[2]), math.max(brake, hover * 0.7))
			up += trunk * mix(FLY.NeckFollow, FLY.NeckFollow * 0.5, k) - air.pitch
			if tuck > 0 then up = mix(up, trunk + rad(FLY.StoopNeck) * (1 - k), tuck) end -- neck in one line with the trunk
			ups[i] = up
			flat += state.neckLong[i] * math.max(cos(up), 0.25)
		end
		local counter = -lifted * FLY.HeadLevel / math.max(flat, 0.5)
		local before = bodyTurn.Rotation * chestTurn.Rotation
		for i = 1, count do
			local k = i / (count + 1)
			local yaw = mix(mix(bend, look, k) * rad(FLY.HeadTurn), gazeYaw, seen) * k
			local whole = turned(yaw, ups[i] + counter - state.neckUp[i], bank * mix(1, FLY.HeadRoll, k) - air.roll)
			turns[state.neck[i]] = before:Inverse() * whole
			before = whole
		end
		local nose = mix(mix(path * 0.3, mix(path * 0.75, trunk, ridden), dive), rad(FLY.BrakeLook), brake)
		local whole = turned(mix(look * rad(FLY.HeadTurn), gazeYaw, seen), mix(nose - air.pitch, gazeUp, seen), bank * FLY.HeadRoll - air.roll)
		turns.Head = before:Inverse() * whole
		turns.Jaw = CFrame.Angles(-rad(FLY.JawBeat) * math.max(0, wave(0.3)) * deep, 0, 0)
	end

	-- Tail: the wave runs out through it, growing; it follows the way the body went, and steers.
	-- every segment is held against the calm trunk, so the swing of the hips bends it at its root and does not tip it over
	local calmTrunk = trunkTurns(0).Rotation
	local before = bodyTurn.Rotation * hips
	local heading, aim = air.yaw, trunk
	local leap = 1 - smooth((air.since - 0.2) / 0.7)
	local side, sink = 0, 0
	-- Before the touch-down no segment may reach into the ground: it curls up as the ground comes near.
	local guard = carried(state, "guard", smooth((FLY.TailGuardFrom - left) / 0.4), jumped, dt)
	if state.body.grow then guard = math.max(guard, (1 - smooth((state.high - 5) / 4)) * (1 - smooth((air.since - 0.8) / 0.4))) end -- a giant's long tail is still over the ground after the leap
	-- how far below the root it is a moment later, from what is left to fall
	local soon = math.max(left - mix(FLY.TailAhead, FLY.TailAheadRidden, level), 0)
	if left < math.huge then
		state.ground = -mix(soon * (FLY.SinkShare * math.max(-air.climb, 0) + FLY.TouchSink), riddenHeight(soon, state.body.grow), level)
	else
		state.ground -= air.climb * dt -- broken off: it stays where it was
	end
	local ground = state.ground
	local lean = CFrame.Angles(air.pitch, 0, 0)
	local place = if #state.tail > 0 then at.Body + bodyTurn * (at.Hips - at.Body) + bodyTurn.Rotation * (turns.Hips * (at.Tail1 - at.Hips)) else Vector3.zero
	for i, name in state.tail do
		local k = i / #state.tail
		if first then state.trailYaw[i], state.trailPitch[i] = heading, aim end
		local rate = 1 - math.exp(-FLY.TailFollow * dt)
		state.trailYaw[i] += wrap(heading - state.trailYaw[i]) * rate
		state.trailPitch[i] += (aim - state.trailPitch[i]) * rate
		-- the tail end swings out while the dragon turns under it, and is held into the turn as a rudder
		side += math.clamp(wrap(state.trailYaw[i] - heading), -0.3, 0.3) * 0.5
		sink += math.clamp(state.trailPitch[i] - aim, -0.3, 0.3)
		heading, aim = state.trailYaw[i], state.trailPitch[i]
		local down = rad(mix(mix(FLY.TailDown, 0, dive), FLY.BrakeTail, math.max(brake, hover * 0.5))) * mix(0.4, 1.1, k) - rad(FLY.LeapTail) * leap * (1 - k)
		local beat = rad(mix(FLY.TailBeat[1], FLY.TailBeat[2], k)) * wave(FLY.LiftLate + FLY.WaveLate + FLY.TailLate * i) * deep
		local idle = rad(FLY.TailIdle) * k * sin(air.time * 1.5 - i * 0.6)
		local whole = turned(side - bend * rad(FLY.Rudder) * k + idle, restPitch + down + beat + sink - state.tailDown[i] * FLY.TailStraight, -bankSpeed * rad(FLY.TailTwist) * k)
		whole = calmTrunk * whole
		if guard > 0 then
			local along = at["Tail" .. (i + 1)]
			along = if along then along - at[name] else state.tailEnd
			local room = ground + mix(FLY.TailRoom[1], FLY.TailRoom[2], k)
			local reach = lean * (whole * along)
			local lowest = math.asin(math.clamp((room - (lean * place).Y) / along.Magnitude, -1, FLY.TailCurl))
			local now = math.asin(math.clamp(reach.Y / along.Magnitude, -1, 1))
			-- softly: from a little above the limit on it gives way
			local soft = rad(FLY.TailSoft)
			local over = lowest + soft - now
			if over > 0 then
				local raise = (if over < 2 * soft then over * over / (4 * soft) else over - soft) * guard
				whole = CFrame.Angles(-raise, 0, 0) * whole
			end
			place += whole * along
		end
		turns[name] = before:Inverse() * whole
		before = whole
	end

	-- Wings, seen from the chest. Close to the ground no tip may beat into it.
	-- A ridden dragon sinks slowly at the end and is low long before the touch: there the height counts, not the time.
	local size = state.body.size
	local close = carried(state, "close", mix(smooth((0.9 - left) / 0.4), 1 - smooth((riddenHeight(left, state.body.grow) / size - FLY.LowHeight[1]) / (FLY.LowHeight[2] - FLY.LowHeight[1])), level), jumped, dt)
	local low = math.max((1 - smooth((state.high - 2) / 9)) * (1 - smooth((air.since - 1.2) / 0.6)), close)
	local strength = deep * (1 + FLY.ClimbDepth * math.max(climb, hover, brake * 0.6) + 0.15 * effort)
	local inward = math.clamp(bend / 1.2, -1, 1)
	for _, wing in state.wings do
		local s = wing.side
		local inner = math.max(0, -inward * s) -- + turn is to the left, side -1
		local outer = math.max(0, inward * s)
		local fold = math.clamp(folding(phase - 0.12) * power * (1 - 0.5 * brake) + FLY.InnerFold * inner * (1 - dive), 0, 1)
		local function part(n: { number }, late: number): (number, number, number) -- up, forward, twist
			-- n: see ConfigDragon.Fly.Arm
			local up = mix(n[1], n[2], power) + n[3] * cos(stroke(phase - late)) * strength
			up += n[13] * fold
			up = mix(up, mix(n[4], n[14], ridden), dive) + FLY.LiftWings * lift
			up = mix(up, n[5] + n[3] * cos(stroke(phase - late)) * strength * 1.05, brake)
			up += (outer - inner) * FLY.TurnLift
			up += (math.max(up, 0) * 0.55 + FLY.LowUp - up) * low
			local reach = (n[6] * sin(stroke(phase - late)) * deep + n[7] * fold) * (1 - FLY.ClimbReach * climb) -- else the skin creases at the haunch
			reach = mix(mix(reach, mix(n[8], n[15], ridden), dive), reach + n[9], brake)
			local twist = mix(n[10] + n[11] * sin(stroke(phase - late - 0.2)) * deep, n[12], brake)
			return rad(up), rad(reach) * s, rad(twist)
		end
		local armUp, armOut, armTwist = part(FLY.Arm, 0)
		local foreUp, foreOut, foreTwist = part(FLY.Fore, 0.18)
		-- beside the rider the upper arm stays low, forearm and hand go high; lower still on the outside of a turn
		armUp = under(armUp, rad(FLY.ArmTop - FLY.ArmTopTurn * outer))
		local handUp, handOut, handTwist = part(FLY.Hand, 0.42)
		local function whole(up: number, out: number, twist: number, rest: number): CFrame
			return CFrame.Angles(0, out, 0) * CFrame.Angles(0, 0, s * (up - rest)) * CFrame.Angles(twist, 0, 0)
		end
		local arm, fore, hand = whole(armUp, armOut, armTwist, wing.arm), whole(foreUp, foreOut, foreTwist, wing.fore), whole(handUp, handOut, handTwist, wing.hand)
		turns[wing.name .. "_Shoulder"] = arm
		turns[wing.name .. "_Forearm"] = arm:Inverse() * fore
		turns[wing.name .. "_Outer"] = fore:Inverse() * hand
		local shut = math.clamp(math.max(fold * FLY.Close, FLY.DiveClose * dive), 0, 1)
		for _, f in wing.fingers do
			-- pressed up by the air on the way down, dragged behind on the way up; the ends last
			local load = wave(0.55 + f.late) * deep * (1 - dive) + 0.35 * (1 - power) * (1 - dive) + 0.6 * brake
			local tip = wave(0.95 + f.late) * deep * (1 - dive) + 0.45 * (1 - power) * (1 - dive) + 0.8 * brake
			turns[f.base] = about(f.closeAxis, f.closeBy * shut) * about(f.liftAxis, rad(FLY.Billow) * load * f.share)
			turns[f.tip] = about(f.liftAxis, rad(FLY.TipBend) * tip * f.share)
		end
	end

	-- Legs: they trail with bent knees and loose feet, late; before the touch-down they reach for the ground.
	local tucked = smooth((air.since - 0.12) / 0.9)
	local reach = carried(state, "reach", smooth((FLY.ReachFrom - left) / FLY.ReachTime), jumped, dt)
	local stretch = carried(state, "stretch", smooth(left / 0.3), jumped, dt)
	local hang = follow(state, "hang", math.max(hover, brake * 0.6), 3, dt)
	for _, leg in state.legs do
		local n = if leg.front then FLY.ForeLeg else FLY.HindLeg
		local function joint(i: number, late: number): CFrame
			local away = mix(n[i], n[i] * FLY.HangShare, hang) * tucked
			local swing = rad(FLY.LegSwing) * (0.5 + 0.5 * i) * wave(late + leg.late) * deep * tucked
			local goal = n[i + 3] * stretch
			local out = if i == 1 then rad(FLY.LegSide) * math.clamp(bend, -1, 1) * tucked else 0
			return CFrame.Angles((rad(away) + swing) * (1 - reach) + rad(goal) * reach, 0, out * (1 - reach))
		end
		turns[leg.name] = joint(1, 1.3)
		turns[leg.name .. "_Shin"] = joint(2, 1.8)
		turns[leg.name .. "_Foot"] = joint(3, 2.4)
	end
	return turns
end

-- GIANTS (ConfigDragon.GiantFrom, T-095): the same flight, `grow` times as large and the root of that slower.
local SMALL = 1.08 -- the size this flight was made and judged on
local BEAT = table.freeze({ 1.274, 0.516, 0.4, 1.2 }) -- seconds a beat = 1.274 * size ^ 0.516 (Brown 2.5, Red 3.4, Black 3.8); the first beats are quicker
local flySmall, newSmall = DragonFlight.pose, DragonFlight.new

function DragonFlight.new(body: Body): State
	if body.size <= ConfigDragon.GiantFrom then return newSmall(body) end
	local grow, at = body.size / SMALL, {}
	for name, place in body.at do at[name] = place / grow end
	return newSmall({ id = body.id, size = SMALL, at = at, grow = grow })
end

function DragonFlight.pose(state: State, air: Air): { [string]: CFrame }
	local grow = state.body.grow
	if not grow then return flySmall(state, air) end
	local slow = math.sqrt(grow)
	local fresh = state.soft.brake == nil
	local since = air.since / slow
	state.hz = slow / (BEAT[1] * (grow * SMALL) ^ BEAT[2]) * (1 + BEAT[3] * math.exp(-since / BEAT[4]))
	local turns = flySmall(state, {
		time = air.time / slow, dt = air.dt / slow, since = since, left = air.left / slow,
		velocity = air.velocity / slow, speed = air.speed / slow, climb = air.climb / slow, turn = air.turn * slow, push = air.push,
		yaw = air.yaw, pitch = air.pitch, roll = air.roll, gaze = if air.gaze then air.gaze / grow else nil,
	})
	-- the ground pose has struck the wings down with the push (DragonGround): the flight goes on from there
	if fresh and air.since < 0.3 then state.phase = TAU * FLY.DownShare * 0.7 end
	for name, turn in turns do turns[name] = turn.Rotation + turn.Position * grow end
	return turns
end

return table.freeze(DragonFlight)
