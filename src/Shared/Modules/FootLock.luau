--!strict
-- Foot locking for R15 walk animations: while the animation has a foot down, that foot stays pinned to the
-- spot in the world where it landed, and two-bone leg IK bends hip + knee to keep it there. When the
-- animation lifts the foot, it is released and eases back to where the animation wants it. Stops the
-- "gliding" look when the body moves faster or in a different direction than the clip's feet.
--
-- Works on a pose (joint name -> Transform) before it is written; returns a new pose.

local Config = require(script.Parent.Parent:WaitForChild("Config"))
local CLIP = Config.ClipFeet

export type Pose = { [string]: CFrame }
-- A swing that shows its clip's own steps. limit = studs a held foot may be off from the clip before it takes a
-- quick step; lunge = the body is in its lunge (so its speed is not walking).
export type ClipSwing = { limit: number, lunge: boolean }

type Leg = {
	hip0: CFrame, -- LowerTorso hip attachment
	hip1: CFrame, -- UpperLeg hip attachment
	knee0: CFrame, -- UpperLeg knee attachment
	knee1: CFrame, -- LowerLeg knee attachment
	ankle0: CFrame, -- LowerLeg ankle attachment
	ankle1: CFrame, -- Foot ankle attachment
	L1: number,
	L2: number,
	lock: Vector3?, -- pinned ankle position (world)
	releaseFrom: Vector3?,
	releaseT: number,
	-- procedural stepping
	planted: Vector3?, -- where this foot stands (world, horizontal position used)
	plantedRot: CFrame?, -- the planted foot's world rotation (it keeps pointing where it landed)
	stepFromRot: CFrame?,
	stepFrom: Vector3?,
	stepTo: Vector3?,
	stepT: number,
	lead: boolean?, -- this step goes in front of the other foot (along the travel direction)
	-- the clip's own steps
	shown: Vector3?, -- where the ankle was put last frame (world)
	pin: Vector3?, -- the spot this foot is held on while the clip has it on the ground
	off: Vector3?, -- shown minus clip, eased out while the foot is in the air
	offT: number,
	shownRot: CFrame?, -- how the foot was turned last frame (world)
	rotFrom: CFrame?, -- foot turn when the clip's steps took over, eased out
	rotT: number,
	hop: Vector3?, -- where a quick step to the clip's spot started (nil = not in one)
	hopT: number,
	hopAim: Vector3?, -- where it will land
	lift: number, -- height left over from the way of standing before, eased out
}
type Rig = { root0: CFrame, root1: CFrame, legs: { [string]: Leg }, restY: number }

local FootLock = {}

local PLANT_HEIGHT = 0.12 -- a foot this close to the lower foot's height counts as down
local MAX_DRIFT = 1.8 -- if the pinned foot gets this far from where the animation wants it, re-plant it
local RELEASE_TIME = 0.12 -- ease from the pinned spot back to the animation after lift-off

local _rigs: { [Model]: Rig | false } = setmetatable({}, { __mode = "k" }) :: any

local function att(model: Model, part: string, name: string): CFrame?
	local p = model:FindFirstChild(part)
	local a = p and p:FindFirstChild(name)
	return if a and a:IsA("Attachment") then a.CFrame else nil
end

