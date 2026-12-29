--!strict
local Players = game:GetService("Players")
local Tags = game:GetService("CollectionService")
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local C = require(Shared:WaitForChild("ConfigDragon"))
local Models = require(script.Parent.Parent:WaitForChild("World"):WaitForChild("GiantModels"))
local Combat = require(script.Parent.CombatService)
local Net = require(Shared.Modules.Net)
local staggerDuration = require(Shared.Config).Combat.WINDUP_STAGGER
local Service = {}

-- Standalone yard bounds until the slice markers exist.
local lower = Vector3.new(-C.FallbackRadius, -C.ZoneDepth, -C.FallbackRadius)
local upper = Vector3.new(C.FallbackRadius, C.Ceiling, C.FallbackRadius)
local landingPoint: Vector3? = nil
local function loadZone()
	local module = script.Parent:FindFirstChild("WorldService")
	if not module or not module:IsA("ModuleScript") then return end
	local world = require(module)
	world.whenReady()
	local yard = world.getMarker("YardCenter")
	local pad = world.getMarker("OutpostLanding")
	if not yard or not pad then return end
	landingPoint = pad.Position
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
	upper = Vector3.new(hi.X + C.ZoneMargin, pad.Position.Y + C.Ceiling, hi.Z + C.ZoneMargin)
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
-- (dragon, flight time, position, yaw): clients replay this smoothly (RideTrack); losing one is fine
local moveRemote = Instance.new("UnreliableRemoteEvent")
moveRemote.Name = "DragonMove"

type Ride = {
	root: BasePart, hum: Humanoid, dragon: Model, params: RaycastParams,
	pos: Vector3, facing: Vector3, input: Vector3, velocity: Vector3,
	speed: number, scale: number, last: number, mode: string, offset: number, forward: number, altitude: number,
	landingY: number?, -- valid touchdown surface for client animation only
	climb: number, floor: number?, -- vertical speed, smoothed ground height
	clock: number, unsent: number, -- seconds of flight simulated, seconds since the last position was sent
	death: RBXScriptConnection?, rotate: boolean,
}
local rides: {[Player]: Ride} = {}
local powerRemote = Instance.new("RemoteEvent")
powerRemote.Name = "DragonPower"
local bondedPowers: {[Player]: string} = {}

function Service.getPower(player: Player): string?
	return bondedPowers[player]
end

local remountAt: {[Player]: number} = {}
local actions: {[Player]: number} = {}

local function variant(id: string)
	for _, entry in C.Dragons do
		if entry.id == id then return entry end
	end
	error("Unknown dragon " .. id)
end

function Service.spawnWild(id: string, cf: CFrame, ridden: boolean?): Model
	local entry = variant(id)
	local model = Models.build(id, entry.color, entry.size)
	model:SetAttribute("DragonId", id)
	local stand = C.Fields[id].stand
	if stand and not ridden then
		local chest = model:FindFirstChild("Chest", true)
		local z = if chest and chest:IsA("Bone") then model:GetPivot():PointToObjectSpace(chest.WorldPosition).Z else 0
		model:SetAttribute("RingCenter", cf.Position)
		cf = cf * CFrame.new(0,0,stand) * CFrame.Angles(0,math.rad(C.StandAngle),0) * CFrame.new(0,0,-z)
	end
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
	remountAt[player] = os.clock() + C.RemountDelay
	if r.death then r.death:Disconnect() end
	r.dragon:Destroy()
	if r.root.Parent then
		if r.scale > 1 and r.mode == "Ground" and r.hum.Health > 0 then
			-- The rider was more than a house above the landing point.
			local feet = r.pos + Vector3.yAxis * (r.hum.HipHeight + r.root.Size.Y / 2)
			r.root.CFrame = CFrame.lookAt(feet, feet + r.facing)
		end
		r.root.Anchored = false
		r.root.AssemblyLinearVelocity = Vector3.zero
	end
	r.hum.Sit = false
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
	-- A ground packet can outrun Airborne=false. Retain touchdown until the next takeoff.
	if value ~= "Ground" then r.landingY = nil end
	r.dragon:SetAttribute("Airborne", value ~= "Ground")
	player:SetAttribute("FlightMode", value)
