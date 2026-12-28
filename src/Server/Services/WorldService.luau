--!strict
-- Procedural vertical-slice world builder and server-authoritative bridge checkpoint/respawn handler.
-- Contract (docs/slice-contract.md):
--   - Init builds Workspace.Slice once, keeping existing TrainingYard near the origin untouched.
--   - Marker CFrames sit on the exact solid ground surface (Y = floor top), facing natural forward direction.
--   - Public API:
--       WorldService.getMarker(name: string): CFrame?
--       WorldService.whenReady(): ()
--       WorldService.getAllMarkers(): { [string]: CFrame }
--       WorldService.getPartCount(): number
--       WorldService.resetBridge(player: Player): ()
--       WorldService.resetBridgeProgress(player: Player): () (alias for resetBridge)

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local ConfigWorld = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("ConfigWorld"))

local serverRoot = (script.Parent :: Instance).Parent :: Instance
local worldModules = serverRoot:WaitForChild("World")

local WorldParts = require(worldModules:WaitForChild("WorldParts"))
local WorldTerrain = require(worldModules:WaitForChild("WorldTerrain"))
local WorldLighting = require(worldModules:WaitForChild("WorldLighting"))
local BridgeBuilder = require(worldModules:WaitForChild("BridgeBuilder"))
local CollegeBuilder = require(worldModules:WaitForChild("CollegeBuilder"))
local WoodsBuilder = require(worldModules:WaitForChild("WoodsBuilder"))
local OutpostBuilder = require(worldModules:WaitForChild("OutpostBuilder"))

local BRIDGE = ConfigWorld.Bridge

local WorldService = {}

local _ready = false
local _started = false
local _markers: { [string]: CFrame } = {}
local _partCount = 0
local _sliceFolder: Folder? = nil

-- Per-player bridge checkpoint index (0 = BridgeStart, 1..3 = BridgeCheckpoint1..3) and respawn debounce.
local _bridgeCheckpoint: { [Player]: number } = {}
local _checkpointAt: {[Player]: number} = {}
local _lastRespawnAt: { [Player]: number } = {}
local _connections: { RBXScriptConnection } = {}

local CHECKPOINT_MARKERS = {
	[0] = "BridgeStart",
	[1] = "BridgeCheckpoint1",
	[2] = "BridgeCheckpoint2",
	[3] = "BridgeCheckpoint3",
}

local function buildWorldOnce()
	if _ready then
		return
	end

	-- Replace any stale Slice folder so reloads stay clean and idempotent.
	local existing = Workspace:FindFirstChild(ConfigWorld.WORLD_FOLDER_NAME)
	if existing then
		existing:Destroy()
	end

	-- Build off-tree inside a fresh Folder, then parent to Workspace once finished for clean replication.
	local slice = Instance.new("Folder")
	slice.Name = ConfigWorld.WORLD_FOLDER_NAME

	local markersFolder = Instance.new("Folder")
	markersFolder.Name = "Markers"
	markersFolder.Parent = slice

	local ctx = WorldParts.newContext(markersFolder)
	local buildStart = os.clock()

	WorldLighting.apply()
	-- Studio testers can compare lighting locally without a server remote.
	if game:GetService("RunService"):IsStudio() then
		local preview = worldModules:WaitForChild("WorldLighting"):Clone()
		preview.Name = "StudioLighting"
		preview.Parent = ReplicatedStorage:WaitForChild("Shared")
	end
	WorldTerrain.setup()
	CollegeBuilder.build(ctx, slice)
	BridgeBuilder.build(ctx, slice)
	WoodsBuilder.build(ctx, slice)
	OutpostBuilder.build(ctx, slice)

	slice.Parent = Workspace

	_sliceFolder = slice
	_markers = ctx.markers
	_partCount = ctx.partCount
	_ready = true

	-- Validate every contract marker exists.
	local missing = {}
	for _, markerName in ConfigWorld.REQUIRED_MARKERS do
		if not _markers[markerName] then
			table.insert(missing, markerName)
		end
	end
	if #missing > 0 then
		warn(`[WorldService] Missing required markers: {table.concat(missing, ", ")}`)
	end
	if _partCount > ConfigWorld.MAX_PART_BUDGET then
		warn(`[WorldService] Part count ({_partCount}) exceeded budget ({ConfigWorld.MAX_PART_BUDGET})`)
	else
		print(`[WorldService] Built Workspace.{ConfigWorld.WORLD_FOLDER_NAME} ({_partCount} anchored parts, {#ConfigWorld.REQUIRED_MARKERS} markers, {math.round((os.clock() - buildStart) * 1000)} ms)`)
	end
