--!strict
-- T-084, T-089. How a whole dragon stands, breathes, acts and takes the weight of a landing (48-bone skeleton). Owner: Kestrel.
-- Turns are given as in DragonFlight: around the dragon's own axes, on top of the resting pose, in the frame of the joint before it.
-- The trunk moves first; the feet stay where they are and the legs bend to reach them; neck and tail answer late.

local DragonActs = require(script.Parent:WaitForChild("DragonActs"))
local DragonFlight = require(script.Parent:WaitForChild("DragonFlight"))
local ConfigDragon = require(script.Parent.Parent:WaitForChild("ConfigDragon"))
local CROUCH = ConfigDragon.Landing.Crouch
local DragonGround = {}

export type Ground = {
	time: number, dt: number,
	act: DragonActs.Pose?, -- what DragonActs asks for now (crouch, landing, strikes, sleep ...), nil = idle
	landed: number, -- seconds since the touch-down, math.huge if it did not just land
	gaze: Vector3?, -- the point it looks at, measured from the root and turned with it (-Z ahead); nil = nothing special
	-- giants only, while the root is still or already in the air:
	floor: CFrame?, -- where it stood before the leap, or will stand after the landing, measured from the root now
	left: number?, -- seconds until the touch-down, nil when it is not landing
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
	keel: Vector3, -- giants: lowest place of the chest at rest, from the model's own joints
	giant: boolean, slow: number, -- how many times slower than a dragon of size 1.08: the root of how much larger it is
	unit: number, -- 1 for a dragon with hips 3 studs up
	hip: number, hind: Vector3, legs: { Leg },
	fold: { [string]: CFrame }, wingUp: number,
	neckUp: number, neck: { Piece }, tail: { Piece },
	late: number, lateSpeed: number, -- a weight on a spring that follows the trunk: neck and tail hang on it
	gazeYaw: number, gazePitch: number, gazing: number, headAt: Vector3,
	leapAt: number, -- the take-off's own clock: seconds after the hind feet leave the ground
	roarAt: number, roaring: number, -- the roar's own clock (seconds after RoarAt), and how much of it shows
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
	GiantTail = { 0.8, 0.6, 0.55, 0.5, 0.48, 0.5 }, -- the V4 models: thicker, with a barb at the end
	TailLow = 0.22, -- height of a lowered tail, share of the hip height
	GazeSide = rad(70), GazeRate = 5, GazeIn = 3.2, -- furthest look to the side, how fast it follows and begins
	WingLow = 32, FoldFrom = 15, FoldOver = 60, BackMost = 30, -- degrees; swept back further than FoldFrom = folding
	LeapHip = 3.45, LeapAway = 21.5, LeapLag = 0.12, -- the legs of this hip height push as fast as the path leaves the ground (studs, studs a second); how long the others take to catch up
	Soft = 0.95, SoftOver = 0.035, -- share of a leg's reach from which it stretches softly, and how much is left then
	Keel = Vector3.new(0, 1.42, -2.22), KeelFloor = 0.06, KeelSoft = 0.16, -- lowest place of the chest at rest, and how near the ground it may come (hips 3 studs up)
	HeelMost = rad(42), -- it stands on its toes at most this far
})

