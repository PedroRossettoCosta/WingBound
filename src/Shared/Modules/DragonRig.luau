--!strict
-- Builds and poses dragons. If the place has an uploaded model in ReplicatedStorage.DragonModels.<Id>
-- (skinned mesh with bones, standing, head toward -Z, pivot between the feet) that is used;
-- otherwise the simple part dragon below.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ConfigDragon = require(script.Parent.Parent:WaitForChild("ConfigDragon"))
local DragonActs = require(script.Parent:WaitForChild("DragonActs"))
local DragonFlight = require(script.Parent:WaitForChild("DragonFlight"))
local DragonGround = require(script.Parent:WaitForChild("DragonGround"))
local DragonPoses = require(script.Parent:WaitForChild("DragonPoses")) :: { [string]: { [string]: { number } } }

local DragonRig = {}

local function newPart(model: Model, name: string, size: Vector3, color: Color3, shape: Enum.PartType?): Part
	local part = Instance.new("Part")
	part.Name = name
	part.Size = size
	part.Color = color
	part.Material = Enum.Material.SmoothPlastic
	part.Shape = shape or Enum.PartType.Block
	part.Anchored = false
	part.CanCollide = false
	part.CanTouch = false
	part.CanQuery = false
	part.Massless = true
	part.TopSurface = Enum.SurfaceType.Smooth
	part.BottomSurface = Enum.SurfaceType.Smooth
	part.Parent = model
	return part
end

local function connect(parent: BasePart, child: BasePart, name: string, offset: CFrame): Motor6D
	local motor = Instance.new("Motor6D")
	motor.Name = name
	motor.Part0 = parent
	motor.Part1 = child
	motor.C0 = offset
	motor.C1 = CFrame.identity
	motor.Parent = parent
	return motor
end

local function weld(parent: BasePart, child: BasePart, name: string, offset: CFrame)
	local motor = Instance.new("Weld")
	motor.Name = name
	motor.Part0 = parent
	motor.Part1 = child
	motor.C0 = offset
	motor.C1 = CFrame.identity
	motor.Parent = parent
end

local function buildFromModel(template: Model, id: string, scale: number): Model
	local source = template:Clone()
	source:ScaleTo(source:GetScale() * scale * ConfigDragon.ModelScale)
	source:PivotTo(CFrame.identity)
	local model = Instance.new("Model")
	model.Name = "Dragon"
	model:SetAttribute("DragonScale", scale)
	model:SetAttribute("RiderHeight", ConfigDragon.SeatHeight[id] or 5 * scale)
	model:SetAttribute("RiderForward", ConfigDragon.SeatForward)
	local root = newPart(model, "Root", Vector3.new(0.5, 0.5, 0.5) * scale, Color3.new())
	root.Transparency = 1
	root.Anchored = true
	model.PrimaryPart = root
	-- The bones sit in a separate root part that the meshes hang on by Motor6Ds; keep those joints.
	local bone = source:FindFirstChildWhichIsA("Bone", true)
	local boneRoot = bone and bone:FindFirstAncestorWhichIsA("BasePart")
	for _, part in source:GetDescendants() do
		if part:IsA("BasePart") then
			part.Anchored = false
			part.CanCollide, part.CanTouch, part.CanQuery, part.Massless = false, false, false, true
			local offset = part.CFrame
			local jointed = part ~= boneRoot and part:FindFirstChildWhichIsA("Motor6D") ~= nil
			if part == boneRoot then
				part.Name = "BoneRoot"
				part.Transparency = 1
			end
			part.Parent = model
			if not jointed then weld(root, part, part.Name .. "Weld", offset) end
		end
	end
	source:Destroy()
	model:SetAttribute("DragonPose", if DragonPoses[id] then id else "Red")
	model:SetAttribute("HasDragonBones", true)
	return model
end