end

local RunService = game:GetService("RunService")
local C = require(ReplicatedStorage.Shared.ConfigParapet)
local Path = require(ReplicatedStorage.Shared.Modules.ParapetPath)
local Step = require(ReplicatedStorage.Shared.Modules.ParapetStep)
local input = Instance.new("RemoteEvent")
input.Name = "ParapetInput"
local rng = Random.new()
local completed: {[Player]: number} = {}
local falls: {[Player]: number} = {}
local lastTest: {[Player]: number} = {}

local function side(): number
	return if rng:NextInteger(0,1) == 0 then -1 else 1
end

local function schedule(i: number, before: number, after: number): ({[number]: number}, number)
	local gusts: {[number]: number} = {}
	local counts = C.GustCounts[i]
	local count = rng:NextInteger(counts[1],counts[2])
	-- One late gust on the far side. Each earlier gust gets its own group of
	-- steps, clear of the first footfall, the lip and the landing.
	if count > 0 and after >= 3 then
		gusts[before + rng:NextInteger(2,after-1)] = side()
		count -= 1
	end
	for j = 1,count do
		local first = 2 + math.floor((j-1)*(before-3)/count)
		local last = math.floor(j*(before-3)/count)
		gusts[rng:NextInteger(first,math.max(first,last))] = side()
	end
	local rain = math.huge
	if i > 1 and (i == 3 or rng:NextNumber() < C.RainChance) then
		rain = rng:NextInteger(2,math.max(2,before-C.RainSteps))
	end
	return gusts, rain
end

local function newRun(root: BasePart, i: number, height: number, failures: number)
	local state = Step.new(i)
	local factor, window = Step.ease(failures)
	state.factor = factor
	local _, _, before = Path.leg(i,false)
	local after = 0
	if i ~= 1 then
		local _, _, count = Path.leg(i,true)
		after = count
	end
	local gusts, rain = schedule(i,before,after)
	return {
		root = root, i = i, height = height, state = state, window = window,
		before = before, after = after, gusts = gusts, rain = rain,
		lastSide = 0, repeats = 0, move = 0,
		deadline = 0, pressed = false, unlock = 0,
		lastInput = -math.huge, lastJump = -math.huge, nextUpdate = 0,
	}
end
type Run = typeof(newRun(nil :: any, 0, 0, 0))
local runs: {[Player]: Run} = {}

local function stride(r: Run, index: number)
	local far = index > r.before
	local first, last, count = Path.leg(r.i,far)
	local n = if far then index-r.before else index
	local goal = first + (last-first)*n/count
	local gust = r.gusts[index] or 0
	local direction = side()
	if r.repeats >= C.SameSideLimit then direction = -r.lastSide end
	r.repeats = if direction == r.lastSide then r.repeats + 1 else 1
	r.lastSide = direction
	local bias = direction*rng:NextNumber(C.TipMin,C.TipMax)
	local wet = index >= r.rain and index < r.rain+C.RainSteps
	local slide = if wet and rng:NextNumber() < C.SlideChance then direction*C.SlideDistance else 0
	Step.begin(r.state,index,goal,bias,gust,wet,slide)
end

local function release(p: Player)
	local r = runs[p]
	if r then
		runs[p] = nil
		if r.root.Parent then
			r.root.Anchored = false
			r.root.AssemblyLinearVelocity = Vector3.zero
		end
		p:SetAttribute("Balancing", false)
		if p.Parent then input:FireClient(p,"Stop") end
	end
