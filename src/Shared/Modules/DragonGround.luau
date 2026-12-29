--!strict
-- T-084, T-089. How a whole dragon stands, breathes, acts and takes the weight of a landing (48-bone skeleton). Owner: Kestrel.
-- Turns are given as in DragonFlight: around the dragon's own axes, on top of the resting pose, in the frame of the joint before it.
-- The trunk moves first; the feet stay where they are and the legs bend to reach them; neck and tail answer late.

local DragonActs = require(script.Parent:WaitForChild("DragonActs"))
local DragonFlight = require(script.Parent:WaitForChild("DragonFlight"))
local DragonGround = {}

export type Ground = {
	time: number, dt: number,
	act: DragonActs.Pose?, -- what DragonActs asks for now (crouch, landing, strikes, sleep ...), nil = idle
	landed: number, -- seconds since the touch-down, math.huge if it did not just land
	gaze: Vector3?, -- the point it looks at, measured from the root and turned with it (-Z ahead); nil = nothing special
}
type Piece = { name: string, long: number, up: number, share: number } -- one joint of neck or tail: length, slope at rest, share of a bend
type Leg = {
	name: string, front: boolean, right: boolean,
	hip: Vector3, ankle: Vector3, toe: Vector3,
	upper: number, lower: number, -- lengths
	line: Vector3, hinge: Vector3, atHip: number, atAnkle: number, -- resting: hip to ankle, knee axis, angles between the bones and that line
}
export type State = {
	body: DragonFlight.Body,
	unit: number, -- 1 for a dragon with hips 3 studs up
	hip: number, hind: Vector3, legs: { Leg },
	fold: { [string]: CFrame }, wingUp: number,
	neckUp: number, neck: { Piece }, tail: { Piece },
	late: number, lateSpeed: number, -- a weight on a spring that follows the trunk: neck and tail hang on it
	gazeYaw: number, gazePitch: number, gazing: number, headAt: Vector3,
}

local rad = math.rad
local G = table.freeze({
	Breath = 1.7, BreathPitch = rad(1.3), BreathLift = 0.05, -- radians per second, chest turn, studs
	Shift = 0.13, ShiftRoll = rad(1.2), -- weight from one side to the other: studs, turn
	Sink = 0.5, -- drop = 1 lowers the hips by this share of their height
	BodyShare = 0.55, ChestShare = 0.55, HipsShare = -0.2, -- how an act's pitch is spread over the back: it arches
	Neck = { 0.45, 0.33, 0.22 }, -- share of a bend each neck joint takes
	NeckStretch = 1.2, NeckBack = rad(108), -- a neck never leans further back than this
	LateSpring = 13, LateDamp = 0.42, LateNeck = 0.3, LateTail = 0.11, -- radians per second, damping, turn per stud
	TailRadius = { 0.8, 0.55, 0.4, 0.32, 0.25, 0.22 }, -- half as thick as the tail, studs: it never goes into the ground
	TailLow = 0.22, -- height of a lowered tail, share of the hip height
	GazeSide = rad(70), GazeRate = 5, GazeIn = 3.2, -- furthest look to the side, how fast it follows and begins
	WingLow = 32, FoldFrom = 15, FoldOver = 60, BackMost = 30, -- degrees; swept back further than FoldFrom = folding
	Soft = 0.95, SoftOver = 0.035, -- share of a leg's reach from which it stretches softly, and how much is left then
	HeelMost = rad(42), -- it stands on its toes at most this far
})