local function getRig(model: Model): Rig?
	local cached = _rigs[model]
	if cached ~= nil then
		return cached or nil
	end
	local root0 = att(model, "HumanoidRootPart", "RootRigAttachment")
	local root1 = att(model, "LowerTorso", "RootRigAttachment")
	local legs: { [string]: Leg } = {}
	local ok = root0 ~= nil and root1 ~= nil
	for _, side in { "Left", "Right" } do
		local hip0 = att(model, "LowerTorso", side .. "HipRigAttachment")
		local hip1 = att(model, side .. "UpperLeg", side .. "HipRigAttachment")
		local knee0 = att(model, side .. "UpperLeg", side .. "KneeRigAttachment")
		local knee1 = att(model, side .. "LowerLeg", side .. "KneeRigAttachment")
		local ankle0 = att(model, side .. "LowerLeg", side .. "AnkleRigAttachment")
		local ankle1 = att(model, side .. "Foot", side .. "AnkleRigAttachment")
		if hip0 and hip1 and knee0 and knee1 and ankle0 and ankle1 then
			legs[side] = {
				hip0 = hip0,
				hip1 = hip1,
				knee0 = knee0,
				knee1 = knee1,
				ankle0 = ankle0,
				ankle1 = ankle1,
				L1 = (knee0.Position - hip1.Position).Magnitude,
				L2 = (ankle0.Position - knee1.Position).Magnitude,
				lock = nil,
				releaseFrom = nil,
				releaseT = 0,
				planted = nil,
				plantedRot = nil,
				stepFromRot = nil,
				stepFrom = nil,
				stepTo = nil,
				stepT = 0,
				shown = nil,
				pin = nil,
				off = nil,
				offT = 0,
				shownRot = nil,
				rotFrom = nil,
				rotT = 0,
				hop = nil,
				hopT = 0,
				lift = 0,
			}
		else
			ok = false
		end
	end
	local rig: Rig? = nil
	if ok then
		-- ankle height under the root while standing straight = a foot on the ground
		local l = legs.Left
		local rest = (root0 :: CFrame) * (root1 :: CFrame):Inverse() * l.hip0 * l.hip1:Inverse() * l.knee0 * l.knee1:Inverse() * l.ankle0
		rig = { root0 = root0 :: CFrame, root1 = root1 :: CFrame, legs = legs, restY = rest.Y }
	end
	_rigs[model] = rig or false
	return rig
end

-- Rotation whose Y axis is y and whose Z axis is as close as possible to zHint.
local function frameYZ(y: Vector3, zHint: Vector3): CFrame
	local z = zHint - y * zHint:Dot(y)
	if z.Magnitude < 1e-4 then
		z = Vector3.new(0, 0, 1) - y * y.Z
	end
	z = z.Unit
	return CFrame.fromMatrix(Vector3.zero, y:Cross(z), y, z)
end

-- Forget pinned feet (call when the walk layer stops: attacks, sprint, jumping).
function FootLock.reset(model: Model)
	local rig = getRig(model)
	if rig then
		for _, leg in rig.legs do
			leg.lock, leg.releaseFrom = nil, nil
			leg.planted, leg.stepFrom, leg.stepTo = nil, nil, nil
			leg.plantedRot, leg.stepFromRot = nil, nil
			leg.shown, leg.shownRot, leg.pin, leg.off, leg.lift = nil, nil, nil, nil, 0
		end
		(rig :: any).mode = "step"
	end
end