-- The touch-down, by seconds after it: hind feet, front feet, knees and trunk give, it stands up. The wings: SPREAD.
local LANDING: { { at: number, pose: DragonActs.Pose } } = {
	{ at = 0, pose = { pitch = 9, drop = 0.12, neck = 6, tailLow = 0.2 } },
	{ at = 0.12, pose = { pitch = 5, drop = 0.55, neck = 5, tailLow = 0.4 } },
	{ at = 0.24, pose = { pitch = -7, drop = 0.92, neck = 0, tailLow = 0.5 } },
	{ at = 0.42, pose = { pitch = -4, drop = 0.62, neck = 0, tailLow = 0.3 } },
	{ at = 0.72, pose = { pitch = 1, drop = 0.02, neck = 2 } },
	{ at = 1, pose = {} },
}
-- The take-off, by seconds after the hind feet leave the ground. It lifts its head, sinks onto its hind legs with the wings half
-- open, the front feet come off, and the hind legs stretch last. Then the flight takes over, with the legs still hanging.
local LEAP: { { at: number, pose: DragonActs.Pose } } = {
	{ at = -0.8, pose = {} },
	{ at = -0.6, pose = { pitch = 3, neck = 12, head = -4, wings = 0.2, wingUp = 48 } },
	{ at = -0.36, pose = { pitch = 12, drop = 0.95, fwd = -0.12, neck = -12, head = 8, wings = 1, open = 0.6, wingUp = 58, tailLow = 0.8, timed = 1, still = 1 } },
	{ at = -0.26, pose = { pitch = 15, drop = 1, fwd = -0.12, neck = -14, head = 8, wings = 1, open = 0.7, wingUp = 64, tailLow = 0.9, timed = 1, still = 1 } },
	{ at = -0.12, pose = { pitch = 27, drop = 0.72, fwd = -0.06, neck = -8, head = 4, wings = 1, open = 0.95, wingUp = 74, tailLow = 0.8, hang = 0.52, timed = 1, still = 1 } },
	-- from here on the path carries it: the legs have given their push
	{ at = 0, free = true, pose = { pitch = 38, drop = 0.23, fwd = 0.24, wings = 1, wingUp = 80, tailLow = 0.4, hang = 1, timed = 1, still = 1 } },
	{ at = 0.2, pose = { pitch = 42, drop = 0.23, fwd = 0.18, wings = 1, wingUp = 78, hang = 1, trail = 1, timed = 1, still = 1 } },
	{ at = 0.8, pose = { pitch = 40, drop = 0.23, fwd = 0.18, wings = 1, wingUp = 60, hang = 1, trail = 1, timed = 1, still = 1 } },
}
local LEAPT = 0.8

