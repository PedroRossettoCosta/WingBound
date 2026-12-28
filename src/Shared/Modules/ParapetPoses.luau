--!strict
-- T-076. Walking the parapet one step at a time: balancing over each step, near-falls, the crouch at a gap, the
-- leap and the low landing. Nothing is a clip: every pose is worked out from the step state in ParapetStep.
--
-- local walker = ParapetPoses.new(model)               nil when the R15 attachments are missing
-- local pose = walker:pose(attributes, rootCFrame, dt) { [joint name] = Transform }, all 15 joints
--   attributes = { Balance, ParapetStep, ParapetPose, ParapetPhase }
-- Make one walker per crossing and drop it afterwards. It never writes to the character.
--
-- How it works: a foot on the stone is held by its toe at one spot in the world. The hips are placed over the feet
-- (not over the root), as low as both legs need. Balance moves the hips first, then the chest, then the arms:
-- three springs in a row, so every correction travels up the body.
-- Angles are degrees. In root space X+ = right, Z- = ahead. Leaning forward and looking down are negative.

local Shared = script.Parent.Parent
local C: any = require(Shared:WaitForChild("ConfigParapet"))
local Path = require(script.Parent:WaitForChild("ParapetPath"))

export type Attributes = { Balance: number?, ParapetStep: number?, ParapetPose: string?, ParapetPhase: number? }
export type Pose = { [string]: CFrame }
export type Walker = { pose: (self: Walker, attributes: Attributes, rootCFrame: CFrame, dt: number) -> Pose }

local HALF_STONE = C.Width / 2
local EDGE_ROOM = 0.06 -- studs a foot keeps from the edge of a gap
local MARGIN = 0.03 -- studs a foot keeps from the edge of the stone
local LEG = 1.93 -- leg length of a normal avatar: distances marked "leg" below are for this size
local STRETCH = 0.985 -- a leg never gets straighter than this

local PEEL = 0.16 -- part of Reach where the heel comes up and the toe is still down
local CONTACT = 0.3 -- part of Plant where the toe touches
local HEEL_DOWN = 0.55 -- part of Plant where the heel is down
local HOVER_HEIGHT = 0.13 -- toe above the stone while it feels for it
local LIFT = 0.3 -- extra height of the foot while it passes the other
local TAKEOFF = 0.1 -- part of Leap before the feet leave the stone
local NEAR_FROM, NEAR_FULL = 0.55, 0.92 -- balance where the near-fall starts and is at its worst
local WINDMILL = 1.75 -- arm circles a second
local RELIEF = 1.25 -- seconds of catching breath after a near-fall

type Leg = {
	sign: number,
	h0: CFrame, h1: CFrame, k0: CFrame, k1: CFrame, a0: CFrame, a1: CFrame,
	thigh: Vector3, shin: Vector3, length: number,
	ankle: Vector3, -- from the bottom front edge of the foot (its toe) to the ankle
	width: number, -- of the foot
	long: number, -- of the foot
	side: number, -- how far from the middle of the stone it stands
	-- where the foot is now, in the world: toe on this spot, turned by yaw, heel up by pitch
	toe: Vector3, yaw: number, pitch: number,
	down: boolean,
	base: Vector3, -- toe without the near-fall swing
	from: Vector3, fromYaw: number, fromPitch: number, -- when the current pose started
}
type Spring = { x: number, v: number }

local Poses = {}
Poses.__index = Poses

local function smooth(a: number, b: number, v: number): number
	local t = math.clamp((v - a) / (b - a), 0, 1)
	return t * t * (3 - 2 * t)
end

local function mix(a: number, b: number, t: number): number
	return a + (b - a) * t
end

-- Up and down again: 0 at a and d, 1 between b and c.
local function hill(a: number, b: number, c: number, d: number, v: number): number
	return smooth(a, b, v) * (1 - smooth(c, d, v))
end

local function rot(x: number, y: number, z: number): CFrame
	return CFrame.Angles(0, math.rad(y), 0) * CFrame.Angles(math.rad(x), 0, 0) * CFrame.Angles(0, 0, math.rad(z))
end

local function spring(s: Spring, target: number, speed: number, damping: number, dt: number): number
	local steps = math.clamp(math.floor(dt * 120) + 1, 1, 12)
	local h = dt / steps
	for _ = 1, steps do
		s.v += (speed * speed * (target - s.x) - 2 * damping * speed * s.v) * h
		s.x += s.v * h
	end
	return s.x
end

-- A number from -1 to 1 that is the same every time for this step: no two steps alike, but nothing flickers.
local function vary(step: number, which: number): number
	local v = math.sin(step * 12.9898 + which * 78.233) * 43758.5453
	return 2 * (v - math.floor(v)) - 1
end

-- Slow wandering between -1 and 1.
local function drift(t: number, which: number): number
	return 0.5 * math.sin(t * 2.3 + which * 1.7) + 0.32 * math.sin(t * 3.9 + which * 4.1) + 0.18 * math.sin(t * 6.7 + which * 2.9)
end

local function flat(v: Vector3): Vector3
	return Vector3.new(v.X, 0, v.Z)
end

