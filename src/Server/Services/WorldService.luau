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
local input = Instance.new("RemoteEvent")
input.Name = "ParapetInput"
local rng = Random.new()
local completed: {[Player]: number} = {}
local falls: {[Player]: number} = {}
local lastTest: {[Player]: number} = {}

local function side(): number
	return if rng:NextInteger(0,1) == 0 then -1 else 1
end

type Gust = {distance: number, source: number, duration: number}
type Forecast = {events: {Gust}, speed: number}

-- Lay out warnings in distance order at the fastest permitted pace. Walking
-- slower only stretches the calm intervals. Each push uses real seconds.
local function forecast(distance: number, count: number, afterGap: boolean): Forecast
	local maxSpeed = C.Speed+C.SpeedRange
	local events: {Gust} = {}
	if count == 0 then return {events = events, speed = maxSpeed} end

	-- Leave room for one simulation step at each boundary (discrete crossings).
	local pad = 2*C.MaxStep + C.ReplicateInterval
	local reserved = C.RingClearance + (count-1)*C.GustSpacing + count*pad
	local offsets: {number} = {}
	for j = 1,count do
		local duration = rng:NextNumber(C.GustMin,C.GustMax)
		reserved += C.Warning+duration
		table.insert(events,{distance = 0, source = side(), duration = duration})
		table.insert(offsets,rng:NextNumber())
	end
	table.sort(offsets)
	local budget = math.max(distance/maxSpeed,reserved+C.WeatherSlack)
	local speed = distance/budget
	local cursor = if afterGap then C.RingClearance else 0
	for j,event in events do
		event.distance = speed*(cursor+offsets[j]*(budget-reserved))
		cursor += C.Warning+event.duration+C.GustSpacing+pad
	end
	return {events = events, speed = speed}
end

local function newRun(root: BasePart, i: number, height: number, failures: number)
	-- Two normal attempts by default. Only a fall consumes an attempt.
	local steps = math.max(0, failures + 1 - C.EaseAfter)
	local factor = math.max(C.EaseMin, 1 - steps*C.EaseStep)
	local window = math.min(C.EaseWindowMax, C.Window + steps*C.EaseWindow)
	local counts = C.GustCounts[i]
	local count = rng:NextInteger(counts[1],counts[2])
	local before = if i == 1 then Path.length(i) else Path.gap(i)-C.Approach
	local landing = if i == 1 then 0 else Path.gap(i)+C.Gap+C.Margin
	local after = Path.length(i)-landing
	local rainAt = math.huge
	if i > 1 and (i == 3 or rng:NextNumber() < C.RainChance) then
		-- Sample walking distance, excluding the ring and flight.
		local d = rng:NextNumber(C.RainStart*(C.Speed+C.SpeedRange),before+after-C.RainTail*(C.Speed+C.SpeedRange))
		rainAt = if d < before then d else landing+d-before
	end
	return {
		factor = factor, window = window,
		root = root, i = i, height = height, d = 0, elapsed = 0,
		balance = 0, lean = 0, drift = side(), move = Vector3.zero,
		weather = forecast(before,math.max(0,count-1),false),
		second = forecast(after,math.min(1,count),true),
		legStart = 0, gustIndex = 1, warning = math.huge,
		rainAt = rainAt, dryAt = 0,
		phase = "Walk", deadline = 0, pressed = false, unlock = 0,
		lastInput = -math.huge, lastJump = -math.huge, nextUpdate = 0,
	}