-- GIANTS (T-095). The same shape, about 5 to 11 times as large. All times below are its own: `slow` times as long (Red: 3).
-- So it falls and swings as something that heavy does. What must look quick, the push and the strike of the wings, is short here.
-- With `floor` the feet stay on their place in the world while the root already rises, or still sinks: they let go when the leg is
-- out of reach. pitch is against the horizon, wingTip bends elbow and wrist (+ up), heel lets the ankle fold (-) or stretch.
local GIANT = table.freeze({ Size = 1.08, WingLow = -40, LetGo = { 1.8, 1.5 }, HeelFrom = 0.92, HeelOver = 1.5, Trail = Vector3.new(0, 0.05, 0.75) }) -- LetGo: front and hind feet, how far out of reach (share of the leg) until they hang free
local GIANT_LEAP: { { at: number, pose: DragonActs.Pose, free: boolean? } } = {
	{ at = -0.8, pose = {} },
	{ at = -0.62, pose = { pitch = 4, drop = -0.03, neck = 14, head = -5, wings = 0.4, open = 0.3, wingUp = 50, still = 0.6 } },
	{ at = -0.36, pose = { pitch = 5, drop = 0.8, fwd = -0.16, neck = -14, head = 10, wings = 1, open = 0.75, wingUp = 66, wingBack = 8, tailLow = 0.8, heel = -9, still = 1 } },
	{ at = -0.23, pose = { pitch = 6, drop = 0.89, fwd = -0.2, neck = -20, head = 12, wings = 1, open = 0.95, wingUp = 80, wingBack = 6, wingTip = 6, tailLow = 0.9, heel = -11, still = 1 } },
	{ at = -0.09, pose = { pitch = 22, drop = 0.52, fwd = -0.05, neck = -12, head = 6, wings = 1, wingUp = 68, wingBack = -8, wingTip = 24, tailLow = 0.7, heel = -4, still = 1 } },
	{ at = 0, free = true, pose = { pitch = 50, drop = 0.03, fwd = 0.28, neck = 0, wings = 1, wingUp = 38, wingBack = -14, wingTip = 26, tailLow = 0.3, still = 1 } },
	{ at = 0.1, pose = { pitch = 56, drop = -0.02, fwd = 0.28, neck = 4, wings = 1, wingUp = 10, wingBack = -12, wingTip = 16, still = 1 } },
	{ at = 0.22, pose = { pitch = 54, drop = -0.02, fwd = 0.2, neck = 4, wings = 1, wingUp = 6, wingBack = -4, wingTip = -2, still = 1 } },
	{ at = 0.8, pose = { pitch = 38, wings = 1, wingUp = 30, still = 1 } },
}
-- hind feet, knees, ankles; then the chest comes down on the front legs; the body swings past and rises slowly, neck and tail last
local GIANT_LANDING: { { at: number, pose: DragonActs.Pose } } = {
	{ at = -0.6, pose = { pitch = 48, drop = -0.1, neck = 8, wings = 1, wingUp = 42, still = 1 } },
	{ at = -0.1, pose = { pitch = 48, drop = -0.2, neck = 6, wings = 1, wingUp = 46, still = 1 } },
	{ at = 0, pose = { pitch = 46, drop = 0, neck = 6, heel = 14, wings = 1, wingUp = 44, still = 1 } },
	{ at = 0.12, pose = { pitch = 40, drop = 0.5, fwd = 0.02, neck = 6, heel = 16, wings = 1, wingUp = 52, tailLow = 0.1, still = 1 } },
	{ at = 0.26, pose = { pitch = 22, drop = 0.8, fwd = 0.05, neck = 10, heel = -6, wings = 1, wingUp = 52, tailLow = 0.2, still = 1 } },
	{ at = 0.42, pose = { pitch = -4, drop = 0.8, fwd = 0.08, neck = 12, heel = -11, wings = 1, wingUp = 52, tailLow = 0.5, still = 1 } },
	{ at = 0.58, pose = { pitch = -9, drop = 0.74, fwd = 0.08, neck = -8, head = -4, heel = -10, wings = 1, wingUp = 48, tailLow = 0.75, still = 1 } },
	{ at = 0.95, pose = { pitch = -3, drop = 0.3, fwd = 0.03, neck = -10, heel = -3, wings = 1, wingUp = 42, tailLow = 0.5, still = 1 } },
	{ at = 1.35, pose = { pitch = 2, drop = -0.03, neck = 4, wings = 0.5, wingUp = 40, still = 0.6 } },
	{ at = 1.85, pose = {} },
}
local LANDED, HANDOVER = 0.95, 0.35 -- the look or an act takes over during the last HANDOVER seconds
-- The wings have their own time: wide open through the squash, the best picture of the scene, then they fold.
local SPREAD = { hold = 0.55, over = 1.25, up = 40 }
-- As it stands up: a look at the player from close by, head low and tilted, until the roar gathers itself.
local LOOK = { from = 0.6, full = 1.18, out = 1.3, over = 1.65, pose = { low = 1, lowAt = 1.62, head = 0, headRoll = 13, drop = 0.1, pitch = -3 } }