end

local function fall(p: Player, r: Run, direction: number)
	falls[p] = (falls[p] or 0) + 1
	local root = r.root
	if direction == 0 then
		local offset = if r.state.pose == "Leap" then C.Gap-C.MissInset else C.MissInset
		root.CFrame = Path.frame(r.i,Path.gap(r.i)+offset) + Vector3.yAxis*r.height
		input:FireClient(p,"Late")
	else
		-- A failed first/last Reach must miss the wide stands as well as the beam.
		local d = math.clamp(r.state.distance,C.FallClearance,Path.length(r.i)-C.FallClearance)
		root.CFrame = Path.frame(r.i,d)*CFrame.new(direction*C.FallOffset,r.height,0)
		input:FireClient(p,"Slip")
	end
	release(p)
	root.AssemblyLinearVelocity = root.CFrame.RightVector*direction*C.FallSide - Vector3.yAxis*C.FallDown
end

local function onInput(p: Player, action: unknown, value: unknown)
	local now = Workspace:GetServerTimeNow()
	if action == "Test" and RunService:IsStudio() and now-(lastTest[p] or 0) > 1 then
		lastTest[p] = now
		local char = p.Character
		local root = char and char:FindFirstChild("HumanoidRootPart")
		if root and root:IsA("BasePart") and p:GetAttribute("QuestStep") == "Bridge" then
			release(p)
			_bridgeCheckpoint[p], _checkpointAt[p], completed[p] = 3, os.clock(), 3
			falls[p] = nil
			p:SetAttribute("BridgeCheckpoint",3)
			root.AssemblyLinearVelocity = Vector3.zero
			root.CFrame = Path.frame(4,0)+Vector3.yAxis*BRIDGE.RESPAWN_HEIGHT_OFFSET
		end
		return
	end
	local r = runs[p]
	if not r then return end
	if action == "Move" and typeof(value) == "number" and value >= -1 and value <= 1
		and now-r.lastInput >= C.InputInterval then
		r.move, r.lastInput = value, now
	elseif action == "Jump" and value == nil and (r.state.pose == "Edge" or (r.state.pose == "Leap" and r.i == 4))
		and not r.pressed and now >= r.unlock and now-r.lastJump >= C.InputInterval then
		r.lastJump = now
		if now < r.deadline-r.window then
			r.unlock = now+C.Lock
			input:FireClient(p,"Early",r.deadline)
		elseif now <= r.deadline+C.Grace then
			r.pressed = true
			input:FireClient(p,"Good")
		end
	end
end

local function advance(p: Player, r: Run, dt: number, now: number)
	local s = r.state
	local prior = s.pose
	local axis = if now-r.lastInput < C.InputTimeout then r.move else 0
	if prior == "Edge" or prior == "Leap" then
		-- Ring, root and pose all use the same deadline, including after a hitch.
		dt = math.max(0,s.duration - (r.deadline-now) - s.time)
	end
	local result = Step.advance(s,axis,dt,false)
	if result == "Fall" then
		fall(p,r,math.sign(s.balance))
		return
	end

	if prior == "Edge" or prior == "Leap" then
		local needsPress = prior == "Edge" or r.i == 4
		if now >= r.deadline and (r.pressed or not needsPress) then
			if prior == "Edge" then
				Step.leap(s,Path.gap(r.i)+C.Gap+C.Margin)
				r.deadline, r.pressed = now+C.Leap, false
				input:FireClient(p,"Leap")
				if r.i == 4 then input:FireClient(p,"Ring",r.deadline,C.Leap) end
			else
				Step.land(s)
			end
		elseif now > r.deadline+C.Grace then
			fall(p,r,0)
			return
		end
	elseif result == "Done" then
		if prior == "Plant" and s.step == r.before and r.after > 0 then
			Step.edge(s)
			r.deadline, r.pressed = now+C.Lead, false
			input:FireClient(p,"Ring",r.deadline,C.Lead)
		elseif s.step < r.before + r.after then
			stride(r,s.step+1)
		else
			-- Completion is earned only by the last Plant, inside the next stand.
			r.root.CFrame = Path.root(s,r.height)
			completed[p] = r.i
			release(p)
			return
		end
	end
	r.root.CFrame = Path.root(s,r.height)
	if prior ~= s.pose or now >= r.nextUpdate then
		r.nextUpdate = now+C.ReplicateInterval
		input:FireClient(p,"State",s,now,r.height,r.window)
	end