-- The touch-down, by seconds after it: hind feet, front feet, knees and trunk give, it stands up, the wings fold.
local LANDING: { { at: number, pose: DragonActs.Pose } } = {
	{ at = 0, pose = { pitch = 9, drop = 0.12, neck = 6, wings = 1, wingUp = 50, tailLow = 0.2 } },
	{ at = 0.12, pose = { pitch = 5, drop = 0.55, neck = 5, wings = 1, wingUp = 54, wingBack = -4, tailLow = 0.4 } },
	{ at = 0.24, pose = { pitch = -7, drop = 0.92, neck = 0, wings = 1, wingUp = 57, wingBack = -4, tailLow = 0.5 } },
	{ at = 0.42, pose = { pitch = -4, drop = 0.62, neck = 0, wings = 1, wingUp = 48, wingBack = 6, tailLow = 0.3 } },
	{ at = 0.72, pose = { pitch = 1, drop = 0.02, neck = 2, wings = 0.55, wingUp = 48, wingBack = 14 } },
	{ at = 1, pose = {} },
}
local LANDED, HANDOVER = 0.95, 0.35 -- the look or an act takes over during the last HANDOVER seconds
-- As it stands up: a look at the player from close by, head low and tilted, until the roar gathers itself.
local LOOK = { from = 0.55, full = 0.92, out = 1.3, over = 1.65, pose = { low = 1, lowAt = 1.62, head = 0, headRoll = 13, drop = 0.1, pitch = -3 } }

local REST: DragonActs.Pose = {
	pitch = 0, yaw = 0, roll = 0, drop = 0, fwd = 0,
	neck = 0, neckYaw = 0, head = 0, headYaw = 0, headRoll = 0, jaw = 0, low = 0, lowAt = 0.4,
	wings = 0, wingUp = 48, wingBack = 0, open = 1, tail = 0, tailCurl = 0, tailLow = 0,
	claw = 0, clawUp = 90, clawOut = 0, tuck = 0, still = 0, shake = 0, steps = 0, chest = 1,
}

local function smooth(k: number): number
	k = math.clamp(k, 0, 1)
	return k * k * (3 - 2 * k)
end

local function mix(a: DragonActs.Pose, b: DragonActs.Pose, k: number): DragonActs.Pose
	local out: DragonActs.Pose = {}
	for name, rest in REST do
		local x = a[name] or rest
		out[name] = x + ((b[name] or rest) - x) * k
	end
	return out
end

-- A soft curve through the keys, without a stop at each of them.
local function through(keys: { { at: number, pose: DragonActs.Pose } }, t: number): DragonActs.Pose
	local n = #keys
	local i = 1
	while i < n - 1 and t >= keys[i + 1].at do i += 1 end
	local a, b = keys[i], keys[i + 1]
	local before, after = keys[math.max(i - 1, 1)], keys[math.min(i + 2, n)]
	local long = b.at - a.at
	local u = math.clamp((t - a.at) / long, 0, 1)
	local u2, u3 = u * u, u * u * u
	local out: DragonActs.Pose = {}
	for name, rest in REST do
		local p0, p1 = a.pose[name] or rest, b.pose[name] or rest
		local m0 = if i == 1 then 0 else (p1 - (before.pose[name] or rest)) / (b.at - before.at) * long
		local m1 = if i + 1 == n then 0 else ((after.pose[name] or rest) - p0) / (after.at - a.at) * long
		out[name] = p0 * (2 * u3 - 3 * u2 + 1) + m0 * (u3 - 2 * u2 + u) + p1 * (3 * u2 - 2 * u3) + m1 * (u3 - u2)
	end
	return out
end

-- The smallest turn that brings one direction to another.
local function arc(from: Vector3, to: Vector3): CFrame
	local a, b = from.Unit, to.Unit
	local cross, dot = a:Cross(b), math.clamp(a:Dot(b), -1, 1)
	if cross.Magnitude < 1e-5 then return CFrame.identity end
	return CFrame.fromAxisAngle(cross.Unit, math.acos(dot))
end

local function pivot(at: Vector3, turn: CFrame): CFrame -- the move of everything that hangs on a joint
	return CFrame.new(at) * turn * CFrame.new(-at)
end

local function elevation(d: Vector3): number
	return math.atan2(d.Y, Vector3.new(d.X, 0, d.Z).Magnitude)
end

