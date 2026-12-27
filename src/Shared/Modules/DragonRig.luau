--!strict
-- Builds and poses dragons. If the place has an uploaded model in ReplicatedStorage.DragonModels.<Id>
-- (skinned mesh with bones, standing, head toward -Z, pivot between the feet) that is used;
-- otherwise the simple part dragon below.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ConfigDragon = require(script.Parent.Parent:WaitForChild("ConfigDragon"))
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
	model:SetAttribute("RiderHeight", 5 * scale)
	local root = newPart(model, "Root", Vector3.new(0.5, 0.5, 0.5) * scale, Color3.new())
	root.Transparency = 1
	root.Anchored = true
	model.PrimaryPart = root
	for _, part in source:GetDescendants() do
		if part:IsA("MeshPart") then
			part.Anchored = false
			part.CanCollide, part.CanTouch, part.CanQuery, part.Massless = false, false, false, true
			local offset = part.CFrame
			part.Parent = model
			weld(root, part, part.Name .. "Weld", offset)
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
	weld(root, body, "BodyWeld", CFrame.new(0, 2.45 * scale, 0))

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
			weld(body, leg, leg.Name .. "Weld", CFrame.new(x, -1.48 * scale, z) * CFrame.Angles(0, 0, math.rad(90)))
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

type BoneRig = { bones: { [string]: { Bone } }, rest: { [Bone]: CFrame }, air: number, last: number }
local _bones: { [Model]: BoneRig } = setmetatable({}, { __mode = "k" }) :: any

local function boneRig(model: Model): BoneRig?
	local rig = _bones[model]
	if rig then
		return rig
	end
	local root = model.PrimaryPart
	if not root then
		return nil
	end
	local bones: { [string]: { Bone } } = {}
	local rest: { [Bone]: CFrame } = {}
	for _, bone in model:GetDescendants() do
		if bone:IsA("Bone") then
			bones[bone.Name] = bones[bone.Name] or {}
			table.insert(bones[bone.Name], bone)
			rest[bone] = root.CFrame.Rotation:Inverse() * bone.WorldCFrame.Rotation
		end
	end
	if not bones.Body then
		return nil -- still streaming in
	end
	rig = { bones = bones, rest = rest, air = 0, last = 0 }
	_bones[model] = rig
	return rig
end

-- Turns are given around the dragon's own axes (X right, Y up, -Z forward) on top of the flying pose.
local function poseBones(model: Model, time: number, airborne: boolean)
	local rig = boneRig(model)
	if not rig then
		return
	end
	local dt = math.clamp(time - rig.last, 0, 0.1)
	rig.last = time
	rig.air += ((if airborne then 1 else 0) - rig.air) * math.min(1, dt * 4)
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
	for name, list in rig.bones do
		local q = flying and flying[name]
		local base = if q and air > 0.01 then CFrame.identity:Lerp(CFrame.new(0, 0, 0, q[1], q[2], q[3], q[4]), air) else CFrame.identity
		local turn = turns[name]
		for _, bone in list do
			local rest = rig.rest[bone]
			bone.Transform = if turn then rest:Inverse() * turn * rest * base else base
		end
	end
end

function DragonRig.pose(model: Model, time: number, airborne: boolean)
	if model.Parent and model:GetAttribute("HasDragonBones") then
		poseBones(model, time, airborne)
		return
	end
	if not model.Parent or not model:GetAttribute("HasDragonRigMotors") then
		return
	end
	local amplitude = if airborne then 0.72 else 0.24
	local flap = math.sin(time * (if airborne then 8 else 3.2)) * amplitude
	local sway = math.sin(time * 1.35) * 0.22
	local pitch = math.sin(time * 1.8) * 0.08

	local leftWing = model:FindFirstChild("LeftWingMotor", true)
	local rightWing = model:FindFirstChild("RightWingMotor", true)
	local neck = model:FindFirstChild("NeckMotor", true)
	local head = model:FindFirstChild("HeadMotor", true)
	local tail1 = model:FindFirstChild("Tail1Motor", true)
	local tail2 = model:FindFirstChild("Tail2Motor", true)
	local tail3 = model:FindFirstChild("Tail3Motor", true)
	if leftWing and leftWing:IsA("Motor6D") then
		leftWing.Transform = CFrame.Angles(0, 0, flap)
	end
	if rightWing and rightWing:IsA("Motor6D") then
		rightWing.Transform = CFrame.Angles(0, 0, -flap)
	end
	if neck and neck:IsA("Motor6D") then
		neck.Transform = CFrame.Angles(pitch, sway * 0.25, 0)
	end
	if head and head:IsA("Motor6D") then
		head.Transform = CFrame.Angles(-pitch * 0.5, math.sin(time * 1.1 + 0.7) * 0.07, 0)
	end
	if tail1 and tail1:IsA("Motor6D") then
		tail1.Transform = CFrame.Angles(0, sway * 0.65, 0)
	end
	if tail2 and tail2:IsA("Motor6D") then
		tail2.Transform = CFrame.Angles(0, sway, 0)
	end
	if tail3 and tail3:IsA("Motor6D") then
		tail3.Transform = CFrame.Angles(0, sway * 1.35, 0)
	end
end

return table.freeze(DragonRig)
