--[[
	Export the IN-GAME combat animations (AI clip body + IK sword arms, same timing as the game)
	to a localhost receiver, for the Blender review file.

	How to run (Claude does this via the Studio MCP, EDIT mode):
	  1. python -I <scratchpad>/anim_receiver_game.py 8766     (saves JSON to anim_export_game/)
	  2. HttpService.HttpEnabled = true (temporarily), run this file's code with execute_luau, restore HttpEnabled
	  3. Blender MCP: rebuild art/combat_animations_review.blend from the JSON (see progress.md)

	Mirrors AnimController: clip TimePosition mapping (start->strike over windup, strike->finish over recovery),
	pose-key timeline + easing for the sword arm, ready -> action arm blend, left-hand grip.
]]

local Http = game:GetService("HttpService")
local RS = game:GetService("ReplicatedStorage")
local Modules = RS.Shared.Modules
local Config = require(RS.Shared.Config)
local Poses = require(Modules.Poses)
local ArmIK = require(Modules.ArmIK)
local AnimClips = require(Modules.AnimClips)

local URL = "http://127.0.0.1:8766/"
local FPS = 30
local KEY_TIMES = { antic = 0.5, coil = 0.82 }
local FOLLOW_AT, SETTLE_AT = 0.18, 0.55
local GRIP_HANDLE_OFFSET = 0.5
local DEFAULT_POLE_R = Vector3.new(0.45, -1, 0.45).Unit
local DEFAULT_POLE_L = Vector3.new(-0.5, -1, 0.3).Unit

local rig = game.ServerStorage.AnimGenRig
local clipFolder = game.ServerStorage.RBX_ASSISTANT_ANIMGEN
local CLIP_NAMES = {
	Light1 = "katanaFighterFirstCo", Light2 = "katanaFighterSecondC", Light3 = "katanaFighterThirdCo",
	Light4 = "katanaFighterFourthC", Light5 = "katanaFighterComboFi", Heavy = "heavyTwoHandedJumpin",
	Sweep = "lowCrouchingSpinning", Idle = "standingUprightRelax", Block = "holdingAKatanaUpHori",
}

local function r4(x) return math.floor(x * 10000 + 0.5) / 10000 end
local function cf(c) local t = { c:GetComponents() }; for i, v in t do t[i] = r4(v) end; return t end

-- ===== easing (same as AnimController) =====
local function c01(x) return math.clamp(x, 0, 1) end
local Ease = {
	outSine = function(x) return math.sin(c01(x) * math.pi / 2) end,
	inOutSine = function(x) return -(math.cos(math.pi * c01(x)) - 1) / 2 end,
	inQuad = function(x) x = c01(x); return x * x end,
	outCubic = function(x) x = c01(x); return 1 - (1 - x) ^ 3 end,
	smooth = function(x) x = c01(x); return x * x * (3 - 2 * x) end,
}

local function vec(t) return Vector3.new(t[1], t[2], t[3]) end
local function armOf(pose)
	if not pose or not pose.R then return nil end
	return { dir = vec(pose.R.dir).Unit, reach = pose.R.reach, blade = vec(pose.R.blade).Unit, pole = (pose.R.pole and vec(pose.R.pole) or DEFAULT_POLE_R).Unit }
end
local function slerp(a, b, t)
	local angle = math.acos(math.clamp(a:Dot(b), -1, 1))
	if angle < 1e-3 then return a:Lerp(b, t) end
	local axis = a:Cross(b)
	if axis.Magnitude < 1e-3 then axis = a:Cross(Vector3.yAxis) end
	return CFrame.fromAxisAngle(axis.Unit, angle * t) * a
end
local function blendArm(a, b, t)
	if not b or t <= 0 then return a end
	return { dir = slerp(a.dir, b.dir, t), reach = a.reach + (b.reach - a.reach) * t, blade = slerp(a.blade, b.blade, t), pole = slerp(a.pole, b.pole, t) }
end