-- Wings folded along the body: upper arm back, forearm forward, fingers closed and pointing to the tail.
local function folded(at: { [string]: Vector3 }): { [string]: CFrame }
	local out: { [string]: CFrame } = {}
	for _, side in { "L", "R" } do
		local x = if side == "R" then 1 else -1
		local wing = "Wing" .. side .. "_"
		local shoulder, elbow, wrist = at[wing .. "Shoulder"], at[wing .. "Forearm"], at[wing .. "Outer"]
		if not (shoulder and elbow and wrist) then continue end
		local upper = arc(elbow - shoulder, Vector3.new(0.34 * x, 0.3, 0.9))
		local fore = arc(upper * (wrist - elbow), Vector3.new(0.13 * x, 0.6, -0.8)) * upper
		out[wing .. "Shoulder"] = upper
		out[wing .. "Forearm"] = upper:Inverse() * fore
		local first, fourth = at[wing .. "Finger1_Tip"], at[wing .. "Finger4_Tip"]
		if not (first and fourth) then continue end
		-- the hand: finger 1 on top, the others below it
		local function frame(along: Vector3, other: Vector3): CFrame
			local a = along.Unit
			local n = a:Cross(other).Unit
			return CFrame.fromMatrix(Vector3.zero, a, n, a:Cross(n))
		end
		local hand = frame(Vector3.new(0.06 * x, -0.1, 1), Vector3.new(0.02 * x, -0.6, 1)) * frame(first - wrist, fourth - wrist):Inverse()
		out[wing .. "Outer"] = fore:Inverse() * hand
		for i = 1, 4 do
			local name = wing .. "Finger" .. i
			local base, tip = at[name], at[name .. "_Tip"]
			if not (base and tip) then continue end
			local finger = arc(hand * (tip - base), Vector3.new((0.1 - 0.03 * i) * x, -0.06 - 0.1 * i, 1)) * hand
			out[name] = hand:Inverse() * finger
			-- the outer half closes a little more, as a fan does
			out[name .. "_Tip"] = CFrame.Angles(rad(9 - 5 * i), 0, 0)
		end
	end
	return out
end