function DragonRig.build(color: Color3, scale: number, id: string?): Model
	assert(scale > 0 and scale < math.huge, "DragonRig scale must be a finite positive number")
	local models = ReplicatedStorage:FindFirstChild("DragonModels")
	local template = models and id and models:FindFirstChild(id)
	if template and template:IsA("Model") then
		return buildFromModel(template, id :: string, scale)
	end
	local model = Instance.new("Model")
	model.Name = "Dragon"
	model:SetAttribute("DragonScale", scale)

	local root = newPart(model, "Root", Vector3.new(0.5, 0.5, 0.5) * scale, color)
	root.Transparency = 1
	root.Anchored = true
	model.PrimaryPart = root

	local body = newPart(model, "Body", Vector3.new(2.5, 1.7, 3.5) * scale, color, Enum.PartType.Ball)
	connect(root, body, "BodyMotor", CFrame.new(0, 2.45 * scale, 0))

	local belly = newPart(model, "Belly", Vector3.new(1.75, 1.1, 2.5) * scale, color, Enum.PartType.Ball)
	weld(body, belly, "BellyWeld", CFrame.new(0, -0.38 * scale, -0.05 * scale))

	local neck = newPart(model, "Neck", Vector3.new(0.85, 0.9, 1.55) * scale, color, Enum.PartType.Ball)
	connect(body, neck, "NeckMotor", CFrame.new(0, 0.25 * scale, -1.45 * scale))
	local head = newPart(model, "Head", Vector3.new(1.15, 0.9, 1.55) * scale, color, Enum.PartType.Ball)
	connect(neck, head, "HeadMotor", CFrame.new(0, 0.08 * scale, -0.95 * scale))
	local muzzle = newPart(model, "Muzzle", Vector3.new(0.72, 0.48, 0.8) * scale, color, Enum.PartType.Ball)
	weld(head, muzzle, "MuzzleWeld", CFrame.new(0, -0.12 * scale, -0.88 * scale))

	local leftWing = newPart(model, "LeftWing", Vector3.new(4.2, 0.22, 2.1) * scale, color, Enum.PartType.Wedge)
	local leftWingMotor = connect(body, leftWing, "LeftWingMotor", CFrame.new(-1.05 * scale, 0.55 * scale, 0.15 * scale) * CFrame.Angles(0, 0, math.rad(7)))
	local rightWing = newPart(model, "RightWing", Vector3.new(4.2, 0.22, 2.1) * scale, color, Enum.PartType.Wedge)
	local rightWingMotor = connect(body, rightWing, "RightWingMotor", CFrame.new(1.05 * scale, 0.55 * scale, 0.15 * scale) * CFrame.Angles(0, 0, math.rad(-7)))

	leftWingMotor.C1 = CFrame.new(2 * scale, 0, 0)
	rightWingMotor.C1 = CFrame.new(-2 * scale, 0, 0)

	local tail1 = newPart(model, "Tail1", Vector3.new(0.9, 0.85, 1.8) * scale, color, Enum.PartType.Ball)
	connect(body, tail1, "Tail1Motor", CFrame.new(0, 0.12 * scale, 1.55 * scale))
	local tail2 = newPart(model, "Tail2", Vector3.new(0.65, 0.62, 1.65) * scale, color, Enum.PartType.Ball)
	connect(tail1, tail2, "Tail2Motor", CFrame.new(0, 0, 1.15 * scale))
	local tail3 = newPart(model, "Tail3", Vector3.new(0.35, 0.38, 1.5) * scale, color, Enum.PartType.Ball)
	connect(tail2, tail3, "Tail3Motor", CFrame.new(0, 0, 1.05 * scale))

	for _, side in { -1, 1 } do
		local eyeColor = if color.R > 0.9 then Color3.fromRGB(32, 116, 255) else Color3.fromRGB(255, 191, 56)
		local eye = newPart(model, "Eye", Vector3.one * 0.24 * scale, eyeColor, Enum.PartType.Ball)
		eye.Material = Enum.Material.Neon
		weld(head, eye, "EyeWeld", CFrame.new(Vector3.new(side * 0.46, 0.1, -0.38) * scale))
		local horn = newPart(model, "Horn", Vector3.new(0.21, 0.65, 0.32) * scale, Color3.fromRGB(245, 215, 167), Enum.PartType.Wedge)
		weld(head, horn, "HornWeld", CFrame.new(Vector3.new(side * 0.32, 0.52, 0.25) * scale) * CFrame.Angles(0.5, 0, 0))
		for _, fore in { false, true } do
			local legName = if fore then "ForeLeg" else "HindLeg"
			local x = side * (if fore then 0.78 else 0.82) * scale
			local z = (if fore then -0.85 else 1.0) * scale
			local leg = newPart(model, legName .. if side < 0 then "Left" else "Right", Vector3.new(1.95, 0.52, 0.58) * scale, color, Enum.PartType.Cylinder)
			local hip = connect(body, leg, leg.Name .. "Motor", CFrame.new(x, -0.6 * scale, z) * CFrame.Angles(0, 0, math.rad(90)))
			hip.C1 = CFrame.new(0.88 * scale, 0, 0) -- turns at the hip
		end
	end

	local saddle = newPart(model, "Saddle", Vector3.new(1.7, 0.22, 1.35) * scale, Color3.fromRGB(75, 48, 31))
	weld(body, saddle, "SaddleWeld", CFrame.new(0, 0.84 * scale, 0.1 * scale))
	local riderAttachment = Instance.new("Attachment")
	riderAttachment.Name = "RiderAttachment"
	riderAttachment.Position = Vector3.new(0, 1.71 * scale, 0)
	riderAttachment.Parent = saddle
	model:SetAttribute("RiderHeight", 5 * scale)

	model:SetAttribute("HasDragonRigMotors", true)
	return model
end

-- Where the joints are at rest, in the dragon's own space, so one act fits every body.
type Shape = {
	hip: number, -- height of the hind hips; lengths in DragonActs are shares of this
	belly: number, -- how far the body can sink before it lies on the ground, as a share of hip
	at: { [string]: Vector3 }, -- joint -> rest position
	neckLength: number, neckUp: number, -- neck to head: length, angle above the horizon
	tailLength: number, tailUp: number,
	wingUp: number,
	wingLow: number, -- degrees: lower than this and the wing goes through the ground
	heel: number, -- how far the foot reaches behind its hip, as a share of hip
}
local NECK_BACK = math.rad(108) -- a neck never leans further back than this
local JOINTS = { "Body", "Neck", "Head", "Tail1", "WingL", "WingR", "LegFL", "LegFR", "LegBL", "LegBR" }

local function newShape(at: { [string]: Vector3 }, tailEnd: Vector3, wingEnd: Vector3, belly: number, wingLow: number, heel: number): Shape?
	for _, name in JOINTS do
		if not at[name] then
			return nil
		end
	end
	local function line(from: Vector3, to: Vector3): (number, number)
		local d = to - from
		return math.max(d.Magnitude, 0.01), math.atan2(d.Y, Vector3.new(d.X, 0, d.Z).Magnitude)
	end
	local neckLength, neckUp = line(at.Neck, at.Head)
	local tailLength, tailUp = line(at.Tail1, tailEnd)
	local _, wingUp = line(at.WingR, wingEnd)
	return {
		hip = (at.LegBL.Y + at.LegBR.Y) / 2, belly = belly, at = at,
		neckLength = neckLength, neckUp = neckUp, tailLength = tailLength, tailUp = tailUp, wingUp = wingUp, wingLow = wingLow, heel = heel,
	}
end

-- How a wild dragon moves through the air right now, measured from its root.
type Flight = {
	at: Vector3, yaw: number, velocity: Vector3, turn: number, power: number, fold: number, phase: number,
	trail: { Vector2 }, -- where the tail segments still point: pitch, yaw
}
local AIR, LANDING = ConfigDragon.Air, ConfigDragon.Landing
-- A giant's own times, in seconds of a dragon of size `Size` (times `slow`): how long the ground pose keeps the body after the leap,
-- how long before the touch-down it takes trunk and legs (ridden also: at this height, 1 = a third of its hips), and how long that takes.
local GIANT = table.freeze({ Size = 1.08, LeapHold = 0.16, ReachFrom = 0.62, ReachHeight = 3, HoldTime = 0.42 })