end

local function place(r: Ride)
	local cf = CFrame.lookAt(r.pos, r.pos + r.facing)
	r.dragon:PivotTo(cf)
	r.root.CFrame = cf * CFrame.new(0, r.offset, -r.forward)
end

local function publish(r: Ride)
	r.unsent = 0
	moveRemote:FireAllClients(r.dragon, r.clock, r.pos, math.atan2(-r.facing.X, -r.facing.Z), r.landingY)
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
	if os.clock() < (remountAt[player] or 0) then return false end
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
	local field = C.Fields[id]
	local height = field.saddle or (if field.back then field.back * 1.13 + 1.1 else C.Saddle * variant(id).size)
	if workspace:Raycast(hit.Position + Vector3.yAxis, Vector3.yAxis * (height + 2), params) then return false end
	local facing = root.CFrame.LookVector * Vector3.new(1,0,1)
	if facing.Magnitude < 0.01 then return false end
	local dragon = Service.spawnWild(id, CFrame.new(hit.Position), true)
	params.FilterDescendantsInstances = {char, dragon}
	params:AddToFilter(Tags:GetTagged("DragonPass")) -- invisible walls for people on foot
	local r: Ride = {
		root = root, hum = hum, dragon = dragon, params = params,
		pos = hit.Position, facing = facing.Unit, input = Vector3.zero, velocity = Vector3.zero,
		last = -math.huge, mode = "Ground",
		speed = field.speed or C.Speed, scale = dragon:GetAttribute("FlightTimeScale") or 1,
		offset = (dragon:GetAttribute("RiderHeight") or height) :: number,
		forward = (dragon:GetAttribute("RiderForward") or 0) :: number,
		altitude = hit.Position.Y + C.Clearance, rotate = hum.AutoRotate, death = nil,
		climb = 0, floor = nil, landingY = nil, clock = 0, unsent = 0,
	}
	dragon:SetAttribute("Rider", player.UserId)
	rides[player] = r
	r.death = hum.Died:Connect(function() Service.dismount(player) end)
	root.Anchored = true
	hum.AutoRotate = false
	hum.Sit = true
	place(r)
	publish(r)
	mode(player, r, "Ground")
	player:SetAttribute("Mounted", true)
	return true
end

local function stagger(npc: Model, attacker: Model)
	local entity = Combat.getEntity(npc)
	if entity and Combat.stagger(entity, staggerDuration) then
		Combat.markCombat(entity)
		Net.get("CombatFX"):FireAllClients(Net.FX.Stagger, npc, attacker, staggerDuration)
	end
end

local function breathe(player: Player, r: Ride?)
	local char = player.Character
	local root = char and char:FindFirstChild("HumanoidRootPart")
	local hum = char and char:FindFirstChildOfClass("Humanoid")
	if not Service.getDragon(player) or not char or not root or not root:IsA("BasePart")
		or not hum or hum.Health <= 0 or char:GetAttribute("Stunned") then return end
	local now = workspace:GetServerTimeNow()
	if now < (player:GetAttribute("BreathReadyAt") or 0) then return end
	local attacker = Combat.getEntity(char)
	if not attacker or not Combat.markCombat(attacker) then return end
	player:SetAttribute("BreathReadyAt", now + C.BreathCooldown)
	local origin = root.Position
	local facing = if r then r.facing else root.CFrame.LookVector
	local aim = (facing - Vector3.yAxis * (if r and r.mode ~= "Ground" then 0.8 else 0.1)).Unit
	remote:FireAllClients(origin, aim, r and r.dragon)
	-- Other enemies must not shield the rest of a pack from the cone.
	local enemies = Tags:GetTagged("CombatNPC")
	local params = RaycastParams.new()
	local ignored: {Instance} = table.clone(enemies)
	table.insert(ignored, char)
	params.FilterDescendantsInstances = ignored
	params.RespectCanCollide = true
	for _, npc in enemies do
		if not npc:IsA("Model") or not npc:IsDescendantOf(workspace) or Players:GetPlayerFromCharacter(npc) then continue end
		if npc:GetAttribute("Behavior") == "Sparring" then continue end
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
			or not (math.abs(direction.Y) <= 1) or not (Vector3.new(direction.X,0,direction.Z).Magnitude <= 1.001) then return end
		r.last = now
		r.input = direction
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
		elseif action == "Fly" then
			if r.mode == "Ground" then
				r.altitude = math.min(upper.Y, r.pos.Y + C.Clearance)
				mode(player, r, "Fly")
			elseif r.mode == "Fly" then
				mode(player, r, "Land")
			else
				r.altitude = r.pos.Y
				mode(player, r, "Fly")
			end
		end
	end
