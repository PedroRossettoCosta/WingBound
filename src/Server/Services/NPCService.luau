--!strict
-- Simple NPC fighters. Any Model in Workspace tagged "CombatNPC" (with a Humanoid + HumanoidRootPart)
-- becomes a fighter. Its "Behavior" attribute picks the attack pattern:
--   Dummy    - never attacks (training)
--   Sparring - nonlethal heavy and three lights; teaches parry
--   Raider   - lights + heavies, chases further
--   Captain  - adds the unparryable sweep (must be dodged)
-- On death the NPC respawns from a copy kept in ServerStorage.

local CollectionService = game:GetService("CollectionService")
local PathfindingService = game:GetService("PathfindingService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local ServerStorage = game:GetService("ServerStorage")

local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"))
local CombatService = require(script.Parent:WaitForChild("CombatService"))

local NPC = Config.NPC
local TAG = "CombatNPC"

type Pattern = { { name: string, weight: number } }

local PATTERNS: { [string]: Pattern } = {
	Dummy = {},
	Sparring = { { name = "NpcLight", weight = 7 }, { name = "NpcHeavy", weight = 3 } },
	Raider = { { name = "NpcLight", weight = 6 }, { name = "NpcHeavy", weight = 4 } },
	Captain = { { name = "NpcLight", weight = 5 }, { name = "NpcHeavy", weight = 3 }, { name = "NpcSweep", weight = 2 } },
}

local NPCService = {}

local _templates: Folder
local _random = Random.new()

local function pickAttack(pattern: Pattern): string?
	local total = 0
	for _, entry in pattern do
		total += entry.weight
	end
	if total == 0 then
		return nil
	end
	local roll = _random:NextNumber() * total
	for _, entry in pattern do
		roll -= entry.weight
		if roll <= 0 then
			return entry.name
		end
	end
	return pattern[#pattern].name
end

local function nearestTarget(from: Vector3, range: number, owner: number?, yardHome: Vector3?): BasePart?
	local best: BasePart? = nil
	local bestDist = range
	for _, player in Players:GetPlayers() do
		if owner and player.UserId ~= owner then continue end
		local character = player.Character
		local humanoid = character and character:FindFirstChildOfClass("Humanoid")
		local root = character and character:FindFirstChild("HumanoidRootPart")
		if humanoid and humanoid.Health > 0 and root and root:IsA("BasePart") then
			if yardHome and (root.Position - yardHome).Magnitude > NPC.SPARRING_HOME_RADIUS then continue end
			local dist = (root.Position - from).Magnitude
			if dist < bestDist then
				best = root
				bestDist = dist
			end
		end
	end
	return best
end

-- Prefer a nearby student over a bystander. Rotate between sequences
-- so a player who stays closest cannot monopolize the lesson.
local function nextStudent(from: Vector3, home: Vector3, after: number): BasePart?
	local first: BasePart? = nil
	local nextRoot: BasePart? = nil
	local firstId, nextId = math.huge, math.huge
	for _, p in Players:GetPlayers() do
		if p:GetAttribute("QuestStep") ~= "Yard" then continue end
		local char = p.Character
		local root = char and char:FindFirstChild("HumanoidRootPart")
		local h = char and char:FindFirstChildOfClass("Humanoid")
		if not h or h.Health <= 0 or not root or not root:IsA("BasePart")
			or (root.Position - home).Magnitude > NPC.SPARRING_HOME_RADIUS then continue end
		-- A partner lured away from the lesson can still see students at home.
		if math.min((root.Position - from).Magnitude, (root.Position - home).Magnitude) > NPC.AGGRO_RANGE.Sparring then continue end
		if p.UserId < firstId then first, firstId = root, p.UserId end
		if p.UserId > after and p.UserId < nextId then nextRoot, nextId = root, p.UserId end
	end
	return nextRoot or first
end

local function faceTowards(root: BasePart, position: Vector3)
	local flat = Vector3.new(position.X, root.Position.Y, position.Z)
	if (flat - root.Position).Magnitude > 0.1 then
		root.CFrame = CFrame.lookAt(root.Position, flat)
	end
end

-- Walks straight when nothing is in the way; otherwise follows a path around walls and up stairs.
type Route = {path: Path, points: {PathWaypoint}, index: number, at: number, busy: boolean, search: RaycastParams}
local function newRoute(): Route
	local search = RaycastParams.new()
	search.FilterType = Enum.RaycastFilterType.Include
	search.RespectCanCollide = true
	return {
		path = PathfindingService:CreatePath({AgentRadius = 2, AgentHeight = 5, AgentCanJump = false}),
		points = {}, index = 1, at = -math.huge, busy = false, search = search,
	}
end

local function isClear(route: Route, from: Vector3, goal: Vector3): boolean
	if math.abs(goal.Y - from.Y) > NPC.PATH_HEIGHT then return false end
	local solid: {Instance} = {workspace.Terrain}
	for _, name in {"Slice", "TrainingYard"} do
		local folder = workspace:FindFirstChild(name)
		if folder then table.insert(solid, folder) end
	end
	route.search.FilterDescendantsInstances = solid
	-- Fighters inside those folders are not walls.
	local hit = workspace:Raycast(from, goal - from, route.search)
	local model = hit and hit.Instance:FindFirstAncestorOfClass("Model")
	return hit == nil or (model ~= nil and model:FindFirstChildOfClass("Humanoid") ~= nil)
end

local function walkTo(route: Route, root: BasePart, hum: Humanoid, goal: Vector3)
	if isClear(route, root.Position, goal) then
		table.clear(route.points)
		hum:MoveTo(goal)
		return
	end
	if not route.busy and os.clock() - route.at >= NPC.PATH_REFRESH then
		route.busy, route.at = true, os.clock()
		task.spawn(function()
			local ok = pcall(function() route.path:ComputeAsync(root.Position, goal) end)
			if ok and route.path.Status == Enum.PathStatus.Success then
				route.points, route.index = route.path:GetWaypoints(), 2
			end
			route.busy = false
		end)
	end
	local point = route.points[route.index]
	while point and ((point.Position - root.Position) * Vector3.new(1, 0, 1)).Magnitude < NPC.PATH_REACH do
		route.index += 1
		point = route.points[route.index]
	end
	hum.AutoRotate = true
	hum:MoveTo(if point then point.Position else goal)
end

-- One queue per character root. Queue order is arrival order, independent of AI tick order.
type Queue = {waiting: {Model}, owner: Model?, expires: number, ready: number}
local queues: {[BasePart]: Queue} = setmetatable({}, {__mode = "k"}) :: any

local function leave(q: Queue, model: Model, resolved: boolean)
	if q.owner == model then
		q.owner = nil
		if resolved then q.ready = os.clock() + NPC.TURN_GAP end
	end
	local i = table.find(q.waiting, model)
	if i then table.remove(q.waiting, i) end
end

local function request(target: BasePart, model: Model): Queue
	local q: Queue = queues[target] or {waiting = {}, owner = nil, expires = 0, ready = 0}
	queues[target] = q
	if q.owner ~= model and not table.find(q.waiting, model) then table.insert(q.waiting, model) end
	if not q.owner then
		local first = 1
		for i, candidate in q.waiting do
			if candidate:GetAttribute("Behavior") == "Captain" then first = i break end
		end
		q.owner = table.remove(q.waiting, first)
		q.expires = os.clock() + NPC.TURN_TIMEOUT
	end
	return q
end

local function orbit(q: Queue, model: Model, root: BasePart, hum: Humanoid, target: BasePart, route: Route)
	if not isClear(route, root.Position, target.Position) then
		hum.WalkSpeed = NPC.ORBIT_APPROACH_SPEED
		walkTo(route, root, hum, target.Position)
		return
	end
	local radius = (NPC.ORBIT_MIN + NPC.ORBIT_MAX) / 2
	local slot = table.find(q.waiting, model) or 1
	local angle = os.clock() * NPC.ORBIT_SPEED / radius + NPC.ORBIT_LEAD
		+ (slot - 1) * math.pi * 2 / math.max(1, #q.waiting)
	-- Limit each waypoint to a short arc so changing slots never cuts through the player.
	local offset = (root.Position - target.Position) * Vector3.new(1, 0, 1)
	local bearing = math.atan2(offset.Z, offset.X)
	local errorAngle = (angle - bearing + math.pi) % (2 * math.pi) - math.pi
	angle = bearing + math.clamp(errorAngle, -NPC.ORBIT_LEAD, NPC.ORBIT_LEAD)
	local goal = target.Position + Vector3.new(math.cos(angle), 0, math.sin(angle)) * radius
	hum.AutoRotate = false
	hum.WalkSpeed = if offset.Magnitude < NPC.ORBIT_MIN or offset.Magnitude > NPC.ORBIT_MAX
		then NPC.ORBIT_APPROACH_SPEED else NPC.ORBIT_SPEED
	faceTowards(root, target.Position)
	hum:MoveTo(goal)
end

local function runBrain(model: Model)
	local entity = CombatService.register(model, nil)
	if not entity then
		return
	end
	local root = entity.root
	local humanoid = entity.humanoid
	pcall(function()
		root:SetNetworkOwner(nil)
	end)

	local home = root.Position
	local behavior = (model:GetAttribute("Behavior") :: string?) or "Dummy"
	local pattern = PATTERNS[behavior] or PATTERNS.Dummy
	local aggroRange = (NPC.AGGRO_RANGE :: any)[behavior] or 0
	local sequence = if behavior == "Sparring" then {"NpcHeavy", "NpcLight", "NpcLight", "NpcLight"}
		elseif behavior == "Captain" then {"NpcLight", "NpcLight", "NpcLight", "NpcHeavy", "NpcSweep"} else nil
	local index = 1
	local lastStudent = -math.huge
	local lastAttack = os.clock()
	local engaged: BasePart? = nil
	local yardHome = if behavior == "Sparring" then home else nil
	local leash = if yardHome then NPC.SPARRING_HOME_RADIUS else NPC.LEASH_RANGE
	local turnTarget: BasePart? = nil
	local turnStarted = os.clock()
	local queuedFor: BasePart? = nil
	local route = newRoute()
	local speed, autoRotate = humanoid.WalkSpeed, humanoid.AutoRotate
	local function withdraw()
		local q = queuedFor and queues[queuedFor]
		if q then
			CombatService.cancelNpcSwing(entity)
			leave(q, model, false)
		end
		queuedFor = nil
		humanoid.WalkSpeed, humanoid.AutoRotate = speed, autoRotate
	end

	while model.Parent and humanoid.Health > 0 do
		task.wait(NPC.THINK_INTERVAL)
		if not model.Parent or humanoid.Health <= 0 then break end
		if #pattern == 0 then
			continue -- dummy: just stand
		end
		-- Engage players who come close; keep chasing until they leave the leash range around home.
		local engagedHumanoid = engaged and engaged.Parent and engaged.Parent:FindFirstChildOfClass("Humanoid")
		if
			engaged
			and (not engaged:IsDescendantOf(workspace) or not engagedHumanoid or engagedHumanoid.Health <= 0 or (engaged.Position - home).Magnitude > leash)
		then
			engaged = nil
		end
		if yardHome and entity.phase ~= "Windup" then
			if engaged and engaged == turnTarget and os.clock() - turnStarted >= NPC.SPARRING_TURN_TIMEOUT then
				local char = engaged.Parent
				local student = if char and char:IsA("Model") then Players:GetPlayerFromCharacter(char) else nil
				if student then lastStudent = student.UserId end
				turnTarget, engaged = nil, nil
				index = 1
			end
			engaged = nextStudent(root.Position, home, lastStudent) or engaged
		end
		if not engaged then
			engaged = nearestTarget(root.Position, aggroRange, model:GetAttribute("QuestOwner"), yardHome)
		end
		if yardHome and engaged ~= turnTarget then
			turnTarget, turnStarted = engaged, os.clock()
		end
		local target = engaged
		if queuedFor ~= target then withdraw() end
		if not target then
			if behavior == "Sparring" and entity.phase == "Idle" and humanoid.Health < humanoid.MaxHealth then
				humanoid.Health = humanoid.MaxHealth
			end
			if (root.Position - home).Magnitude > 3 then
				walkTo(route, root, humanoid, home)
			end
			continue
		end
		local q = queues[target]
		if q and q.owner == model and os.clock() >= q.expires then
			withdraw()
			humanoid:MoveTo(root.Position)
			continue
		end
		if CombatService.isBusy(entity) then
			if entity.phase ~= "Windup" and queuedFor then withdraw() end
			humanoid:MoveTo(root.Position) -- stand still while attacking or stunned
			continue
		end
		queuedFor = target
		local turn = request(target, model)
		if turn.owner ~= model then
			orbit(turn, model, root, humanoid, target, route)
			continue
		end
		humanoid.WalkSpeed, humanoid.AutoRotate = speed, autoRotate
		local dist = (target.Position - root.Position).Magnitude
		if dist > NPC.ATTACK_RANGE then
			walkTo(route, root, humanoid, target.Position)
			continue
		end
		humanoid:MoveTo(root.Position)
		faceTowards(root, target.Position)
		if os.clock() >= turn.ready and os.clock() - lastAttack >= NPC.MIN_ATTACK_GAP then
			local attackName = if sequence then sequence[index] else pickAttack(pattern)
			if attackName and CombatService.startAttack(entity, attackName, target, function(resolved)
				leave(turn, model, resolved)
			end) then
				turn.expires = os.clock() + NPC.TURN_TIMEOUT
				lastAttack = os.clock()
				turnStarted = lastAttack
				if sequence then
					if behavior == "Sparring" and (index == 1 or index == #sequence) then
						lastAttack += NPC.SPARRING_PAUSE
					end
					if behavior == "Sparring" and index == #sequence and target.Parent and target.Parent:IsA("Model") then
						local student = Players:GetPlayerFromCharacter(target.Parent)
						if student then lastStudent = student.UserId end
					end
					index = index % #sequence + 1
				end
			end
		end
	end
	withdraw()
end

local function onTagged(instance: Instance)
	if not instance:IsA("Model") or not instance:IsDescendantOf(workspace) then
		return
	end
	local model = instance
	local humanoid = model:FindFirstChildOfClass("Humanoid")
	if not humanoid then
		warn(`[NPCService] {model:GetFullName()} is tagged {TAG} but has no Humanoid`)
		return
	end

	if model:GetAttribute("QuestOwner") then
		task.spawn(runBrain, model)
		return -- QuestService owns the wave and its cleanup.
	end
	-- Keep a clean copy for respawning.
	local template = model:Clone()
	local parent = model.Parent
	template.Parent = _templates

	humanoid.Died:Connect(function()
		task.wait(NPC.RESPAWN_TIME)
		model:Destroy()
		local fresh = template:Clone()
		fresh.Parent = parent
		-- The clone keeps the tag, so onTagged runs again for it; drop this template copy.
		template:Destroy()
	end)

	task.spawn(runBrain, model)
end

function NPCService:Init()
	_templates = Instance.new("Folder")
	_templates.Name = "NPCTemplates"
	_templates.Parent = ServerStorage
end

function NPCService:Start()
	CollectionService:GetInstanceAddedSignal(TAG):Connect(onTagged)
	for _, instance in CollectionService:GetTagged(TAG) do
		task.spawn(onTagged, instance)
	end
end

return NPCService
