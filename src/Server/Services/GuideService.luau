--!strict
-- The people who greet the player and give the task of each part. QuestService asks `step` every tick.
-- Client contract: attribute GuideTalk = guide id while that guide is speaking to the player.
local Players = game:GetService("Players")
local RS = game:GetService("ReplicatedStorage")
local Tween = game:GetService("TweenService")
local C = require(RS.Shared.ConfigGuide)
local World = require(script.Parent.WorldService)
local Outfit = require(script.Parent.Parent.World.OutfitBuilder)

local GuideService = {}
type Person = {id: string, position: Vector3, root: BasePart?, facing: number, wave: AnimationTrack?}
type Talk = {met: {[string]: boolean}, id: string?, endsAt: number}
local byStep: {[string]: Person} = {}
local talks: {[Player]: Talk} = {}

local function talkOf(p: Player): Talk
	local t = talks[p]
	if not t then
		t = {met = {}, id = nil, endsAt = 0}
		talks[p] = t
	end
	return t
end

local function finish(p: Player, t: Talk)
	t.id = nil
	p:SetAttribute("GuideTalk", nil)
end

-- Returns the line and place for the tracker while the guide still has to be met, or nil when the task may run.
function GuideService.step(p: Player, step: string, pos: Vector3): (string?, Vector3?)
	local t = talkOf(p)
	local person = byStep[step]
	if t.id and (os.clock() >= t.endsAt or not person or person.id ~= t.id) then finish(p, t) end
	if not person then return nil, nil end
	local guide = C.Guides[person.id]
	if not t.met[person.id] then
		if (pos - person.position).Magnitude > C.TalkRadius then
			if not guide.gate then return nil, nil end
			return "Talk to " .. guide.name, person.position
		end
		t.met[person.id] = true
		t.id = person.id
		t.endsAt = os.clock() + #guide.lines * C.LineSeconds + 1
		p:SetAttribute("GuideTalk", person.id)
		if person.wave then person.wave:Play() end
	end
	if t.id and guide.gate then return "Listen to " .. guide.name, person.position end
	return nil, nil
end

-- The player tapped through the last line.
function GuideService.heard(p: Player)
	local t = talks[p]
	if t and t.id then finish(p, t) end
end

function GuideService.skip(p: Player, step: string)
	local person = byStep[step]
	if person then
		local t = talkOf(p)
		t.met[person.id] = true
		finish(p, t)
	end
end

local function build(id: string, guide: any, person: Person, folder: Folder)
	local look = Instance.new("HumanoidDescription")
	for _, limb in {"HeadColor", "TorsoColor", "LeftArmColor", "RightArmColor", "LeftLegColor", "RightLegColor"} do
		(look :: any)[limb] = guide.skin
	end
	local model = Players:CreateHumanoidModelFromDescription(look, Enum.HumanoidRigType.R15)
	model.Name = guide.name
	local animate = model:FindFirstChild("Animate")
	if animate then animate:Destroy() end
	local humanoid = model:FindFirstChildOfClass("Humanoid") :: Humanoid
	local root = model:FindFirstChild("HumanoidRootPart") :: BasePart
	humanoid.DisplayName = guide.name
	humanoid.HealthDisplayType = Enum.HumanoidHealthDisplayType.AlwaysOff
	humanoid.NameDisplayDistance = 60
	humanoid.EvaluateStateMachine = false
	Outfit.dress(model, guide.outfit)
	root.Anchored = true
	local stand = person.position + Vector3.yAxis * (humanoid.HipHeight + root.Size.Y / 2)
	model:PivotTo(CFrame.new(stand) * CFrame.Angles(0, person.facing, 0))
	model.Parent = folder
	person.root = root
	local animator = humanoid:FindFirstChildOfClass("Animator") or Instance.new("Animator", humanoid)
	local function track(asset: string, priority: Enum.AnimationPriority): AnimationTrack
		local a = Instance.new("Animation")
		a.AnimationId = asset
		local loaded = (animator :: Animator):LoadAnimation(a)
		loaded.Priority = priority
		return loaded
	end
	local idle = track(C.Idle, Enum.AnimationPriority.Idle)
	idle.Looped = true
	idle:Play()
	local wave = track(C.Wave, Enum.AnimationPriority.Action)
	wave.Looped = false
	person.wave = wave
end

local function faceNearest(person: Person)
	local root = person.root
	if not root then return end
	local best, target = C.FaceRadius, nil :: Vector3?
	for _, p in Players:GetPlayers() do
		local char = p.Character
		local at = char and char.PrimaryPart
		if at then
			local d = (at.Position - root.Position).Magnitude
			if d < best then best, target = d, at.Position end
		end
	end
	if not target then return end
	local to = target - root.Position
	if Vector2.new(to.X, to.Z).Magnitude < 1 then return end
	local yaw = math.atan2(-to.X, -to.Z)
	local turn = (yaw - person.facing + math.pi) % (2 * math.pi) - math.pi
	if math.abs(turn) < math.rad(C.FaceMinAngle) then return end
	person.facing = yaw
	Tween:Create(root, TweenInfo.new(C.FaceSeconds), {CFrame = CFrame.new(root.Position) * CFrame.Angles(0, yaw, 0)}):Play()
end

function GuideService:Start()
	World.whenReady()
	Players.PlayerRemoving:Connect(function(p) talks[p] = nil end)
	local folder = Instance.new("Folder")
	folder.Name = "Guides"
	folder.Parent = workspace
	local people: {Person} = {}
	for id, guide in C.Guides do
		local marker = World.getMarker(guide.marker)
		if not marker then
			warn("[GuideService] Missing marker " .. guide.marker)
			continue
		end
		local spot = marker.Position + guide.offset
		local hit = workspace:Raycast(spot + Vector3.yAxis * 6, -Vector3.yAxis * 14)
		if hit then spot = hit.Position end
		local to = marker.Position - spot
		local person: Person = {id = id, position = spot, root = nil, facing = math.atan2(-to.X, -to.Z), wave = nil}
		byStep[guide.step] = person
		table.insert(people, person)
		-- The figure needs Roblox's servers; without it the talk still works at the same spot.
		task.spawn(function()
			local ok, err = pcall(build, id, guide, person, folder)
			if not ok then warn("[GuideService] " .. id, err) end
		end)
	end
	while true do
		for _, person in people do faceNearest(person) end
		task.wait(0.4)
	end
end

return GuideService