-- The roar, by seconds after its hit. It gathers low, the chest swells and leads, the neck shoots forward and up joint by
-- joint, the head arrives last with its mouth on the player; then it trembles, sweeps and empties, and settles with a heavy breath.
local ROAR = table.freeze({
	Gather = { pitch = -8, drop = 0.24, low = 0.7, lowAt = 0.75, head = -14, chest = 1.12, wings = 1, open = 0.34, wingUp = 44, tailLow = 0.5 },
	Cry = { pitch = 6, fwd = 0.13, drop = 0.06, wings = 1, open = 0.6, wingUp = 44, wingBack = -8 },
	Chest = { -0.3, 0.27 }, Neck = { { -0.26, 0.26 }, { -0.23, 0.27 }, { -0.2, 0.27 } }, Head = { -0.18, 0.26 }, Jaw = { -0.14, 0.2 }, -- begin, length
	Bend = { rad(-7), rad(-15), rad(-12) }, -- the neck at the top, joint by joint: up, then arched forward
	Over = rad(9), OverFade = 7, -- it shoots a little too far and comes back
	Snout = rad(6.5), JawOpen = 50, NoGaze = rad(-8), -- snout above the line to the player's head
	Swell = 1.36, Empty = 0.92, -- size of the chest at the hit and when the air is out
	Hold = 1.15, Settle = 0.6, -- the cry ends, and the time it takes to stand easy again
	Sweep = rad(6), -- to each side
	Fast = 53, Slow = 36, -- tremble, radians per second
	ShakeChest = rad(0.45), ShakeNeck = rad(0.8), ShakeHead = rad(1.5), ShakeRoll = rad(1.4),
	WingsOpen = 0.24, -- further open while it cries
	Lash = rad(10), LashRate = 6.6, LashLate = 0.22,
	Breath = 0.13, BreathAt = 1.15, BreathLong = 0.65, BreathNod = rad(7),
})

local REST: DragonActs.Pose = {
	pitch = 0, yaw = 0, roll = 0, drop = 0, fwd = 0,
	neck = 0, neckYaw = 0, head = 0, headYaw = 0, headRoll = 0, jaw = 0, low = 0, lowAt = 0.4,
	wings = 0, wingUp = 48, wingBack = 0, open = 1, tail = 0, tailCurl = 0, tailLow = 0,
	claw = 0, clawUp = 90, clawOut = 0, tuck = 0, still = 0, shake = 0, steps = 0, chest = 1, 
	heel = 0, wingTip = 0, -- giants: degrees
	pawUp = 0, pawOn = 0, pawTip = 0, -- see DragonActs
	hang = 0, trail = 0, timed = 0, -- the leap: how far the front and the hind feet have let go, and that this, not the reach, decides it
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

type Key = { at: number, pose: DragonActs.Pose, free: boolean? }
-- A soft curve through the keys, without a stop at each of them. At a `free` key the speed may change at once.
local function through(keys: { Key }, t: number): DragonActs.Pose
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
		local m0 = if i == 1 then 0 elseif a.free then p1 - p0 else (p1 - (before.pose[name] or rest)) / (b.at - before.at) * long
		local m1 = if i + 1 == n then 0 elseif b.free then (p1 - p0) * 1.1 else ((after.pose[name] or rest) - p0) / (after.at - a.at) * long
		out[name] = p0 * (2 * u3 - 3 * u2 + 1) + m0 * (u3 - 2 * u2 + u) + p1 * (3 * u2 - 2 * u3) + m1 * (u3 - u2)
	end
	return out
end

local function stage(t: number, part: { number }): number
	return smooth((t - part[1]) / part[2])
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
	local giant = body.size > ConfigDragon.GiantFrom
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
		keel = Vector3.new(0, 0.467 * at.LegFL.Y, 0.92 * at.Neck.Z),
		body = body, giant = giant, slow = if giant then math.sqrt(body.size / GIANT.Size) else 1, unit = unit, hip = hind.Y, hind = Vector3.new(0, hind.Y, hind.Z), legs = legs,
		fold = folded(at), wingUp = elevation(at.WingR_Outer - at.WingR_Shoulder),
		neckUp = elevation(at.Head - at.Neck), neck = row({ "Neck", "Neck2", "Neck3", "Head" }, G.Neck), tail = tail,
		late = 0, lateSpeed = 0, gazeYaw = 0, gazePitch = 0, gazing = 0, headAt = at.Head, leapAt = 99, roarAt = 99, roaring = 0, -- long over (never math.huge: its sine is not a number)
	}