-- Sword-arm spec + grip + weight at elapsed e for an attack (mirrors sampleAction for attacks)
local function attackArm(p, w, r, e)
	local keys = {
		{ t = w * KEY_TIMES.antic, pose = p.antic, ease = Ease.outSine },
		{ t = w * KEY_TIMES.coil, pose = p.coil, ease = Ease.inOutSine },
		{ t = w, pose = p.contact, ease = Ease.inQuad },
		{ t = w + r * FOLLOW_AT, pose = p.follow, ease = Ease.outCubic },
		{ t = w + r * SETTLE_AT, pose = p.settle, ease = Ease.inOutSine },
	}
	local grip = function(pose) return pose.L == "grip" and 1 or 0 end
	if e < keys[1].t then
		return armOf(keys[1].pose), grip(keys[1].pose), keys[1].ease(e / keys[1].t)
	end
	for i = 1, #keys - 1 do
		local a, b = keys[i], keys[i + 1]
		if e < b.t then
			local k = b.ease((e - a.t) / (b.t - a.t))
			return blendArm(armOf(a.pose), armOf(b.pose), k), grip(a.pose) + (grip(b.pose) - grip(a.pose)) * k, 1
		end
	end
	local last = keys[#keys]
	return armOf(last.pose), grip(last.pose), 1 - Ease.smooth((e - last.t) / (w + r - last.t))
end

-- ===== clip sampling (lerp between keyframes) =====
local function loadClip(name)
	local ks = clipFolder:FindFirstChild(name)
	local kfs = ks:GetKeyframes()
	table.sort(kfs, function(a, b) return a.Time < b.Time end)
	local frames = {}
	for _, kf in kfs do
		local m = {}
		for _, p in kf:GetDescendants() do if p:IsA("Pose") then m[p.Name] = p.CFrame end end
		table.insert(frames, { t = kf.Time, poses = m })
	end
	return frames
end
local function clipAt(frames, t)
	local a, b = frames[1], frames[#frames]
	for i = 1, #frames - 1 do
		if frames[i + 1].t >= t then a, b = frames[i], frames[i + 1]; break end
	end
	local k = if b.t > a.t then c01((t - a.t) / (b.t - a.t)) else 0
	local out = {}
	for name, cfa in a.poses do out[name] = cfa:Lerp(b.poses[name] or cfa, k) end
	return out
end

-- ===== rig =====
local joints = {}
local parts = {}
for _, d in rig:GetDescendants() do
	if d:IsA("BasePart") and d.Parent == rig then parts[d.Name] = { size = { d.Size.X, d.Size.Y, d.Size.Z } } end
	if d:IsA("AnimationConstraint") then
		table.insert(joints, { name = d.Name, p0 = d.Attachment0.Parent.Name, p1 = d.Attachment1.Parent.Name, c0 = d.Attachment0.CFrame, c1 = d.Attachment1.CFrame })
	end
end
local rigR, rigL = ArmIK.measure(rig, "Right"), ArmIK.measure(rig, "Left")
local grip = rig.RightHand:FindFirstChild("RightGripAttachment")
local rigOut = { parts = parts, joints = {}, grip = { grip.Position.X, grip.Position.Y, grip.Position.Z } }
for _, j in joints do table.insert(rigOut.joints, { name = j.name, p0 = j.p0, p1 = j.p1, c0 = cf(j.c0), c1 = cf(j.c1) }) end

-- torso rotation relative to the root (for char-space -> torso-space), from Root + Waist poses
local function toTorsoFrom(poses)
	local rootJ, waistJ
	for _, j in joints do
		if j.p1 == "LowerTorso" then rootJ = j elseif j.p1 == "UpperTorso" then waistJ = j end
	end
	local lower = rootJ.c0 * (poses.LowerTorso or CFrame.new()) * rootJ.c1:Inverse()
	local upper = lower * waistJ.c0 * (poses.UpperTorso or CFrame.new()) * waistJ.c1:Inverse()
	return upper.Rotation:Inverse()
end

local function applyArms(poses, arm, gripW)
	local toTorso = toTorsoFrom(poses)
	local dirT, bladeT, poleT = toTorso * arm.dir, toTorso * arm.blade, toTorso * arm.pole
	local sR, eR, wR = ArmIK.solve(rigR, ArmIK.targetFrom(rigR, dirT, arm.reach), bladeT, poleT)
	poses.RightUpperArm, poses.RightLowerArm, poses.RightHand = sR, eR, wR
	if gripW > 0.01 then
		local wristPos = rigR.shoulder + sR * (rigR.u0 + eR * rigR.f0)
		local sL, eL, wL = ArmIK.solve(rigL, wristPos - bladeT * GRIP_HANDLE_OFFSET, bladeT, toTorso * DEFAULT_POLE_L)
		local function mix(n, ik) poses[n] = (poses[n] or CFrame.new()):Lerp(ik, gripW) end
		mix("LeftUpperArm", sL); mix("LeftLowerArm", eL); mix("LeftHand", wL)
	end
end

local function send(name, frames, strike, finish)
	local out = {}
	for _, f in frames do
		local p = {}
		for k, v in f.poses do if k ~= "HumanoidRootPart" then p[k] = cf(v) end end
		table.insert(out, { t = f.t, poses = p })
	end
	local body = Http:JSONEncode({ name = name, start = 0, strike = strike, finish = finish, frames = out, rig = rigOut })
	local ok, res = pcall(function() return Http:PostAsync(URL, body, Enum.HttpContentType.ApplicationJson) end)
	return name .. ": " .. (ok and ("sent " .. #out .. "f") or ("FAIL " .. tostring(res)))
end

local results = {}
local readyArm = armOf(Poses.Ready)
local moves = {
	{ "Light1", "PlayerLight", 1 }, { "Light2", "PlayerLight", 2 }, { "Light3", "PlayerLight", 3 },
	{ "Light4", "PlayerLight", 4 }, { "Light5", "PlayerLight", 5 }, { "Heavy", "PlayerHeavy", 1 },
	{ "Sweep", "NpcSweep", 1 }, { "EnemyLight", "NpcLight", 1 }, { "EnemyHeavy", "NpcHeavy", 1 },
}
-- SLOWMO: export at this fraction of real speed so fast player moves are readable when scrubbing
local SLOWMO = 0.5
for _, m in moves do
	local key = AnimClips.forAttack(m[2], m[3])
	local clipInfo = AnimClips[key]
	local frames = loadClip(CLIP_NAMES[key])
	local def = Config.Attacks[m[2]]
	local w, r = def.windup, def.recovery
	local p = Poses.forAttack(m[2], m[3])
	local out = {}
	local n = math.ceil((w + r) / SLOWMO * FPS)
	for i = 0, n do
		local e = (i / FPS) * SLOWMO
		local pos = if e < w then clipInfo.start + (clipInfo.strike - clipInfo.start) * (e / w)
			else clipInfo.strike + (clipInfo.finish - clipInfo.strike) * math.min(1, (e - w) / r)
		local poses = clipAt(frames, pos)
		local arm, gripW, weight = attackArm(p, w, r, e)
		applyArms(poses, blendArm(readyArm, arm, weight), gripW * weight)
		table.insert(out, { t = i / FPS, poses = poses })
	end
	table.insert(results, send(m[1], out, w / SLOWMO, (w + r) / SLOWMO))
end
-- Idle (looping clip + angled idle-stance offset + low guard) and Block (held guard frame + two-handed block arms)
local JOINT_PART = { Root = "LowerTorso", Waist = "UpperTorso", Neck = "Head", LeftHip = "LeftUpperLeg", RightHip = "RightUpperLeg",
	LeftKnee = "LeftLowerLeg", RightKnee = "RightLowerLeg", LeftShoulder = "LeftUpperArm", LeftElbow = "LeftLowerArm" }
local function offsetCF(v)
	local rot = CFrame.Angles(math.rad(v[1]), math.rad(v[2]), math.rad(v[3]))
	return if v[4] then CFrame.new(v[4], v[5] or 0, v[6] or 0) * rot else rot
end
do
	local frames = loadClip(CLIP_NAMES.Idle)
	local out = {}
	for i = 0, 90 do
		local poses = clipAt(frames, i / FPS)
		for joint, v in Poses.IdleStanceOffset do
			local part = JOINT_PART[joint]
			if part then poses[part] = (poses[part] or CFrame.new()) * offsetCF(v) end
		end
		applyArms(poses, readyArm, 0)
		table.insert(out, { t = i / FPS, poses = poses })
	end
	table.insert(results, send("Idle", out, 0, 3))
end
do
	local frames = loadClip(CLIP_NAMES.Block)
	local info = AnimClips.Block
	local blockArm = armOf(Poses.Block)
	local out = {}
	for i = 0, 30 do
		local k = math.min(1, i / 4)
		local poses = clipAt(frames, info.start + (info.hold - info.start) * k)
		applyArms(poses, blendArm(readyArm, blockArm, k), k)
		table.insert(out, { t = i / FPS, poses = poses })
	end
	table.insert(results, send("Block", out, 0, 1))
end
return table.concat(results, "\n")