function DragonGround.new(body: DragonFlight.Body): State
	local at = body.at
	local hind = (at.LegBL + at.LegBR) / 2
	local unit = hind.Y / 3
	local legs: { Leg } = {}
	for _, name in { "LegFL", "LegFR", "LegBL", "LegBR" } do
		local hip, knee, ankle = at[name], at[name .. "_Shin"], at[name .. "_Foot"]
		if not (hip and knee and ankle) then continue end
		local a, b, line = knee - hip, ankle - knee, ankle - hip
		table.insert(legs, {
			name = name, front = string.sub(name, 4, 4) == "F", right = string.sub(name, 5, 5) == "R",
			hip = hip, ankle = ankle, toe = Vector3.new(ankle.X, 0.12 * unit, ankle.Z - 0.6 * unit),
			upper = a.Magnitude, lower = b.Magnitude, line = line, hinge = a:Cross(b).Unit,
			atHip = math.acos(math.clamp(a.Unit:Dot(line.Unit), -1, 1)), atAnkle = math.acos(math.clamp(b.Unit:Dot(line.Unit), -1, 1)),
		})
	end
	-- a joint that is not there is skipped, the others take its share
	local function row(names: { string }, share: { number }?): { Piece }
		local there, out: { Piece }, sum = {}, {}, 0
		for i, name in names do
			if at[name] then table.insert(there, { name = name, share = if share then share[i] or 0 else 1 }) end
		end
		for i = 1, #there - 1 do
			local d = at[there[i + 1].name] - at[there[i].name]
			sum += there[i].share
			table.insert(out, { name = there[i].name, long = d.Magnitude, up = elevation(d), share = there[i].share })
		end
		for _, piece in out do piece.share /= sum end
		return out
	end
	local tail = row({ "Tail1", "Tail2", "Tail3", "Tail4", "Tail5", "Tail6" })
	local tip = tail[#tail]
	table.insert(tail, { name = if at.Tail6 then "Tail6" elseif at.Tail5 then "Tail5" else "Tail4", long = tip.long * 1.7, up = tip.up, share = 0 }) -- behind the last joint: the spear
	return {
		body = body, unit = unit, hip = hind.Y, hind = Vector3.new(0, hind.Y, hind.Z), legs = legs,
		fold = folded(at), wingUp = elevation(at.WingR_Outer - at.WingR_Shoulder),
		neckUp = elevation(at.Head - at.Neck), neck = row({ "Neck", "Neck2", "Neck3", "Head" }, G.Neck), tail = tail,
		late = 0, lateSpeed = 0, gazeYaw = 0, gazePitch = 0, gazing = 0, headAt = at.Head,
	}
end

-- Hip or shoulder has moved with the trunk; the foot goes to its place, the knee bends as it must.
local function stand(s: State, leg: Leg, trunk: CFrame, p: DragonActs.Pose, time: number, turns: { [string]: CFrame })
	local unit = s.unit
	local hip = trunk * leg.hip
	local step = math.sin(time * 11 + (if leg.front == leg.right then math.pi else 0)) * p.steps
	local move = Vector3.new(0, math.max(0, step) * 0.45 * unit, 0)
	local reach = leg.upper + leg.lower
	-- sinking puts the heel down, stretching raises it
	local far = (leg.ankle + move - hip).Magnitude - reach * 0.985
	local sole = (leg.ankle - leg.toe).Magnitude
	local heel = math.clamp(far / sole, 0, 1) * G.HeelMost - rad(14) * p.drop * (if leg.front then 0.4 else 1)
	local foot = CFrame.Angles(-heel, 0, 0)
	local ankle = leg.toe + foot * (leg.ankle - leg.toe) + move + Vector3.new(0, math.max(0, heel) * 0.78 * unit, 0) -- the claws stay above the ground
	-- still out of reach: the foot leaves the ground and hangs under the body, a little pulled up
	local off = smooth(((ankle - hip).Magnitude / reach - 1) / 0.3)
	if off > 0 then
		ankle = ankle:Lerp(trunk * (leg.ankle + Vector3.new(0, 0.55, -0.35) * unit), off)
	end
	local line = ankle - hip
	-- the knee never snaps straight: the last part of the reach is given up softly
	local share = line.Magnitude / reach
	if share > G.Soft then share = G.Soft + G.SoftOver * (1 - math.exp((G.Soft - share) / G.SoftOver)) end
	local long = math.max(share * reach, math.abs(leg.upper - leg.lower) * 1.1 + 0.05)
	local atHip = math.acos(math.clamp((leg.upper ^ 2 + long ^ 2 - leg.lower ^ 2) / (2 * leg.upper * long), -1, 1))
	local atAnkle = math.acos(math.clamp((leg.lower ^ 2 + long ^ 2 - leg.upper ^ 2) / (2 * leg.lower * long), -1, 1))
	local swing = arc(leg.line, line)
	local thigh = swing * CFrame.fromAxisAngle(leg.hinge, leg.atHip - atHip)
	local shin = swing * CFrame.fromAxisAngle(leg.hinge, atAnkle - leg.atAnkle)
	foot = foot:Lerp(shin * CFrame.Angles(rad(-30), 0, 0), off * off)
	-- a front leg can strike (claw) or be pulled up (tuck)
	local free = if leg.front and leg.right then p.claw elseif leg.front then off * math.clamp(p.tuck / 40, 0, 1) else 0
	if free > 0 then
		local up = if leg.right then p.clawUp else 20 + p.tuck
		local bend = math.clamp((up - 45) / 90, 0, 1) * 62
		local wide = CFrame.Angles(0, 0, if leg.right then rad(p.clawOut) else 0)
		local arm = wide * CFrame.Angles(rad(up - bend * 0.5), 0, 0)
		local fore = arm * CFrame.Angles(rad(bend), 0, 0)
		thigh, shin = thigh:Lerp(arm, free), shin:Lerp(fore, free)
		foot = foot:Lerp(fore * CFrame.Angles(rad(25 - bend), 0, 0), free)
	end
	turns[leg.name] = trunk.Rotation:Inverse() * thigh
	turns[leg.name .. "_Shin"] = thigh:Inverse() * shin
	turns[leg.name .. "_Foot"] = shin:Inverse() * foot
end

function DragonGround.pose(s: State, g: Ground): { [string]: CFrame }
	local at, unit, hip, time, dt = s.body.at, s.unit, s.hip, g.time, math.clamp(g.dt, 0, 0.1)
	local p = mix(g.act or REST, REST, 0)
	local landing = if g.landed < LANDED then 1 - smooth((g.landed - LANDED + HANDOVER) / HANDOVER) else 0
	if landing > 0 then p = mix(p, through(LANDING, g.landed), landing) end
	local busy = if g.landed < LOOK.out then 0 else p.still -- the roar gathers itself from LOOK.out on

	-- the look: only at somebody, and only until the next act begins
	local want = if g.gaze then (1 - busy) else 0
	s.gazing += math.clamp(want - s.gazing, -G.GazeIn * dt, G.GazeIn * dt)
	local looking = s.gazing * smooth((g.landed - LOOK.from) / (LOOK.full - LOOK.from)) * (1 - smooth((g.landed - LOOK.out) / (LOOK.over - LOOK.out)))
	if looking > 0 and g.landed < LOOK.over then p = mix(p, LOOK.pose, looking * (1 - landing)) end
	if g.gaze then
		local d = g.gaze - s.headAt
		local flat = math.max(Vector3.new(d.X, 0, d.Z).Magnitude, 0.5)
		local yaw = math.clamp(math.atan2(-d.X, -d.Z), -G.GazeSide, G.GazeSide)
		local pitch = math.clamp(math.atan2(d.Y, flat), rad(-50), rad(40))
		local k = if s.gazing <= G.GazeIn * dt then 1 else 1 - math.exp(-G.GazeRate * dt)
		s.gazeYaw += (yaw - s.gazeYaw) * k
		s.gazePitch += (pitch - s.gazePitch) * k
	end
	local gazing = smooth(s.gazing)

	-- trunk
	local live = 1 - p.still
	local breath = math.sin(time * G.Breath)
	local sway = (math.sin(time * 0.53) + 0.5 * math.sin(time * 0.31 + 1)) * live
	local shake = p.shake * math.sin(time * 47)
	local pitch, sink = rad(p.pitch + shake * 0.5), p.drop * G.Sink * hip
	local heading = CFrame.Angles(0, rad(p.yaw), 0)
	local tilt = CFrame.Angles(pitch * G.BodyShare, 0, rad(p.roll) * 0.6 + sway * G.ShiftRoll)
	local body = CFrame.new(sway * G.Shift * unit, -sink, -p.fwd * hip) * pivot(s.hind, tilt)
	local turns: { [string]: CFrame } = {}
	turns.Body = CFrame.new(heading * (body * at.Body) - at.Body) * heading * tilt
	local full = p.chest - 1 -- a deep breath lifts and opens the chest
	turns.Chest = CFrame.new(0, (breath * G.BreathLift * live + full * 0.9) * unit, -full * 0.5 * unit)
		* CFrame.Angles(pitch * G.ChestShare + breath * G.BreathPitch * live + full * 0.35, 0, rad(p.roll) * 0.4 - sway * G.ShiftRoll * 0.6)
	turns.Hips = CFrame.Angles(pitch * G.HipsShare, 0, 0)
	local chest, hips = body * pivot(at.Chest, turns.Chest), body * pivot(at.Hips, turns.Hips)
	for _, leg in s.legs do
		stand(s, leg, if leg.front then chest else hips, p, time, turns)
	end

	-- the weight on the spring: `lag` > 0 while neck and tail are still above where the trunk has gone
	local goal = (body * at.Chest).Y - at.Chest.Y
	for _ = 1, 4 do
		local h = dt / 4
		s.lateSpeed += ((goal - s.late) * G.LateSpring ^ 2 - 2 * G.LateDamp * G.LateSpring * s.lateSpeed) * h
		s.late += s.lateSpeed * h
	end
	local lag = math.clamp((s.late - goal) / unit, -1, 1)

	-- neck: a bend spread over three joints, or as far down as brings the head to lowAt
	local chestUp = pitch * (G.BodyShare + G.ChestShare) + full * 0.35
	local bend = math.min(rad(p.neck) * G.NeckStretch, math.max(0, G.NeckBack - s.neckUp - chestUp))
	if p.low > 0 then
		local base, high, low = (chest * at.Neck).Y, 0, rad(-130)
		for _ = 1, 9 do
			local try, y, turned = (high + low) / 2, base, chestUp
			for _, piece in s.neck do
				turned += try * piece.share
				y += piece.long * math.sin(piece.up + turned)
			end
			if y > p.lowAt * hip then high = try else low = try end
		end
		bend += ((high + low) / 2 - bend) * p.low
	end
	bend += lag * G.LateNeck + math.sin(time * G.Breath - 0.9) * 0.018 * live
	local wander = (math.sin(time * 0.47) + 0.6 * math.sin(time * 0.83 + 2)) * live * (1 - gazing) * rad(9)
	local neckYaw, headYaw = rad(p.neckYaw) + wander * 0.5, rad(p.neckYaw + p.headYaw) + wander
	neckYaw += (s.gazeYaw * 0.55 - neckYaw) * gazing
	headYaw += (s.gazeYaw - headYaw) * gazing
	local now = chest
	for _, piece in s.neck do
		local turn = CFrame.Angles(0, neckYaw * piece.share, 0) * CFrame.Angles(bend * piece.share, 0, 0)
		turns[piece.name] = turn
		now *= pivot(at[piece.name], turn)
	end
	s.headAt = now * at.Head
	-- the head keeps its own level: where it looks does not depend on what the neck does under it
	local nose = (chestUp + bend) * 0.7 * (1 - p.low) + rad(p.head) - lag * G.LateNeck * 0.6
	nose += (s.gazePitch + rad(p.head) - nose) * gazing
	local face = CFrame.Angles(0, headYaw, 0) * CFrame.Angles(nose + rad(shake * 1.5), 0, 0) * CFrame.Angles(0, 0, rad(p.headRoll))
	turns.Head = now.Rotation:Inverse() * face
	turns.Jaw = CFrame.Angles(-rad(math.max(0, p.jaw + shake * 3)), 0, 0)

	-- tail: each piece has a slope of its own above the ground, and follows the one before it late
	local height, before = (hips * at.Tail1).Y, pitch * (G.BodyShare + G.HipsShare)
	for i, piece in s.tail do
		local up = piece.up - rad(p.tail) * (0.4 + 0.12 * i) + lag * G.LateTail * i + math.sin(time * 1.1 - i * 0.7) * 0.03 * live
		local flat = math.asin(math.clamp((G.TailLow * hip - height) / (piece.long * 1.5), -0.5, 0.25))
		up += (flat - up) * p.tailLow
		local floor = G.TailRadius[i] * unit - height
		up = math.max(up, math.asin(math.clamp(floor / piece.long, -1, 0.6)))
		height += piece.long * math.sin(up)
		local turned = piece.up - up
		turns[piece.name] = CFrame.Angles(0, rad(p.tailCurl) * 0.67 + math.sin(time * 0.9 - i * 0.65) * (0.03 + 0.012 * i) * live, 0) * CFrame.Angles(turned - before, 0, 0)
		before = turned
	end

	-- wings: folded unless an act opens them; the fingers close first, the shoulder last
	local open = math.min(p.wings, 1) * p.open * (1 - math.clamp((p.wingBack - G.FoldFrom) / G.FoldOver, 0, 1))
	local shut = 1 - open
	local lift = (rad(math.max(p.wingUp, G.WingLow)) - s.wingUp) * open
	local back = rad(math.min(p.wingBack, G.BackMost)) * open
	for name, turn in s.fold do
		local k = if string.find(name, "Shoulder") then smooth((shut - 0.25) / 0.75) elseif string.find(name, "Forearm") then smooth((shut - 0.12) / 0.8)
			elseif string.find(name, "Outer") then smooth(shut / 0.9) else smooth(shut / 0.7)
		turns[name] = CFrame.identity:Lerp(turn, k)
	end
	for _, side in { "L", "R" } do
		local x = if side == "R" then 1 else -1
		local name = "Wing" .. side .. "_Shoulder"
		turns[name] = CFrame.Angles(0, -x * back, 0) * CFrame.Angles(0, 0, x * (lift + breath * 0.02 * live + lag * 0.12)) * (turns[name] or CFrame.identity)
	end
	return turns
end

return table.freeze(DragonGround)