-- A dragon on the 48-bone skeleton: DragonFlight and DragonGround move all of it, wild and ridden alike.
type Whole = {
	name: { [string]: string }, -- bone -> its name by where it is (left is left)
	flying: DragonFlight.State, standing: DragonGround.State,
	at: Vector3, yaw: number, velocity: Vector3, turn: number, push: number, fresh: boolean,
	since: number?, landed: number, -- times: left the ground, touched it
	sky: { [string]: CFrame }, -- last pose in the air, to fade out of
	-- giants (ConfigDragon.GiantFrom): the ground pose has trunk and legs a little longer after a leap, and sooner before a touch-down
	giant: boolean, slow: number, -- slow: how many times slower than a small one
	hold: number, -- 0..1: how much of trunk and legs is the ground pose
	stood: CFrame?, floor: CFrame?, left: number?, -- the root when it last stood; the ground seen from the root; seconds to the touch-down
}
-- What a flight controller knows better than the root shows. left = seconds until the feet touch while it lands, else nil.
export type Drive = { velocity: Vector3, turn: number, left: number? }

type BoneRig = { bones: { [string]: { Bone } }, rest: { [Bone]: CFrame }, joint: { [string]: string }, shape: Shape?, air: number, last: number, flight: Flight?, turns: { [string]: CFrame }?, at: { [string]: Vector3 }, body: CFrame, chest: CFrame, whole: Whole?,
	turnOf: { [string]: CFrame }, count: number, checked: number }
local _bones: { [Model]: BoneRig } = setmetatable({}, { __mode = "k" }) :: any

type PartRig = { motors: { [string]: Motor6D }, shape: Shape, chest: { [BasePart]: Vector3 }, swollen: boolean }
local _parts: { [Model]: PartRig } = setmetatable({}, { __mode = "k" }) :: any
local _acts: { [Model]: DragonActs.State } = setmetatable({}, { __mode = "k" }) :: any

local function actPose(model: Model, time: number, airborne: boolean): DragonActs.Pose?
	local state = _acts[model]
	if not state then
		state = DragonActs.newState()
		_acts[model] = state
	end
	local skyAt = model:GetAttribute("SkyAt")
	local crouch = LANDING.Crouch * (model:GetAttribute("FlightTimeScale") or 1)
	if not airborne and type(skyAt) == "number" and time >= skyAt and time < skyAt + crouch then
		return DragonActs.crouch(state, time, (time - skyAt) / crouch)
	end
	local act = model:GetAttribute("Act")
	local at, windup = model:GetAttribute("ActAt"), model:GetAttribute("ActFor")
	local held = model:GetAttribute("ActHold")
	return DragonActs.sample(
		state,
		if type(act) == "string" and not airborne then act else "",
		if type(at) == "number" then at else nil,
		if type(windup) == "number" then windup else nil,
		time,
		if type(held) == "number" then held else nil,
		((model:GetAttribute("DragonScale") or 1) :: number) > ConfigDragon.GiantFrom
	)
end

-- Joint turns around the dragon's own axes (X right, Y up, -Z forward). Body also moves.
local function actTurns(shape: Shape, p: DragonActs.Pose, time: number): { [string]: CFrame }
	local rad = math.rad
	local at, hip = shape.at, shape.hip
	local shake = p.shake * math.sin(time * 47)
	local pitch = rad(p.pitch + shake * 0.7)
	local heading = CFrame.Angles(0, rad(p.yaw), 0)
	local turn = CFrame.Angles(pitch, 0, rad(p.roll))
	-- the body turns on its hind feet, then sinks and moves
	local hind = Vector3.new(0, hip, (at.LegBL.Z + at.LegBR.Z) / 2)
	local sink = p.drop * shape.belly * hip
	local function place(point: Vector3): Vector3 -- before heading
		return hind + turn * (point - hind) + Vector3.new(0, -sink, -p.fwd * hip)
	end
	local pivot = at.Body
	local turns: { [string]: CFrame } = {}
	turns.Body = CFrame.new(heading * place(pivot) - pivot) * heading * turn

	-- neck: a turn on top of the rest pose, or as far down as it takes to bring the head to lowAt
	local reach = math.clamp((p.lowAt * hip - place(at.Neck).Y) / shape.neckLength, -0.95, 0.95)
	local neck = math.min(rad(p.neck), math.max(0, NECK_BACK - shape.neckUp - pitch))
	neck += (math.asin(reach) - shape.neckUp - pitch - neck) * p.low
	local head = rad(p.head)
	head += (-pitch - neck) * p.low
	turns.Neck = CFrame.Angles(0, rad(p.neckYaw), 0) * CFrame.Angles(neck, 0, 0)
	turns.Head = CFrame.Angles(0, rad(p.headYaw), 0) * CFrame.Angles(head + rad(shake * 1.5), 0, 0)
	turns.Jaw = CFrame.Angles(-rad(p.jaw + shake * 3), 0, 0)

	local fall = math.clamp((0.22 * hip - place(at.Tail1).Y) / shape.tailLength, -0.9, 0.9)
	local tail = rad(p.tail)
	tail += (shape.tailUp - math.asin(fall) - pitch - tail) * p.tailLow
	local curl = CFrame.Angles(0, rad(p.tailCurl), 0)
	turns.Tail1 = CFrame.Angles(tail, rad(p.tailCurl), 0)
	turns.Tail2, turns.Tail3, turns.Tail4 = curl, curl, curl

	local raise = (rad(math.max(p.wingUp, shape.wingLow)) - shape.wingUp) * p.wings
	local back = rad(p.wingBack) * p.wings
	turns.WingR = CFrame.Angles(0, -back, 0) * CFrame.Angles(0, 0, raise)
	turns.WingL = CFrame.Angles(0, back, 0) * CFrame.Angles(0, 0, -raise)

	-- feet stay on the ground: a leg whose hip sinks slides forward (backward would push the claws into the ground)
	local upright = turn:Inverse()
	for _, name in { "LegFL", "LegFR", "LegBL", "LegBR" } do
		local rest = at[name]
		local angle = math.acos(math.clamp(place(rest).Y / rest.Y, 0.12, 1))
		-- a hind leg that slides forward turns its heel down: it bends (moves up into the haunch) by as much
		local bend = if name == "LegBL" or name == "LegBR" then math.sin(angle) * shape.heel * hip else 0
		angle += rad(math.sin(time * 11 + (if name == "LegFL" or name == "LegBR" then math.pi else 0)) * 13 * p.steps)
		if name == "LegFR" then
			angle += (rad(p.clawUp) - angle) * p.claw
		elseif name == "LegFL" then
			angle += rad(p.tuck)
		end
		local out = if name == "LegFR" then rad(p.clawOut) * p.claw else 0
		turns[name] = CFrame.new(upright * Vector3.new(0, bend, 0)) * upright * CFrame.Angles(0, 0, -out) * CFrame.Angles(angle, 0, 0)
	end
	return turns