end

-- How far the dragon may move this frame: along walls and trees instead of stopping dead in front of them.
local function slide(r: Ride, travel: Vector3): (Vector3, boolean)
	local touched = false
	for _ = 1, 3 do
		if travel.Magnitude < 1e-3 then return Vector3.zero, touched end
		local probe = travel + travel.Unit * C.WallGap
		local hit = workspace:Raycast(r.pos + Vector3.yAxis * 2, probe, r.params)
			or workspace:Raycast(r.root.Position, probe, r.params)
		if not hit then return travel, touched end
		touched = true
		local normal = hit.Normal * Vector3.new(1, 0, 1)
		local into = if normal.Magnitude > 0.05 then travel:Dot(normal.Unit) else 0
		if into >= 0 then return Vector3.zero, true end
		travel -= normal.Unit * into
	end
	return Vector3.zero, true -- a corner
end

local function step(player: Player, r: Ride, dt: number)
	if constrain(r.pos) ~= r.pos or not r.root.Anchored or not r.root:IsDescendantOf(workspace) or r.root.Parent ~= player.Character
		or not r.dragon.Parent or r.hum.Health <= 0 or not r.hum.Parent
		or (r.root.Position - r.pos - Vector3.yAxis * r.offset).Magnitude > 2 + r.forward then
		Service.dismount(player)
		return
	end
	if not r.hum.Sit then r.hum.Sit = true end
	if r.mode == "Ground" then
		if not ground(r.pos + Vector3.yAxis, 2, r.params) then
			Service.dismount(player)
		end
		return
	end
	local steer = if os.clock() - r.last <= C.InputTimeout then r.input else Vector3.zero
	if steer.Y ~= 0 then
		if r.mode == "Land" then mode(player, r, "Fly") end
		-- where the climb runs out once the button is released
		r.altitude = math.clamp(r.pos.Y + r.climb * r.scale / C.ClimbEase, lower.Y, upper.Y)
	end
	local horizontal = Vector3.new(steer.X, 0, steer.Z)
	r.velocity = r.velocity:Lerp(horizontal * r.speed, 1 - math.exp(-C.Accel * dt))
	local travel = r.velocity * dt
	local assist = r.mode == "Fly" and steer.Y == 0 and horizontal.Magnitude > 0.1
	local pad = landingPoint
	if assist and pad then
		local toPad = (pad - r.pos) * Vector3.new(1,0,1)
		if toPad.Magnitude < C.ApproachDistance and toPad:Dot(horizontal) > 0 then
			r.altitude = math.max(r.altitude, pad.Y + C.Clearance)
		end
	end
	if travel.Magnitude > 0.001 then
		local ahead = travel.Unit
		local allowed, touched = slide(r, travel)
		if assist and (touched or workspace:Raycast(r.root.Position, ahead * C.LookAhead, r.params)) then
			r.altitude = math.min(upper.Y, math.max(r.altitude, r.pos.Y + C.Clearance))
		end
		if touched then
			travel = allowed
			r.velocity = travel / dt
		end
		if r.velocity.Magnitude > 1 then
			local yaw = math.atan2(-r.facing.X, -r.facing.Z)
			local target = math.atan2(-r.velocity.X, -r.velocity.Z)
			local diff = math.atan2(math.sin(target-yaw), math.cos(target-yaw))
			local turn = math.clamp(diff * C.TurnEase, -C.TurnRate, C.TurnRate) * dt
			r.facing = CFrame.Angles(0, yaw + turn, 0).LookVector
		end
	end
	local pos = constrain(r.pos + travel)
	local floor = ground(pos + Vector3.yAxis, C.ProbeDepth, r.params)
	local landing = r.mode == "Land" and floor and floor.Normal.Y >= 0.65
		and floor.Position.Y >= lower.Y
	-- Ground to keep clear of: here and a bit ahead. It rises at once and sinks slowly, so bumps do not shake the ride.
	r.landingY = if landing and floor then floor.Position.Y else nil
	local height = if floor then floor.Position.Y else nil
	if r.mode == "Fly" then
		local front = ground(pos + r.velocity * C.FloorAhead + Vector3.yAxis * r.offset, C.ProbeDepth, r.params)
		if front then height = math.max(height or -math.huge, front.Position.Y) end
	end
	if height and r.floor then height = math.max(height, r.floor - C.FloorFall * dt) end
	r.floor = height
	local goal = r.altitude
	if r.mode == "Land" then
		goal = if landing and floor then floor.Position.Y
			elseif floor then floor.Position.Y + C.MinClearance
			else r.pos.Y
	else
		if steer.Y ~= 0 then goal = if steer.Y > 0 then upper.Y else lower.Y end
		if height then goal = math.max(goal, height + C.MinClearance) end
	end
	-- Climb speed eases in and out instead of switching between up, still and down.
	local left = goal - pos.Y
	local fastest = C.Climb * r.scale * (if steer.Y ~= 0 then math.abs(steer.Y) else 1)
	local wanted = math.clamp(left * C.ClimbEase / r.scale + math.sign(left) * 0.5, -fastest, fastest)
	r.climb += (wanted - r.climb) * (1 - math.exp(-C.ClimbAccel * dt))
	local dy = r.climb * dt
	if left == 0 or (dy * left > 0 and math.abs(dy) >= math.abs(left)) then
		dy = left
		r.climb = 0
	end
	if dy > 0 and workspace:Raycast(pos, Vector3.yAxis * (r.offset + 3 + dy), r.params) then
		dy = 0
		r.climb = 0
	end
	local displacement = pos + Vector3.yAxis * dy - r.pos
	if displacement.Magnitude > r.speed * dt then
		displacement = displacement.Unit * r.speed * dt
	end
	r.pos = constrain(r.pos + displacement)
	if landing and math.abs(goal - r.pos.Y) < 0.01 then
		mode(player, r, "Ground")
		r.velocity = Vector3.zero
		r.input = Vector3.zero
		r.climb, r.floor = 0, nil
		r.altitude = goal + C.Clearance
	end
	place(r)
