--!strict
local Players = game:GetService("Players")
local Tags = game:GetService("CollectionService")
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local C = require(Shared:WaitForChild("ConfigDragon"))
local Rig = require(Shared:WaitForChild("Modules"):WaitForChild("DragonRig"))
local Combat = require(script.Parent.CombatService)
local Net = require(Shared.Modules.Net)
local staggerDuration = require(Shared.Config).Combat.WINDUP_STAGGER
local Service = {}

-- Standalone yard bounds until the slice markers exist.
local lower = Vector3.new(-C.FallbackRadius, -C.ZoneDepth, -C.FallbackRadius)
local upper = Vector3.new(C.FallbackRadius, C.Ceiling, C.FallbackRadius)
local function loadZone()
	local module = script.Parent:FindFirstChild("WorldService")
	if not module or not module:IsA("ModuleScript") then return end
	local world = require(module)
	world.whenReady()
	local yard = world.getMarker("YardCenter")
	if not yard or not world.getMarker("OutpostLanding") then return end
	local lo, hi = yard.Position, yard.Position
	for _, name in {"BridgeStart", "BridgeCheckpoint1", "BridgeCheckpoint2", "BridgeCheckpoint3",
		"BridgeEnd", "WoodsEntrance", "DragonSpot1", "DragonSpot2", "DragonSpot3", "DragonSpot4",
		"DragonSpot5", "DragonSpot6", "OutpostLanding", "RaiderSpawn1", "RaiderSpawn2",
		"RaiderSpawn3", "RaiderSpawn4", "CaptainSpawn"} do
		local marker = world.getMarker(name)
		if marker then
			lo = lo:Min(marker.Position)
			hi = hi:Max(marker.Position)
		end
	end
	lower = lo - Vector3.new(C.ZoneMargin, C.ZoneDepth, C.ZoneMargin)
	upper = hi + Vector3.new(C.ZoneMargin, C.Ceiling, C.ZoneMargin)
end

local function constrain(pos: Vector3): Vector3
	return pos:Max(lower):Min(upper)
end
local powers: {[string]: string} = {
	Brown = "Stoneguard", Green = "Briar", Navy = "Undertow",
	Red = "Ember", White = "Frost", Black = "Eclipse",
}
local remote = Instance.new("RemoteEvent")
remote.Name = "DragonInput"

type Ride = {
	root: BasePart, hum: Humanoid, dragon: Model, params: RaycastParams,
	pos: Vector3, facing: Vector3, input: Vector3, velocity: Vector3,
	last: number, mode: string, offset: number, altitude: number,
	death: RBXScriptConnection?, rotate: boolean,
}
local rides: {[Player]: Ride} = {}
local powerRemote = Instance.new("RemoteEvent")
powerRemote.Name = "DragonPower"
local bondedPowers: {[Player]: string} = {}

function Service.getPower(player: Player): string?
	return bondedPowers[player]
end

local actions: {[Player]: number} = {}

local function variant(id: string)
	for _, entry in C.Dragons do
		if entry.id == id then return entry end
	end
	error("Unknown dragon " .. id)
end

function Service.spawnWild(id: string, cf: CFrame): Model
	local entry = variant(id)
	local model = Rig.build(entry.color, entry.size)
	model:SetAttribute("DragonId", id)
	model:PivotTo(cf)
	model.Parent = workspace
	Tags:AddTag(model, "WingDragon")
	return model
end

function Service.getDragon(player: Player): string?
	return player:GetAttribute("DragonId")
end

function Service.dismount(player: Player)
	local r = rides[player]
	if not r then return end
	rides[player] = nil
	if r.death then r.death:Disconnect() end
	r.dragon:Destroy()
	if r.root.Parent then
		r.root.Anchored = false
		r.root.AssemblyLinearVelocity = Vector3.zero
	end
	r.hum.AutoRotate = r.rotate
	player:SetAttribute("Mounted", false)
	player:SetAttribute("FlightMode", nil)
end

function Service.giveDragon(player: Player, id: string)
	assert(powers[id], "Unknown dragon")
	Service.dismount(player)
	player:SetAttribute("DragonId", id)
	bondedPowers[player] = powers[id]
	powerRemote:FireClient(player, powers[id])
end

local function mode(player: Player, r: Ride, value: string)
	r.mode = value
	r.dragon:SetAttribute("Airborne", value ~= "Ground")
	player:SetAttribute("FlightMode", value)
end

local function place(r: Ride)
	local cf = CFrame.lookAt(r.pos, r.pos + r.facing)
	r.dragon:PivotTo(cf)
	r.root.CFrame = cf + Vector3.yAxis * r.offset
end

