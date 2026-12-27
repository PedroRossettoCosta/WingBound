--!strict
local Players = game:GetService("Players")
local RS = game:GetService("ReplicatedStorage")
local Tags = game:GetService("CollectionService")
local C = require(RS.Shared.ConfigQuest)
local World = require(script.Parent.WorldService)
local Dragon = require(script.Parent.DragonService)
local Trial = require(script.Parent.TrialService)
local Weapons = require(script.Parent.WeaponService)
local Guide = require(script.Parent.GuideService)
local Outfit = require(script.Parent.Parent.World.OutfitBuilder)

local Quest = {}
type Session = {
	step: string, character: Model?, pendingSpawn: Model?, wave: number, lastInput: number,
	mobs: {{model: Model, home: CFrame}}, slot: number, blocked: boolean,
	flightSeconds: number, airborneAt: number?, resetting: boolean, lastCancel: number, removing: RBXScriptConnection?,
}
local sessions: {[Player]: Session} = {}
local templates: {[string]: Model} = {}
local nextStep: {[string]: string} = {
	Bridge = "Yard", Yard = "Trial", Trial = "Fly", Fly = "Raiders", Raiders = "Captain", Captain = "Done",
}
local spawns: {[string]: string} = {
	Yard = "YardCenter", Trial = "WoodsEntrance", Fly = "WoodsEntrance",
	Raiders = "OutpostLanding", Captain = "OutpostLanding", Done = "OutpostLanding",
}

local function clearWave(s: Session)
	for _, mob in s.mobs do mob.model:Destroy() end
	table.clear(s.mobs)
end

local function objective(p: Player, text: string, position: Vector3?)
	p:SetAttribute("QuestText", text)
	p:SetAttribute("QuestTarget", position)
end

local function marker(name: string): CFrame
	return assert(World.getMarker(name), "Missing quest marker " .. name)
end

local function enter(p: Player, s: Session, step: string)
	clearWave(s)
	Trial.clear(p)
	s.wave = 1
	s.blocked = false
	s.step = step
	p:SetAttribute("QuestStep", step)
	p:SetAttribute("YardRackUnavailable", nil)
	p:SetAttribute("YardReleaseHint", nil)
	p:SetAttribute("YardCooldownHintUntil", nil)
	if step == "Done" then
		Dragon.dismount(p)
		objective(p, "The outpost is safe. To be continued", nil)
	end
end

function Quest.getStep(p: Player): string?
	local s = sessions[p]
	return if s then s.step else nil
end

function Quest.advance(p: Player, fromStep: string): boolean
	local s = sessions[p]
	if not s or s.step ~= fromStep or not nextStep[fromStep] then return false end
	local destination = nextStep[fromStep]
	if (destination == "Raiders" and not templates.Raider) or (destination == "Captain" and not templates.Captain) then
		s.blocked = true
		objective(p, "The outpost encounter is unavailable.", nil)
		return false
	end
	enter(p, s, destination)
	return true
end

local function restart(p: Player, s: Session, failed: boolean, removing: boolean?)
	if s.resetting then return end
	s.resetting = true
	Dragon.dismount(p)
	for _, key in {"DragonId", "DragonName", "YearSword", "YardDefenses"} do p:SetAttribute(key, nil) end
	p:SetAttribute("BreathReadyAt", 0)
	p:SetAttribute("TrialFailed", failed)
	s.flightSeconds, s.airborneAt = 0, nil
	World.resetBridge(p)
	enter(p, s, "Bridge")
	objective(p, "Cross the bridge", marker("BridgeStart").Position)
	local old = p.Character
	-- A death/reset already replaces the character. A live failure or replay
	-- also needs a fresh combat entity, inventory and cooldowns.
	local hum = old and old:FindFirstChildOfClass("Humanoid")
	if not removing and hum and hum.Health > 0 and old and old.Parent then
		task.defer(function()
			if sessions[p] ~= s or p.Character ~= old then return end
			local ok, err = pcall(function() p:LoadCharacterAsync() end)
			if not ok then
				warn("Quest respawn", err)
				s.character = nil
				s.resetting = false
			end
		end)
	end
end

local function nearestSparring(position: Vector3): Vector3
	local best = math.huge
	local point = marker("YardCenter").Position
	for _, m in Tags:GetTagged("CombatNPC") do
		if not m:IsA("Model") or not m:IsDescendantOf(workspace) or m:GetAttribute("Behavior") ~= "Sparring" then continue end
		local h = m:FindFirstChildOfClass("Humanoid")
		local pos = m:GetPivot().Position
		local d = (pos - position).Magnitude
		if h and h.Health > 0 and d < best then point, best = pos, d end
	end
	return point
end

-- Reuse the first vacant slot. A centered spiral keeps the first player
-- on the marker and separates concurrent waves without changing their AI.
local function freeSlot(): number
	local used: {[number]: boolean} = {}
	for _, other in sessions do used[other.slot] = true end
	local slot = 0
	while used[slot] do slot += 1 end
	return slot
end