function FootLock.apply(model: Model, pose: Pose, dt: number): Pose
	local rig = getRig(model)
	local hrp = model:FindFirstChild("HumanoidRootPart")
	if not rig or not hrp or not hrp:IsA("BasePart") or not pose.Root then
		return pose
	end
	local lt = hrp.CFrame * rig.root0 * pose.Root * rig.root1:Inverse()

	-- forward kinematics of the animation's legs
	type Fk = { ul: CFrame, ll: CFrame, ft: CFrame, hip: Vector3, knee: Vector3, ankle: Vector3, height: number }
	local fk: { [string]: Fk } = {}
	for side, leg in rig.legs do
		local hipT, kneeT, ankleT = pose[side .. "Hip"], pose[side .. "Knee"], pose[side .. "Ankle"]
		if not (hipT and kneeT and ankleT) then
			return pose
		end
		local ul = lt * leg.hip0 * hipT * leg.hip1:Inverse()
		local ll = ul * leg.knee0 * kneeT * leg.knee1:Inverse()
		local ft = ll * leg.ankle0 * ankleT * leg.ankle1:Inverse()
		local ankle = (ll * leg.ankle0).Position
		fk[side] = {
			ul = ul,
			ll = ll,
			ft = ft,
			hip = (lt * leg.hip0).Position,
			knee = (ul * leg.knee0).Position,
			ankle = ankle,
			height = hrp.CFrame:PointToObjectSpace(ankle).Y,
		}
	end
	local lowest = math.min(fk.Left.height, fk.Right.height)

	local out = table.clone(pose)
	for side, leg in rig.legs do
		local f = fk[side]
		local planted = f.height < lowest + PLANT_HEIGHT
		local target = f.ankle
		if planted then
			if not leg.lock or (leg.lock - f.ankle).Magnitude > MAX_DRIFT then
				leg.lock = f.ankle
			end
			leg.releaseFrom = nil
			target = leg.lock :: Vector3
		else
			if leg.lock then
				leg.releaseFrom, leg.releaseT, leg.lock = leg.lock, 0, nil
			end
			if leg.releaseFrom then
				leg.releaseT += dt
				local k = math.clamp(leg.releaseT / RELEASE_TIME, 0, 1)
				k = k * k * (3 - 2 * k)
				target = (leg.releaseFrom :: Vector3):Lerp(f.ankle, k)
				if k >= 1 then
					leg.releaseFrom = nil
				end
			end
		end
		if (target - f.ankle).Magnitude < 1e-3 then
			continue
		end

		-- two-bone IK: hip -> knee -> ankle, knee bending the way the animation's knee points
		local d = target - f.hip
		local dist = math.clamp(d.Magnitude, math.abs(leg.L1 - leg.L2) + 0.01, leg.L1 + leg.L2 - 0.001)
		local dir = d.Unit
		local a = (leg.L1 * leg.L1 - leg.L2 * leg.L2 + dist * dist) / (2 * dist)
		local h = math.sqrt(math.max(leg.L1 * leg.L1 - a * a, 0))
		local pole = f.knee - f.hip
		pole -= dir * pole:Dot(dir)
		if pole.Magnitude < 1e-4 then
			pole = f.ul.LookVector
		end
		local knee = f.hip + dir * a + pole.Unit * h
		local ankle = f.hip + dir * dist

		local ulRot = frameYZ((f.hip - knee).Unit, f.ul.ZVector)
		local llRot = frameYZ((knee - ankle).Unit, f.ll.ZVector)
		local hipFrame = (lt * leg.hip0).Rotation
		out[side .. "Hip"] = hipFrame:Inverse() * ulRot * leg.hip1.Rotation
		local kneeFrame = ulRot * leg.knee0.Rotation
		out[side .. "Knee"] = kneeFrame:Inverse() * llRot * leg.knee1.Rotation
		local ankleFrame = llRot * leg.ankle0.Rotation
		out[side .. "Ankle"] = ankleFrame:Inverse() * f.ft.Rotation * leg.ankle1.Rotation -- foot keeps the animation's angle
	end
	return out
end

-- ===== procedural stepping =====
-- The pose keeps its stance (e.g. the idle); the feet stay planted in the world and take a quick arced step
-- whenever the body has moved (or turned) too far from them, one foot at a time - like a fencer's advance.
-- No foot ever moves while it is on the ground, so nothing slides, in any direction.

local STEP_TRIGGER = 0.55 -- a foot this far (horizontally) from where the stance wants it starts a step
local STEP_TIME_SLOW, STEP_TIME_FAST = 0.3, 0.21 -- seconds per step, standing still vs moving at ~10 studs/s
local STEP_HEIGHT = 0.22 -- lift at the middle of a step
local KNEE_TURN = 0.4 -- a foot held this far from the clip's spot bends its knee toward its toes
local STEP_EDGE = 0.12 -- a quick step only lifts / only lowers the foot in this first / last part of it
local TURN_TRIGGER = math.rad(30) -- body turned this far from a planted foot -> that foot steps around
local MIN_GAP = 0.35 -- along the travel direction, the back foot stays at least this far behind the front one
local STEP_LEAD = 0.6 -- land ahead of the moving body by this fraction of a step's travel
local MOVE_LEAN = math.rad(6) -- body lean into the motion at ~7 studs/s
local STEP_SINK = 0.22 -- hips drop this much while moving, so the knees bend and the planted foot stays reachable
local LEAD_TRIGGER = 0.6 -- the foot on the side you're moving toward steps at this fraction of STEP_TRIGGER

