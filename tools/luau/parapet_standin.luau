--!strict
-- Offline only (tools/luau/test_parapet.py): a plain walk with the interface of ParapetPoses, to try the test tool with.
-- Not for the game and not the look we want: feet stay where they land, legs by two-bone IK, arms out.
local Path = require(script.Parent.ParapetPath)
local Standin = {}
Standin.__index = Standin

local STEP = 1.6
local ZERO = Vector3.zero

local function smooth(t: number): number
	return t * t * (3 - 2 * t)
end

local function basis(up: Vector3): CFrame
	return CFrame.fromMatrix(ZERO, (Vector3.xAxis - up * up.X).Unit, up)
end

function Standin.new(model: Model): any
	local at: { [string]: CFrame } = {}
	for _, item in model:GetDescendants() do
		if item:IsA("Attachment") and item.Parent then
			at[item.Parent.Name .. item.Name] = item.CFrame
		end
	end
	if not at.HumanoidRootPartRootRigAttachment then return nil end
	local humanoid = model:FindFirstChildOfClass("Humanoid") :: any
	return setmetatable({
		at = at, step = 0, feet = {}, from = {}, sole = (model:FindFirstChild("LeftFoot") :: any).Size.Y / 2 + at.LeftFootLeftAnkleRigAttachment.Y,
		hip = humanoid.HipHeight + (model:FindFirstChild("HumanoidRootPart") :: any).Size.Y / 2,
	}, Standin)
end

function Standin.leg(self: any, out: any, side: string, torso: CFrame, target: CFrame)
	local at = self.at
	local h0, h1 = at["LowerTorso" .. side .. "HipRigAttachment"], at[side .. "UpperLeg" .. side .. "HipRigAttachment"]
	local k0, k1 = at[side .. "UpperLeg" .. side .. "KneeRigAttachment"], at[side .. "LowerLeg" .. side .. "KneeRigAttachment"]
	local a0 = at[side .. "LowerLeg" .. side .. "AnkleRigAttachment"]
	local hip = torso * h0
	local delta = target.Position - hip.Position
	local a, b = (h1.Position - k0.Position).Magnitude, (k1.Position - a0.Position).Magnitude
	local d = math.min(delta.Magnitude, a + b - 0.001)
	local axis = delta.Unit
	local pole = -Vector3.zAxis
	local forward = (pole - axis * pole:Dot(axis)).Unit
	local along = (a * a - b * b + d * d) / (2 * d)
	local upper = axis * along + forward * math.sqrt(math.max(0, a * a - along * along))
	local thigh, shin = basis(-upper.Unit), basis((upper - axis * d).Unit)
	out[side .. "Hip"] = hip.Rotation:Inverse() * thigh
	out[side .. "Knee"] = thigh:Inverse() * shin
	out[side .. "Ankle"] = shin:Inverse() * target.Rotation
end

function Standin.pose(self: any, attributes: any, root: CFrame, dt: number): any
	local A = CFrame.Angles
	local p: number, step: number, name: string = attributes.ParapetPhase, attributes.ParapetStep, attributes.ParapetPose
	local lean = attributes.Balance
	local floor = -self.hip + self.sole
	local moving = if step % 2 == 1 then "Right" else "Left"
	local other = if moving == "Right" then "Left" else "Right"
	if not self.feet.Left then
		self.feet[moving] = root * CFrame.new(if moving == "Right" then 0.1 else -0.1, floor, STEP / 2)
		self.feet[other] = root * CFrame.new(if other == "Right" then 0.1 else -0.1, floor, -STEP / 2)
	end
	local targets: any = {}
	local crouch = 0.35
	if name == "Leap" then
		for _, side in { "Left", "Right" } do
			local z = if side == moving then -1.0 else 1.0
			targets[side] = CFrame.new(if side == "Right" then 0.35 else -0.35, floor + 0.7, z)
			self.feet[side] = nil
		end
	else
		if name == "Land" or name == "Edge" then crouch = 0.9 end
		for _, side in { "Left", "Right" } do
			local x = if side == "Right" then 0.1 else -0.1
			if not self.feet[side] then
				self.feet[side] = root * CFrame.new(x, floor, if side == moving then -STEP / 2 else STEP / 2)
			end
			targets[side] = root:ToObjectSpace(self.feet[side])
		end
		if name == "Reach" or name == "Hover" or name == "Plant" then
			if self.step ~= step then
				self.step, self.start = step, self.feet[moving]
			end
			local lift = if name == "Reach" then smooth(p) else if name == "Hover" then 1 else 1 - smooth(p)
			local start = root:ToObjectSpace(self.start)
			local there = root * CFrame.new(if moving == "Right" then 0.1 else -0.1, floor, -1.5 * STEP)
			if name == "Plant" then
				self.aim = self.aim or there
				there = self.feet[other] * CFrame.new(if moving == "Right" then 0.2 else -0.2, 0, -STEP)
			end
			local goal = root:ToObjectSpace(there)
			local z = if name == "Plant" then goal.Position.Z else start.Position.Z + (-STEP - start.Position.Z) * (if name == "Hover" then 1 else smooth(p))
			if name == "Plant" then z = -STEP + (z + STEP) * smooth(p) end
			local out = (if moving == "Right" then 0.8 else -0.8) * lift
			targets[moving] = CFrame.new(out + 0.1 * (if moving == "Right" then 1 else -1), floor + 0.4 * lift, z) * A(-0.3 * lift, 0, 0)
			if name == "Plant" and p >= 1 then self.feet[moving] = there end
			if name == "Plant" and p < 1 then self.last = there end
		elseif name == "Set" and self.last and self.step ~= step then
			local side = other
			self.feet[side] = self.last
			targets[side] = root:ToObjectSpace(self.last)
			self.last = nil
		end
	end
	local out: any = {
		Root = CFrame.new(0.1 * lean, -crouch, 0) * A(0, 0, -0.17 * lean),
		Waist = A(-0.1, 0, -0.2 * lean), Neck = A(0.05, 0, 0.3 * lean),
		RightShoulder = A(0, 0, 1.4 + 0.5 * lean), LeftShoulder = A(0, 0, -1.4 + 0.5 * lean),
		RightElbow = A(0.2, 0, 0), LeftElbow = A(0.2, 0, 0), RightWrist = A(0, 0, 0), LeftWrist = A(0, 0, 0),
	}
	local torso = self.at.HumanoidRootPartRootRigAttachment * out.Root * self.at.LowerTorsoRootRigAttachment:Inverse()
	for side, target in targets do
		self:leg(out, side, torso, target)
	end
	return out
end

return Standin