function Poses.new(model: Model): Walker?
	local frames: { [string]: CFrame } = {}
	for _, item in model:GetDescendants() do
		if item:IsA("Attachment") and item.Parent then
			frames[item.Parent.Name .. item.Name] = item.CFrame
		end
	end
	local r0, r1 = frames.HumanoidRootPartRootRigAttachment, frames.LowerTorsoRootRigAttachment
	local root = model:FindFirstChild("HumanoidRootPart")
	local humanoid = model:FindFirstChildOfClass("Humanoid")
	if not (r0 and r1 and humanoid and root and root:IsA("BasePart")) then return nil end
	local legs: { [string]: Leg } = {}
	for _, side in { "Left", "Right" } do
		local hip, knee, ankle = side .. "HipRigAttachment", side .. "KneeRigAttachment", side .. "AnkleRigAttachment"
		local h0, h1 = frames["LowerTorso" .. hip], frames[side .. "UpperLeg" .. hip]
		local k0, k1 = frames[side .. "UpperLeg" .. knee], frames[side .. "LowerLeg" .. knee]
		local a0, a1 = frames[side .. "LowerLeg" .. ankle], frames[side .. "Foot" .. ankle]
		local foot = model:FindFirstChild(side .. "Foot")
		if not (h0 and h1 and k0 and k1 and a0 and a1 and foot and foot:IsA("BasePart")) then return nil end
		local thigh, shin = h1.Position - k0.Position, k1.Position - a0.Position
		if math.min(thigh.Magnitude, shin.Magnitude) < 0.05 then return nil end
		local size = foot.Size
		legs[side] = {
			sign = if side == "Right" then 1 else -1,
			h0 = h0, h1 = h1, k0 = k0, k1 = k1, a0 = a0, a1 = a1,
			thigh = thigh, shin = shin, length = thigh.Magnitude + shin.Magnitude,
			ankle = a1.Position + Vector3.new(0, size.Y / 2, size.Z / 2),
			width = size.X, long = size.Z,
			side = math.max(0, math.min(0.13, HALF_STONE - MARGIN - size.X / 2)),
			toe = Vector3.zero, yaw = 0, pitch = 0, down = false,
			base = Vector3.zero, from = Vector3.zero, fromYaw = 0, fromPitch = 0,
		}
	end
	local function s(x: number): Spring
		return { x = x, v = 0 }
	end
	local length = (legs.Left.length + legs.Right.length) / 2
	local self = {
		r0 = r0, r1 = r1, root = root, humanoid = humanoid, legs = legs,
		length = length, scale = length / LEG,
		clock = 0, floor = 0, look = Vector3.new(0, 0, -1),
		now = "", step = 0, held = 0, start = Vector3.zero,
		ready = false, stride = C.StepLength,
		ends = {} :: { [any]: number }, -- where the feet land after a leap, ahead of the root
		hips = s(0), chest = s(0), arms = s(0), nextKick = 0, kicks = 0,
		near = 0, side = 1, wheel = 0, worst = 0, relief = RELIEF,
		over = s(0), saw = s(0), px = s(0), py = s(0), pz = s(0),
		pitch = s(-6), yaw = s(0), roll = s(0), bend = s(-10), twist = s(0), nod = s(-20), turn = s(0),
		up = { Left = s(75), Right = s(75) }, ahead = { Left = s(5), Right = s(5) }, elbow = { Left = s(25), Right = s(25) },
	}
	return setmetatable(self, Poses) :: any
end

-- Middle of the stone next to a point, or nil away from the parapet.
local function stone(p: Vector3): Vector3?
	for i = 1, #C.Bend do
		local a, b = Path.bounds(i)
		if p.Z <= a.Z + 4 and p.Z >= b.Z - 4 then
			local at = Path.frame(i, a.Z - p.Z).Position
			return if math.abs(at.X - p.X) < 6 and math.abs(at.Y - p.Y) < 12 then at else nil
		end
	end
	return nil
end

-- Which stretch a point is on, and how far along it. nil away from the parapet.
local function place(p: Vector3): (number?, number)
	for i = 1, #C.Bend do
		local a, b = Path.bounds(i)
		if p.Z <= a.Z + 4 and p.Z >= b.Z - 4 then return i, a.Z - p.Z end
	end
	return nil, 0
end

-- The real length of the steps here: every leg of a stretch is divided into whole strides.
local function strideAt(p: Vector3): number
	local i, d = place(p)
	if not i then return C.StepLength end
	local first, last, count = Path.leg(i, d > Path.gap(i) + C.Gap / 2)
	return (last - first) / count
end

-- An ankle this far along the stretch, moved back so that the whole foot is on the stone and not over the gap.
local function clearOfGap(leg: Leg, i: number, d: number): number
	local gap = Path.gap(i)
	if d < gap + C.Gap / 2 then return math.min(d, gap - EDGE_ROOM - leg.ankle.Z) end
	return math.max(d, gap + C.Gap + EDGE_ROOM + leg.long - leg.ankle.Z)
end