end

function Service:Start()
	loadZone()
	local function join(player: Player)
		player:SetAttribute("Mounted", false)
		player:SetAttribute("BreathReadyAt", 0)
		player:GetAttributeChangedSignal("DragonId"):Connect(function()
			if not Service.getDragon(player) then
				Service.dismount(player)
				bondedPowers[player] = nil
				powerRemote:FireClient(player, nil)
			end
		end)
		player.CharacterRemoving:Connect(function() Service.dismount(player) end)
	end
	Players.PlayerAdded:Connect(join)
	for _, player in Players:GetPlayers() do join(player) end
	Players.PlayerRemoving:Connect(function(player)
		Service.dismount(player)
		actions[player] = nil
		remountAt[player] = nil
		bondedPowers[player] = nil
	end)
	remote.OnServerEvent:Connect(input)
	powerRemote.Parent = Shared
	moveRemote.Parent = Shared
	remote.Parent = Shared
	game:GetService("RunService").Heartbeat:Connect(function(dt)
		dt = math.min(dt, C.MaxStep)
		for player, r in rides do
			step(player, r, dt)
			if rides[player] ~= r then continue end
			-- the same dt that moved the dragon, so position and time always fit together
			r.clock += dt
			r.unsent += dt
			if r.unsent >= C.SendInterval - 0.002 then publish(r) end
		end
	end)
end

return Service