end

-- Hip or shoulder has moved with the trunk; the foot goes to its place, the knee bends as it must.
local function stand(s: State, leg: Leg, trunk: CFrame, p: DragonActs.Pose, time: number, floor: CFrame, turns: { [string]: CFrame })
	local unit = s.unit
	local hip = trunk * leg.hip
	local step = math.sin(time * 11 + (if leg.front == leg.right then math.pi else 0)) * p.steps
	local move = Vector3.new(0, math.max(0, step) * 0.45 * unit, 0)
	local paw = s.giant and leg.front and leg.right and (p.pawUp ~= 0 or p.pawOn ~= 0) -- this foot strikes: its place moves
	if paw then move += Vector3.new(0, p.pawUp, -p.pawOn) * s.hip end
	local reach = leg.upper + leg.lower
	-- sinking puts the heel down, stretching raises it
	local far = (floor * (leg.ankle + move) - hip).Magnitude - reach * (if s.giant and not leg.front then GIANT.HeelFrom else 0.985) -- a giant's ankle begins to stretch before the knee is done
	local sole = (leg.ankle - leg.toe).Magnitude
	local heel = math.clamp(far / (sole * (if s.giant and not leg.front then GIANT.HeelOver else 1)), 0, 1) * G.HeelMost - rad(5) * p.drop * (if leg.front then 0.4 else 1) + rad(p.heel) * (if leg.front then 0.4 else 1)
	if paw then heel = math.min(heel, rad(12)) + rad(p.pawTip) end
	local foot = CFrame.Angles(-heel, 0, 0)
	local ankle = leg.toe + foot * (leg.ankle - leg.toe) + move + Vector3.new(0, math.max(0, heel) * (if not s.giant then 0.78 elseif leg.front then 0.8 else 0.5) * unit, 0) -- the claws stay above the ground
	if s.giant and heel < 0 then ankle += Vector3.new(0, -heel * 0.6 * unit, 0) end
	foot, ankle = floor.Rotation * foot, floor * ankle
	-- still out of reach: the foot leaves the ground and hangs under the body, a little pulled up
	local off = smooth(((ankle - hip).Magnitude / reach - 1) / (if not s.giant then 0.3 elseif leg.front then GIANT.LetGo[1] else GIANT.LetGo[2]))
	if paw then off = 0 end
	if p.timed > 0 then off += ((if leg.front then p.hang else p.trail) - off) * p.timed end
	if off > 0 then
		local under = if leg.front or p.timed == 0 then Vector3.new(0, 0.55, -0.35) else Vector3.new(0, 0.15, 0.5)
		if s.giant and not leg.front then under = GIANT.Trail end -- after the push the hind legs trail
		ankle = ankle:Lerp(trunk * (leg.ankle + under * unit), off)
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
	local slow, giant = s.slow, s.giant
	local at, unit, hip, time, dt = s.body.at, s.unit, s.hip, g.time / slow, math.clamp(g.dt, 0, 0.25) / slow
	local landed = g.landed / slow
	if giant and g.left then landed = -g.left / slow end
	local floor = if giant and g.floor then g.floor else CFrame.identity
	local p = mix(g.act or REST, REST, 0)
	local leap = g.act and g.act.leap
	if leap then s.leapAt = (leap - 1) * (if giant then -GIANT_LEAP[1].at else CROUCH) else s.leapAt += dt end
	local leaping = s.leapAt < LEAPT and landed > LANDED
	if leaping and giant then
		p = through(GIANT_LEAP, s.leapAt)
	elseif leaping then
		p = through(LEAP, s.leapAt)
		-- the path leaves at one speed for every size, but short legs push slower: a small body lags behind the path at first, a large one runs ahead
		local since = math.max(0, s.leapAt)
		local behind = (1 / hip - 1 / G.LeapHip) * G.LeapAway * since * math.exp(-since / G.LeapLag)
		p.drop += behind * 0.75 / G.Sink
		p.fwd -= behind * 0.65
	end
	local over = if giant then GIANT_LANDING[#GIANT_LANDING].at else LANDED
	local landing = if landed < over then 1 - smooth((landed - over + HANDOVER) / HANDOVER) else 0
	if landing > 0 then p = mix(p, through(if giant then GIANT_LANDING else LANDING, landed), landing) end
	local called = g.act and g.act.roarAt
	if called then s.roarAt = called else s.roarAt += dt end
	local roar = s.roarAt
	-- it goes on by itself to its last breath, unless another act wants the body
	local shown = if called or not g.act then smooth((roar + 0.46) / 0.2) * (1 - smooth((roar - ROAR.Hold) / ROAR.Settle)) else 0
	s.roaring = if called or not g.act then shown else math.max(0, s.roaring - 5 * dt)
	local cry = s.roaring
	local hold = smooth((roar + 0.04) / 0.1) * (1 - smooth((roar - ROAR.Hold + 0.1) / 0.3)) * cry -- the voice
	if cry > 0 then
		local up = mix(ROAR.Gather, ROAR.Cry, stage(roar, ROAR.Chest))
		up.low, up.lowAt, up.head = ROAR.Gather.low, ROAR.Gather.lowAt, ROAR.Gather.head -- the neck rises by its own joints, below
		up.open += ROAR.WingsOpen * smooth(roar / 1.05)
		up.tailLow *= 1 - smooth((roar - ROAR.LashLate + 0.3) / 0.3)
		up.still = 1
		local air = smooth(math.clamp(roar, 0, ROAR.Hold) / ROAR.Hold)
		up.chest += (ROAR.Swell - up.chest) * smooth((roar + 0.42) / 0.36)
		up.chest += (ROAR.Empty - up.chest) * air
		p = mix(p, up, cry)
	end
	if roar < 3 then p.chest += ROAR.Breath * math.sin(math.pi * math.clamp((roar - ROAR.BreathAt) / ROAR.BreathLong, 0, 1)) ^ 2 end
	local busy = if landed < LOOK.out then 0 else p.still * (1 - cry) -- the roar gathers itself from LOOK.out on

	-- the look: only at somebody, and only until the next act begins
	local want = if g.gaze then (1 - busy) else 0
	s.gazing += math.clamp(want - s.gazing, -G.GazeIn * dt, G.GazeIn * dt)
	local looking = s.gazing * smooth((landed - LOOK.from) / (LOOK.full - LOOK.from)) * (1 - smooth((landed - LOOK.out) / (LOOK.over - LOOK.out)))
	if looking > 0 and landed < LOOK.over then p = mix(p, LOOK.pose, looking * (1 - landing)) end
	local spread = if giant then 0 else (1 - smooth((landed - SPREAD.hold) / (SPREAD.over - SPREAD.hold))) * (1 - cry)
	if spread > 0 then
		p.wings = math.max(p.wings * (1 - landing), spread)
		p.wingUp += (SPREAD.up - p.wingUp) * spread
		p.wingBack *= 1 - spread
		p.open += (1 - p.open) * spread
	end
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
	-- the voice runs through the body from the chest to the head: later and stronger the further out
	local function tremble(late: number): number
		return (math.sin(time * ROAR.Fast - late * 1.1) + 0.6 * math.sin(time * ROAR.Slow - late * 0.8 + 1)) * hold
	end
	local heading = CFrame.Angles(0, rad(p.yaw), 0)
	local tilt = CFrame.Angles(pitch * G.BodyShare, 0, rad(p.roll) * 0.6 + sway * G.ShiftRoll)
	local upright = CFrame.identity -- the root may be tipped by its flight: the giant's own pose is held against the ground
	if g.floor and giant then
		local side = math.asin(math.clamp(floor.LookVector.X, -1, 1))
		upright = pivot(s.hind, floor.Rotation * CFrame.Angles(0, side, 0))
	end
	local body = upright * CFrame.new(sway * G.Shift * unit, -sink, -p.fwd * hip) * pivot(s.hind, tilt)
	local turns: { [string]: CFrame } = {}
	turns.Body = CFrame.new(heading * (body * at.Body) - at.Body) * heading * body.Rotation
	local full = p.chest - 1 -- a deep breath lifts and opens the chest
	turns.Chest = CFrame.new(0, (breath * G.BreathLift * live + full * 0.9) * unit, -full * 0.5 * unit)
		* CFrame.Angles(pitch * G.ChestShare + breath * G.BreathPitch * live + full * 0.35 + tremble(0) * ROAR.ShakeChest, 0, rad(p.roll) * 0.4 - sway * G.ShiftRoll * 0.6)
	turns.Hips = CFrame.Angles(pitch * G.HipsShare, 0, 0)
	local chest = body * pivot(at.Chest, turns.Chest)
	-- the chest stops softly at the ground: the front of the trunk stays up, the hips still sink
	local keel = chest * (if giant then s.keel else G.Keel * unit)
	local deep, soft = G.KeelFloor * unit - (if giant then (floor:Inverse() * keel).Y else keel.Y), G.KeelSoft * unit
	local held = if deep <= -soft then 0 elseif deep < soft then (deep + soft) ^ 2 / (4 * soft) else deep
	local raise = held / (s.hind.Z - keel.Z)
	if raise > 0 then
		tilt = CFrame.Angles(raise, 0, 0) * tilt
		body = upright * CFrame.new(sway * G.Shift * unit, -sink, -p.fwd * hip) * pivot(s.hind, tilt)
		turns.Body = CFrame.new(heading * (body * at.Body) - at.Body) * heading * body.Rotation
		chest = body * pivot(at.Chest, turns.Chest)
	end
	local hips = body * pivot(at.Hips, turns.Hips)
	for _, leg in s.legs do
		stand(s, leg, if leg.front then chest else hips, p, time, floor, turns)
	end

	-- the weight on the spring: `lag` > 0 while neck and tail are still above where the trunk has gone
	local goal = (body * at.Chest).Y - at.Chest.Y
	local steps = math.max(4, math.ceil(dt / 0.025))
	for _ = 1, steps do
		local h = dt / steps
		s.lateSpeed += ((goal - s.late) * G.LateSpring ^ 2 - 2 * G.LateDamp * G.LateSpring * s.lateSpeed) * h
		s.late += s.lateSpeed * h
	end
	local lag = math.clamp((s.late - goal) / unit, -1, 1)

	-- neck: a bend spread over three joints, or as far down as brings the head to lowAt
	local chestUp = pitch * (G.BodyShare + G.ChestShare) + raise + full * 0.35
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
	local sweep = -ROAR.Sweep * math.cos(math.pi * smooth((roar - 0.05) / (ROAR.Hold - 0.1))) * stage(roar, ROAR.Head) * cry
	neckYaw += sweep * 0.6
	headYaw += sweep
	if roar < 3 then bend -= ROAR.BreathNod * math.sin(math.pi * math.clamp((roar - ROAR.BreathAt - 0.12) / ROAR.BreathLong, 0, 1)) ^ 2 end
	local over = if roar > -0.02 then ROAR.Over * math.sin(math.min((roar + 0.02) * 9, math.pi)) * math.exp(-(roar + 0.02) * ROAR.OverFade) * 2 else 0
	local now = chest
	for i, piece in s.neck do
		local up = bend * piece.share
		if cry > 0 then
			up += (ROAR.Bend[i] + over * piece.share - up) * stage(roar, ROAR.Neck[i]) * cry
			up += tremble(i) * ROAR.ShakeNeck
		end
		local turn = CFrame.Angles(0, neckYaw * piece.share, 0) * CFrame.Angles(up, 0, 0)
		turns[piece.name] = turn
		now *= pivot(at[piece.name], turn)
	end
	s.headAt = now * at.Head
	-- the head keeps its own level: where it looks does not depend on what the neck does under it
	local nose = (chestUp + bend) * 0.7 * (1 - p.low) + rad(p.head) - lag * G.LateNeck * 0.6
	nose += (s.gazePitch + rad(p.head) - nose) * gazing
	if cry > 0 then -- the mouth opens at the player: the snout a little above the line to their head
		local aim = ROAR.NoGaze + (s.gazePitch - ROAR.NoGaze) * gazing + ROAR.Snout + over * 0.4
		local low = rad(ROAR.Gather.head)
		nose += (low + (aim - low) * stage(roar, ROAR.Head) - nose) * cry
		nose += tremble(4) * ROAR.ShakeHead
	end
	local face = CFrame.Angles(0, headYaw, 0) * CFrame.Angles(nose + rad(shake * 1.5), 0, 0) * CFrame.Angles(0, 0, rad(p.headRoll) + tremble(5.5) * ROAR.ShakeRoll)
	turns.Head = now.Rotation:Inverse() * face
	local jaw = p.jaw + shake * 3
	if cry > 0 then
		local wide = ROAR.JawOpen * stage(roar, ROAR.Jaw) * (1 - smooth((roar - ROAR.Hold + 0.05) / 0.4))
		jaw += (wide + tremble(6) * 1.5 - jaw) * cry
	end
	turns.Jaw = CFrame.Angles(-rad(math.max(0, jaw)), 0, 0)

	local lash = ROAR.Lash * smooth((roar - ROAR.LashLate + 0.2) / 0.3) * (1 - smooth((roar - ROAR.Hold - 0.2) / 0.6))
	if g.act and not called then lash *= cry end -- another act has the body
	-- tail: each piece has a slope of its own above the ground, and follows the one before it late
	local height, before = (hips * at.Tail1).Y, pitch * (G.BodyShare + G.HipsShare) + raise
	for i, piece in s.tail do
		local up = piece.up - rad(p.tail) * (0.4 + 0.12 * i) + lag * G.LateTail * i + math.sin(time * 1.1 - i * 0.7) * 0.03 * live
		local flat = math.asin(math.clamp((G.TailLow * hip - height) / (piece.long * 1.5), -0.5, 0.25))
		up += (flat - up) * p.tailLow
		local floor = (if giant then G.GiantTail[i] else G.TailRadius[i]) * unit - height
		up = math.max(up, math.asin(math.clamp(floor / piece.long, -1, 0.6)))
		height += piece.long * math.sin(up)
		local turned = piece.up - up
		turns[piece.name] = CFrame.Angles(0, rad(p.tailCurl) * 0.67 + math.sin(time * 0.9 - i * 0.65) * (0.03 + 0.012 * i) * live
			+ lash * math.sin((roar - ROAR.LashLate) * ROAR.LashRate - i * 0.75) * (0.5 + 0.18 * i), 0) * CFrame.Angles(turned - before, 0, 0)
		before = turned
	end

	-- wings: folded unless an act opens them; the fingers close first, the shoulder last
	local open = math.min(p.wings, 1) * p.open * (1 - math.clamp((p.wingBack - G.FoldFrom) / G.FoldOver, 0, 1))
	local shut = 1 - open
	local lift = (rad(math.max(p.wingUp, if giant then GIANT.WingLow else G.WingLow)) - s.wingUp) * open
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
		if p.wingTip ~= 0 then
			for part, share in { _Forearm = 0.45, _Outer = 0.55 } do
				local joint = "Wing" .. side .. part
				turns[joint] = CFrame.Angles(0, 0, x * rad(p.wingTip) * share * open) * (turns[joint] or CFrame.identity)
			end
		end
	end
	return turns
end

return table.freeze(DragonGround)
