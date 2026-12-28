--!strict
-- Hand-made corrections that carry the blade around the head and chest where a recorded swing goes through them.
-- The recordings were made on a slimmer body than ours. MocapPlayer applies this once, when it builds a clip: the
-- hand moves and turns, both arms follow, everything else in the clip stays as recorded.
--
-- Each key: { clip second, move right, up, back (studs), turn about the chest's X, Y, Z (degrees) }, in UpperTorso space.
-- Every path starts and ends with nothing, so the poses around the contact moments (0.05 s before to 0.08 s after) are
-- the recorded ones. Timing: SwordSets. Fitted to the small (0.7), normal and large (1.4) body at once.

type Key = { number }
type Path = { Key }

local SwordPaths = {}

SwordPaths.paths = {
	TCSwordCombo = {
		-- after light 1 and the heavy, into light 2: the blade stays beside the left shoulder
		{
			{ 0.9, 0, 0, 0, 0, 0, 0 },
			{ 0.99, 0, 0.02, -0.08, -4, -7, -8 },
			{ 1.07, -0.06, -0.09, -0.16, -10, -13, -16 },
			{ 1.16, -0.29, -0.45, -0.21, -21, -15, -28 },
			{ 1.25, -0.37, -0.5, -0.3, -35, -21, -40 },
			{ 1.33, -0.19, -0.22, -0.5, -29, -24, -44 },
			{ 1.4, 0.14, 0.07, -0.55, -14, -23, -40 },
			{ 1.4667, 0, 0, 0, 0, 0, 0 },
		},
		-- after light 3 the blade rests beside the head; into light 4 it goes around the left and over the head
		{
			{ 2.6667, 0, 0, 0, 0, 0, 0 },
			{ 2.73, -0.04, -0.07, -0.1, -5, -8, -9 },
			{ 2.79, -0.09, -0.14, -0.23, -11, -16, -17 },
			{ 2.86, -0.14, -0.2, -0.4, -19, -27, -26 },
			{ 2.95, -0.16, -0.17, -0.46, -26, -30, -30 },
			{ 3.08, -0.19, -0.07, -0.5, -29, -22, -25 },
			{ 3.24, -0.19, 0.17, -0.87, -41, -25, -34 },
			{ 3.4, -0.22, 0.28, -0.84, -35, -31, -36 },
			{ 3.5, -0.24, 0.22, -0.64, -3, -26, -20 },
			{ 3.6, -0.27, 0.16, -0.68, -8, -38, -43 },
			{ 3.7, -0.05, 0.27, -0.59, -27, -8, -56 },
			{ 3.8, 0.33, 0.33, -0.29, -62, 13, -22 },
			{ 3.925, 0, 0, 0, 0, 0, 0 },
		},
	},
	TCSwordWild = {
		-- heavy windup: the handle goes up beside the head, not through it
		{
			{ 4.98, 0, 0, 0, 0, 0, 0 },
			{ 5.06, 0.16, 0.16, -0.04, 6, -7, 0 },
			{ 5.11, 0.3, 0.22, -0.11, 7, -10, 4 },
			{ 5.16, 0.42, 0.28, -0.16, 6, -11, 10 },
			{ 5.21, 0.34, 0.31, -0.18, 4, -8, 8 },
			{ 5.245, 0.17, 0.26, -0.14, -1, -5, 2 },
			{ 5.2833, 0, 0, 0, 0, 0, 0 },
		},
	},
} :: { [string]: { Path } }

-- The left hand goes along while it is at the handle: fully within NEAR studs of the right one, not at all from FAR.
local NEAR, FAR = 0.65, 1.0

-- The R15 arm the clips were made for (tools/mocap/retarget.py).
type Arm = { shoulder: Vector3, upper: Vector3, lower: Vector3, hand: Vector3 }
local function arm(side: number): Arm
	return {
		shoulder = Vector3.new(0.972 * side, 0.598, 0),
		upper = Vector3.new(0.501 * side, -0.774, 0), -- shoulder to elbow
		lower = Vector3.new(0, -0.807, 0), -- elbow to wrist
		hand = Vector3.new(0, -0.132, 0), -- wrist to the middle of the hand
	}
end
local RIGHT, LEFT = arm(1), arm(-1)

local function smooth(x: number): number
	x = math.clamp(x, 0, 1)
	return x * x * (3 - 2 * x)
end

-- One value of the path at time t: a smooth curve through the keys, at rest at both ends.
local function valueAt(path: Path, t: number, v: number): number
	local i = 1
	while i < #path - 1 and t >= path[i + 1][1] do
		i += 1
	end
	local a, b = path[i], path[i + 1]
	local before, after = path[i - 1], path[i + 2]
	local span = b[1] - a[1]
	local slopeA = if before then (b[v] - before[v]) / (b[1] - before[1]) else 0
	local slopeB = if after then (after[v] - a[v]) / (after[1] - a[1]) else 0
	local u = math.clamp((t - a[1]) / span, 0, 1)
	local u2, u3 = u * u, u * u * u
	return (2 * u3 - 3 * u2 + 1) * a[v]
		+ (u3 - 2 * u2 + u) * span * slopeA
		+ (3 * u2 - 2 * u3) * b[v]
		+ (u3 - u2) * span * slopeB
end

-- Middle of the hand (its turn included) in UpperTorso space.
local function handAt(a: Arm, shoulder: CFrame, elbow: CFrame, wrist: CFrame): CFrame
	local turn = shoulder * elbow * wrist
	return turn + a.shoulder + shoulder * (a.upper + elbow * a.lower) + turn * a.hand
end

-- Brings the hand to goal with as little change as possible: the elbow opens or closes, then the whole arm swings over.
local function reach(a: Arm, shoulder: CFrame, elbow: CFrame, goal: CFrame): (CFrame, CFrame, CFrame)
	local turn = goal.Rotation
	local toWrist = goal.Position - turn * a.hand - a.shoulder
	local lower = elbow * a.lower
	local axis = a.upper:Cross(lower).Unit
	local L1, L2 = a.upper.Magnitude, a.lower.Magnitude
	local was = math.acos(math.clamp(a.upper:Dot(lower) / (L1 * L2), -1, 1))
	local now = math.acos(math.clamp((toWrist:Dot(toWrist) - L1 * L1 - L2 * L2) / (2 * L1 * L2), -0.9, 0.9995))
	local newElbow = CFrame.fromAxisAngle(axis, now - was) * elbow
	local along = shoulder * (a.upper + newElbow * a.lower)
	local newShoulder = CFrame.fromRotationBetweenVectors(along.Unit, toWrist.Unit) * shoulder
	return newShoulder, newElbow, (newShoulder * newElbow):Inverse() * turn
end

-- Corrects one frame of a clip in place. joints: joint name -> index in the frame; t: clip second.
function SwordPaths.apply(name: string, joints: { [string]: number }, frame: { CFrame }, t: number)
	local paths = SwordPaths.paths[name]
	if not paths then
		return
	end
	for _, path in paths do
		if t >= path[1][1] and t <= path[#path][1] then
			local move = Vector3.new(valueAt(path, t, 2), valueAt(path, t, 3), valueAt(path, t, 4))
			local spin = Vector3.new(valueAt(path, t, 5), valueAt(path, t, 6), valueAt(path, t, 7))
			local angle = spin.Magnitude
			if move.Magnitude < 1e-3 and angle < 0.05 then
				return
			end
			local axis = if angle > 1e-3 then spin.Unit else Vector3.yAxis
			local function turnBy(part: number): CFrame
				return CFrame.fromAxisAngle(axis, math.rad(angle) * part)
			end
			local rs, re, rw = joints.RightShoulder, joints.RightElbow, joints.RightWrist
			local ls, le, lw = joints.LeftShoulder, joints.LeftElbow, joints.LeftWrist
			local right = handAt(RIGHT, frame[rs], frame[re], frame[rw])
			local left = handAt(LEFT, frame[ls], frame[le], frame[lw])
			local at = right.Position + move
			frame[rs], frame[re], frame[rw] = reach(RIGHT, frame[rs], frame[re], turnBy(1) * right.Rotation + at)

			local apart = left.Position - right.Position
			local with = smooth((FAR - apart.Magnitude) / (FAR - NEAR))
			if with > 0 then
				local held = at + turnBy(1) * apart
				frame[ls], frame[le], frame[lw] =
					reach(LEFT, frame[ls], frame[le], turnBy(with) * left.Rotation + left.Position:Lerp(held, with))
			end
			return
		end
	end
end

return SwordPaths
