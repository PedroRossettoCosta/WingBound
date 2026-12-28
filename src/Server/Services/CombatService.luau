--!strict
-- Server-authoritative combat + movement state for every fighter (players and NPCs).
-- Clients only send button actions (Net.Actions). Everything else is decided here.
--
-- One-button defense (see docs/design.md > Combat):
--   press  -> parry window opens (PARRY_WINDOW + ping allowance)
--   hit inside window      -> parry (no damage, attacker loses posture + is stunned)
--   still holding after it -> block (30% damage, own posture drains)
--   released before hit    -> full hit, and the next press has no parry window for PARRY_COOLDOWN
--
-- State the client needs is mirrored as attributes on the character model:
--   Posture, MaxPosture, Stamina, MaxStamina, Defending, Stunned, AttackLocked, Broken
--
-- Pressure (2026-12-02): a clean hit, a blocked hit or a parry puts the other fighter under pressure:
-- they can't ATTACK (parry, block and dash still work) during earned locks and chained windups
-- (a miss ends chaining). Only a parry takes the initiative back.
-- Stunned (full lock, nothing works) is now only the posture break.

local Players = game:GetService("Players")
local Tags = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local ServerStorage = game:GetService("ServerStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local QuestConfig = require(Shared:WaitForChild("ConfigQuest"))
local Net = require(Shared:WaitForChild("Modules"):WaitForChild("Net"))

local COMBAT = Config.Combat
local Impact = Config.Impact
local MOVE = Config.Movement
local STAMINA = Config.Stamina
local ATTACKS = Config.Attacks
local NPC = Config.NPC

local MAX_ACTIONS_PER_SECOND = 25

export type Phase = "Idle" | "Windup" | "Recovery"

export type Entity = {
	model: Model,
	humanoid: Humanoid,
	root: BasePart,
	player: Player?,
	isNpc: boolean,

	maxPosture: number,
	posture: number,
	lastPostureDamage: number,
	stamina: number,
	lastStaminaUse: number,
	exhausted: boolean,

	defending: boolean,
	guardRequest: number, -- visual acknowledgement only, never used in combat decisions
	guardHeld: boolean, -- player input survives windup and stun, never a respawn
	yardPressUsed: boolean,
	lessonPressAt: number?, -- a lesson block need not be a combat parry
	defendPressAt: number?, -- nil = this press has no parry window
	parried: boolean, -- this press already landed a parry
	parryCooldownUntil: number,
	lastGuardPress: number,
	missedPresses: {number},
	parryWindow: number,
	knockdownReadyAt: number,

	sprintHeld: boolean,
	sprinting: boolean,

	phase: Phase,
	attackToken: number,
	finishSwing: ((boolean) -> ())?,
	comboIndex: number,
	comboAttack: string?, -- which light chain comboIndex counts (sword or fists)
	lastAttackAt: number,
	attackReadyAt: number,
	bufferedAttack: string?, -- attack pressed while busy (fires as soon as allowed)
	bufferedAt: number,

	stunnedUntil: number,
	attackLockUntil: number, -- can't attack until then (can still defend/dash)
	escapeReadyAt: number, -- when a dash can break out of pressure again (Movement.ESCAPE_COOLDOWN)
	inCombatUntil: number, -- in combat until then (Movement.COMBAT_TIMEOUT); leaving combat resets the escape
	npcParryToken: number, -- NPCs: guards raised by the parry roll (so an old release doesn't drop a new guard)
	pressureRange: number,
	pressuredBy: Entity?, -- who holds the initiative over this fighter
	brokenUntil: number,
	iframesUntil: number,
	swipe: {opens: number, deadline: number, avoided: boolean, dash: boolean?, press: string?, presses: number}?,
	dashReadyAt: number,

	actionCount: number,
	actionWindowStart: number,
	connections: { RBXScriptConnection },
}

local CombatService = {}

local _entities: { [Model]: Entity } = {}
local _fxRemote: RemoteEvent
local _actionRemote: RemoteEvent
local _overlapParams = OverlapParams.new()
_overlapParams.FilterType = Enum.RaycastFilterType.Exclude

-- ===== helpers =====

local function now(): number
	return os.clock()
end

local function fx(kind: string, a: Instance?, b: Instance?, extra: any?)
	_fxRemote:FireAllClients(kind, a, b, extra)
end

local function isAlive(e: Entity): boolean
	return e.model.Parent ~= nil and e.humanoid.Health > 0
end

local function isStunned(e: Entity): boolean
	return now() < e.stunnedUntil
end

local function isAttackLocked(e: Entity): boolean
	return now() < e.attackLockUntil
end

-- Inside someone's combo: locked, or the lock just ran out and the combo can still chain (PRESSURE_CHAIN).
-- A dash here is an escape (on cooldown).
local function isPressured(e: Entity): boolean
	local source = e.pressuredBy
	return isAttackLocked(e) or (source ~= nil and _entities[source.model] == source and isAlive(source)
		and now() < e.attackLockUntil + COMBAT.PRESSURE_CHAIN
		and (source.root.Position - e.root.Position).Magnitude <= e.pressureRange + COMBAT.PRESSURE_MARGIN)
end

local function isBroken(e: Entity): boolean
	return now() < e.brokenUntil
end

local function pingAllowance(e: Entity): number
	local player = e.player
	if not player then
		return 0
	end
	local ok, ping = pcall(function()
		return player:GetNetworkPing()
	end)
	return if ok then math.clamp(ping, 0, COMBAT.PING_ALLOWANCE_MAX) else 0
end

-- Record only accepted input starts. A tap counts even if guard or dash
-- expires before impact. Normal combat windows and cooldowns stay separate.
-- Pressing too early pushes the start of the window back, so mashing does not work.
local function recordTrialDefense(e: Entity, t: number, dashed: boolean)
	local swipe = e.swipe
	if not swipe or swipe.avoided or t > swipe.deadline then return end
	if swipe.dash ~= nil and swipe.dash ~= dashed then
		-- the wrong button never counts; long before the hit it is just moving around
		if t >= swipe.deadline - QuestConfig.WrongPressShown then
			swipe.press, swipe.presses = "Wrong", swipe.presses + 1
		end
		return
	end
	swipe.presses += 1
	if t >= swipe.opens then
		swipe.avoided, swipe.press = true, "Good"
	else
		swipe.press = "Early"
		swipe.opens = math.max(swipe.opens, t + QuestConfig.EarlyPressPenalty)
	end
end

local function spendStamina(e: Entity, amount: number)
	e.stamina = math.max(0, e.stamina - amount)
	e.lastStaminaUse = now()
end

local function finishSwing(e: Entity, resolved: boolean)
	local callback = e.finishSwing
	e.finishSwing = nil
	if callback then callback(resolved) end
end

local function cancelAttack(e: Entity)
	finishSwing(e, false)
	e.attackToken += 1
	e.phase = "Idle"
end

local function stun(e: Entity, duration: number)
	e.stunnedUntil = math.max(e.stunnedUntil, now() + duration)
	e.defending = false
	e.lessonPressAt = nil
	e.defendPressAt = nil
	cancelAttack(e)
end

-- Pressure: target can't attack (but can defend) for `duration`; attacker holds the initiative,
-- so each of the attacker's next attacks keeps the lock going (see startAttack).
local function lockAttacks(target: Entity, attacker: Entity, duration: number, reach: number)
	target.attackLockUntil = math.max(target.attackLockUntil, now() + duration)
	target.pressuredBy = attacker
	target.pressureRange = reach
	target.bufferedAttack = nil
	if target.phase ~= "Idle" then
		cancelAttack(target)
	end
	-- Taking the initiative frees the attacker from any pressure the target had on them.
	if attacker.pressuredBy == target then
		attacker.pressuredBy = nil
		attacker.attackLockUntil = 0
	end
end

-- Attacking or being attacked keeps you in combat (shown on the HUD; the escape cooldown only counts in combat).
local function markCombat(e: Entity)
	e.inCombatUntil = now() + MOVE.COMBAT_TIMEOUT
	e.model:SetAttribute("InCombatUntil", workspace:GetServerTimeNow() + MOVE.COMBAT_TIMEOUT)
end

local function damagePosture(e: Entity, amount: number)
	if amount <= 0 or isBroken(e) then
		return
	end
	e.posture = math.max(0, e.posture - amount)
	e.lastPostureDamage = now()
	if e.posture <= 0 then
		e.brokenUntil = now() + COMBAT.POSTURE_BREAK_WINDOW
		stun(e, COMBAT.POSTURE_BREAK_WINDOW)
		fx(Net.FX.PostureBreak, e.model, nil, COMBAT.POSTURE_BREAK_WINDOW)
		task.delay(COMBAT.POSTURE_BREAK_WINDOW, function()
			if _entities[e.model] == e then
				e.posture = e.maxPosture
			end
		end)
	end
end

-- ===== hit resolution =====

-- A solo student can practice taking the initiative. Other players cannot
-- interrupt a lesson, including when two students share the same partner.
local function canInterrupt(source: Entity, victim: Entity): boolean
	if victim.model:GetAttribute("Behavior") ~= "Sparring" then return true end
	if not source.player or source.player:GetAttribute("QuestStep") ~= "Yard" then return false end
	for _, other in _entities do
		if other ~= source and other.player and other.player:GetAttribute("QuestStep") == "Yard"
			and isAlive(other) and (other.root.Position - victim.root.Position).Magnitude <= NPC.AGGRO_RANGE.Sparring then
			return false
		end
	end
	return true
end

local function dealDamage(attacker: Entity, target: Entity, amount: number)
	if target.model:GetAttribute("Behavior") == "Sparring"
		or (attacker.model:GetAttribute("Behavior") == "Sparring" and target.player) then
		amount = math.clamp(amount, 0, math.max(0, target.humanoid.Health - NPC.SPARRING_MIN_HEALTH))
	end
	target.humanoid:TakeDamage(amount)
end

-- NPC assemblies are server-owned. Move in swept increments, never by an
-- unbounded impulse. Reject missing floor under either side of the landing.
local function pushBack(e: Entity, away: Vector3)
	local root = e.root
	if away.Magnitude < COMBAT.MIN_HORIZONTAL_LOOK or root.Anchored then return end
	local direction = away.Unit
	local side = direction:Cross(Vector3.yAxis) * (Impact.PathBox.X / 2)
	local params = RaycastParams.new()
	params.FilterDescendantsInstances = {e.model}
	params.RespectCanCollide = true
	params.IgnoreWater = true
	local depth = e.humanoid.HipHeight + root.Size.Y / 2
	local function supported(point: Vector3): boolean
		local floor = workspace:Raycast(point, -Vector3.yAxis * (depth + Impact.GroundSlack), params)
		return floor ~= nil and floor.Normal.Y >= Impact.MinFloorNormal
			and math.abs(floor.Distance - depth) <= Impact.GroundSlack
	end
	local start = now()
	local moved = 0
	while moved < Impact.PushDistance do
		RunService.Heartbeat:Wait()
		if _entities[e.model] ~= e or not isAlive(e) or root.Anchored or not isStunned(e) then return end
		local progress = math.min(1, (now() - start) / Impact.PushTime)
		local goal = Impact.PushDistance * (1 - (1 - progress)^2)
		while moved < goal do
			local step = math.min(Impact.PathStep, goal - moved)
			local delta = direction * step
			local nextPos = root.Position + delta
			local edge = nextPos + direction * Impact.EdgeMargin
			-- Blockcast misses walls already overlapping the starting box.
			local probe = direction * (step + Impact.PathBox.Z / 2)
			if workspace:Raycast(root.Position, probe, params)
				or workspace:Raycast(root.Position + side, probe, params)
				or workspace:Raycast(root.Position - side, probe, params)
				or workspace:Blockcast(root.CFrame, Impact.PathBox, delta, params)
				or not supported(nextPos) or not supported(edge)
				or not supported(edge + side) or not supported(edge - side) then return end
			root.AssemblyLinearVelocity = Vector3.zero
			root.CFrame += delta
			moved += step
		end
	end
end

-- Earliest next press with a parry window. Mirror T-043 for visual prediction
-- without letting the client decide whether a press earns a parry.
local function publishGuardReady(e: Entity, t: number)
	local ready = e.parryCooldownUntil
	local misses = e.missedPresses
	if #misses >= 2 then
		local reset = e.lastGuardPress + COMBAT.PARRY_RESET
		local expire = misses[#misses - 1] + COMBAT.PARRY_MISS_HISTORY
		ready = math.max(ready, math.min(reset, expire))
	end
	e.model:SetAttribute("GuardReadyAt", workspace:GetServerTimeNow() + (ready - t))
end

-- Count the current press provisionally. Only a successful contact removes it.
local function beginGuard(e: Entity, t: number)
	local misses = e.missedPresses
	if t - e.lastGuardPress >= COMBAT.PARRY_RESET then table.clear(misses) end
	while misses[1] and t - misses[1] >= COMBAT.PARRY_MISS_HISTORY do
		table.remove(misses, 1)
	end
	e.lastGuardPress = t
	e.parryWindow = if #misses == 0 then COMBAT.PARRY_WINDOW elseif #misses == 1 then COMBAT.PARRY_REDUCED_WINDOW else 0
	e.defendPressAt = if t >= e.parryCooldownUntil and e.parryWindow > 0 then t else nil
	table.insert(misses, t)
	e.parryCooldownUntil = t + COMBAT.PARRY_COOLDOWN
	publishGuardReady(e, t)
end

local function current(e: Entity): boolean
	return _entities[e.model] == e and isAlive(e) and (not e.player or e.player.Character == e.model)
end

local function releaseGuard(e: Entity)
	e.guardHeld, e.defending = false, false
	e.lessonPressAt, e.defendPressAt = nil, nil
	if e.player then e.player:SetAttribute("YardReleaseHint", nil) end
end

-- Only a fresh, immediately accepted Down calls beginGuard. Resuming a hold
-- never grants a parry or lesson press, or changes the missed-press history.
local function tryHeldGuard(e: Entity): boolean
	if not e.guardHeld then return false end
	local player = e.player
	if not player or not current(e) or player:GetAttribute("Mounted") or player:GetAttribute("Balancing")
		or e.model:GetAttribute("SheathBusy") then
		-- The touch button can disappear without a corresponding DefendUp.
		releaseGuard(e)
		return false
	end
	if e.defending or e.phase == "Windup" or isStunned(e) then return false end
	if e.phase == "Recovery" then cancelAttack(e) end
	if not isAttackLocked(e) then e.pressuredBy = nil end
	e.defending = true
	e.parried = false
	e.sprinting = false
	e.yardPressUsed = false
	e.defendPressAt = nil
	e.lessonPressAt = nil
	return true
end

local function applyHit(attacker: Entity, target: Entity, def: Config.AttackDef, finisher: boolean, attackName: string)
	local t = now()
	markCombat(attacker)
	markCombat(target)

	if t < target.iframesUntil then
		fx(Net.FX.Dodge, target.model, attacker.model)
		return
	end

	-- A stun may have expired between the last heartbeat and this hit.
	tryHeldGuard(target)
	if target.defending and not def.unparryable then
		if target.player and target.player:GetAttribute("QuestStep") == "Yard"
			and attacker.model:GetAttribute("Behavior") == "Sparring"
			and (not QuestConfig.YardNeedsSword or target.player:GetAttribute("YearSword") or target.player:GetAttribute("YardRackUnavailable")) then
			local player = target.player
			local pressed = target.lessonPressAt
			if pressed and not target.yardPressUsed and t - pressed <= QuestConfig.YardFreshWindow then
				target.yardPressUsed = true
				local count = (player:GetAttribute("YardDefenses") or 0) + 1
				player:SetAttribute("YardDefenses", math.min(count, QuestConfig.YardDefenses))
				player:SetAttribute("YardReleaseHint", nil)
				player:SetAttribute("YardCooldownHintUntil", nil)
			else
				player:SetAttribute("YardReleaseHint", true)
			end
		end
		local window = target.parryWindow + pingAllowance(target)
		local pressAt = target.defendPressAt
		if pressAt and not target.parried and t - pressAt <= window then
			-- Parry
			target.parried = true
			if target.player then
				table.remove(target.missedPresses)
				target.parryCooldownUntil = t + COMBAT.PARRY_SUCCESS_COOLDOWN
				publishGuardReady(target, t)
			end
			if not canInterrupt(target, attacker) then
				fx(Net.FX.Parry, target.model, attacker.model)
				return
			end
			damagePosture(attacker, COMBAT.PARRY_POSTURE_DAMAGE)
			-- The parried attacker can't attack for a short window (can still parry/block): the parrier's
			-- chance to strike. Attacking inside it keeps the pressure going.
			lockAttacks(attacker, target, COMBAT.PARRY_STUN, if target.isNpc then ATTACKS.NpcLight.range
				elseif target.model:GetAttribute("HasSword") then ATTACKS.PlayerLight.range else ATTACKS.FistLight.range)
			fx(Net.FX.Parry, target.model, attacker.model)
			return
		end
		-- Block
		dealDamage(attacker, target, def.damage * COMBAT.BLOCK_DAMAGE_MULTIPLIER)
		fx(Net.FX.Block, target.model, attacker.model)
		if not canInterrupt(attacker, target) then return end
		-- Blocking doesn't take the initiative: the blocker stays unable to attack while the chain goes on.
		lockAttacks(target, attacker, math.max(COMBAT.HIT_STUN, def.recovery + COMBAT.PRESSURE_GRACE), def.range)
		damagePosture(target, def.posture * COMBAT.BLOCK_POSTURE_MULTIPLIER)
		return
	end

	-- Clean hit
	local counterHit = target.phase == "Windup" -- caught winding up: staggered (before lockAttacks cancels it)
	local damage = def.damage
	if isBroken(target) then
		damage *= COMBAT.POSTURE_BREAK_DAMAGE_MULTIPLIER
	end
	dealDamage(attacker, target, damage)
	local strong = finisher or def == ATTACKS.PlayerHeavy or def == ATTACKS.FistHeavy or def == ATTACKS.NpcHeavy
	local interrupt = canInterrupt(attacker, target)
	local behavior = target.model:GetAttribute("Behavior")
	local recovering = strong and t < target.knockdownReadyAt
	local down = not recovering and strong and interrupt and target.isNpc and (behavior == "Raider" or behavior == "Sparring") and isAlive(target)
	fx(Net.FX.Hit, target.model, attacker.model, {
		attack = attackName, strong = strong, finisher = finisher, down = down,
		interrupt = interrupt and not (recovering and counterHit),
		side = if attacker.comboIndex % 2 == 0 then -1 else 1,
	})
	-- A protected windup keeps both its animation and its lunge.
	if recovering or not interrupt or not isAlive(target) then return end
	if counterHit and target.isNpc then
		local lunge = target.root:FindFirstChild("WB_Lunge")
		if lunge and lunge:IsA("Attachment") then lunge:Destroy() end
	end
	local posture = def.posture * (if finisher then COMBAT.FINISHER_POSTURE_MULTIPLIER else 1)
	damagePosture(target, posture)

	lockAttacks(target, attacker, math.max(COMBAT.HIT_STUN, def.recovery + COMBAT.PRESSURE_GRACE), def.range)
	if counterHit and not isBroken(target) then
		stun(target, COMBAT.WINDUP_STAGGER)
		fx(Net.FX.Stagger, target.model, attacker.model, COMBAT.WINDUP_STAGGER)
	end

	if down then
		local duration = Impact.HeavyStop + Impact.FallTime + Impact.FloorBlend + Impact.RiseTime
		target.knockdownReadyAt = t + duration + Impact.KnockdownImmunity
		stun(target, duration)
		local away = (target.root.Position - attacker.root.Position) * Vector3.new(1, 0, 1)
		task.delay(Impact.HeavyStop, pushBack, target, away)
	elseif strong and target.isNpc and behavior == "Captain" then
		stun(target, Impact.StaggerTime)
	end
end

local function findTargets(attacker: Entity, def: Config.AttackDef, intended: BasePart?): { Entity }
	local origin = attacker.root.CFrame
	local walls: RaycastParams? = nil
	if attacker.player then
		local look = origin.LookVector * Vector3.new(1, 0, 1)
		if not (look.Magnitude >= COMBAT.MIN_HORIZONTAL_LOOK) then return {} end
		origin = CFrame.lookAt(origin.Position, origin.Position + look.Unit)
		-- Dead fighters leave _entities before their bodies leave the map.
		local ignore = Tags:GetTagged("CombatNPC")
		for _, p in Players:GetPlayers() do
			local character = p.Character
			if character then table.insert(ignore, character) end
		end
		local params = RaycastParams.new()
		params.FilterDescendantsInstances = ignore
		params.RespectCanCollide = true
		params.IgnoreWater = true
		walls = params
	end
	local cf = origin * CFrame.new(0, 0, -def.range / 2)
	local size = Vector3.new(def.width, COMBAT.HITBOX_HEIGHT, def.range)
	_overlapParams.FilterDescendantsInstances = { attacker.model }

	local found: { [Model]: boolean } = {}
	local targets: { Entity } = {}
	for _, part in workspace:GetPartBoundsInBox(cf, size, _overlapParams) do
		local model = part:FindFirstAncestorOfClass("Model")
		while model and not _entities[model] do
			model = model:FindFirstAncestorOfClass("Model")
		end
		if model and not found[model] then
			found[model] = true
			local target = _entities[model]
			if attacker.player and target.player then continue end
			if intended and target.root ~= intended then continue end
			local owner = model:GetAttribute("QuestOwner")
			local foe = attacker.model:GetAttribute("QuestOwner")
			if owner and (not attacker.player or attacker.player.UserId ~= owner) then continue end
			if foe and (not target.player or target.player.UserId ~= foe) then continue end
			if isAlive(target) then
				if walls then
					local delta = target.root.Position - origin.Position
					local upper = origin.Position + Vector3.yAxis * COMBAT.MELEE_UPPER_RAY
					if workspace:Raycast(origin.Position, delta, walls) and workspace:Raycast(upper, delta, walls) then
						continue
					end
				end
				table.insert(targets, target)
			end
		end
	end
	return targets
end

-- Placeholder sword welded to the right hand like a real grip: the blade comes out of the fist
-- along the hand's -Z (perpendicular to the forearm); the wrist aims it (see ArmIK).
-- Sword handle on the left hip, pommel forward-up, blade running back and down (handle -Y = blade direction).
local SHEATH_C0 = CFrame.new(-0.8, 0.1, -0.45) * CFrame.Angles(math.rad(-70), math.rad(-8), 0)
local SHEATH_COOLDOWN = 0.4

-- The handle goes through the middle of the fist and the guard rests against its front, for any hand size.
-- toGuard = studs from the grip point (0.3 below the handle's centre) to the guard. Refitted when the hand is resized.
local function gripInFist(sword: Model, hand: BasePart, weld: Weld, toGuard: number)
	local function fit()
		local place = CFrame.new(0, 0, toGuard - hand.Size.Z / 2 - Config.Sword.GUARD_GAP)
		local handC0 = place * CFrame.Angles(math.rad(90), 0, 0) * CFrame.new(0, 0.3, 0)
		sword:SetAttribute("HandC0", handC0)
		if weld.Part0 == hand then
			weld.C0 = handC0
		end
	end
	fit()
	local resized = hand:GetPropertyChangedSignal("Size"):Connect(fit)
	sword.Destroying:Once(function()
		resized:Disconnect()
	end)
end

local function giveSword(model: Model)
	local hand = model:FindFirstChild("RightHand")
	if not hand or not hand:IsA("BasePart") or model:FindFirstChild("WB_Sword") then
		return
	end
	-- Modelled sword (ServerStorage.WB_StraightSword, made in Blender: art/models/WB_StraightSword.*).
	-- Its invisible "Handle" follows the same convention as the placeholder below (-Y toward the blade,
	-- centre 0.3 toward the pommel), so grip, sheathing and the mocap grip all work unchanged.
	local template = ServerStorage:FindFirstChild("WB_StraightSword")
	if template and template:IsA("Model") and template:FindFirstChild("Handle") then
		local sword = template:Clone()
		sword.Name = "WB_Sword"
		local handle = sword:FindFirstChild("Handle") :: BasePart
		local guard = sword:FindFirstChild("Guard")
		local toGuard = if guard and guard:IsA("BasePart") then (handle.Position - guard.Position).Magnitude - 0.3 else 0.714
		local gripWeld = Instance.new("Weld")
		gripWeld.Name = "GripWeld"
		gripWeld.Part0 = hand
		gripWeld.Part1 = handle
		gripWeld.Parent = handle
		gripInFist(sword, hand, gripWeld, toGuard)
		sword:SetAttribute("BackSheath", true)
		-- straight scabbard across the back (hilt over the right shoulder), sized to the blade
		local hip = model:FindFirstChild("UpperTorso")
		if hip and hip:IsA("BasePart") then
			local scabbard = Instance.new("Part")
			scabbard.Name = "Scabbard"
			scabbard.Size = Vector3.new(0.2, 4.1, 0.48)
			scabbard.Color = Color3.fromRGB(45, 22, 20)
			scabbard.Material = Enum.Material.Leather
			scabbard.CanCollide = false
			scabbard.CanQuery = false
			scabbard.CanTouch = false
			scabbard.Massless = true
			scabbard.Parent = sword
			local w = Instance.new("Weld")
			w.Part0 = hip
			w.Part1 = scabbard
			w.C0 = Config.Sword.BACK_SCABBARD_C0
			w.Parent = scabbard
		end
		sword.Parent = model
		model:SetAttribute("HasSword", true)
		model:SetAttribute("Sheathed", false)
		return
	end
	local sword = Instance.new("Model")
	sword.Name = "WB_Sword"

	local function part(name: string, size: Vector3, color: Color3, material: Enum.Material): Part
		local p = Instance.new("Part")
		p.Name = name
		p.Size = size
		p.Color = color
		p.Material = material
		p.CanCollide = false
		p.CanQuery = false
		p.CanTouch = false
		p.Massless = true
		p.CastShadow = false
		p.Parent = sword
		return p
	end
	-- Katana-like proportions: long two-hand handle, small guard, long slim blade.
	local handle = part("Handle", Vector3.new(0.2, 1.1, 0.2), Color3.fromRGB(40, 30, 30), Enum.Material.Fabric)
	local guard = part("Guard", Vector3.new(0.12, 0.1, 0.55), Color3.fromRGB(150, 130, 70), Enum.Material.Metal)
	-- Curved katana: three blade segments, each bending a little more toward the spine (bows upward).
	local steel = Color3.fromRGB(205, 210, 220)
	local blade = part("Blade", Vector3.new(0.07, 1.6, 0.26), steel, Enum.Material.Metal)
	local bladeMid = part("BladeMid", Vector3.new(0.07, 1.4, 0.24), steel, Enum.Material.Metal)
	local bladeTip = part("BladeTip", Vector3.new(0.07, 1.2, 0.2), steel, Enum.Material.Metal)

	local function weld(p0: BasePart, p1: BasePart, offset: CFrame): Weld
		local w = Instance.new("Weld")
		w.Part0 = p0
		w.Part1 = p1
		w.C0 = offset
		w.Parent = p1
		return w
	end
	local gripWeld = weld(hand, handle, CFrame.identity)
	gripWeld.Name = "GripWeld"
	gripInFist(sword, hand, gripWeld, 0.3)
	-- Scabbard on the left hip (stays there; the sword slides in when sheathed)
	local hip = model:FindFirstChild("LowerTorso")
	if hip and hip:IsA("BasePart") then
		-- two segments so it follows the katana's curve
		local dark = Color3.fromRGB(30, 22, 22)
		local scabbard = part("Scabbard", Vector3.new(0.18, 2.3, 0.4), dark, Enum.Material.SmoothPlastic)
		local scabbardTip = part("ScabbardTip", Vector3.new(0.18, 2.2, 0.34), dark, Enum.Material.SmoothPlastic)
		weld(hip, scabbard, SHEATH_C0 * CFrame.new(0, -0.65 - 1.15, 0))
		weld(scabbard, scabbardTip, CFrame.new(0, -1.15, 0) * CFrame.Angles(math.rad(10), 0, 0) * CFrame.new(0, -1.1, 0))
	end
	weld(handle, guard, CFrame.new(0, -0.6, 0))
	weld(handle, blade, CFrame.new(0, -0.6 - 0.05 - 0.8, 0))
	weld(blade, bladeMid, CFrame.new(0, -0.8, 0) * CFrame.Angles(math.rad(5), 0, 0) * CFrame.new(0, -0.7, 0))
	weld(bladeMid, bladeTip, CFrame.new(0, -0.7, 0) * CFrame.Angles(math.rad(7), 0, 0) * CFrame.new(0, -0.6, 0))
	sword.Parent = model
	model:SetAttribute("HasSword", true)
	model:SetAttribute("Sheathed", false)
end

-- Sheathe (sword into the hip scabbard, normal Roblox idle/walk) or draw (sword in hand, combat animations).
-- HasSword drives the client's combat animation layers.
local function setSheathed(model: Model, sheathed: boolean, keepCombatOff: boolean?)
	local sword = model:FindFirstChild("WB_Sword")
	local handle = sword and sword:FindFirstChild("Handle")
	local gripWeld = handle and handle:FindFirstChild("GripWeld")
	local hand = model:FindFirstChild("RightHand")
	local back = sword and sword:GetAttribute("BackSheath") == true
	local hip = model:FindFirstChild(if back then "UpperTorso" else "LowerTorso")
	if not (sword and gripWeld and gripWeld:IsA("Weld") and hand and hip) then
		return
	end
	if sheathed then
		gripWeld.Part0 = hip :: BasePart
		gripWeld.C0 = if back then Config.Sword.BACK_SHEATH_C0 else SHEATH_C0
	else
		gripWeld.Part0 = hand :: BasePart
		gripWeld.C0 = (sword:GetAttribute("HandC0") :: CFrame?) or CFrame.new()
	end
	model:SetAttribute("Sheathed", sheathed)
	model:SetAttribute("HasSword", not sheathed and not keepCombatOff)
end

-- Draw / sheathe with an animation: clients play the arm motion (FX.Sheath, timed on the server clock);
-- the sword changes hands exactly when the hand grabs the hilt / lets go in the scabbard. Busy until done.
local function toggleSheath(e: Entity)
	local model = e.model
	local SW = Config.Sword
	local drawing = model:GetAttribute("Sheathed") == true
	model:SetAttribute("SheathBusy", true)
	if not drawing then
		model:SetAttribute("HasSword", false) -- combat stance off right away
	end
	fx(Net.FX.Sheath, model, nil, { draw = drawing, t = workspace:GetServerTimeNow() })
	task.delay(if drawing then SW.DRAW_GRAB else SW.SHEATHE_INSERT, function()
		if model.Parent then
			setSheathed(model, not drawing, drawing) -- drawing: sword in hand, combat waits for the end
		end
	end)
	task.delay(if drawing then SW.DRAW_TIME else SW.SHEATHE_TIME, function()
		if model.Parent then
			if drawing and model:GetAttribute("Sheathed") == false then
				model:SetAttribute("HasSword", true)
			end
			model:SetAttribute("SheathBusy", false)
		end
	end)
end

-- NPC steps forward during the end of its windup (stops short of whoever is in front).
local LUNGE_START = 0.6
local LUNGE_STOP_DISTANCE = 3.2
local function lungeNpc(e: Entity, def: Config.AttackDef, token: number)
	local distance = def.lunge or 0
	task.delay(def.windup * LUNGE_START, function()
		if e.attackToken ~= token or not isAlive(e) then
			return
		end
		local root = e.root
		local look = root.CFrame.LookVector * Vector3.new(1, 0, 1)
		local room = math.huge
		for other in _entities do
			if other ~= e.model then
				local otherRoot = other:FindFirstChild("HumanoidRootPart")
				if otherRoot and otherRoot:IsA("BasePart") then
					local offset = otherRoot.Position - root.Position
					if offset:Dot(look) > 0 then
						room = math.min(room, offset.Magnitude)
					end
				end
			end
		end
		local travel = math.clamp(math.min(distance, room - LUNGE_STOP_DISTANCE), 0, distance)
		if travel < 0.3 or look.Magnitude < 0.01 then
			return
		end
		local duration = def.windup * (1 - LUNGE_START)
		local attachment = Instance.new("Attachment")
		attachment.Name = "WB_Lunge"
		attachment.Parent = root
		local velocity = Instance.new("LinearVelocity")
		velocity.Attachment0 = attachment
		velocity.VelocityConstraintMode = Enum.VelocityConstraintMode.Plane
		velocity.PrimaryTangentAxis = Vector3.xAxis
		velocity.SecondaryTangentAxis = Vector3.zAxis
		velocity.PlaneVelocity = Vector2.new(look.Unit.X, look.Unit.Z) * (travel / duration)
		velocity.MaxForce = math.huge
		velocity.RelativeTo = Enum.ActuatorRelativeTo.World
		velocity.Parent = attachment
		task.delay(duration, function()
			attachment:Destroy()
		end)
	end)
end

-- ===== public API =====

function CombatService.markCombat(e: Entity): boolean
	if not current(e) then return false end
	markCombat(e)
	return true
end

function CombatService.stagger(e: Entity, duration: number): boolean
	if not current(e) or not (duration > 0 and duration < math.huge) then return false end
	e.bufferedAttack = nil
	stun(e, duration)
	return true
end

-- dash: true = only a dash counts, false = only a block, nil = either (fake-outs).
function CombatService.armTrialSwipe(model: Model, deadline: number, window: number, dash: boolean?)
	local e = _entities[model]
	if e and current(e) then
		e.swipe = {opens = deadline - window, deadline = deadline, avoided = false, dash = dash, press = nil, presses = 0}
	end
end

-- The last press for the armed swipe ("Good", "Early", "Wrong" or nil) and how many there were.
function CombatService.trialPress(model: Model): (string?, number)
	local e = _entities[model]
	local swipe = e and e.swipe
	if not swipe then return nil, 0 end
	return swipe.press, swipe.presses
end

function CombatService.avoidTrialSwipe(model: Model, deadline: number): boolean
	local e = _entities[model]
	if not e or not current(e) then return false end
	local swipe = e.swipe
	if not swipe or swipe.deadline ~= deadline then return false end
	if now() < deadline then return false end
	e.swipe = nil
	return swipe.avoided
end

function CombatService.getEntity(model: Model): Entity?
	return _entities[model]
end

-- Weapons (WeaponService): pick the sword up (goes on the back, then drawn with the animation) / put it back.
function CombatService.equipSword(model: Model): boolean
	local e = _entities[model]
	if not e or not isAlive(e) or model:FindFirstChild("WB_Sword") or CombatService.isBusy(e) then
		return false
	end
	giveSword(model)
	if not model:FindFirstChild("WB_Sword") then return false end
	if e.player then e.player:SetAttribute("YearSword", true) end
	setSheathed(model, true)
	toggleSheath(e) -- draw animation; combat stance turns on when it ends
	return true
end

function CombatService.unequipSword(model: Model): boolean
	local e = _entities[model]
	local sword = model:FindFirstChild("WB_Sword")
	if not e or not sword or CombatService.isBusy(e) or model:GetAttribute("SheathBusy") then
		return false
	end
	sword:Destroy()
	if e.player then e.player:SetAttribute("YearSword", nil) end
	model:SetAttribute("HasSword", false)
	model:SetAttribute("Sheathed", nil)
	return true
end

function CombatService.isBusy(e: Entity): boolean
	return e.phase ~= "Idle" or isStunned(e) or isAttackLocked(e) or e.defending
end

function CombatService.cancelNpcSwing(e: Entity)
	if e.isNpc and e.phase == "Windup" then
		cancelAttack(e)
		local lunge = e.root:FindFirstChild("WB_Lunge")
		if lunge then lunge:Destroy() end
	end
end

-- Starts an attack by name (a key of Config.Attacks). Returns false if not allowed right now.
function CombatService.startAttack(e: Entity, attackName: string, intended: BasePart?, onFinish: ((boolean) -> ())?): boolean
	local def: Config.AttackDef? = (ATTACKS :: any)[attackName]
	if not def or not isAlive(e) or CombatService.isBusy(e) then
		return false
	end
	if e.player and (now() + COMBAT.ATTACK_READY_TOLERANCE < e.attackReadyAt
		or e.player:GetAttribute("Mounted") or e.model:GetAttribute("SheathBusy")) then return false end
	e.bufferedAttack = nil
	local cost = def.stamina or 0
	if cost > 0 then
		if e.stamina < cost then
			return false
		end
		spendStamina(e, cost)
	end

	local t = now()
	local finisher = false
	if attackName == "PlayerLight" or attackName == "FistLight" then
		local chain = if attackName == "FistLight" then COMBAT.FIST_ATTACK_CHAIN else COMBAT.LIGHT_ATTACK_CHAIN
		if t - e.lastAttackAt > COMBAT.COMBO_RESET or e.comboAttack ~= attackName then
			e.comboIndex = 0
		end
		e.comboAttack = attackName
		e.comboIndex = (e.comboIndex % chain) + 1
		finisher = e.comboIndex == chain
	elseif attackName == "NpcLight" then
		e.comboIndex += 1 -- only used so NPC slashes alternate direction
	else
		e.comboIndex = 0
	end
	e.lastAttackAt = t

	e.attackToken += 1
	local token = e.attackToken
	markCombat(e)
	e.phase = "Windup"
	e.finishSwing = onFinish
	e.sprinting = false
	e.pressuredBy = nil
	-- Bridge only the windup. Contact earns recovery and grace in applyHit.
	local pending: {[Entity]: number} = {}
	local bridgeEnd = t + def.windup + COMBAT.PRESSURE_RESOLVE_PAD
	for _, other in _entities do
		if other.pressuredBy ~= e then continue end
		local close = (other.root.Position - e.root.Position).Magnitude <= def.range + COMBAT.PRESSURE_MARGIN
		if def.unparryable or not close or not canInterrupt(e, other) or not isPressured(other) then
			other.pressuredBy = nil
			other.attackLockUntil = 0
		elseif isAttackLocked(other) or (other.phase == "Idle" and not other.defending) then
			pending[other] = other.attackLockUntil
			other.attackLockUntil = math.max(other.attackLockUntil, bridgeEnd)
		end
	end
	-- NPCs step into their swings (players lunge on their own client; see AnimController).
	if e.isNpc and def.lunge then
		lungeNpc(e, def, token)
	end

	-- Clients time the swing animation off the server clock so it lands exactly when the hit does.
	fx(Net.FX.Windup, e.model, nil, { attack = attackName, t = workspace:GetServerTimeNow(), combo = e.comboIndex })

	-- NPCs in reach sometimes parry a player's attack: guard up just before the hit lands.
	if e.player and not def.unparryable then
		for _, npc in _entities do
			if npc.isNpc and npc ~= e then
				local chance = (NPC.PARRY_CHANCE :: any)[npc.model:GetAttribute("Behavior")] or 0
				local offset = npc.root.Position - e.root.Position
				if chance > 0 and offset.Magnitude <= def.range + 3 and canInterrupt(e, npc) and math.random() < chance then
					task.delay(math.max(0, def.windup - NPC.PARRY_LEAD), function()
						if e.attackToken ~= token or not isAlive(npc) or isStunned(npc) or npc.phase == "Windup" or npc.defending then
							return
						end
						if npc.phase == "Recovery" then
							cancelAttack(npc)
						end
						npc.npcParryToken += 1
						local guard = npc.npcParryToken
						if not isAttackLocked(npc) then npc.pressuredBy = nil end
						npc.defending = true
						npc.parried = false
						npc.defendPressAt = now()
						task.delay(NPC.PARRY_HOLD, function()
							if npc.npcParryToken == guard and npc.defending then
								npc.defending = false
								npc.defendPressAt = nil
							end
						end)
					end)
				end
			end
		end
	end

	task.delay(def.windup, function()
		local valid = e.attackToken == token and isAlive(e)
		local targets = if valid then findTargets(e, def, intended) else {}
		-- Release before applyHit: a parry can cancel this attack during resolution.
		if e.attackToken == token then finishSwing(e, valid) end
		-- Keep the source through resolution so a parry can release the earned lock.
		-- Remove only the provisional time before applying fresh contact.
		for other, earned in pending do
			if other.pressuredBy == e and other.attackLockUntil == math.max(earned, bridgeEnd) then
				other.attackLockUntil = earned
			else
				pending[other] = nil
			end
		end
		if valid then
			fx(Net.FX.Swing, e.model, nil, attackName)
			for _, target in targets do
				if now() >= target.iframesUntil then pending[target] = nil end
				applyHit(e, target, def, finisher, attackName)
			end
		end
		for other in pending do
			if other.pressuredBy == e then other.pressuredBy = nil end
		end
		if not valid then return end
		if e.attackToken ~= token then
			tryHeldGuard(e) -- parried during resolution, possibly also stunned
			return
		end
		e.phase = "Recovery"
		-- Defending can cancel the animation, but cannot start another hit sooner.
		if e.player then
			local light = attackName == "PlayerLight" or attackName == "FistLight"
			e.attackReadyAt = now() + def.recovery * (if light then COMBAT.COMBO_CANCEL else 1)
		end
		-- Resolve all hits and commit the usual recovery deadline before guarding.
		if tryHeldGuard(e) then return end
		-- combo cancel: a buffered light attack may start partway through the recovery
		task.delay(def.recovery * COMBAT.COMBO_CANCEL, function()
			if e.attackToken == token and e.bufferedAttack == attackName and (attackName == "PlayerLight" or attackName == "FistLight") then
				e.phase = "Idle"
				CombatService.tryBuffered(e)
			end
		end)
		task.delay(def.recovery, function()
			if e.attackToken == token then
				e.phase = "Idle"
				CombatService.tryBuffered(e)
			end
		end)
	end)
	return true
end

-- Attack input while busy: remember it briefly and fire it the moment it's allowed (no dropped clicks).
function CombatService.requestAttack(e: Entity, attackName: string)
	if CombatService.startAttack(e, attackName) or isStunned(e) or isAttackLocked(e) then return end
	local t = now()
	local left = if e.player then e.attackReadyAt - t else 0
	if e.phase == "Idle" and (left <= 0 or e.defending) then return end
	e.bufferedAttack, e.bufferedAt = attackName, t
	if e.phase == "Idle" then
		-- Heavy recovery can exceed the normal buffer. Age this click from
		-- the first legal moment, and discard it if another attack intervenes.
		e.bufferedAt = e.attackReadyAt
		local token = e.attackToken
		task.delay(left + COMBAT.ATTACK_READY_TOLERANCE, function()
			if current(e) and e.attackToken == token and e.phase == "Idle" then
				CombatService.tryBuffered(e)
			end
		end)
	end
end

function CombatService.tryBuffered(e: Entity)
	local name = e.bufferedAttack
	if not name then
		return
	end
	e.bufferedAttack = nil
	if now() - e.bufferedAt <= COMBAT.ATTACK_INPUT_BUFFER then
		CombatService.startAttack(e, name)
	end
end

function CombatService.register(model: Model, player: Player?): Entity?
	if _entities[model] then
		return _entities[model]
	end
	local humanoid = model:FindFirstChildOfClass("Humanoid")
	local root = model:FindFirstChild("HumanoidRootPart")
	if not humanoid or not root or not root:IsA("BasePart") then
		warn(`[CombatService] {model:GetFullName()} has no Humanoid/HumanoidRootPart`)
		return nil
	end

	local maximum = if model:GetAttribute("Behavior") == "Captain" then COMBAT.CAPTAIN_POSTURE else COMBAT.MAX_POSTURE
	local e: Entity = {
		model = model,
		humanoid = humanoid,
		root = root,
		player = player,
		isNpc = player == nil,
		posture = maximum,
		maxPosture = maximum,
		lastPostureDamage = 0,
		stamina = STAMINA.MAX,
		lastStaminaUse = 0,
		exhausted = false,
		defending = false,
		guardRequest = 0,
		guardHeld = false,
		yardPressUsed = false,
		lessonPressAt = nil,
		defendPressAt = nil,
		parried = false,
		parryCooldownUntil = 0,
		lastGuardPress = -math.huge,
		missedPresses = {},
		parryWindow = COMBAT.PARRY_WINDOW,
		knockdownReadyAt = 0,
		sprintHeld = false,
		sprinting = false,
		phase = "Idle",
		attackToken = 0,
		comboIndex = 0,
		lastAttackAt = 0,
		attackReadyAt = 0,
		bufferedAttack = nil,
		bufferedAt = 0,
		stunnedUntil = 0,
		attackLockUntil = 0,
		pressureRange = 0,
		pressuredBy = nil,
		escapeReadyAt = 0,
		inCombatUntil = 0,
		npcParryToken = 0,
		brokenUntil = 0,
		iframesUntil = 0,
		dashReadyAt = 0,
		actionCount = 0,
		actionWindowStart = 0,
		connections = {},
	}
	_entities[model] = e

	model:SetAttribute("MaxPosture", maximum)
	model:SetAttribute("MaxStamina", STAMINA.MAX)
	-- NPCs (except the training dummy) carry a sword; players start empty-handed (fists) and pick weapons
	-- up from a weapon display (WeaponService).
	if not player and model:GetAttribute("Behavior") ~= "Dummy" then
		giveSword(model)
	elseif player and player:GetAttribute("YearSword") then
		if QuestConfig.KeepSwordOnDeath then
			local step = player:GetAttribute("QuestStep")
			giveSword(model)
			if step ~= "Raiders" and step ~= "Captain" then setSheathed(model, true) end
		else
			player:SetAttribute("YearSword", nil)
		end
	end

	table.insert(e.connections, humanoid.Died:Connect(function()
		CombatService.unregister(model)
	end))
	table.insert(e.connections, model.AncestryChanged:Connect(function(_, parent)
		if parent == nil then
			CombatService.unregister(model)
		end
	end))
	return e
end

function CombatService.unregister(model: Model)
	local e = _entities[model]
	if not e then
		return
	end
	_entities[model] = nil
	cancelAttack(e)
	for _, c in e.connections do
		c:Disconnect()
	end
end

-- ===== player input =====

local function rateLimited(e: Entity): boolean
	local t = now()
	if t - e.actionWindowStart >= 1 then
		e.actionWindowStart = t
		e.actionCount = 0
	end
	e.actionCount += 1
	return e.actionCount > MAX_ACTIONS_PER_SECOND
end

local function onAction(player: Player, action: unknown, request: unknown?)
	if typeof(action) ~= "string" or (Net.Actions :: any)[action] == nil then
		return
	end
	local character = player.Character
	local e = character and _entities[character]
	if not e or not isAlive(e) then return end
	-- Count every input. A release can only clear an existing hold, even at the cap.
	if rateLimited(e) and not (action == Net.Actions.DefendUp and e.guardHeld) then
		return
	end
	-- An optional press number lets the owner discard late replies to quick taps.
	if action == Net.Actions.DefendDown and not e.guardHeld then
		e.guardRequest = if typeof(request) == "number" and request > 0 and request <= COMBAT.GUARD_REQUEST_MAX
			and request % 1 == 0 then request else 0
	end
	local t = now()

	if (player:GetAttribute("Mounted") or player:GetAttribute("Balancing")) and action ~= Net.Actions.DefendUp and action ~= Net.Actions.SprintOff then
		return
	end

	if action == Net.Actions.ToggleSheath then
		if not e.model:FindFirstChild("WB_Sword") then
			return -- nothing to draw
		end
		if isStunned(e) or e.phase ~= "Idle" or e.defending or e.model:GetAttribute("SheathBusy") or t - (e.model:GetAttribute("SheathToggledAt") or 0) < SHEATH_COOLDOWN then
			return
		end
		e.model:SetAttribute("SheathToggledAt", t)
		toggleSheath(e)
		return
	end
	-- Mid draw/sheathe: no attacking, parrying or blocking (movement still works).
	-- Sheathed: you fight with your fists (FistLight / FistHeavy), parry and block as usual.
	if e.model:GetAttribute("SheathBusy") and (action == Net.Actions.DefendDown or action == Net.Actions.Light or action == Net.Actions.Heavy) then
		return
	end
	local fists = e.model:GetAttribute("HasSword") ~= true -- no sword, or it is on the back

	if action == Net.Actions.DefendDown then
		if e.guardHeld then return end
		e.guardHeld = true
		if not tryHeldGuard(e) then return end
		beginGuard(e, t)
		-- Never widen defendPressAt. Only the two lessons read this timestamp.
		e.lessonPressAt = if QuestConfig.LessonPressIgnoresCooldown then t else e.defendPressAt
		local step = player:GetAttribute("QuestStep")
		if step == "Trial" then
			if e.lessonPressAt then recordTrialDefense(e, t, false) end
		elseif step == "Yard" and not e.defendPressAt then
			player:SetAttribute("YardCooldownHintUntil", t + QuestConfig.YardCooldownHintSeconds)
		end
	elseif action == Net.Actions.DefendUp then
		releaseGuard(e)
	elseif action == Net.Actions.Light then
		CombatService.requestAttack(e, if fists then "FistLight" else "PlayerLight")
	elseif action == Net.Actions.Heavy then
		CombatService.requestAttack(e, if fists then "FistHeavy" else "PlayerHeavy")
	elseif action == Net.Actions.SprintOn then
		e.sprintHeld = true
	elseif action == Net.Actions.SprintOff then
		e.sprintHeld = false
	elseif action == Net.Actions.Dash then
		if t < e.dashReadyAt or isStunned(e) or e.phase == "Windup" or e.stamina < STAMINA.DASH_COST then
			return
		end
		-- Under pressure: the dash is an escape out of the combo, on its own long cooldown.
		if isPressured(e) then
			if t < e.escapeReadyAt then
				return
			end
			e.escapeReadyAt = t + MOVE.ESCAPE_COOLDOWN
			e.attackLockUntil = 0
			e.pressuredBy = nil
			e.model:SetAttribute("EscapeReadyAt", workspace:GetServerTimeNow() + MOVE.ESCAPE_COOLDOWN)
			fx(Net.FX.Escape, e.model, nil, MOVE.ESCAPE_COOLDOWN)
		end
		e.pressuredBy = nil -- any dash (escape, or a normal one in a gap) ends the combo chain
		if e.phase == "Recovery" then
			cancelAttack(e)
		end
		spendStamina(e, STAMINA.DASH_COST)
		e.dashReadyAt = t + MOVE.DASH_COOLDOWN
		-- The client already started moving before this arrived, so extend i-frames by its ping.
		e.iframesUntil = t + MOVE.DASH_IFRAMES + pingAllowance(e)
		recordTrialDefense(e, t, true)
		fx(Net.FX.Dash, e.model)
	end
end

-- Same path as the Action remote (used by automated playtests; validates like a real client message).
function CombatService.handleAction(player: Player, action: unknown)
	onAction(player, action, nil)
end

-- ===== per-frame update =====

local function setAttr(model: Model, name: string, value: any)
	if model:GetAttribute(name) ~= value then
		model:SetAttribute(name, value)
	end
end

local function update(dt: number)
	local t = now()
	for model, e in _entities do
		if not isAlive(e) then
			continue
		end

		tryHeldGuard(e) -- resume after a stagger or posture break

		-- Sprint
		-- Use real horizontal speed (MoveDirection isn't reliable on the server for players).
		local velocity = e.root.AssemblyLinearVelocity
		local moving = Vector3.new(velocity.X, 0, velocity.Z).Magnitude > 2
		if e.exhausted and e.stamina >= STAMINA.MIN_TO_SPRINT then
			e.exhausted = false
		end
		e.sprinting = e.sprintHeld
			and moving
			and not e.exhausted
			and not e.defending
			and e.phase == "Idle"
			and not isStunned(e)
		if e.sprinting then
			spendStamina(e, STAMINA.SPRINT_DRAIN * dt)
			if e.stamina <= 0 then
				e.exhausted = true
				e.sprinting = false
			end
		elseif t - e.lastStaminaUse >= STAMINA.REGEN_DELAY then
			e.stamina = math.min(STAMINA.MAX, e.stamina + STAMINA.REGEN * dt)
		end

		-- Leaving combat: the escape is ready again.
		if e.inCombatUntil > 0 and t >= e.inCombatUntil then
			e.inCombatUntil = 0
			e.escapeReadyAt = 0
			model:SetAttribute("InCombatUntil", nil)
			model:SetAttribute("EscapeReadyAt", nil)
		end

		-- Posture regen
		if not isBroken(e) and t - e.lastPostureDamage >= COMBAT.POSTURE_REGEN_DELAY then
			e.posture = math.min(e.maxPosture, e.posture + COMBAT.POSTURE_REGEN * dt)
		end

		-- Speed (server owns WalkSpeed)
		local speed = MOVE.WALK_SPEED
		if isStunned(e) then
			speed = MOVE.BLOCK_SPEED * 0.5
		elseif isAttackLocked(e) and not e.defending then
			speed = MOVE.BLOCK_SPEED
		elseif e.defending then
			speed = MOVE.BLOCK_SPEED
		elseif e.phase ~= "Idle" then
			speed = MOVE.ATTACK_SPEED
		elseif e.sprinting then
			speed = MOVE.SPRINT_SPEED
		elseif e.model:GetAttribute("HasSword") == true then
			speed = MOVE.SWORD_WALK_SPEED
		end
		if not e.isNpc and e.humanoid.WalkSpeed ~= speed then
			e.humanoid.WalkSpeed = speed
		end

		-- Mirror state for clients
		setAttr(model, "Posture", math.floor(e.posture + 0.5))
		setAttr(model, "Stamina", math.floor(e.stamina + 0.5))
		setAttr(model, "Defending", e.defending)
		if e.player and e.guardRequest ~= 0 then
			-- Negative means refused or still waiting. A queued hold turns positive on block.
			setAttr(model, "GuardReply", if e.defending then e.guardRequest else -e.guardRequest)
		end
		setAttr(model, "Stunned", isStunned(e))
		setAttr(model, "AttackLocked", isAttackLocked(e))
		setAttr(model, "Pressured", isPressured(e))
		setAttr(model, "Broken", isBroken(e))
		setAttr(model, "Sprinting", e.sprinting)
	end
end

-- ===== lifecycle =====

local function onCharacter(player: Player, character: Model)
	character:WaitForChild("HumanoidRootPart", 10)
	character:WaitForChild("Humanoid", 10)
	if character.Parent then
		CombatService.register(character, player)
	end
end

local function onPlayer(player: Player)
	player.CharacterAdded:Connect(function(character)
		onCharacter(player, character)
	end)
	if player.Character then
		task.spawn(onCharacter, player, player.Character)
	end
end

function CombatService:Init()
	_fxRemote = Net.get("CombatFX")
	_actionRemote = Net.get("Action")
end

function CombatService:Start()
	_actionRemote.OnServerEvent:Connect(onAction)
	Players.PlayerAdded:Connect(onPlayer)
	for _, player in Players:GetPlayers() do
		onPlayer(player)
	end
	RunService.Heartbeat:Connect(update)
end

return CombatService
