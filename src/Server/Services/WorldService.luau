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

local function initPlayer(player: Player)
	_bridgeCheckpoint[player] = 0
	_checkpointAt[player] = os.clock()
	_lastRespawnAt[player] = 0
	player:SetAttribute("BridgeCheckpoint", 0)
end

local function cleanupPlayer(player: Player)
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
	return _bridgeCheckpoint[player] == 3 and enoughTravelTime(player, _markers.BridgeEnd, os.clock())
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
		if nextIdx <= 3 then
			local cpMarker = _markers[CHECKPOINT_MARKERS[nextIdx]]
			if cpMarker then
				local flatDist = Vector3.new(pos.X - cpMarker.Position.X, 0, pos.Z - cpMarker.Position.Z).Magnitude
				local dy = math.abs(pos.Y - cpMarker.Position.Y)
				if flatDist <= cpRadius and dy <= 8 and enoughTravelTime(player, cpMarker, now) then
					_checkpointAt[player] = now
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
	for _, conn in _connections do
		conn:Disconnect()
	end
	table.clear(_connections)
end

return WorldService