end

local function stepRuns(dt: number)
	local now = Workspace:GetServerTimeNow()
	for _, p in Players:GetPlayers() do
		local char = p.Character
		local hum = char and char:FindFirstChildOfClass("Humanoid")
		local root = char and char:FindFirstChild("HumanoidRootPart")
		local r = runs[p]
		if not hum or hum.Health <= 0 or not root or not root:IsA("BasePart")
			or p:GetAttribute("QuestStep") ~= "Bridge" or p:GetAttribute("Mounted")
			or (r and r.root ~= root) then
			release(p)
		elseif r then
			advance(p,r,math.min(dt,C.MaxFrame),now)
		elseif not root.Anchored then
			local i = (_bridgeCheckpoint[p] or 0)+1
			local offset = root.Position-Path.frame(i,0).Position
			if offset.Z <= 0 and offset.Z >= -C.EntryDepth and math.abs(offset.X) <= C.EntryWidth
				and offset.Y >= 0 and offset.Y <= C.EntryHeight then
				completed[p] = i-1
				local run = newRun(root,i,hum.HipHeight+root.Size.Y/2,falls[p] or 0)
				stride(run,1)
				runs[p] = run
				root.CFrame = Path.root(run.state,run.height)
				root.AssemblyLinearVelocity = Vector3.zero
				root.Anchored = true
				p:SetAttribute("Balancing",true)
			end
		end
	end
end

local function initPlayer(player: Player)
	release(player)
	falls[player] = nil
	completed[player] = 0
	_bridgeCheckpoint[player] = 0
	_checkpointAt[player] = os.clock()
	_lastRespawnAt[player] = 0
	player:SetAttribute("BridgeCheckpoint", 0)
end

local function cleanupPlayer(player: Player)
	release(player)
	falls[player] = nil
	completed[player], lastTest[player] = nil, nil
	_bridgeCheckpoint[player] = nil
	_checkpointAt[player] = nil
	_lastRespawnAt[player] = nil
end

local function isInBridgeCorridor(pos: Vector3): boolean
	return pos.X >= BRIDGE.CORRIDOR_MIN_X
		and pos.X <= BRIDGE.CORRIDOR_MAX_X
		and pos.Z >= BRIDGE.CORRIDOR_MIN_Z
		and pos.Z <= BRIDGE.CORRIDOR_MAX_Z
end

local function respawnAtCheckpoint(player: Player, root: BasePart)
	local idx = _bridgeCheckpoint[player] or 0
	local markerName = CHECKPOINT_MARKERS[idx] or "BridgeStart"
	local target = _markers[markerName] or _markers.BridgeStart
	if not target then
		return
	end

	_lastRespawnAt[player] = os.clock()
	root.AssemblyLinearVelocity = Vector3.zero
	root.AssemblyAngularVelocity = Vector3.zero
	root.CFrame = target + Vector3.new(0, BRIDGE.RESPAWN_HEIGHT_OFFSET, 0)
end

local function enoughTravelTime(player: Player, goal: CFrame, now: number): boolean
	local start = _markers[CHECKPOINT_MARKERS[_bridgeCheckpoint[player] or 0]]
	local reached = _checkpointAt[player]
	if not start or not reached then return false end
	return now - reached >= (goal.Position - start.Position).Magnitude / BRIDGE.CHECKPOINT_MAX_SPEED
end