-- Toe position that puts a flat foot's ankle this far ahead of a point, on its own side of the stone.
local function spot(self: any, leg: Leg, from: Vector3, ahead: number, yaw: number): Vector3
	local p = from + self.look * ahead
	local i, d = place(p)
	if i then p += Vector3.new(0, 0, d - clearOfGap(leg, i, d)) end
	local at = stone(p) or Vector3.new(p.X, self.floor, p.Z)
	local right = Vector3.new(-self.look.Z, 0, self.look.X)
	-- a turned foot sticks out further: stand closer to the middle
	local room = HALF_STONE - MARGIN - leg.width / 2 - leg.long / 2 * math.abs(math.sin(math.rad(yaw)))
	local ankle = flat(at) + right * (leg.sign * math.clamp(leg.side, 0, math.max(0, room)))
	local level = leg.ankle - Vector3.new(0, leg.ankle.Y, 0)
	local turned = self.facing * CFrame.Angles(0, math.rad(yaw), 0)
	-- the middle of the foot is what stays on the line
	return ankle - turned * level + Vector3.new(0, at.Y, 0)
end

-- Turned out as far as the stone has room for.
local function toesOut(leg: Leg, degrees: number): number
	local room = math.max(0, HALF_STONE - MARGIN - leg.width / 2 - leg.side * 0.5)
	return -leg.sign * math.min(degrees, math.deg(math.asin(math.min(1, room * 2 / leg.long))))
end

local function ankleOf(self: any, leg: Leg, toe: Vector3, yaw: number, pitch: number): CFrame
	local r = self.facing * CFrame.Angles(0, math.rad(yaw), 0) * CFrame.Angles(math.rad(-pitch), 0, 0)
	return CFrame.new(toe + r * leg.ankle) * r
end

local function stand(self: any, leg: Leg, from: Vector3, ahead: number)
	leg.yaw = toesOut(leg, 5)
	leg.toe = spot(self, leg, from, ahead, leg.yaw)
	leg.base, leg.pitch, leg.down = leg.toe, 0, true
end

local function legBasis(right: Vector3, up: Vector3): CFrame
	return CFrame.fromMatrix(Vector3.zero, right, up, right:Cross(up))
end

local function restBasis(up: Vector3): CFrame
	return legBasis((Vector3.new(1, 0, 0) - up * up.X).Unit, up)
end

-- Two-bone leg: hip, knee and ankle that put the foot at target (root space), knee towards pole.
local function solveLeg(out: Pose, side: string, leg: Leg, torso: CFrame, target: CFrame, pole: Vector3, loose: number)
	local hip = torso * leg.h0
	local delta = target.Position - hip.Position
	local a, b = leg.thigh.Magnitude, leg.shin.Magnitude
	local d = delta.Magnitude
	-- loose (0 to 1): a leg thrown out in a near-fall never goes quite straight, or the knee would snap
	local far = 0.72 * (a + b)
	if d > far then d = mix(d, far + 0.2 * (a + b) * (1 - math.exp((far - d) / (0.2 * (a + b)))), loose) end
	d = math.clamp(d, math.abs(a - b) + 0.001, (a + b) * 0.999)
	local axis = delta.Unit
	local forward = (pole - axis * pole:Dot(axis)).Unit
	local along = (a * a - b * b + d * d) / (2 * d)
	local upper = axis * along + forward * math.sqrt(math.max(0, a * a - along * along))
	local lower = axis * d - upper
	local right = axis:Cross(forward)
	local thigh = legBasis(right, -upper.Unit) * restBasis(leg.thigh.Unit):Inverse()
	local shin = legBasis(right, -lower.Unit) * restBasis(leg.shin.Unit):Inverse()
	out[side .. "Hip"] = hip.Rotation:Inverse() * thigh * leg.h1.Rotation
	out[side .. "Knee"] = (thigh * leg.k0.Rotation):Inverse() * shin * leg.k1.Rotation
	out[side .. "Ankle"] = (shin * leg.a0.Rotation):Inverse() * target.Rotation * leg.a1.Rotation
end

-- Arm in chest space. up: 0 hangs, 90 straight out. ahead: 0 to the side, 90 in front, negative = behind.
local function solveArm(out: Pose, side: string, sign: number, up: number, ahead: number, elbow: number, wrist: number)
	local u, f = math.rad(up), math.rad(ahead)
	local dir = Vector3.new(sign * math.sin(u) * math.cos(f), -math.cos(u), -math.sin(u) * math.sin(f))
	local bend = Vector3.new(-sign * 0.25, 0.45, -1)
	local back = -(bend - dir * bend:Dot(dir)).Unit
	local y = -dir
	out[side .. "Shoulder"] = CFrame.fromMatrix(Vector3.zero, y:Cross(back), y, back)
	out[side .. "Elbow"] = CFrame.Angles(math.rad(elbow), 0, 0)
	out[side .. "Wrist"] = CFrame.Angles(math.rad(wrist), 0, 0)
end