local function solveLeg(leg: Leg, lt: CFrame, ul: CFrame, ll: CFrame, ft: CFrame, hip: Vector3, kneeAnim: Vector3, target: Vector3, out: Pose, side: string): Vector3
	local d = target - hip
	local dist = math.clamp(d.Magnitude, math.abs(leg.L1 - leg.L2) + 0.01, leg.L1 + leg.L2 - 0.001)
	local dir = d.Unit
	local a = (leg.L1 * leg.L1 - leg.L2 * leg.L2 + dist * dist) / (2 * dist)
	local h = math.sqrt(math.max(leg.L1 * leg.L1 - a * a, 0))
	local pole = kneeAnim - hip
	pole -= dir * pole:Dot(dir)
	if pole.Magnitude < 1e-4 then
		pole = ul.LookVector
	end
	local knee = hip + dir * a + pole.Unit * h
	local ankle = hip + dir * dist
	local ulRot = frameYZ((hip - knee).Unit, ul.ZVector)
	local llRot = frameYZ((knee - ankle).Unit, ll.ZVector)
	out[side .. "Hip"] = (lt * leg.hip0).Rotation:Inverse() * ulRot * leg.hip1.Rotation
	out[side .. "Knee"] = (ulRot * leg.knee0.Rotation):Inverse() * llRot * leg.knee1.Rotation
	out[side .. "Ankle"] = (llRot * leg.ankle0.Rotation):Inverse() * ft.Rotation * leg.ankle1.Rotation
	return ankle
end

local function flat(p: Vector3): Vector3
	return Vector3.new(p.X, 0, p.Z)
end

local function smooth(k: number): number
	k = math.clamp(k, 0, 1)
	return k * k * (3 - 2 * k)
end

-- Puts both feet flat on the ground at given spots, with the hips lowered, whatever the length of the legs.
-- drop, x and z in leg lengths (x = right, z = back, from the middle of the body), toes in radians to the left.
export type FootSpot = { x: number, z: number, toes: number }
function FootLock.stand(model: Model, pose: Pose, drop: number, right: FootSpot, left: FootSpot): Pose
	local rig = getRig(model)
	if not rig or not pose.Root then
		return pose
	end
	local out = table.clone(pose)
	local size = rig.legs.Left.L1 + rig.legs.Left.L2
	out.Root = CFrame.new(0, -drop * size, 0) * pose.Root.Rotation
	local lt = rig.root0 * out.Root * rig.root1:Inverse()
	for side, spot in { Right = right, Left = left } do
		local leg = rig.legs[side]
		local ft = CFrame.Angles(0, spot.toes, 0)
		local hip = (lt * leg.hip0).Position
		solveLeg(leg, lt, ft, ft, ft, hip, hip + ft.LookVector, Vector3.new(spot.x * size, rig.restY, spot.z * size), out, side)
	end
	return out
end