end

local function countBones(model: Model): number
	local count = 0
	for _, item in model:GetDescendants() do
		if item:IsA("Bone") then count += 1 end
	end
	return count
end

local function boneRig(model: Model, time: number): BoneRig?
	local rig = _bones[model]
	-- after streaming out and in there are other bones, and they may come in several pieces: look again
	if rig and rig.bones.Body[1]:IsDescendantOf(model) then
		if math.abs(time - rig.checked) < 1 then return rig end
		rig.checked = time
		if countBones(model) == rig.count then return rig end
	end
	local old = rig
	local root = model.PrimaryPart
	if not root then
		return nil
	end
	local bones: { [string]: { Bone } } = {}
	local rest: { [Bone]: CFrame } = {}
	local at: { [string]: Vector3 } = {}
	local turnOf: { [string]: CFrame } = {}
	local count = 0
	for _, bone in model:GetDescendants() do
		if bone:IsA("Bone") then
			local name = bone.Name
			count += 1
			bones[name] = bones[name] or {}
			table.insert(bones[name], bone)
			-- a bone known from before rests as it did then
			local turn = if old and old.turnOf[name] then old.turnOf[name] else root.CFrame.Rotation:Inverse() * bone.WorldCFrame.Rotation
			rest[bone], turnOf[name] = turn, turn
			at[name] = if old and old.at[name] then old.at[name] else root.CFrame:PointToObjectSpace(bone.WorldCFrame.Position)
		end
	end
	-- still streaming in: it holds still until it is all there
	if not bones.Body or (old and count < old.count) then
		return nil
	end
	if at.Chest and at.Hips then
		for _, name in JOINTS do
			if not at[if string.find(name, "^Wing") then name .. "_Shoulder" else name] then return nil end
		end
	end
	-- left and right by where the joint is, not by what the model calls it
	local joint: { [string]: string } = {}
	local placed: { [string]: Vector3 } = {}
	for name, position in at do
		local side = if position.X < 0 then "L" else "R"
		local known = if string.find(name, "^Wing[LR]_Shoulder$") then "Wing" .. side
			elseif string.find(name, "^Leg[FB][LR]$") then string.sub(name, 1, 4) .. side
			else name
		joint[name] = known
		placed[known] = position
	end
	local wing = if joint.WingL_Shoulder == "WingR" then at.WingL_Outer else at.WingR_Outer
	local shape = if at.Tail4 and wing then newShape(placed, at.Tail4, wing, 0.5, 32, 0.17) else nil
	local made: BoneRig = { bones = bones, rest = rest, joint = joint, shape = shape, air = 0, last = 0, at = at, body = CFrame.identity, chest = CFrame.identity,
		turnOf = turnOf, count = count, checked = time }
	rig = made
	if at.Chest and at.Hips then
		local name: { [string]: string } = {}
		local where: { [string]: Vector3 } = {}
		for own, position in at do
			local kind, tail = string.match(own, "^(Wing)[LR](.*)$")
			if not kind then kind, tail = string.match(own, "^(Leg[FB])[LR](.*)$") end
			local known = if kind and tail then kind .. (if position.X < 0 then "L" else "R") .. tail else own
			name[own], where[known] = known, position
		end
		local body: DragonFlight.Body = {
			id = (model:GetAttribute("DragonPose") or "Red") :: string, size = (model:GetAttribute("DragonScale") or 1) :: number, at = where,
		}
		made.whole = {
			name = name, flying = DragonFlight.new(body), standing = DragonGround.new(body),
			at = root.Position, yaw = 0, velocity = Vector3.zero, turn = 0, push = 0, fresh = true,
			since = nil, landed = -math.huge, sky = {},
			giant = body.size > ConfigDragon.GiantFrom, slow = if body.size > ConfigDragon.GiantFrom then math.sqrt(body.size / GIANT.Size) else 1, hold = 1,
		}
	end
	if old and old.count == count then -- the same dragon is back: its motion goes on
		made.air, made.last, made.body, made.whole, made.flight, made.turns = old.air, old.last, old.body, old.whole, old.flight, old.turns
	end
	_bones[model] = made
	return rig
end


local function ease(now: number, goal: number, rate: number, dt: number): number
	return now + (goal - now) * (1 - math.exp(-rate * dt))
end

local function smooth(k: number): number
	k = math.clamp(k, 0, 1)
	return k * k * (3 - 2 * k)
end

local function wrap(angle: number): number
	return (angle + math.pi) % (2 * math.pi) - math.pi
end

-- Seconds since the leap and until the touch-down of a wild dragon in the air, nil for all others.
local function wildFlight(model: Model, time: number): (number?, number)
	local skyAt, landAt = model:GetAttribute("SkyAt"), model:GetAttribute("LandAt")
	if type(skyAt) ~= "number" then return nil, math.huge end
	local left = if type(landAt) == "number" then landAt - time else math.huge
	local since = time - skyAt - LANDING.Crouch * (model:GetAttribute("FlightTimeScale") or 1)
	if since < 0 or left <= 0 then return nil, math.huge end
	return since, left
end