function Poses.pose(self: any, attributes: Attributes, rootCFrame: CFrame, dt: number): Pose
	dt = math.clamp(dt, 0, 0.1)
	local S: number = self.scale
	local function number(v: any, default: number): number
		return if type(v) == "number" and v == v then v else default
	end
	local balance = math.clamp(number(attributes.Balance, 0), -1, 1)
	local step = math.floor(number(attributes.ParapetStep, 1))
	local pose = attributes.ParapetPose or "Set"
	local u = math.clamp(number(attributes.ParapetPhase, 0), 0, 1)
	if not (pose == "Reach" or pose == "Hover" or pose == "Plant" or pose == "Edge" or pose == "Leap" or pose == "Land") then
		pose = "Set"
	end
	self.clock += dt
	local t: number = self.clock

	local position = rootCFrame.Position
	self.facing = rootCFrame.Rotation
	self.look = flat(rootCFrame.LookVector).Unit
	local height = self.humanoid.HipHeight + self.root.Size.Y / 2 -- root above the stone
	if pose ~= "Leap" then self.floor = position.Y - height end
	local ground = Vector3.new(position.X, self.floor, position.Z)

	-- odd steps move the right foot, even steps the left; the other one carries the weight
	local moving: Leg = if step % 2 == 1 then self.legs.Right else self.legs.Left
	local standing: Leg = if step % 2 == 1 then self.legs.Left else self.legs.Right
	local gap = pose == "Edge" or pose == "Leap" or pose == "Land"

	local lost = pose ~= "Leap" and math.abs((standing.toe - ground):Dot(self.look)) > 2.2 + S
	if not self.ready or ((pose == "Set" or pose == "Land") and pose ~= self.now) then self.stride = strideAt(position) end
	local STEP: number = self.stride -- studs from one foot to the other
	if not self.ready or (lost and pose ~= "Land") then
		local front, back = if gap then moving else standing, if gap then standing else moving
		stand(self, front, ground, STEP / 2)
		stand(self, back, ground, -STEP / 2)
		self.start = ground
	end
	if pose ~= self.now or step ~= self.step then
		if step ~= self.step or pose == "Set" then self.start = ground end
		for _, leg in self.legs do
			leg.from, leg.fromYaw, leg.fromPitch = if pose == "Hover" then leg.base else leg.toe, leg.yaw, leg.pitch
		end
		if pose == "Leap" then
			local i = place(position)
			local first = if i then Path.leg(i, true) else 0
			if i then
				local a, b, n = Path.leg(i, true)
				STEP = (b - a) / n
				self.stride = STEP
			end
			for _, leg in self.legs do
				local e = if leg == moving then STEP / 2 else -0.3 * STEP
				self.ends[leg] = if i then clearOfGap(leg, i, first + e) - first else e
			end
		elseif pose == "Land" then
			for _, leg in self.legs do
				-- feet come down where they are, on the line
				local at = spot(self, leg, leg.toe + self.facing * Vector3.new(leg.ankle.X, 0, leg.ankle.Z), 0, leg.yaw)
				leg.toe, leg.base, leg.down = at, at, true
			end
			self.hips.v += 5 * vary(step, 20)
		elseif pose == "Reach" then
			self.hips.v += 1.4 * -standing.sign
		end
		self.held = 0
		self.now, self.step = pose, step
	end
	self.held += dt
	local held: number = self.held

	-- ===== balance: hips, then chest, then arms =====
	local hot = smooth(NEAR_FROM, NEAR_FULL, math.abs(balance))
	if gap then hot = 0 end
	self.near += (hot - self.near) * (1 - math.exp(-(if hot > self.near then 14 else 5) * dt))
	local near: number = self.near
	if math.abs(balance) > 0.3 then self.side = if balance > 0 then 1 else -1 end
	self.worst = math.max(self.worst - 0.25 * dt, hot)
	if self.worst > 0.45 and math.abs(balance) < 0.3 then
		self.worst, self.relief = 0, 0
	end
	self.relief = math.min(RELIEF, self.relief + dt)
	local gasp = hill(0, 0.12, 0.22, 0.45, self.relief / RELIEF) -- chest opens, head up
	local sigh = hill(0.25, 0.5, 0.6, 1, self.relief / RELIEF) -- then everything drops
	local wait = pose == "Hover" -- on one leg everything works harder
	if t >= self.nextKick then
		-- small corrections at uneven moments
		self.kicks += 1
		self.nextKick = t + (if wait then 0.42 else 0.75) + 0.25 * vary(self.kicks, 1)
		self.hips.v += (if wait then 2.6 else 0.9) * (1 + 0.5 * vary(self.kicks, 2)) * (if self.hips.x > 0 then -1 else 1)
	end
	local hips = spring(self.hips, balance + (if wait then 0.16 else 0.05) * drift(t, 1), 13, 0.55, dt)
	local chest = spring(self.chest, hips, 10, 0.5, dt)
	local arms = spring(self.arms, chest, 9, 0.42, dt)
	local busy = math.clamp(math.abs(self.hips.v) * 0.12 + math.abs(balance) * 0.6, 0, 1)

	-- ===== the foot that moves =====
	local landYaw = toesOut(moving, 5 + 4 * vary(step, 3))
	-- one step ahead of the other foot; if that one landed short, catch up over a few steps
	local from = ((standing.toe + self.facing * Vector3.new(0, 0, standing.ankle.Z)) - self.start):Dot(self.look)
	local land = spot(self, moving, self.start, math.clamp(STEP * 1.5, from + STEP * 0.7, from + STEP * 1.1), landYaw)
	local over = land - self.look * (0.1 * S) + Vector3.new(0, HOVER_HEIGHT * S, 0)
	local swinging = 0 -- how free the foot is, for the near-fall
	local lateral = Vector3.new(-self.look.Z, 0, self.look.X)
	if pose == "Reach" then
		local peel = smooth(0, PEEL, u)
		local s = smooth(0.25, 1, u) -- forward, after it has moved out to the side
		moving.down = u < PEEL * 0.8
		if moving.down then
			moving.base, moving.pitch = moving.from, mix(moving.fromPitch, 42, peel)
		else
			-- round the standing leg, not through it, and close to the side of the stone
			local clear = (moving.width + standing.width) / 2 + 0.05 + 0.05 * S * (1 + vary(step, 4))
			local out = smooth(PEEL * 0.8, 0.36, u) * (1 - smooth(0.76, 1, s)) * (clear - moving.side - standing.side)
			local lift = math.max(math.sin(math.pi * s), 0.5 * hill(PEEL * 0.8, 0.4, 0.5, 0.7, u)) * (LIFT + 0.1 * vary(step, 5)) * S
			moving.base = moving.from:Lerp(over, s) + lateral * (moving.sign * out) + Vector3.new(0, lift, 0)
			moving.pitch = mix(mix(mix(moving.fromPitch, 42, peel), 4, smooth(0.1, 0.5, s)), 20 + 7 * vary(step, 6), smooth(0.55, 1, s))
			moving.yaw = mix(moving.fromYaw, landYaw, s)
		end
		swinging = smooth(0.25, 0.6, s)
	elseif pose == "Hover" then
		-- the toe searches: forward and back, side to side, almost touching
		local a = smooth(0, 0.35, held) * S
		local tap = math.max(0, math.sin(held * (6 + 1.5 * vary(step, 7)))) -- dips
		moving.down = false
		moving.base = moving.from:Lerp(over, smooth(0, 0.3, held))
			+ lateral * (0.16 * a * drift(held * 1.6, step + 2))
			+ self.look * (0.24 * a * drift(held * 1.3, step + 5))
			+ Vector3.new(0, a * (0.07 - 0.13 * tap + 0.05 * busy), 0)
		moving.pitch = mix(moving.fromPitch, 22 + 6 * tap + 5 * drift(held * 1.5, step), smooth(0, 0.3, held))
		moving.yaw = mix(moving.fromYaw, landYaw + 5 * drift(held, step + 9), smooth(0, 0.3, held))
		swinging = 1
	elseif pose ~= "Leap" and not moving.down then
		-- toe, then heel
		local k = if pose == "Plant" then u / CONTACT else held / 0.12
		local s = smooth(0, 1, k)
		moving.yaw = mix(moving.fromYaw, landYaw, s)
		moving.pitch = mix(moving.fromPitch, 17, s)
		moving.base = moving.from:Lerp(land, s)
		if k >= 1 then
			moving.down, moving.base, moving.yaw = true, land, landYaw
			self.hips.v += 0.8 * vary(step, 8) -- the stone answers
		end
	end
	moving.toe = moving.base
	if swinging > 0 and near > 0.001 then
		-- the free leg flies out against the fall; on the falling side it kicks up in front instead of crossing over
		local w = near * swinging * S
		local away = moving.sign ~= self.side
		moving.toe += lateral * (moving.sign * w * (if away then 1.2 else 0.45))
			+ self.look * (w * (if away then -0.45 else 0.1))
			+ Vector3.new(0, w * (if away then 0.62 else 0.6) + 0.1 * w * math.sin(t * 9), 0)
	end

	-- ===== where the weight is =====
	local toRoot = rootCFrame:Inverse()
	local function ahead(leg: Leg, toe: Vector3): number
		return -(toRoot * ankleOf(self, leg, toe, leg.yaw, 0).Position).Z
	end
	local function across(leg: Leg): number
		return (toRoot * ankleOf(self, leg, leg.toe, leg.yaw, 0).Position).X
	end
	local As, Am = ahead(standing, standing.toe), ahead(moving, moving.toe)
	local Al = ahead(moving, land)
	-- while the foot searches, the hips are only as far ahead as this leg needs to reach the stone
	local low = 0.77 * self.length
	local lean = math.max(0.42 * S, (Al - As) - math.sqrt(math.max(0, (self.length * STRETCH) ^ 2 - low * low)))
	local along, sink, over1 = 0, 0.24, standing.sign -- over1: which foot carries it, 0 = both
	local pitch, yaw, bend, nod, turn = -5, 0, -9, -14, 0
	local heel = 0 -- heel of the foot behind
	local open, reach, elbow = 80, 6, 24 -- arms
	local hand = 16
	if pose == "Set" then
		along, over1 = mix((As + Am) / 2, As, 0.35 * smooth(0, 1, u)), standing.sign * 0.5 * smooth(0, 1, u)
		sink, heel = 0.27 - 0.05 * u, 14
		bend, nod = -5, mix(0, -22, smooth(0.35, 1, u))
		open, elbow = 76, 28
	elseif pose == "Reach" then
		local rest = mix((As + ahead(moving, moving.from)) / 2, As, 0.35) -- where Set left her
		along = mix(mix(rest, As + 0.06 * S, smooth(0, 0.5, u)), As + lean, smooth(0.45, 1, u))
		sink = mix(0.2, 0.36, smooth(0.5, 1, u)) - 0.03 * hill(0.25, 0.45, 0.55, 0.75, u)
		yaw = moving.sign * mix(-7, 9, smooth(0.2, 1, u))
		pitch, bend = -6, mix(-6, -13, smooth(0.4, 1, u))
		nod = -33 + 4 * vary(step, 9)
		open = 84 + 6 * hill(0.2, 0.45, 0.6, 1, u)
	elseif pose == "Hover" then
		along, sink = As + lean, 0.38 + 0.07 * math.sin(held * 4.2 + step)
		yaw, pitch, bend = moving.sign * 9, -7, -14
		nod = -36 + 4 * vary(step, 9)
		open, elbow = 88 + 10 * math.sin(held * 3.1 + step), 26 + 16 * math.sin(held * 2.3 + step)
		reach = 6 + 15 * math.sin(held * 2.7 + 2 * step)
		over1 *= 1 + 0.6 * math.sin(held * 3.6)
	elseif pose == "Plant" then
		local w = smooth(CONTACT * 0.8, 1, u)
		along = mix(As + lean, (As + Al) / 2 + 0.05 * S, w)
		over1 = mix(standing.sign, 0, w)
		sink = 0.36 - 0.08 * w + 0.07 * hill(CONTACT, 0.45, 0.5, 0.85, u)
		yaw, pitch = moving.sign * mix(9, 6, w), -6
		bend, nod = mix(-13, -4, w), mix(-34, 2 + 4 * vary(step, 10), smooth(0.35, 0.7, u)) -- then she looks up
		heel = 20 * smooth(0.5, 1, u)
		open, elbow = 82 - 6 * hill(CONTACT, 0.45, 0.6, 0.9, u), 25
	elseif pose == "Edge" then
		-- down into the gap, across to the other side, then the crouch
		local crouch = smooth(0.5, 0.95, u)
		over1 = 0
		along = mix((As + Am) / 2, Am, 0.3 * smooth(0, 0.3, u) - 0.15 * crouch)
		sink = mix(0.26, 0.7, crouch) + 0.015 * math.sin(t * 5)
		pitch, bend = mix(-6, -20, crouch), mix(mix(-10, -24, hill(0, 0.15, 0.25, 0.42, u)), -46, crouch)
		nod = mix(mix(-12, -52, hill(-0.05, 0.08, 0.24, 0.4, u)), 2, smooth(0.26, 0.4, u))
		heel = mix(12, 40, crouch)
		open, reach, elbow = mix(72, 48, crouch), mix(6, -62, crouch), mix(24, 14, crouch)
	elseif pose == "Leap" then
		-- push-off stretch, long split with the arms thrown open, then everything comes forward for the stone
		local push = smooth(0, TAKEOFF * 1.2, u)
		local split = smooth(0.2, 0.46, u)
		local fold = smooth(0.58, 0.94, u)
		-- short legs bend more to reach both spots
		local tuck = (self.length - math.sqrt(math.max(0, (self.length * STRETCH) ^ 2 - (STEP / 2) ^ 2))) / S
		over1, along = 0, mix(mix(mix((As + Am) / 2, 0.45 * S, push), 0.1 * S, split), -0.1 * S, fold)
		sink = mix(mix(0.7, -0.04, push), math.max(0.36, tuck + 0.03), fold)
		pitch = mix(mix(mix(-14, -16, push), 4, split), -16, fold)
		bend = mix(mix(mix(-40, -10, push), 7, split), -34, fold)
		nod = mix(mix(mix(2, 12, push), 0, split), -30, smooth(0.5, 0.85, u))
		yaw = moving.sign * mix(mix(6 * push, 20, split), 0, fold)
		open = mix(mix(mix(48, 128, push), 98, split), 72, fold)
		reach = mix(mix(mix(-62, 48, push), -34, smooth(0.22, 0.52, u)), 44, fold)
		elbow = mix(mix(mix(14, 10, push), 22, split), 30, fold)
	else -- Land
		local drop = smooth(-0.05, 0.13, u) * (1 - smooth(0.42, 0.98, u))
		over1, along = 0, mix((As + Am) / 2, Am, 0.16)
		sink = 0.27 + 0.47 * drop
		pitch, bend = -6 - 14 * drop, -7 - 42 * drop
		nod = mix(mix(-26, -34, drop), -6, smooth(0.45, 0.8, u))
		heel = 12 + 32 * drop
		open, reach, elbow = 80 + 8 * drop - 10 * hill(0.5, 0.7, 0.8, 1, u), 6 + 12 * drop, 24 - 8 * drop
	end

	-- the near-fall folds the chest, and the relief opens it and lets it drop
	sink += 0.16 * near + 0.05 * sigh - 0.04 * gasp
	bend += -20 * near + 11 * gasp - 9 * sigh
	pitch -= 8 * near
	nod += 4 * near + 20 * gasp - 12 * sigh
	open += 5 * near + 8 * gasp - 34 * sigh
	elbow += -8 * near + 26 * sigh
	reach += 8 * sigh

	-- thick short legs cannot fold as far: their knees would go into the stone
	if gap then sink -= 2.2 * math.max(0, standing.long / self.length - 0.53) * math.clamp((sink - 0.3) / 0.3, 0, 1) end

	-- ===== hips =====
	local roll = -7 * hips
	local x = (if pose == "Leap" then 0 else (across(standing) + across(moving) * (if moving.down then 1 else 0)) / (if moving.down then 2 else 1))
		+ over1 * 0.17 * S + hips * 0.3 * S
	-- the free hip hangs a little, then hitches up to pass the foot
	roll += over1 * (5 - (if pose == "Reach" then 8 * hill(0.15, 0.4, 0.6, 0.9, u) else 0))
	local first = not self.ready
	local function follow(s: Spring, target: number, speed: number, damping: number): number
		if first then s.x, s.v = target, 0 end
		return spring(s, target, speed, damping, dt)
	end
	local quick = if gap then 24 else 16
	local hx = follow(self.px, x, 16, 0.85)
	local hz = follow(self.pz, -along, 22, 1)
	local down = follow(self.py, sink * S, if gap then 26 else 15, 0.8)
	local hipRot = rot(follow(self.pitch, pitch, quick, 0.9), follow(self.yaw, yaw, 14, 0.8), follow(self.roll, roll, 18, 0.8))
	local straight = (self.r0 * self.r1:Inverse()) -- LowerTorso in root space when standing straight
	local torso = CFrame.new(hx, straight.Y - down, hz) * hipRot

	-- ===== feet =====
	local feet: { [string]: CFrame } = {}
	local behind = if ahead(standing, standing.toe) < Am then standing else moving
	-- a leg that is left far behind comes up on its toes instead of pulling the hips down
	heel = math.max(heel, 46 * smooth(0.42, 0.72, (-hz - ahead(behind, behind.toe)) / self.length))
	for side, leg in self.legs do
		if pose == "Leap" then
			-- pushed off until the leg is straight, then a long stride in the air, then both reach for the stone
			local lead = leg == moving
			local hip = (torso * leg.h0).Position
			local held2 = leg.down and u < TAKEOFF
			if held2 then
				leg.pitch = mix(leg.fromPitch, 48, smooth(0, TAKEOFF, u))
				local ankle = (toRoot * ankleOf(self, leg, leg.toe, leg.yaw, leg.pitch)).Position
				held2 = (ankle - hip).Magnitude < leg.length * 0.995
			end
			if held2 then
				feet[side] = toRoot * ankleOf(self, leg, leg.toe, leg.yaw, leg.pitch)
			else
				if leg.down then
					leg.down, leg.fromPitch = false, leg.pitch
					leg.from = (toRoot * ankleOf(self, leg, leg.toe, leg.yaw, leg.pitch)).Position - hip
				end
				local L = leg.length
				local air = smooth(TAKEOFF * 0.6, 0.24, u)
				local split = smooth(0.2, 0.48, u)
				local down2 = smooth(0.58, 0.97, u)
				-- lead: knee drives up, then the leg reaches out long. behind: stays stretched from the push, then follows
				local drive = if lead then Vector3.new(leg.sign * 0.02 * L, -0.4 * L, -0.42 * L) else Vector3.new(leg.sign * 0.02 * L, -0.86 * L, 0.46 * L)
				local reachOut = if lead then Vector3.new(leg.sign * 0.02 * L, -0.42 * L, -0.86 * L) else Vector3.new(leg.sign * 0.03 * L, -0.42 * L, 0.88 * L)
				local at = leg.from:Lerp(drive, air):Lerp(reachOut, split)
				local ends = Vector3.new(leg.sign * leg.side, leg.ankle.Y - height, -(self.ends[leg] or 0)) - hip
				at = at:Lerp(ends, down2)
				-- the leg behind swings through under her, not through the stone
				at += Vector3.new(0, (if lead then 0.06 else 0.2) * L * math.sin(math.pi * down2), 0)
				if at.Magnitude > L * STRETCH then at = at.Unit * (L * STRETCH) end
				leg.pitch = mix(mix(mix(leg.fromPitch, if lead then 22 else 66, air), if lead then -4 else 58, split), if lead then 4 else 24, down2)
				leg.yaw = mix(leg.yaw, toesOut(leg, 5), air)
				local r = CFrame.Angles(0, math.rad(leg.yaw), 0) * CFrame.Angles(math.rad(-leg.pitch), 0, 0)
				feet[side] = CFrame.new(hip + at) * r
				local world = rootCFrame * feet[side]
				leg.toe = world.Position - world.Rotation * leg.ankle
				leg.base = leg.toe
			end
		else
			if leg.down and not (leg == moving and pose == "Reach") then
				-- heel: up behind, rolling down after the toe in front
				local goal = if leg == behind then heel else 0
				local k = if leg == moving and pose == "Plant" then 1 - math.exp(-dt * 26 * smooth(CONTACT * 0.9, HEEL_DOWN, u)) else 1 - math.exp(-dt * (if pose == "Land" then 22 else 11))
				leg.pitch += (goal - leg.pitch) * k
			end
			feet[side] = toRoot * ankleOf(self, leg, leg.toe, leg.yaw, leg.pitch)
		end
	end

	-- no lower than she wants, no higher than both legs can reach
	if pose ~= "Leap" then
		local drop = 0
		for side, leg in self.legs do
			local foot = feet[side].Position
			if leg == moving and not leg.down then
				foot -= toRoot.Rotation * (leg.toe - leg.base)
			end
			local hip = (torso * leg.h0).Position
			local off = Vector3.new(foot.X - hip.X, 0, foot.Z - hip.Z).Magnitude
			local most = math.sqrt(math.max(0.04, (leg.length * STRETCH) ^ 2 - off * off))
			local need = hip.Y - foot.Y - most
			-- rounded off, so the hips do not hit a ceiling
			local soft = 0.05 * S
			need = if need > soft then need elseif need < -soft then 0 else (need + soft) ^ 2 / (4 * soft)
			drop = math.max(drop, need)
		end
		torso = CFrame.new(0, -drop, 0) * torso
	end

	local out: Pose = {}
	for side, leg in self.legs do
		-- the hip opens to bring the knee round the other leg
		local wide = if gap then 0.35 elseif leg == moving and pose == "Reach" then 0.16 + 0.75 * hill(0, 0.22, 0.6, 0.95, u) else 0.16
		solveLeg(out, side, leg, torso, feet[side], Vector3.new(leg.sign * wide, 0, -1), if leg.down or pose == "Leap" then 0 else math.min(1, near * 2))
	end
	out.Root = self.r0:Inverse() * torso * self.r1

	-- ===== chest and head: turned in root space, so the head stays calm on a busy body =====
	local side: number = self.side
	local chestRoll = -13 * chest - 7 * near * side - 2.5 * follow(self.over, over1, 8, 0.7) + 2.5 * drift(t, 3)
	local chestRot = rot(
		follow(self.bend, bend + 1.5 * drift(t * 0.7, 4), if gap then 20 else 12, 0.75),
		follow(self.twist, -0.7 * yaw - 7 * chest + 3 * vary(step, 11), 9, 0.65),
		chestRoll
	)
	out.Waist = hipRot:Inverse() * chestRot
	local headRot = rot(
		follow(self.nod, nod, 9, 0.85),
		follow(self.turn, 3 * vary(step, 12) + 5 * drift(t * 0.4, 6), 6, 1),
		(0.35 + 0.35 * near) * chestRoll
	)
	out.Neck = chestRot:Inverse() * headRot

	-- ===== arms: always working =====
	-- they work against each other: the free leg's side goes high and back, the other low and in front, and as the
	-- weight arrives they change over. How far is different in every step.
	local over2 = if pose == "Reach" then 0.7 + 0.3 * smooth(0.1, 0.7, u) elseif wait then 1 elseif pose == "Plant" then 1 - 1.7 * smooth(0.25, 0.9, u) elseif pose == "Set" then 0.7 else 0
	local saw = follow(self.saw, over2 * moving.sign * (1 + 0.45 * vary(step, 14)), 8, 0.6) * (1 - near)
	self.wheel += dt * WINDMILL * 2 * math.pi * (0.4 + 0.6 * near) * side
	for name, leg in self.legs do
		local sign = leg.sign
		local n = if sign > 0 then 10 else 20
		local alive = (if gap then 0.45 elseif wait then 1.5 else 1) * (0.7 + 0.6 * busy)
		-- the line of the arms tips with the body, more than the body: the high arm is the counterweight
		local lift = open - sign * (24 - 10 * near) * arms + alive * 11 * drift(t * 0.9, n) + 10 * vary(step, n)
		lift += sign * 19 * saw - (if gap then 0 else 8 * (1 - near))
		local swing = reach - sign * 16 * saw + alive * 13 * drift(t * 0.75, n + 1) + 10 * vary(step, n + 1) - sign * 8 * chest
		local crook = elbow + (if gap then 0 else 12 - sign * 10 * saw) + alive * 10 * drift(t * 1.1, n + 2) + 9 * vary(step, n + 2)
		local a = follow(self.up[name], lift, if gap then 17 else 10, 0.6)
		local f = follow(self.ahead[name], swing, if gap then 17 else 9, 0.65)
		local e = follow(self.elbow[name], crook, if gap then 17 else 10, 0.7)
		-- near-fall: big circles, one arm half a turn behind the other
		local wheel = self.wheel + (if sign > 0 then 0 else 2.6)
		a += 42 * near * math.cos(wheel)
		f += near * (30 * math.sin(wheel) - 6)
		-- hands trail the arms
		local wrist = hand + 0.09 * -self.up[name].v + 6 * drift(t * 1.3, n + 3)
		-- a raised arm stops beside the head, not in it
		local high = 92 - 14 * near - 0.8 * math.max(0, math.abs(f) - 18)
		if a > high then a = high + (a - high) / (1 + (a - high) / (34 - 16 * near)) end
		solveArm(out, name, sign, math.max(a, 12), math.clamp(f, -75, 80), math.clamp(e, 4, 95), math.clamp(wrist, -30, 45))
	end
	self.ready = true
	return out
end

return Poses