-- The clip's own steps without sliding: a foot the clip has on the ground is held where it landed, a foot in the
-- air follows the clip. When the body does not travel the way the clip expects (short or no lunge, walking), the
-- held foot ends up too far from the clip's spot and takes a quick step to it, one foot at a time.
-- Works from the body's real movement, so it is the same for your own character, other players and NPCs.
-- Returns ankle targets and foot rotations.
local function clipSteps(rig: Rig, hrp: BasePart, pose: Pose, swing: ClipSwing, vel: Vector3, dt: number): { [string]: { target: Vector3, ft: CFrame } }?
	local speed = vel.Magnitude
	local walk = if not swing.lunge and speed > CLIP.WALK_SPEED then vel else Vector3.zero
	-- while walking a step lands a little ahead of the clip's spot, so the foot can stay down longer
	local lead = if walk == Vector3.zero then walk else walk.Unit * math.min(speed * CLIP.LEAD_TIME, swing.limit * 0.8)
	-- the clip's feet, before the sink and lean that step() adds to the body
	local lt = hrp.CFrame * rig.root0 * pose.Root * rig.root1:Inverse()
	local ground = hrp.Position.Y + rig.restY
	local result: { [string]: { target: Vector3, ft: CFrame } } = {}
	for _, side in { "Left", "Right" } do
		local leg = rig.legs[side]
		local other = rig.legs[if side == "Left" then "Right" else "Left"]
		local hipT, kneeT, ankleT = pose[side .. "Hip"], pose[side .. "Knee"], pose[side .. "Ankle"]
		if not (hipT and kneeT and ankleT) then
			return nil
		end
		local ll = lt * leg.hip0 * hipT * leg.hip1:Inverse() * leg.knee0 * kneeT * leg.knee1:Inverse()
		local ft = ll * leg.ankle0 * ankleT * leg.ankle1:Inverse()
		local c = (ll * leg.ankle0).Position
		if not leg.off then
			leg.off = if leg.shown then leg.shown - c else Vector3.zero
			leg.offT, leg.pin, leg.hop = 0, nil, nil
			leg.rotFrom, leg.rotT = leg.shownRot, 0
		end
		if leg.rotFrom then
			leg.rotT += dt
			local k = smooth(leg.rotT / CLIP.BLEND)
			ft = CFrame.new(ft.Position) * leg.rotFrom:Lerp(ft.Rotation, k)
			if k >= 1 then
				leg.rotFrom = nil
			end
		end
		leg.offT += dt
		local left = (leg.off :: Vector3) * (1 - smooth(leg.offT / CLIP.BLEND)) -- what is left of the offset
		local down = c.Y - ground < CLIP.DOWN_HEIGHT
		if down and not leg.hop then
			if not leg.pin then
				leg.pin = flat(c + left)
				left = Vector3.new(0, left.Y, 0)
				leg.off, leg.offT = left, 0
			end
			local miss = ((leg.pin :: Vector3) - flat(c)).Magnitude
			if miss > swing.limit and (not other.hop or miss > swing.limit * CLIP.BOTH_STEP) then
				leg.hop, leg.hopT, leg.hopAim, leg.pin = leg.pin, 0, nil, nil
			end
		end
		local target: Vector3
		if leg.hop then
			leg.hopT += dt
			local k = math.min(leg.hopT / CLIP.STEP_TIME, 1)
			-- the body keeps walking during the step: aim where the clip's spot will be when the foot lands
			local spot = flat(c) + lead + walk * CLIP.STEP_TIME * (1 - k)
			-- the landing spot settles while the foot comes down; the foot travels only while it is off the ground
			if leg.hopAim then
				spot = (leg.hopAim :: Vector3):Lerp(spot, 1 - k)
			end
			leg.hopAim = spot
			target = (leg.hop :: Vector3):Lerp(spot, smooth((k - STEP_EDGE) / (1 - 2 * STEP_EDGE)))
				+ Vector3.yAxis * (c.Y + left.Y + STEP_HEIGHT * math.sin(math.pi * k))
			if k >= 1 then
				leg.hop, leg.pin = nil, spot
			end
		elseif down then
			target = (leg.pin :: Vector3) + Vector3.yAxis * (c.Y + left.Y)
		else
			if leg.pin then
				left = leg.pin - flat(c) + Vector3.new(0, left.Y, 0)
				leg.off, leg.offT, leg.pin = left, 0, nil
			end
			target = c + left
		end
		-- when the swing ends, the planted feet carry on from exactly here
		leg.planted, leg.plantedRot = target, ft.Rotation
		leg.stepFrom, leg.stepTo, leg.stepFromRot = nil, nil, nil
		result[side] = { target = target, ft = ft }
	end
	return result
end