local function spawnOffset(slot: number): Vector3
	local angle = slot * math.pi * (3 - math.sqrt(5))
	local radius = C.WaveSpacing * math.sqrt(slot)
	return Vector3.new(math.cos(angle) * radius, C.SpawnLift, math.sin(angle) * radius)
end

local function spawnEnemy(p: Player, s: Session, kind: string, name: string)
	local mob = templates[kind]:Clone()
	mob:SetAttribute("QuestOwner", p.UserId)
	local home = marker(name) + spawnOffset(s.slot)
	mob:PivotTo(home)
	table.insert(s.mobs, {model = mob, home = home})
	mob.Parent = workspace
	Tags:AddTag(mob, "CombatNPC")
end

local function encounter(p: Player, s: Session)
	local boss = s.step == "Captain"
	if #s.mobs == 0 then
		if boss then
			spawnEnemy(p, s, "Captain", "CaptainSpawn")
		else
			for _, i in C.Waves[s.wave] do spawnEnemy(p, s, "Raider", "RaiderSpawn" .. i) end
		end
	end
	local target: Vector3? = nil
	for _, enemy in s.mobs do
		local m = enemy.model
		local h = m:FindFirstChildOfClass("Humanoid")
		if not m.Parent or not h or h.Health <= 0 then continue end
		local root = m:FindFirstChild("HumanoidRootPart")
		if root and root:IsA("BasePart") and root.Position.Y < enemy.home.Position.Y - C.FallDepth then
			-- Reposition this same fighter, preserving health and posture.
			m:PivotTo(enemy.home)
			root.AssemblyLinearVelocity = Vector3.zero
			root.AssemblyAngularVelocity = Vector3.zero
			h:MoveTo(root.Position)
		end
		target = target or m:GetPivot().Position
	end
	if target then
		local text = if boss then "Defeat the Captain. Dash through the sweep!"
			else string.format("Defeat the raiders  %d/%d", s.wave, #C.Waves)
		objective(p, text, target)
		return
	end
	clearWave(s)
	if not boss and s.wave < #C.Waves then
		s.wave += 1
	else
		Quest.advance(p, s.step)
	end
end

local function update(p: Player, s: Session)
	local char = p.Character
	local h = char and char:FindFirstChildOfClass("Humanoid")
	local root = char and char:FindFirstChild("HumanoidRootPart")
	if not char or not char:IsDescendantOf(workspace) or not h or h.Health <= 0 or not root or not root:IsA("BasePart") then return end
	local step = s.step
	local cp = p:GetAttribute("BridgeCheckpoint") or 0
	if char ~= s.character then
		-- CharacterAdded precedes parenting and engine spawn placement. Wait
		-- a full quest tick in Workspace, then recheck this same character.
		if s.pendingSpawn ~= char then
			s.pendingSpawn = char
			return
		end
		s.pendingSpawn = nil
		s.character = char
		p:SetAttribute("YardReleaseHint", nil)
		s.resetting = false
		local name = spawns[step] or (if cp > 0 then "BridgeCheckpoint" .. cp else "BridgeStart")
		char:PivotTo(marker(name) + Vector3.yAxis * C.SpawnLift)
		root.AssemblyLinearVelocity = Vector3.zero
	end
	if s.resetting or s.blocked then return end
	local pos = root.Position
	if step ~= "Trial" or not Trial.started(p) then
		local line, place = Guide.step(p, step, pos)
		if line then
			objective(p, line, place)
			return
		end
	end
	if step == "Bridge" then
		local goal = marker(if cp < 3 then "BridgeCheckpoint" .. (cp + 1) else "BridgeEnd")
		objective(p, "Cross the bridge  " .. cp .. "/3", goal.Position)
		if cp == 3 and (pos - goal.Position).Magnitude <= C.BridgeRadius and World.canFinishBridge(p) then Quest.advance(p, step) end
	elseif step == "Yard" then
		if C.YardNeedsSword and not p:GetAttribute("YearSword") then
			local rack = Weapons.nearestSwordRack(pos)
			p:SetAttribute("YardRackUnavailable", rack == nil)
			if rack then
				objective(p, "Take the sword from the rack", rack)
				return
			end
		end
		local count = p:GetAttribute("YardDefenses") or 0
		if count >= C.YardDefenses then
			Quest.advance(p, step)
			return
		end
		local text = if p:GetAttribute("YardReleaseHint") then "Let go, then press again!"
			elseif os.clock() < (p:GetAttribute("YardCooldownHintUntil") or 0) then "Wait a moment, then press once!"
			else string.format("Press Block when your partner swings  %d/%d", count, C.YardDefenses)
		objective(p, text, nearestSparring(pos))
	elseif step == "Trial" then
		local result = Trial.step(p, char, pos)
		if result == "Fail" then restart(p, s, true)
		elseif result == "Bonded" then Quest.advance(p, step) end
	elseif step == "Fly" then
		local goal = marker("OutpostLanding")
		local mode = p:GetAttribute("FlightMode")
		if p:GetAttribute("Mounted") and (mode == "Fly" or mode == "Land") then
			local now = os.clock()
			s.flightSeconds += now - (s.airborneAt or now)
			s.airborneAt = now
		else
			s.airborneAt = nil
		end
		objective(p, "Fly to the outpost and dismount at the marker", goal.Position)
		if s.flightSeconds >= C.FlightMinSeconds and p:GetAttribute("DragonName") and not p:GetAttribute("Mounted") and (pos - goal.Position).Magnitude <= C.LandingRadius then
			Quest.advance(p, step)
		end
	elseif step == "Raiders" or step == "Captain" then
		encounter(p, s)
	end
end

local function input(p: Player, action: unknown, value: unknown)
	local s = sessions[p]
	if not s or typeof(action) ~= "string" then return end
	if action == "Dismiss" and p:GetAttribute("TrialFailed") then
		p:SetAttribute("TrialFailed", false)
		return
	end
	if s.resetting then return end
	if action == "Heard" then
		Guide.heard(p)
		return
	end
	-- Testing only: jump straight to the bonding trial.
	if action == "TestTrial" and game:GetService("RunService"):IsStudio() then
		local character = p.Character
		if character and p:GetAttribute("Mounted") ~= true then
			p:SetAttribute("DragonId", nil)
			p:SetAttribute("DragonName", nil)
			enter(p, s, "Trial")
			Guide.skip(p, "Trial")
			character:PivotTo(marker("WoodsEntrance") + Vector3.yAxis * C.SpawnLift)
		end
		return
	end
	-- Testing only: jump straight to the outpost fights.
	if action == "TestOutpost" and game:GetService("RunService"):IsStudio() then
		local character = p.Character
		if character and p:GetAttribute("Mounted") ~= true then
			local landing = marker("OutpostLanding")
			enter(p, s, "Raiders")
			p:SetAttribute("YearSword", true)
			p:RequestStreamAroundAsync(landing.Position, 5)
			if sessions[p] == s and p.Character == character then
				character:PivotTo(landing + Vector3.yAxis * C.SpawnLift)
			end
		end
		return
	end
	local now = os.clock()
	if action == "CancelBond" then
		if s.step == "Trial" and now - s.lastCancel >= C.InputGap then
			s.lastCancel = now
			Trial.input(p, action, nil, Vector3.zero)
		end
		return
	end
	if now - s.lastInput < C.InputGap then return end
	s.lastInput = now
	local char = p.Character
	local h = char and char:FindFirstChildOfClass("Humanoid")
	local root = char and char:FindFirstChild("HumanoidRootPart")
	if not h or h.Health <= 0 or not root or not root:IsA("BasePart") then return end
	if action == "Replay" and value == nil and s.step == "Done" then
		restart(p, s, false)
	elseif s.step == "Trial" and (action == "Pick" or value == nil) then
		Trial.input(p, action, value, root.Position)
	elseif action == "Name" and s.step == "Fly" and typeof(value) == "number" and value % 1 == 0 and C.Names[value] then
		p:SetAttribute("DragonName", C.Names[value])
	end
end

local function join(p: Player)
	if sessions[p] then return end
	local s: Session = {
		step = "Bridge", character = nil, pendingSpawn = nil, slot = freeSlot(), blocked = false, wave = 1, mobs = {}, lastInput = -math.huge,
		flightSeconds = 0, airborneAt = nil, resetting = false, lastCancel = -math.huge, removing = nil,
	}
	sessions[p] = s
	enter(p, s, "Bridge")
	s.removing = p.CharacterRemoving:Connect(function()
		s.airborneAt = nil
		if Trial.started(p) then
			restart(p, s, true, true)
		elseif s.step == "Trial" then
			Trial.clear(p)
		end
	end)
end

function Quest:Init()
	-- Cache pristine rigs before NPCService starts AI or equips weapons.
	for _, m in Tags:GetTagged("CombatNPC") do
		local kind = m:GetAttribute("Behavior")
		if m:IsA("Model") and typeof(kind) == "string" then Outfit.dress(m, kind) end
		if m:IsA("Model") and m:IsDescendantOf(workspace) and (kind == "Raider" or kind == "Captain") and not templates[kind] then
			local copy = m:Clone()
			Tags:RemoveTag(copy, "CombatNPC")
			templates[kind] = copy
		end
	end
	for _, kind in {"Raider", "Captain"} do
		if not templates[kind] then
			warn("[QuestService] Missing " .. kind .. " template. Its encounter is disabled.")
		end
	end
	local remote = Instance.new("RemoteEvent")
	remote.Name = "QuestInput"
	remote.OnServerEvent:Connect(input)
	remote.Parent = RS
end

function Quest:Start()
	World.whenReady()
	Players.PlayerRemoving:Connect(function(p)
		local s = sessions[p]
		if not s then return end
		sessions[p] = nil
		if s.removing then s.removing:Disconnect() end
		clearWave(s)
		Trial.clear(p)
	end)
	Players.PlayerAdded:Connect(join)
	for _, p in Players:GetPlayers() do join(p) end
	while true do
		for p, s in sessions do
			local ok, err = pcall(update, p, s)
			if not ok then warn("Quest update", p, err) end
		end
		task.wait(C.Tick)
	end
end

return Quest