local function ground(origin: Vector3, depth: number, params: RaycastParams): RaycastResult?
	local hit = workspace:Raycast(origin, -Vector3.yAxis * depth, params)
	while hit do
		local model = hit.Instance:FindFirstAncestorOfClass("Model")
		if not model or not model:FindFirstChildOfClass("Humanoid") then break end
		params:AddToFilter(model)
		hit = workspace:Raycast(origin, -Vector3.yAxis * depth, params)
	end
	return hit
end

function Service.mount(player: Player): boolean
	local id = Service.getDragon(player)
	local char = player.Character
	local root = char and char:FindFirstChild("HumanoidRootPart")
	local hum = char and char:FindFirstChildOfClass("Humanoid")
	if not id or rides[player] or not char or not root or not root:IsA("BasePart")
		or root.Anchored or not hum or hum.Health <= 0 or hum.Sit then return false end
	local entity = Combat.getEntity(char)
	if not entity or Combat.isBusy(entity) or char:GetAttribute("Pressured") then return false end
	local params = RaycastParams.new()
	params.FilterDescendantsInstances = {char}
	params.RespectCanCollide = true
	local hit = ground(root.Position, hum.HipHeight + root.Size.Y + 2, params)
	if not hit or hit.Normal.Y < 0.65 or constrain(hit.Position) ~= hit.Position then return false end
	local height = C.Saddle * variant(id).size
	if workspace:Raycast(hit.Position + Vector3.yAxis, Vector3.yAxis * (height + 2), params) then return false end
	local facing = root.CFrame.LookVector * Vector3.new(1,0,1)
	if facing.Magnitude < 0.01 then return false end
	local dragon = Service.spawnWild(id, CFrame.new(hit.Position))
	params.FilterDescendantsInstances = {char, dragon}
	local r: Ride = {
		root = root, hum = hum, dragon = dragon, params = params,
		pos = hit.Position, facing = facing.Unit, input = Vector3.zero, velocity = Vector3.zero,
		last = -math.huge, mode = "Ground", offset = height,
		altitude = hit.Position.Y + C.Clearance, rotate = hum.AutoRotate, death = nil,
	}
	rides[player] = r
	r.death = hum.Died:Connect(function() Service.dismount(player) end)
	root.Anchored = true
	hum.AutoRotate = false
	place(r)
	mode(player, r, "Ground")
	player:SetAttribute("Mounted", true)
	return true
end

-- Mirror CombatService.stun through its registered entity until a public helper exists.
local function stagger(npc: Model, attacker: Model)
	local entity = Combat.getEntity(npc)
	if entity then
		entity.stunnedUntil = math.max(entity.stunnedUntil, os.clock() + staggerDuration)
		entity.defending = false
		entity.defendPressAt = nil
		entity.attackToken += 1
		entity.phase = "Idle"
		entity.bufferedAttack = nil
	end
	Net.get("CombatFX"):FireAllClients(Net.FX.Stagger, npc, attacker, staggerDuration)
end

local function breathe(player: Player, r: Ride?)
	local char = player.Character
	local root = char and char:FindFirstChild("HumanoidRootPart")
	local hum = char and char:FindFirstChildOfClass("Humanoid")
	if not Service.getDragon(player) or not char or not root or not root:IsA("BasePart")
		or not hum or hum.Health <= 0 or char:GetAttribute("Stunned") then return end
	local now = workspace:GetServerTimeNow()
	if now < (player:GetAttribute("BreathReadyAt") or 0) then return end
	player:SetAttribute("BreathReadyAt", now + C.BreathCooldown)
	local origin = root.Position
	local facing = if r then r.facing else root.CFrame.LookVector
	local aim = (facing - Vector3.yAxis * (if r and r.mode ~= "Ground" then 0.8 else 0.1)).Unit
	remote:FireAllClients(origin, aim)
	-- Other enemies must not shield the rest of a pack from the cone.
	local enemies = Tags:GetTagged("CombatNPC")
	local params = RaycastParams.new()
	local ignored: {Instance} = table.clone(enemies)
	table.insert(ignored, char)
	params.FilterDescendantsInstances = ignored
	params.RespectCanCollide = true
	for _, npc in enemies do
		if not npc:IsA("Model") or not npc:IsDescendantOf(workspace) or Players:GetPlayerFromCharacter(npc) then continue end
		local owner = npc:GetAttribute("QuestOwner")
		if owner ~= nil and owner ~= player.UserId then continue end
		local target = npc:FindFirstChild("HumanoidRootPart")
		local hum = npc:FindFirstChildOfClass("Humanoid")
		if not hum or hum.Health <= 0 or not target or not target:IsA("BasePart") then continue end
		local delta = target.Position - origin
		if delta.Magnitude > C.BreathRange or delta.Unit:Dot(aim) < C.BreathCos then continue end
		if not workspace:Raycast(origin, delta, params) then
			stagger(npc, char)
			hum:TakeDamage(C.BreathDamage)
		end
	end
end