-- A wild dragon beats its wings to climb, sails when it is level, pulls them in to dive and spreads them wide to brake.
-- Neck and head lead into a turn, the tail follows the way the body went. These turns start from the resting pose.
local FROM_REST = { Neck = true, Head = true, LegFL = true, LegFR = true, LegBL = true, LegBR = true }
local function flightTurns(rig: BoneRig, model: Model, time: number, dt: number, since: number, left: number): { [string]: CFrame }?
	local root, shape = model.PrimaryPart, rig.shape
	if not root or not shape then return nil end
	local look = root.CFrame.LookVector
	local yaw, pitch = math.atan2(-look.X, -look.Z), math.asin(math.clamp(look.Y, -1, 1))
	local f = rig.flight
	if not f then
		local now = Vector2.new(pitch, yaw)
		f = {
			at = root.Position, yaw = yaw, velocity = Vector3.zero, turn = 0, power = 1, fold = 0, trail = { now, now, now, now },
			phase = if since < 0.3 then math.pi / 2 else time * AIR.Beat, -- the leap starts with the wings up
		}
		rig.flight = f
	end
	if dt > 0 then
		local moved = (root.Position - f.at) / dt
		if moved.Magnitude < 200 then
			f.velocity = f.velocity:Lerp(moved, 1 - math.exp(-6 * dt))
			f.turn = ease(f.turn, math.clamp(wrap(yaw - f.yaw) / dt, -1.2, 1.2), 3.5, dt)
		end
	end
	f.at, f.yaw = root.Position, yaw
	local speed = f.velocity.Magnitude
	local climb = f.velocity.Y / math.max(speed, 8)
	local brake = smooth((LANDING.FlareTime + LANDING.FlareEarly - left) / 0.5)
	local reach = smooth((AIR.ReachFrom - left) / AIR.ReachTime)
	local hover = math.max(1 - math.clamp(speed / 18, 0, 1), brake)
	local sailing = climb < 0.12 and hover < 0.3 and time % (AIR.FlapTime + AIR.GlideTime) > AIR.FlapTime
	f.fold = ease(f.fold, math.clamp((-climb - AIR.FoldFrom) / 0.3, 0, 1) * (1 - brake), if brake > 0 then 9 else 5, dt)
	f.power = ease(f.power, if brake < 0.5 and (sailing or climb < -AIR.FoldFrom) then 0 else 1, if brake > 0 then 7 else 3, dt)
	f.phase += dt * (AIR.Beat + AIR.HoverBeat * hover) * (0.4 + 0.6 * f.power)
	local power, fold, beat = f.power, f.fold, f.phase
	local size = (model:GetAttribute("DragonScale") or 1) :: number
	-- close to the ground no wing tip may beat into it: before the touch-down, and a big dragon's first beat
	local first = math.clamp((size - AIR.SmallSize) / 0.2, 0, 1) * (1 - smooth((since - AIR.FirstBeat) / 0.4)) * AIR.FirstBeatHeld
	local low = math.max(smooth((AIR.LowFrom - left) / AIR.LowTime), first)
	local leap = 1 - smooth((since - AIR.LeapTail) / 0.5) -- just off the ground: the tail stays up
	local level = 1 - hover

	local wave = math.sin(beat)
	local flap = wave * (AIR.Flap + AIR.ClimbFlap * math.clamp(climb * 3 + hover, 0, 1) + AIR.BrakeFlap * brake) * power
		+ AIR.GlideUp * (1 - power) * (1 - fold) - AIR.FoldDrop * fold
	flap += (math.max(flap, 0) * 0.6 + AIR.LowUp - flap) * low
	-- the outer wing follows late, and folds a little while the wing comes up
	local tip = (math.sin(beat - 0.9) * 0.42 - math.max(0, math.cos(beat)) * 0.22) * power + math.sin(time * 5) * 0.03 * (1 - power)
	tip += (math.max(tip, 0) - tip) * low
	local back = AIR.FoldBack * fold - AIR.SpreadForward * brake
	local function wing(side: number): (CFrame, CFrame)
		return CFrame.Angles(0, -side * back, 0) * CFrame.Angles(0, 0, side * flap),
			CFrame.Angles(0, -side * AIR.FoldTip * fold, 0) * CFrame.Angles(0, 0, side * tip)
	end
	local rightName, leftName = "WingR", "WingL"
	if rig.joint.WingL_Shoulder == "WingR" then rightName, leftName = leftName, rightName end
	local bob = math.sin(beat + 0.6) * 0.05 * power
	local body = AIR.BodyPitch * level + bob
	-- neck stretched out from the shoulders; the head turns back to where it is going, or to the ground it lands on
	local neck = AIR.NeckUp + (AIR.BrakeNeckUp - AIR.NeckUp) * brake - shape.neckUp - bob * 1.5
	local aim = pitch * AIR.HeadShare
	aim += (AIR.BrakeHead - aim) * brake
	local turns: { [string]: CFrame } = {
		Body = CFrame.new(0, math.cos(beat) * AIR.Heave * size * power * (1 - reach), 0) * CFrame.Angles(body, 0, 0),
		Neck = CFrame.Angles(0, f.turn * AIR.NeckTurn, 0) * CFrame.Angles(neck, 0, 0),
		Head = CFrame.Angles(0, f.turn * AIR.HeadTurn, 0) * CFrame.Angles(aim - pitch - body - neck, 0, 0),
	}
	turns[rightName .. "_Shoulder"], turns[rightName .. "_Outer"] = wing(1)
	turns[leftName .. "_Shoulder"], turns[leftName .. "_Outer"] = wing(-1)
	-- every tail segment turns to where the one before it pointed a moment ago
	local before = Vector2.new(pitch, yaw)
	for i = 1, 4 do
		local own = f.trail[i]
		own += Vector2.new(before.X - own.X, wrap(before.Y - own.Y)) * (1 - math.exp(-AIR.TailLag * dt))
		f.trail[i] = own
		local bendX = math.clamp(own.X - before.X, -AIR.TailBend, AIR.TailBend)
		local bendY = math.clamp(wrap(own.Y - before.Y), -AIR.TailBend, AIR.TailBend)
		turns["Tail" .. i] = CFrame.Angles(math.sin(beat - 0.9 - i * 0.7) * AIR.TailWave * (0.4 + 0.6 * power) + bendX + AIR.BrakeTail * brake + (if i == 1 then AIR.LeapTailUp * leap + AIR.BrakeTailRoot * brake else 0), 0, 0)
			* CFrame.Angles(0, bendY + math.sin(time * 1.6 - i * 0.6) * 0.05, 0)
		before = own
	end
	-- legs: pushed off, then folded back along the belly, then reaching for the ground
	local folded = smooth((since - 0.1) / 0.8)
	for _, name in { "LegFL", "LegFR", "LegBL", "LegBR" } do
		local front = name == "LegFL" or name == "LegFR"
		local away = if front then AIR.ForeLegBack else AIR.LegBack
		local out = if front then AIR.ForeLegReach else AIR.LegReach
		out *= math.clamp(left / 0.3, 0, 1) -- straight again to stand on
		local angle = away * folded + (out - away * folded) * reach
		turns[name] = CFrame.Angles(angle + math.sin(beat - 1.2) * 0.05 * power * (1 - reach), 0, 0)
	end
	return turns