function FootLock.step(model: Model, pose: Pose, dt: number, free: { [string]: boolean }?, walking: boolean?, rootDrop: number?, swing: ClipSwing?): Pose
	local rig = getRig(model)
	local hrp = model:FindFirstChild("HumanoidRootPart")
	if not rig or not hrp or not hrp:IsA("BasePart") or not pose.Root then
		return pose
	end
	local v = hrp.AssemblyLinearVelocity
	local vel = Vector3.new(v.X, 0, v.Z)
	local speed = vel.Magnitude
	local stepTime = STEP_TIME_SLOW + (STEP_TIME_FAST - STEP_TIME_SLOW) * math.clamp(speed / 10, 0, 1)
	-- Knees: a straight-legged stance has no reach to spare, so a planted foot gets dragged. Sink the hips
	-- a little while moving (smoothed) so the legs can bend and actually hold the feet in place.
	local rigState = rig :: any
	local clipFeet = if swing then clipSteps(rig, hrp, pose, swing, vel, dt) else nil
	if not clipFeet then
		for _, leg in rig.legs do
			leg.pin, leg.off, leg.rotFrom, leg.hop = nil, nil, nil, nil
		end
	end
	-- with the clip's own steps the clip bends the knees itself, so the sink eases out
	local sinkGoal = if clipFeet then 0 else math.clamp(speed / 6, 0, 1) * STEP_SINK
	rigState.sink = (rigState.sink or 0) + (sinkGoal - (rigState.sink or 0)) * math.min(1, dt * 8)
	-- lean a few degrees into the direction of travel (in the root's frame), so moving looks intended
	-- rather than the legs running away from a stiff upper body
	local localVel = hrp.CFrame:VectorToObjectSpace(vel)
	local leanTarget = Vector3.new(localVel.Z, 0, -localVel.X) * (MOVE_LEAN / 7) -- axis: tip toward the motion
	rigState.lean = (rigState.lean or Vector3.zero):Lerp(leanTarget, math.min(1, dt * 6))
	local lean = rigState.lean :: Vector3
	pose = table.clone(pose)
	local sink = rigState.sink
	if walking then
		local dip = 0
		for _, leg in rig.legs do
			if leg.stepTo and leg.stepT < 1 / 3 then
				dip = math.max(dip, 0.05 * math.sin(math.pi * 3 * leg.stepT))
			end
		end
		sink += dip
	end
	local upright = hrp.CFrame * rig.root0 * pose.Root * rig.root1:Inverse() -- the body before the sink and the lean
	pose.Root = CFrame.new(0, -sink, 0) * CFrame.Angles(lean.X, 0, lean.Z) * pose.Root
	local lt = hrp.CFrame * rig.root0 * pose.Root * rig.root1:Inverse()

	type Fk = { ul: CFrame, ll: CFrame, ft: CFrame, hip: Vector3, knee: Vector3, ankle: Vector3 }
	local fk: { [string]: Fk } = {}
	for side, leg in rig.legs do
		local hipT, kneeT, ankleT = pose[side .. "Hip"], pose[side .. "Knee"], pose[side .. "Ankle"]
		if not (hipT and kneeT and ankleT) then
			return pose
		end
		-- A striking leg follows its own animation. Undo the procedural sink at the
		-- hip in joint space so all three original rotations remain intact.
		if free and free[side] then
			local lift = (lt * leg.hip0):VectorToObjectSpace(Vector3.yAxis * sink)
			hipT += lift
			pose[side .. "Hip"] = hipT
			leg.stepFrom, leg.stepTo, leg.stepFromRot = nil, nil, nil
			leg.stepT = 0
		end
		local ul = lt * leg.hip0 * hipT * leg.hip1:Inverse()
		local ll = ul * leg.knee0 * kneeT * leg.knee1:Inverse()
		local ft = ll * leg.ankle0 * ankleT * leg.ankle1:Inverse()
		if free and free[side] then
			leg.planted = (ll * leg.ankle0).Position
			leg.plantedRot = ft.Rotation
			leg.shown, leg.shownRot = leg.planted, leg.plantedRot
		end
		fk[side] = { ul = ul, ll = ll, ft = ft, hip = (lt * leg.hip0).Position, knee = (ul * leg.knee0).Position, ankle = (ll * leg.ankle0).Position }
	end

	-- Changing between the clip's steps and the procedural ones eases the height, so the foot does not pop.
	local mode = if clipFeet then "clip" else "step"
	local changed = mode ~= (rigState.mode or "step")
	if changed then
		rigState.mode, rigState.modeT = mode, 0
	end
	rigState.modeT = (rigState.modeT or 0) + dt
	local liftLeft = 1 - smooth(rigState.modeT / CLIP.BLEND)
	if clipFeet then
		local out = table.clone(pose)
		for side, leg in rig.legs do
			local f, want = fk[side], clipFeet[side]
			leg.lift = 0
			leg.shownRot = want.ft.Rotation
			-- the further the foot is held from the clip's spot, the more the knee follows the toes (no flipping knee)
			local toes = flat(want.ft.LookVector)
			local kneeHint = f.knee
			if toes.Magnitude > 1e-3 then
				local away = math.min(flat(want.target - f.ankle).Magnitude / KNEE_TURN, 1)
				kneeHint = f.knee:Lerp(f.hip + (f.knee - f.hip) * 0.5 + toes.Unit * 0.6, away)
			end
			leg.shown = solveLeg(leg, lt, f.ul, f.ll, want.ft, f.hip, kneeHint, want.target, out, side)
		end
		return out
	end

	-- start at most one new step at a time (the foot that is furthest behind); the other must be planted
	local anyStepping = false
	for _, leg in rig.legs do
		if leg.stepTo then
			anyStepping = true
		end
	end
	do
		-- Which foot steps: like a fencer, the foot on the side you're moving toward goes first (advancing:
		-- the front foot; retreating: the back foot; sideways: that side's foot) and the other follows once
		-- it has landed, so the legs never cross. Standing still/turning: the foot that's furthest off.
		local dirn = if speed > 0.5 then vel / speed else nil
		local best, bestSide = -math.huge, nil
		for side, leg in rig.legs do
			if not (free and free[side]) and leg.planted and not leg.stepTo then
				local err = (flat(leg.planted) - flat(fk[side].ankle)).Magnitude
				-- turning in place (shift lock + camera): the body twists away from the planted foot;
				-- once it is more than TURN_TRIGGER off, count it as far enough to step
				if leg.plantedRot then
					local a, b = flat(leg.plantedRot.LookVector), flat(fk[side].ft.LookVector)
					if a.Magnitude > 1e-3 and b.Magnitude > 1e-3 then
						local turn = math.acos(math.clamp(a.Unit:Dot(b.Unit), -1, 1))
						if turn > TURN_TRIGGER then
							err = math.max(err, STEP_TRIGGER * 1.01 + turn)
						end
					end
				end
				-- normally one foot at a time; if the body runs away from the planted foot too, let it go early
				local trigger = if anyStepping then STEP_TRIGGER * 2.2 else STEP_TRIGGER
				local other = rig.legs[if side == "Left" then "Right" else "Left"]
				local lead = 0
				if dirn and other then
					lead = (flat(fk[side].ankle) - flat(fk[if side == "Left" then "Right" else "Left"].ankle)):Dot(dirn)
				end
				if lead > 0.1 then
					trigger *= LEAD_TRIGGER -- the leading foot starts the step a bit earlier
				end
				if err > trigger then
					local score = err + (if lead > 0.1 then 10 else 0)
					if score > best then
						best, bestSide = score, side
					end
				end
			end
		end
		if bestSide then
			local leg = rig.legs[bestSide]
			leg.stepFrom = leg.planted
			leg.stepFromRot = leg.plantedRot
			leg.stepTo = fk[bestSide].ankle + vel * stepTime * STEP_LEAD
			leg.stepT = 0
			leg.lead = nil
		end
	end

	-- Never let the feet pass each other along the travel direction (no crossing/leapfrogging): the foot
	-- whose stance spot is further in the direction of travel stays at least MIN_GAP ahead of the other.
	local dirn2 = if speed > 0.5 then vel / speed else nil
	local function ordered(side: string, target: Vector3): Vector3
		if not dirn2 then
			return target
		end
		local otherSide = if side == "Left" then "Right" else "Left"
		local other = rig.legs[otherSide]
		local otherPos = other.stepTo or other.planted
		if not otherPos then
			return target
		end
		-- with the feet nearly side by side, keep the choice made earlier in this step (switching makes the foot jump)
		local ahead = (flat(fk[side].ankle) - flat(fk[otherSide].ankle)):Dot(dirn2)
		local leg = rig.legs[side]
		if leg.lead == nil or math.abs(ahead) > MIN_GAP then
			leg.lead = ahead > 0
		end
		-- both feet in the air: only one can go in front, or each pushes the other's landing spot further away
		if other.stepTo and other.lead == leg.lead then
			leg.lead = not leg.lead
		end
		local isLead = leg.lead
		local gap = (flat(target) - flat(otherPos :: Vector3)):Dot(dirn2)
		if isLead and gap < MIN_GAP then
			return target + dirn2 * (MIN_GAP - gap)
		elseif not isLead and gap > -MIN_GAP then
			return target - dirn2 * (gap + MIN_GAP)
		end
		return target
	end

	local out = table.clone(pose)
	for side, leg in rig.legs do
		if free and free[side] then continue end
		local f = fk[side]
		if not leg.planted then
			leg.planted = f.ankle
		end
		if not leg.plantedRot then
			leg.plantedRot = f.ft.Rotation
		end
		local footRot: CFrame = leg.plantedRot :: CFrame
		-- stance height: the hips sank and the body leaned, the feet did neither (the lean would push the front foot
		-- into the floor); the thrust already lowered Root, so give that back too
		local standY = (upright * lt:PointToObjectSpace(f.ankle)).Y + (rootDrop or 0)
		local target: Vector3
		if leg.stepTo and leg.stepFrom then
			leg.stepT += dt / stepTime
			-- keep aiming where the stance wants the foot (it moves with the body) plus the lead
			leg.stepTo = ordered(side, f.ankle + vel * stepTime * STEP_LEAD * (1 - math.min(leg.stepT, 1)))
			local k = math.clamp(leg.stepT, 0, 1)
			local e = k * k * (3 - 2 * k)
			local p = flat(leg.stepFrom):Lerp(flat(leg.stepTo :: Vector3), e)
			target = Vector3.new(p.X, standY + (if walking then 0.28 else STEP_HEIGHT) * math.sin(math.pi * k), p.Z)
			footRot = (leg.stepFromRot or f.ft.Rotation):Lerp(f.ft.Rotation, e) -- the foot turns while in the air
			if leg.stepT >= 1 then
				leg.planted = leg.stepTo
				leg.plantedRot = f.ft.Rotation
				leg.stepFrom, leg.stepTo, leg.stepFromRot = nil, nil, nil
			end
		else
			local p = leg.planted :: Vector3
			target = Vector3.new(p.X, standY, p.Z)
		end
		if changed then
			leg.lift = if leg.shown then leg.shown.Y - target.Y else 0
		end
		target += Vector3.yAxis * leg.lift * liftLeft
		-- knee points between where the hips want it and where the planted foot points (no twisted legs)
		local toes = flat(footRot.LookVector)
		local kneeHint = f.knee
		if toes.Magnitude > 1e-3 then
			kneeHint = f.hip + (f.knee - f.hip) * 0.5 + toes.Unit * 0.6
		end
		local ftPlanted = CFrame.new(f.ft.Position) * footRot
		leg.shownRot = footRot
		leg.shown = solveLeg(leg, lt, f.ul, f.ll, ftPlanted, f.hip, kneeHint, target, out, side)
	end
	return out
end

return FootLock