local function input(player: Player, action: any, direction: any)
	local now = os.clock()
	local r = rides[player]
	if action == "Steer" then
		if not r or now - r.last < C.SteerInterval / 2 or typeof(direction) ~= "Vector3"
			or direction.Y ~= 0 or not (direction.Magnitude <= 1.001) then return end
		r.last = now
		r.input = direction / math.max(1, direction.Magnitude)
		return
	end
	if typeof(action) ~= "string" or direction ~= nil or now < (actions[player] or 0) then return end
	actions[player] = now + C.ActionInterval
	if action == "Fire" then
		breathe(player, r)
	elseif not r then
		if action == "Mount" then Service.mount(player) end
	elseif r.hum.Health > 0 and r.root.Parent == player.Character then
		if action == "Mount" and r.mode == "Ground" then
			Service.dismount(player)
		elseif action == "Up" then
			local rise = if r.mode == "Ground" then C.Clearance else C.AltitudeStep
			local base = if r.mode == "Fly" then r.altitude else r.pos.Y
			r.altitude = math.min(upper.Y, base + rise)
			mode(player, r, "Fly")
		elseif action == "Down" and r.mode ~= "Ground" then
			r.altitude = math.max(lower.Y, math.min(r.pos.Y, r.altitude) - C.AltitudeStep)
			mode(player, r, "Land")
		end
	end
end

local function step(player: Player, r: Ride, dt: number)
	if constrain(r.pos) ~= r.pos or not r.root.Anchored or not r.root:IsDescendantOf(workspace) or r.root.Parent ~= player.Character
		or not r.dragon.Parent or r.hum.Health <= 0 or not r.hum.Parent
		or (r.root.Position - r.pos - Vector3.yAxis * r.offset).Magnitude > 2 then
		Service.dismount(player)
		return
	end
	if r.mode == "Ground" then
		if not ground(r.pos + Vector3.yAxis, 2, r.params) then
			Service.dismount(player)
		end
		return
	end
	local steer = if os.clock() - r.last <= C.InputTimeout then r.input else Vector3.zero
	r.velocity = r.velocity:Lerp(steer * C.Speed, 1 - math.exp(-7 * dt))
	local travel = r.velocity * dt
	if travel.Magnitude > 0.001 then
		local wall = workspace:Raycast(r.pos + Vector3.yAxis * 2, travel + travel.Unit * 2, r.params)
		local highWall = workspace:Raycast(r.root.Position, travel + travel.Unit * 2, r.params)
		if wall or highWall then travel = Vector3.zero end
		local yaw = math.atan2(-r.facing.X, -r.facing.Z)
		local target = math.atan2(-r.velocity.X, -r.velocity.Z)
		local diff = math.atan2(math.sin(target-yaw), math.cos(target-yaw))
		r.facing = CFrame.Angles(0, yaw + math.clamp(diff, -5*dt, 5*dt), 0).LookVector
	end
	local pos = constrain(r.pos + travel)
	local floor = ground(pos + Vector3.yAxis, C.ProbeDepth, r.params)
	local landing = r.mode == "Land" and floor and floor.Normal.Y >= 0.65
		and floor.Position.Y >= lower.Y and r.altitude <= floor.Position.Y + C.AltitudeStep
	local goal = r.altitude
	if floor then
		goal = if landing then floor.Position.Y else math.max(goal, floor.Position.Y + C.AltitudeStep)
	end
	local dy = math.clamp(goal - pos.Y, -C.Climb*dt, C.Climb*dt)
	if dy > 0 and workspace:Raycast(pos, Vector3.yAxis * (r.offset + 3 + dy), r.params) then dy = 0 end
	local displacement = pos + Vector3.yAxis * dy - r.pos
	if displacement.Magnitude > C.Speed * dt then
		displacement = displacement.Unit * C.Speed * dt
	end
	r.pos = constrain(r.pos + displacement)
	if landing and math.abs(goal - r.pos.Y) < 0.01 then
		mode(player, r, "Ground")
		r.velocity = Vector3.zero
		r.altitude = goal + C.Clearance
	end
	place(r)
end

function Service:Start()
	loadZone()
	local function join(player: Player)
		player:SetAttribute("Mounted", false)
		player:SetAttribute("BreathReadyAt", 0)
		player.CharacterRemoving:Connect(function() Service.dismount(player) end)
	end
	Players.PlayerAdded:Connect(join)
	for _, player in Players:GetPlayers() do join(player) end
	Players.PlayerRemoving:Connect(function(player)
		Service.dismount(player)
		actions[player] = nil
		bondedPowers[player] = nil
	end)
	remote.OnServerEvent:Connect(input)
	powerRemote.Parent = Shared
	remote.Parent = Shared
	game:GetService("RunService").Heartbeat:Connect(function(dt)
		for player, r in rides do step(player, r, math.min(dt, C.MaxStep)) end
	end)
end

return Service