end

-- Height of a ridden dragon this long before its feet touch, as DragonFlight works it out.
local function riddenHeight(left: number, scale: number): number
	local fast, rate = ConfigDragon.Climb * scale, ConfigDragon.ClimbEase / scale
	local slow = (fast - 0.5) / rate
	local late = math.log(1 + rate * slow / 0.5) / rate
	return if left > late then slow + fast * (left - late) else 0.5 * (math.exp(rate * left) - 1) / rate
end

-- A giant between air and ground: how much of trunk and legs the ground pose has now, and where the ground is.
local function holdGiant(w: Whole, model: Model, root: BasePart, dt: number, airborne: boolean, wild: boolean, left: number)
	local leaping = w.standing.leapAt < GIANT.LeapHold
	local held = true
	-- a ridden giant sinks slower and slower: it is close to the ground long before the touch-down
	local scale = model:GetAttribute("FlightTimeScale") or 1
	local close = left < math.huge and not wild and riddenHeight(left, scale) < GIANT.ReachHeight * w.standing.unit
	if not airborne then
		w.stood, w.floor, w.left = root.CFrame, nil, nil
	elseif left < GIANT.ReachFrom * w.slow or close then
		local place = model:GetAttribute("LandCF") :: CFrame?
		w.floor = if wild and place then root.CFrame:Inverse() * place else CFrame.new(0, -riddenHeight(left, scale), 0)
		w.left = left
	elseif leaping and w.stood then
		w.floor, w.left = root.CFrame:Inverse() * w.stood, nil
	else
		held = false
		-- a landing broken off: the legs fade out of the pose they had. After a leap the ground stays behind.
		if w.hold <= 0 then w.floor, w.left = nil, nil elseif not w.left and w.stood then w.floor = root.CFrame:Inverse() * w.stood end
	end
	w.hold = math.clamp(w.hold + (if held then dt else -dt) / (GIANT.HoldTime * w.slow), 0, 1)
end