function WorldService.canFinishBridge(player: Player): boolean
	return completed[player] == 4 and _bridgeCheckpoint[player] == 3 and enoughTravelTime(player, _markers.BridgeEnd, os.clock())
end

local function stepBridgeCheckpoints()
	local now = os.clock()
	local cpRadius = BRIDGE.CHECKPOINT_RADIUS

	for _, player in Players:GetPlayers() do
		local character = player.Character
		local humanoid = character and character:FindFirstChildOfClass("Humanoid")
		local root = character and character:FindFirstChild("HumanoidRootPart")
		if not humanoid or humanoid.Health <= 0 or not root or not root:IsA("BasePart") then
			continue
		end

		local pos = root.Position

		-- Advance bridge checkpoints strictly one at a time (no skipping).
		local currentIdx = _bridgeCheckpoint[player] or 0
		local nextIdx = currentIdx + 1
		if nextIdx <= 3 and completed[player] == nextIdx then
			local cpMarker = _markers[CHECKPOINT_MARKERS[nextIdx]]
			if cpMarker then
				local flatDist = Vector3.new(pos.X - cpMarker.Position.X, 0, pos.Z - cpMarker.Position.Z).Magnitude
				local dy = math.abs(pos.Y - cpMarker.Position.Y)
				local onStand = math.min(cpRadius, BRIDGE.PLATFORMS[nextIdx+1].size.Z/2)
					if flatDist <= onStand and dy <= 8 and enoughTravelTime(player, cpMarker, now) then
					_checkpointAt[player] = now
					falls[player] = nil
					_bridgeCheckpoint[player] = nextIdx
					player:SetAttribute("BridgeCheckpoint", nextIdx)
				end
			end
		end

		-- Respawn on fall inside the bridge chasm corridor (never interfere when mounted on a dragon).
		if
			player:GetAttribute("Mounted") ~= true
			and isInBridgeCorridor(pos)
			and pos.Y < BRIDGE.FALL_Y
			and now - (_lastRespawnAt[player] or 0) >= BRIDGE.RESPAWN_DEBOUNCE
		then
			respawnAtCheckpoint(player, root)
		end
	end
end

-- ===== Public API =====

function WorldService.whenReady(): ()
	if not _ready then
		-- Build lazily if another service calls whenReady() before WorldService:Init() runs.
		buildWorldOnce()
	end
end

function WorldService.getMarker(name: string): CFrame?
	if not _ready then
		buildWorldOnce()
	end
	return _markers[name]
end

function WorldService.getAllMarkers(): { [string]: CFrame }
	if not _ready then
		buildWorldOnce()
	end
	local copy: { [string]: CFrame } = {}
	for k, v in _markers do
		copy[k] = v
	end
	return copy
end

function WorldService.getPartCount(): number
	if not _ready then
		buildWorldOnce()
	end
	return _partCount
end

function WorldService.resetBridge(player: Player): ()
	if player.Parent then
		initPlayer(player)
	end
end

-- Alias kept so callers wired to resetBridgeProgress (e.g., QuestService) keep working.
function WorldService.resetBridgeProgress(player: Player): ()
	WorldService.resetBridge(player)
end

function WorldService:Init()
	buildWorldOnce()
end

function WorldService:Start()
	if _started then
		return
	end
	_started = true

	input.Parent = ReplicatedStorage
	table.insert(_connections, input.OnServerEvent:Connect(onInput))
	table.insert(_connections, RunService.Heartbeat:Connect(stepRuns))
	table.insert(_connections, Players.PlayerAdded:Connect(initPlayer))
	table.insert(_connections, Players.PlayerRemoving:Connect(cleanupPlayer))
	for _, player in Players:GetPlayers() do
		initPlayer(player)
	end

	task.spawn(function()
		while _started do
			task.wait(BRIDGE.CHECK_INTERVAL)
			stepBridgeCheckpoints()
		end
	end)
end

function WorldService:Stop()
	_started = false
	for p in runs do release(p) end
	for _, conn in _connections do
		conn:Disconnect()
	end
	table.clear(_connections)
end

return WorldService