end
type Run = typeof(newRun(nil :: any, 0, 0, 0))
local runs: {[Player]: Run} = {}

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
		local offset = if r.phase == "Leap" then C.Gap-C.MissInset else C.MissInset
		root.CFrame = Path.frame(r.i,Path.gap(r.i)+offset) + Vector3.yAxis*r.height
		input:FireClient(p,"Late")
	else
		root.CFrame += root.CFrame.RightVector*direction*C.FallOffset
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
	if action == "Move" and typeof(value) == "Vector3" and value.Magnitude <= 1.01
		and now-r.lastInput >= C.InputInterval then
		r.move, r.lastInput = value, now
	elseif action == "Jump" and (r.phase == "Approach" or (r.phase == "Leap" and r.i == 4))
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
	local i = r.i
	local gap = Path.gap(i)
	r.elapsed += dt
	local gust, pushing = 0,false
	if r.phase == "Walk" and r.d >= r.rainAt then
		r.rainAt, r.dryAt = math.huge,r.elapsed+C.RainDuration
	end
	local wet = r.elapsed < r.dryAt
	local y = 0
	if r.phase == "Walk" then
		local event = r.weather.events[r.gustIndex]
		if event and r.d-r.legStart >= event.distance then
			r.warning = math.min(r.warning,r.elapsed)
			local age = r.elapsed-r.warning
			if age < C.Warning+event.duration then
				gust, pushing = event.source,age >= C.Warning
			else
				r.gustIndex += 1
				r.warning = math.huge
			end
		end
		local cf = Path.frame(i,r.d)
		local move = if now-r.lastInput < C.InputTimeout then r.move else Vector3.zero
		r.balance, r.lean = Path.integrate(i,r.balance,r.lean,r.drift,move:Dot(cf.RightVector),
			wet,if pushing then gust else 0,dt,r.factor)
		if math.abs(r.balance) >= 1 then
			fall(p,r,math.sign(r.balance))
			return
		end
		local throttle = math.clamp(move:Dot(cf.LookVector),-1,1)
		local speed = r.weather.speed
		-- Preserve a speed change on both sides of neutral even on short legs.
		local range = speed*C.SpeedRange/(C.Speed+C.SpeedRange)
		r.d += dt*(speed-range*(1-throttle))
		if r.d >= Path.length(i)+C.ExitInset then
			completed[p] = i
			release(p)
			return
		elseif r.d >= gap-C.Approach and r.d < gap then
			r.phase, r.deadline = "Approach", now+C.Lead
			input:FireClient(p,"Ring",r.deadline,C.Lead)
		end
	elseif r.phase == "Approach" then
		r.d = gap-C.Margin-(C.Approach-C.Margin)*math.max(0,r.deadline-now)/C.Lead
		if now >= r.deadline and r.pressed then
			r.phase, r.deadline, r.pressed = "Leap", now+C.Leap, false
			r.balance, r.lean = 0, 0
			input:FireClient(p,"Leap")
			if i == 4 then input:FireClient(p,"Ring",r.deadline,C.Leap) end
		elseif now > r.deadline+C.Grace then
			fall(p,r,0)
			return
		end
	else
		local t = math.clamp(1-(r.deadline-now)/C.Leap,0,1)
		r.d = gap-C.Margin+t*(C.Gap+2*C.Margin)
		y = 4*C.Height*t*(1-t)
		if t >= 1 then
			if i ~= 4 or r.pressed then
				r.phase = "Walk"
				r.weather, r.legStart = r.second,r.d
				r.gustIndex, r.warning = 1,math.huge
			elseif now > r.deadline+C.Grace then
				fall(p,r,0)
				return
			end
		end
	end
	r.root.CFrame = Path.frame(i,r.d)+Vector3.yAxis*(r.height+y)
	if now >= r.nextUpdate then
		r.nextUpdate = now+C.ReplicateInterval
		input:FireClient(p,"State",r.balance,gust,pushing,wet,r.root.CFrame,
			i,r.lean,r.drift,r.phase == "Walk",now,r.factor,r.window)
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
			advance(p,r,math.min(dt,C.MaxStep),now)
		elseif not root.Anchored then
			local i = (_bridgeCheckpoint[p] or 0)+1
			local offset = root.Position-Path.frame(i,0).Position
			if offset.Z <= 0 and offset.Z >= -C.EntryDepth and math.abs(offset.X) <= C.EntryWidth
				and offset.Y >= 0 and offset.Y <= C.EntryHeight then
				completed[p] = i-1
				runs[p] = newRun(root,i,hum.HipHeight+root.Size.Y/2,falls[p] or 0)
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
				if flatDist <= cpRadius and dy <= 8 and enoughTravelTime(player, cpMarker, now) then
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