-- The point in the world a dragon looks at (a player's head), nil = nothing. Set it every frame while it lasts.
local _gaze: { [Model]: Vector3 } = setmetatable({}, { __mode = "k" }) :: any
function DragonRig.gaze(model: Model, point: Vector3?)
	_gaze[model] = point :: any
end

-- Every bone of the 48, in the air and on the ground. The same for a wild and a ridden dragon.
local function poseWhole(rig: BoneRig, w: Whole, model: Model, time: number, dt: number, airborne: boolean, wild: number?, left: number, drive: Drive?)
	local root = model.PrimaryPart
	if not root then return end
	local look, side = root.CFrame.LookVector, root.CFrame.RightVector
	local yaw = math.atan2(-look.X, -look.Z)
	if dt > 0 and not w.fresh then
		local moved = if drive then drive.velocity else (root.Position - w.at) / dt
		if moved.Magnitude < 200 then
			local before = w.velocity.Magnitude
			w.velocity = w.velocity:Lerp(moved, 1 - math.exp(-6 * dt))
			w.push = ease(w.push, (w.velocity.Magnitude - before) / dt, 5, dt)
			w.turn = ease(w.turn, math.clamp(if drive then drive.turn else wrap(yaw - w.yaw) / dt, -2.5, 2.5), 6, dt)
		end
	end
	w.at, w.yaw, w.fresh = root.Position, yaw, false
	if drive and drive.left then left = math.max(drive.left, 0.01) end
	local seen = _gaze[model]
	local gaze = if seen then root.CFrame:PointToObjectSpace(seen) else nil
	if airborne then
		local since = w.since
		if not since then
			since = if wild then time - wild else time
			w.since = since
			w.flying = DragonFlight.new(w.flying.body)
		end
		w.sky = DragonFlight.pose(w.flying, {
			time = time, dt = dt, since = time - (since :: number), left = left,
			velocity = w.velocity, speed = w.velocity.Magnitude, climb = w.velocity.Y, turn = w.turn, push = w.push,
			yaw = yaw, pitch = math.asin(math.clamp(look.Y, -1, 1)), roll = math.asin(math.clamp(side.Y, -1, 1)),
			gaze = gaze,
		})
	elseif w.since then
		w.since, w.landed = nil, time
	end
	local air = rig.air
	if w.giant then holdGiant(w, model, root, dt, airborne, wild ~= nil, left) end
	local stand = if air < 0.999 or (w.giant and w.hold > 0)
		then DragonGround.pose(w.standing, { time = time, dt = dt, act = actPose(model, time, airborne), landed = time - w.landed, gaze = gaze, floor = w.floor, left = w.left })
		else {}
	-- a giant's trunk and legs go over by `hold`; neck, tail and wings by `air`, and keep the direction the flight gives them
	local flying, keep = if w.giant then 1 - smooth(w.hold) else 0, {} :: { [string]: CFrame }
	if w.giant and w.hold > 0 and air > 0.001 then
		local function whole(from: { [string]: CFrame }, name: string): CFrame
			return (from[name] or CFrame.identity).Rotation
		end
		local shown: { [string]: CFrame } = {}
		for _, name in { "Body", "Chest", "Hips" } do shown[name] = (stand[name] or CFrame.identity):Lerp(w.sky[name] or CFrame.identity, flying) end
		local chest = (whole(shown, "Body") * whole(shown, "Chest")):Inverse() * whole(w.sky, "Body") * whole(w.sky, "Chest")
		local hips = (whole(shown, "Body") * whole(shown, "Hips")):Inverse() * whole(w.sky, "Body") * whole(w.sky, "Hips")
		keep = { Neck = chest, WingL_Shoulder = chest, WingR_Shoulder = chest, Tail1 = hips }
	end
	for own, list in rig.bones do
		local name = w.name[own]
		local sky = w.sky[name] or CFrame.identity
		if keep[name] then sky = keep[name] * sky end
		local share = if w.giant and (name == "Body" or name == "Chest" or name == "Hips" or string.sub(name, 1, 3) == "Leg") then flying else air
		local turn = (stand[name] or CFrame.identity):Lerp(sky, if share < 0.001 then 0 else share)
		for _, bone in list do
			local rest = rig.rest[bone]
			bone.Transform = rest:Inverse() * turn * rest
		end
		if own == "Body" then rig.body = turn elseif own == "Chest" then rig.chest = turn end
	end
end

-- Where the rider sits now, measured from the root: the saddle point moved and turned with the body.
-- Set the rider's root to root.CFrame * DragonRig.seat(model), after DragonRig.pose of the same frame.
function DragonRig.seat(model: Model): CFrame
	local height, forward = model:GetAttribute("RiderHeight"), model:GetAttribute("RiderForward")
	local saddle = Vector3.new(0, if type(height) == "number" then height else 5, if type(forward) == "number" then -forward else 0)
	local rig, parts = _bones[model], _parts[model]
	local middle, turn = Vector3.zero, CFrame.identity
	if rig and rig.at.Body then
		middle, turn = rig.at.Body, rig.body
	elseif parts then
		local motor = parts.motors.Body
		middle, turn = motor.C0.Position, motor.Transform
	end
	local seat = CFrame.new(middle) * turn * CFrame.new(saddle - middle)
	if rig and rig.whole and rig.whole.giant then -- a giant's saddle lies at the base of its neck: it goes with the chest
		seat = CFrame.new(middle) * turn * CFrame.new(rig.at.Chest - middle) * rig.chest * CFrame.new(saddle - rig.at.Chest)
	end
	return seat
end

-- Wing beats counted so far by a wild dragon in the air (for the sound), nil for all others.
function DragonRig.beats(model: Model): number?
	local rig = _bones[model]
	local w = rig and rig.whole
	if w then return if w.since then math.floor(w.flying.beats) else nil end
	local f = rig and rig.flight
	return if f and f.power > 0.4 then math.floor((f.phase - math.pi / 2) / (2 * math.pi)) else nil
end

-- Turns are given around the dragon's own axes (X right, Y up, -Z forward) on top of the flying pose.
local function poseBones(model: Model, time: number, airborne: boolean, drive: Drive?)
	local rig = boneRig(model, time)
	if not rig then
		return
	end
	local dt = math.clamp(time - rig.last, 0, 0.25) -- far dragons are posed only a few times a second
	rig.last = time
	local since, left = wildFlight(model, time)
	local wild = since ~= nil
	airborne = if model:GetAttribute("SkyAt") then wild else airborne
	local giant = rig.whole and rig.whole.giant and rig.whole
	local high = airborne and not (giant and giant.standing.leapAt < GIANT.LeapHold)
	rig.air += ((if high then 1 else 0) - rig.air) * math.min(1, dt * (if giant then (if high then 9 else 12) / giant.slow elseif rig.whole then (if airborne then 9 else 12) elseif wild or rig.turns then 9 else 4))
	if rig.whole then
		poseWhole(rig, rig.whole, model, time, dt, airborne, since, left, drive)
		return
	end
	local air = rig.air
	local flying = DragonPoses[model:GetAttribute("DragonPose") :: string]
	local beat = time * 4.2
	local flap = math.sin(beat) * 0.5 * air + math.sin(time * 1.3) * 0.035 * (1 - air)
	local tip = math.sin(beat - 0.9) * 0.42 * air -- the outer wing follows late
	local bob = math.sin(beat + 0.6) * 0.03 * air
	local sway = math.sin(time * 1.35)
	local breath = math.sin(time * 1.8) * 0.03
	local turns: { [string]: CFrame } = {
		Body = CFrame.Angles(bob, 0, 0),
		Neck = CFrame.Angles(breath - bob, sway * 0.05, 0),
		Head = CFrame.Angles(-breath * 0.7, math.sin(time * 1.1 + 0.7) * 0.08, 0),
		WingL_Shoulder = CFrame.Angles(0, 0, -flap),
		WingR_Shoulder = CFrame.Angles(0, 0, flap),
		WingL_Outer = CFrame.Angles(0, 0, -tip),
		WingR_Outer = CFrame.Angles(0, 0, tip),
		Tail1 = CFrame.Angles(0, sway * 0.07, 0),
		Tail2 = CFrame.Angles(0, math.sin(time * 1.35 - 0.6) * 0.1, 0),
		Tail3 = CFrame.Angles(0, math.sin(time * 1.35 - 1.2) * 0.14, 0),
		Tail4 = CFrame.Angles(0, math.sin(time * 1.35 - 1.8) * 0.17, 0),
	}
	if since then
		rig.turns = flightTurns(rig, model, time, dt, since, left)
	else
		rig.flight = nil
		if air < 0.0001 then rig.turns = nil end -- until then the last pose in the air fades out
	end
	local wildTurns = rig.turns
	if wildTurns then
		for name, turn in wildTurns do
			turns[name] = (turns[name] or CFrame.identity):Lerp(turn, air)
		end
	end
	local act = actPose(model, time, airborne)
	local acting = if act and rig.shape then actTurns(rig.shape, act, time) else nil
	local still = if act then act.still else 0
	-- after the touch-down neck and head go down with the body as they were in the air, and only then rise with it
	local landAt = model:GetAttribute("LandAt")
	local held = if wildTurns and not since and type(landAt) == "number" then 1 - smooth((time - landAt - AIR.HeadHold) / AIR.HeadRise) else 0
	for name, list in rig.bones do
		local q = flying and flying[name]
		local base = if q and air > 0.01 and not (wildTurns and FROM_REST[name]) then CFrame.identity:Lerp(CFrame.new(0, 0, 0, q[1], q[2], q[3], q[4]), air) else CFrame.identity
		local turn = turns[name]
		if acting then
			local move = acting[rig.joint[name]]
			local idle = (turn or CFrame.identity):Lerp(CFrame.identity, still)
			turn = if move then move * idle else idle
		end
		if held > 0 and wildTurns and (name == "Neck" or name == "Head") and wildTurns[name] then
			turn = (turn or CFrame.identity):Lerp(wildTurns[name], held)
		end
		for _, bone in list do
			local rest = rig.rest[bone]
			local own = if turn then rest:Inverse() * turn * rest * base else base
			bone.Transform = own
			if name == "Body" then rig.body = rest * own * rest:Inverse() end
		end
	end
end

-- The simple dragon: joint names as in actTurns, sizes from its scale (see DragonRig.build).
local PART_JOINTS = {
	Body = "BodyMotor", Neck = "NeckMotor", Head = "HeadMotor", WingL = "LeftWingMotor", WingR = "RightWingMotor",
	Tail1 = "Tail1Motor", Tail2 = "Tail2Motor", Tail3 = "Tail3Motor",
	LegFL = "ForeLegLeftMotor", LegFR = "ForeLegRightMotor", LegBL = "HindLegLeftMotor", LegBR = "HindLegRightMotor",
}

local function partRig(model: Model): PartRig?
	local rig = _parts[model]
	if rig and rig.motors.Body.Parent then -- gone after streaming out: look again
		return rig
	end
	local motors: { [string]: Motor6D } = {}
	for name, motorName in PART_JOINTS do
		local motor = model:FindFirstChild(motorName, true)
		if not (motor and motor:IsA("Motor6D")) then
			return nil
		end
		motors[name] = motor
	end
	local body, belly = model:FindFirstChild("Body"), model:FindFirstChild("Belly")
	if not (body and body:IsA("BasePart") and belly and belly:IsA("BasePart")) then
		return nil
	end
	local middle = motors.Body.C0.Position
	local at: { [string]: Vector3 } = { Body = middle }
	for name, motor in motors do
		if name ~= "Body" then
			at[name] = middle + motor.C0.Position
		end
	end
	at.Head = at.Neck + motors.Head.C0.Position
	local tailEnd = at.Tail1 + motors.Tail2.C0.Position + motors.Tail3.C0.Position * 1.7
	local wing = motors.WingR
	local shape = newShape(at, tailEnd, at.WingR + wing.C0.Rotation * Vector3.new(1, 0, 0), 0.82, -90, 0)
	if not shape then
		return nil
	end
	rig = { motors = motors, shape = shape, chest = { [body] = body.Size, [belly] = belly.Size }, swollen = false }
	_parts[model] = rig
	return rig
end

-- Is it this dragon's turn to be posed? Ask once a frame, before DragonRig.pose. away = studs from the camera; seen = on the
-- screen; own = ridden by this player or landing for them. Far dragons take turns, so they are not all posed on one frame.
type Due = { share: number, slot: number, rate: number }
local _due: { [Model]: Due } = setmetatable({}, { __mode = "k" }) :: any
local dueCount = 0
function DragonRig.due(model: Model, time: number, away: number, seen: boolean, own: boolean): boolean
	local D = ConfigDragon.Detail
	local size = model:GetAttribute("DragonScale")
	away /= if type(size) == "number" then size else 1
	if own or (seen and away < D.Near) then return true end
	local due = _due[model]
	if not due then
		dueCount += 1
		due = { share = dueCount * 0.618 % 1, slot = 0, rate = 0 }
		_due[model] = due
	end
	local rate = if not seen then D.HiddenRate elseif away < D.Middle then D.MiddleRate else D.FarRate
	local slot = math.floor(time * rate + due.share)
	if slot == due.slot and rate <= due.rate then return false end
	due.slot, due.rate = slot, rate
	return true
end

-- drive: optional, for a ridden dragon whose real speed and turn are known; otherwise measured from the root.
function DragonRig.pose(model: Model, time: number, airborne: boolean, drive: Drive?)
	if model.Parent and model:GetAttribute("HasDragonBones") then
		poseBones(model, time, airborne, drive)
		return
	end
	if not model.Parent or not model:GetAttribute("HasDragonRigMotors") then
		return
	end
	local rig = partRig(model)
	if not rig then
		return -- still streaming in
	end
	local amplitude = if airborne then 0.72 else 0.24
	local flap = math.sin(time * (if airborne then 8 else 3.2)) * amplitude
	local sway = math.sin(time * 1.35) * 0.22
	local pitch = math.sin(time * 1.8) * 0.08
	local turns: { [string]: CFrame } = {
		WingL = CFrame.Angles(0, 0, flap),
		WingR = CFrame.Angles(0, 0, -flap),
		Neck = CFrame.Angles(pitch, sway * 0.25, 0),
		Head = CFrame.Angles(-pitch * 0.5, math.sin(time * 1.1 + 0.7) * 0.07, 0),
		Tail1 = CFrame.Angles(0, sway * 0.65, 0),
		Tail2 = CFrame.Angles(0, sway, 0),
		Tail3 = CFrame.Angles(0, sway * 1.35, 0),
	}
	local act = actPose(model, time, airborne)
	local acting = if act then actTurns(rig.shape, act, time) else nil
	for name, motor in rig.motors do
		local turn = turns[name] or CFrame.identity
		if acting and act then
			turn = acting[name] * turn:Lerp(CFrame.identity, act.still)
		end
		local axes = motor.C0.Rotation
		motor.Transform = axes:Inverse() * turn * axes
	end
	local chest = if act then act.chest else 1
	if chest ~= 1 or rig.swollen then
		rig.swollen = chest ~= 1
		for part, size in rig.chest do
			part.Size = size * chest
		end
	end
end

return table.freeze(DragonRig)
