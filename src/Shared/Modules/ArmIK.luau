--!strict
-- Two-bone arm IK for R15 rigs (Motor6D or AnimationConstraint joints, identity-rotation rig attachments).
-- Given "put the wrist HERE and point the blade THERE" (in UpperTorso space), returns the joint
-- Transforms for Shoulder, Elbow and Wrist. Lets combat poses be authored as hand paths + blade
-- directions, so swings follow real arcs instead of joint-angle soup.
--
-- Joint conventions (measured): Elbow bends forward around the upper arm's local X axis (X+),
-- the hand's -Y runs along the forearm, and the sword blade points along the hand's -Z.

export type Rig = {
	shoulder: Vector3, -- shoulder pivot in UpperTorso space
	u0: Vector3, -- shoulder pivot -> elbow pivot, in upper-arm space
	f0: Vector3, -- elbow pivot -> wrist pivot, in lower-arm space
	L1: number,
	L2: number,
	reach: number, -- max shoulder -> wrist distance
	minReach: number,
}

local ArmIK = {}

local function attachmentPos(model: Model, partName: string, attName: string): Vector3?
	local part = model:FindFirstChild(partName)
	local att = part and part:FindFirstChild(attName)
	return if att and att:IsA("Attachment") then att.Position else nil
end

-- side = "Right" | "Left"
function ArmIK.measure(model: Model, side: string): Rig?
	local s = attachmentPos(model, "UpperTorso", side .. "ShoulderRigAttachment")
	local as = attachmentPos(model, side .. "UpperArm", side .. "ShoulderRigAttachment")
	local ae = attachmentPos(model, side .. "UpperArm", side .. "ElbowRigAttachment")
	local be = attachmentPos(model, side .. "LowerArm", side .. "ElbowRigAttachment")
	local bw = attachmentPos(model, side .. "LowerArm", side .. "WristRigAttachment")
	if not (s and as and ae and be and bw) then
		return nil
	end
	local u0 = ae - as
	local f0 = bw - be
	-- Reach at full extension (theta = 0) and folded (theta = 150 deg), using the real bone geometry.
	local function dist(theta: number): number
		local rx = CFrame.Angles(theta, 0, 0)
		return (u0 + rx * f0).Magnitude
	end
	return {
		shoulder = s,
		u0 = u0,
		f0 = f0,
		L1 = u0.Magnitude,
		L2 = f0.Magnitude,
		reach = dist(0),
		minReach = dist(math.rad(150)),
	}
end

local function perpendicular(v: Vector3, to: Vector3, fallback: Vector3): Vector3
	local p = v - to * v:Dot(to)
	if p.Magnitude < 1e-3 then
		p = fallback - to * fallback:Dot(to)
	end
	return p.Unit
end

local function frame(primary: Vector3, secondary: Vector3): CFrame
	-- Orthonormal frame with columns (primary, secondary, primary x secondary).
	local third = primary:Cross(secondary)
	return CFrame.fromMatrix(Vector3.zero, primary, secondary, third)
end

-- Solve for the elbow bend angle that puts the wrist at distance d from the shoulder.
local function bendFor(rig: Rig, d: number): number
	-- |u0 + Rx(t) f0|^2 = |u0|^2 + |f0|^2 + 2 u0 . (Rx(t) f0); search (monotonic in t on [0, pi]).
	local lo, hi = 0, math.pi * 0.85
	for _ = 1, 18 do
		local mid = (lo + hi) / 2
		local dm = (rig.u0 + CFrame.Angles(mid, 0, 0) * rig.f0).Magnitude
		if dm > d then
			lo = mid
		else
			hi = mid
		end
	end
	return (lo + hi) / 2
end

-- target: wrist position in UpperTorso space. blade: desired blade direction (UpperTorso space).
-- pole: direction the elbow should point (UpperTorso space).
-- Returns Transforms for Shoulder, Elbow, Wrist.
function ArmIK.solve(rig: Rig, target: Vector3, blade: Vector3, pole: Vector3): (CFrame, CFrame, CFrame)
	local toTarget = target - rig.shoulder
	local d = math.clamp(toTarget.Magnitude, rig.minReach + 0.01, rig.reach - 0.005)
	local dirT = if toTarget.Magnitude > 1e-4 then toTarget.Unit else Vector3.new(0, -1, 0)

	local theta = bendFor(rig, d)
	local elbowRot = CFrame.Angles(theta, 0, 0)

	-- Wrist and elbow in upper-arm space for this bend.
	local wristLocal = rig.u0 + elbowRot * rig.f0
	local a1 = wristLocal.Unit
	local a2 = perpendicular(rig.u0, a1, Vector3.new(0, 0, 1))
	-- Desired: wrist along dirT, elbow toward the pole.
	local b1 = dirT
	local b2 = perpendicular(pole, b1, Vector3.new(0, -1, 0.3).Unit)
	local shoulderRot = frame(b1, b2) * frame(a1, a2):Inverse()

	-- Hand: blade along -Z, hand's -Y continuing the forearm as much as the blade allows.
	local armRot = shoulderRot * elbowRot
	local forearm = (armRot * rig.f0).Unit
	local bladeDir = if blade.Magnitude > 1e-4 then blade.Unit else Vector3.new(0, 0, -1)
	local z = -bladeDir
	local y = perpendicular(-forearm, z, Vector3.new(0, 1, 0))
	local x = y:Cross(z)
	local hand = CFrame.fromMatrix(Vector3.zero, x, y, z)
	local wristRot = armRot:Inverse() * hand

	return shoulderRot, elbowRot, wristRot
end

-- Wrist position (UpperTorso space) for a pose given as direction from the shoulder + reach fraction.
function ArmIK.targetFrom(rig: Rig, dir: Vector3, reach: number): Vector3
	local unit = if dir.Magnitude > 1e-4 then dir.Unit else Vector3.new(0, -1, 0)
	return rig.shoulder + unit * (rig.minReach + (rig.reach - rig.minReach) * math.clamp(reach, 0, 1))
end

return ArmIK
