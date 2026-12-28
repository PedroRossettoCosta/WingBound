--!strict
-- The bonding trial. Every dragon has its own list of tasks (ConfigQuest.Trials). A task runs as a
-- coroutine that Trial.step resumes once per quest tick, so a task can simply wait for something.
-- The dragon shows what comes: attributes Act / ActAt / ActFor drive its pose (DragonRig), its glow is
-- white for "block or dash" and orange for "dash only". A mistake costs a heart, no hearts = failed.
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local Http = game:GetService("HttpService")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local C = require(Shared.ConfigQuest)
local Dragons = require(Shared.ConfigDragon).Dragons
local L = require(Shared.ConfigDragon).Landing
local Net = require(Shared.Modules.Net)
local Dragon = require(script.Parent.DragonService)
local World = require(script.Parent.WorldService)
local Combat = require(script.Parent.CombatService)

local Trial = {}
type Task = {
	kind: string, count: number, windup: number?, extra: number?, -- all kinds
	chain: {number}?, quick: {number}?, window: number?, dash: number?, feint: number?, fooled: boolean?, fire: number?, -- Attacks, Stones
	sleep: {number}?, grace: number?, -- Sneak
}
type Attempt = {
	index: number, home: CFrame, center: Vector3, dragon: Model, hearts: number, phase: string,
	position: Vector3, character: Model?, run: thread?, holding: number?, picked: number,
	failed: boolean, props: {Instance}, glow: Highlight,
	landAt: number?, roared: boolean, -- server time of the touchdown; nil while it circles
}
local WHITE = Color3.fromRGB(255, 255, 255)
local ORANGE = Color3.fromRGB(255, 150, 0)
local FIRE = Color3.fromRGB(255, 85, 0) -- neon and bloom make it lighter on screen
local FLAT = Vector3.new(1, 0, 1)

local active: {[Player]: Attempt} = {}
local wild: {[number]: Model} = {}
local busy: {[number]: Player} = {}
local Debris = game:GetService("Debris")
local rng = Random.new()
local labels = "[]"

-- False once the attempt ended, so late effects never touch the dragon again.
local function stillActive(a: Attempt): boolean
	for _, other in active do
		if other == a then return true end
	end
	return false
end

local function refreshLabels()
	local choices: {string} = {}
	for index, dragon in Dragons do
		local trial = (C.Trials :: any)[dragon.id]
		choices[index] = if not wild[index] then ""
			elseif busy[index] then dragon.id .. " / busy"
			else dragon.id .. " / " .. trial.title
	end
	labels = Http:JSONEncode(choices)
end

local function act(dragon: Model, name: string?, at: number?, windup: number?)
	dragon:SetAttribute("ActAt", at or workspace:GetServerTimeNow())
	dragon:SetAttribute("ActFor", windup or 0)
	dragon:SetAttribute("Act", name)
end

local function glow(a: Attempt, color: Color3?)
	a.glow.Enabled = color ~= nil
	if color then a.glow.FillColor, a.glow.OutlineColor = color, color end
end

local function face(a: Attempt)
	local root = a.dragon.PrimaryPart
	if not root then return end
	local flat = (a.position - a.center) * FLAT
	if flat.Magnitude < 1 then return end
	local goal = CFrame.lookAt(root.Position, root.Position + flat)
	TweenService:Create(root, TweenInfo.new(0.35, Enum.EasingStyle.Sine), {CFrame = goal}):Play()
end

-- Clients show the flight from these attributes (LandingController); on the server the dragon stays in its clearing.
local function takeOff(dragon: Model, home: CFrame)
	dragon:SetAttribute("LandAt", nil)
	dragon:SetAttribute("SkyHome", home)
	dragon:SetAttribute("SkyAt", workspace:GetServerTimeNow())
end

local function land(dragon: Model, goal: CFrame, owner: Player?): number
	local at = workspace:GetServerTimeNow() + L.Dive
	dragon:SetAttribute("LandCF", goal)
	dragon:SetAttribute("LandFor", owner and owner.UserId)
	dragon:SetAttribute("LandAt", at)
	act(dragon, "Land", at, L.LegsOut)
	return at
end

function Trial.clear(p: Player)
	local a = active[p]
	if a then
		if a.run and coroutine.status(a.run) == "suspended" then coroutine.close(a.run) end
		for _, prop in a.props do prop:Destroy() end
		a.glow:Destroy()
		if a.dragon.Parent then
			act(a.dragon, nil)
			a.dragon:PivotTo(a.home)
			a.dragon:SetAttribute("LandFor", nil)
			if not a.landAt then
				land(a.dragon, a.home, nil) -- nobody came: it settles down again
			elseif a.landAt > workspace:GetServerTimeNow() then
				a.dragon:SetAttribute("LandCF", a.home)
			end
		end
		if busy[a.index] == p then busy[a.index] = nil end
		refreshLabels()
	end
	active[p] = nil
	p:SetAttribute("TrialWarning", false)
	p:SetAttribute("SwipeAt", nil)
	p:SetAttribute("TrialCue", nil)
	p:SetAttribute("TrialHearts", nil)
	p:SetAttribute("TrialChoosing", false)
	p:SetAttribute("BondReady", false)
end

function Trial.started(p: Player): boolean
	local a = active[p]
	return a ~= nil and (a.phase == "Run" or a.phase == "Bond")
end

function Trial.input(p: Player, action: string, value: unknown, position: Vector3)
	local a = active[p]
	if not a then
		if action ~= "Pick" or p:GetAttribute("TrialChoosing") ~= true then return end
		if typeof(value) ~= "number" or value % 1 ~= 0 or value < 1 or value > #Dragons then return end
		local start = World.getMarker("WoodsEntrance")
		local dragon = wild[value]
		if not start or not dragon or busy[value] or (position - start.Position).Magnitude > C.ChooseRadius then return end
		local home = dragon:GetPivot()
		local highlight = Instance.new("Highlight")
		highlight.Name = "TrialGlow"
		highlight.Enabled = false
		highlight.FillTransparency = 0.82
		highlight.DepthMode = Enum.HighlightDepthMode.Occluded
		highlight.Parent = dragon
		busy[value] = p
		active[p] = {
			index = value, home = home, center = home.Position, dragon = dragon, phase = "Approach",
			hearts = (C.Trials :: any)[Dragons[value].id].hearts, position = position, character = nil,
			run = nil, holding = nil, picked = os.clock(), failed = false, props = {}, glow = highlight,
			landAt = nil, roared = false,
		}
		takeOff(dragon, home)
		refreshLabels()
		p:SetAttribute("TrialChoosing", false)
		p:SetAttribute("QuestTarget", home.Position)
		p:SetAttribute("QuestText", "Follow the " .. Dragons[value].id .. " dragon to its clearing.")
	elseif a.phase == "Landing" then
		if action == "SkipLanding" and a.landAt then
			a.landAt = workspace:GetServerTimeNow() - L.Settle - L.CardPause
			a.dragon:SetAttribute("LandAt", a.landAt)
			act(a.dragon, "Watch")
			a.roared = true
		end
	elseif a.phase == "Warning" then
		if action == "Decline" then
			Trial.clear(p)
		elseif action == "Ready" and (position - a.center).Magnitude <= C.TrialRadius then
			p:SetAttribute("TrialWarning", false)
			a.phase = "Ready"
		end
	elseif action == "CancelBond" then
		a.holding = nil
	elseif action == "BeginBond" and a.phase == "Bond" and (position - a.center).Magnitude <= C.TrialRadius then
		a.holding = a.holding or os.clock()
	end
end

-- ===== helpers for tasks (only call these inside a task coroutine) =====

local function pause(seconds: number)
	local untilTime = os.clock() + seconds
	repeat coroutine.yield() until os.clock() >= untilTime
end

local function say(p: Player, a: Attempt, text: string)
	p:SetAttribute("QuestText", text .. "   " .. string.rep("♥", a.hearts))
end

local function effect(kind: string, a: Attempt, extra: any)
	if a.character then Net.get("CombatFX"):FireAllClients(kind, a.character, nil, extra) end
end

local function hurt(p: Player, a: Attempt)
	a.hearts -= 1
	p:SetAttribute("TrialHearts", a.hearts)
	effect(Net.FX.Hit, a, {attack = "NpcHeavy", strong = true, side = 1})
	if a.hearts <= 0 then
		a.failed = true
		coroutine.yield()
	end
end

local function distance(a: Attempt, point: Vector3): number
	return ((a.position - point) * FLAT).Magnitude
end

local function floorAt(a: Attempt, point: Vector3): Vector3
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	local ignore: {Instance} = {a.dragon}
	for _, other in game:GetService("Players"):GetPlayers() do
		if other.Character then table.insert(ignore, other.Character) end
	end
	for _, prop in a.props do table.insert(ignore, prop) end
	params.FilterDescendantsInstances = ignore
	local hit = workspace:Raycast(Vector3.new(point.X, a.center.Y + 6, point.Z), Vector3.new(0, -14, 0), params)
	return if hit then hit.Position else Vector3.new(point.X, a.center.Y, point.Z)
end

-- Flat glowing disc on the ground.
local function disc(a: Attempt, point: Vector3, radius: number, color: Color3): Part
	local part = Instance.new("Part")
	part.Shape = Enum.PartType.Cylinder
	part.Size = Vector3.new(0.3, radius * 2, radius * 2)
	part.CFrame = CFrame.new(floorAt(a, point) + Vector3.yAxis * 0.2) * CFrame.Angles(0, 0, math.rad(90))
	part.Anchored, part.CanCollide, part.CanQuery, part.CanTouch = true, false, false, false
	part.CastShadow = false
	part.Material = Enum.Material.Neon
	part.Color = color
	part.Parent = workspace
	table.insert(a.props, part)
	return part
end

-- Points on an arc in front of the dragon's resting place.
local function arc(a: Attempt, count: number, radius: number, spread: number): {Vector3}
	local points: {Vector3} = {}
	for i = 1, count do
		local angle = if count == 1 then 0 else math.rad(spread) * ((i - 1) / (count - 1) - 0.5)
		points[i] = a.center + (a.home * CFrame.Angles(0, angle, 0)).LookVector * radius
	end
	return points
end

-- ===== tasks =====

-- ===== visible attacks =====

local function effectPart(size: Vector3, cf: CFrame, color: Color3): Part
	local part = Instance.new("Part")
	part.Size, part.CFrame, part.Color = size, cf, color
	part.Anchored, part.CanCollide, part.CanQuery, part.CanTouch = true, false, false, false
	part.CastShadow = false
	part.Material = Enum.Material.Neon
	part.Parent = workspace
	Debris:AddItem(part, 3)
	return part
end

local function tween(object: Instance, seconds: number, goal: any, style: Enum.EasingStyle?, out: Enum.EasingDirection?)
	TweenService:Create(object, TweenInfo.new(seconds, style or Enum.EasingStyle.Quad, out or Enum.EasingDirection.Out), goal):Play()
end

-- The dragon pulls back, then lunges so the blow lands exactly at `windup` seconds from now.
-- stopped() = true cancels it (feints).
local function strike(a: Attempt, dash: boolean, windup: number, stopped: () -> boolean)
	local root = a.dragon.PrimaryPart
	if not root then return end
	local color = if dash then ORANGE else WHITE
	local flat = (a.position - a.center) * FLAT
	local reach = math.clamp(flat.Magnitude - C.LungeGap, 0, C.LungeMax)
	local forward = if flat.Magnitude > 0.1 then flat.Unit else a.home.LookVector
	local rest = CFrame.lookAt(a.center, a.center + forward)
	local lunge = math.min(0.18, windup * 0.3)
	tween(root, windup - lunge, {CFrame = rest - forward * 2.5}, Enum.EasingStyle.Sine)
	task.delay(windup - lunge, function()
		if stopped() or not root.Parent then return end
		tween(root, lunge, {CFrame = rest + forward * reach}, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
	end)
	task.delay(windup - 0.06, function()
		if stopped() or not root.Parent then return end
		local target = a.position
		if dash then
			-- tail: a low bar whips across the ground in front of the dragon
			local pivot = CFrame.lookAt(a.center + Vector3.yAxis * 1.2, a.center + Vector3.yAxis * 1.2 + forward)
			local length = C.TrialRadius + 4
			local bar = effectPart(Vector3.new(1.1, 1.1, length), pivot * CFrame.Angles(0, math.rad(80), 0) * CFrame.new(0, 0, -length / 2), color)
			bar.Transparency = 0.25
			task.spawn(function()
				for i = 1, 6 do
					task.wait(0.03)
					bar.CFrame = pivot * CFrame.Angles(0, math.rad(80 - 160 * i / 6), 0) * CFrame.new(0, 0, -length / 2)
				end
				tween(bar, 0.2, {Transparency = 1})
			end)
		else
			-- claw: three slashes across the player, top right to bottom left
			local view = CFrame.lookAt(target - forward * 1.6 + Vector3.yAxis * 0.4, target + Vector3.yAxis * 0.4)
			for i = -1, 1 do
				local slash = effectPart(Vector3.new(0.28, 0.4, 0.12), view * CFrame.new(i * 1.3 + 1.4, 2.2, 0) * CFrame.Angles(0, 0, math.rad(32)), color)
				tween(slash, 0.12, {Size = Vector3.new(0.34, 6.4, 0.12), CFrame = view * CFrame.new(i * 1.3, 0, 0) * CFrame.Angles(0, 0, math.rad(32))})
				task.delay(0.14, tween, slash, 0.22, {Transparency = 1, Size = Vector3.new(0.05, 7, 0.05)})
			end
		end
	end)
	task.delay(windup + 0.16, function()
		if root.Parent and not stopped() then tween(root, 0.25, {CFrame = rest}) end
	end)
end

-- A fireball flies from the dragon's mouth and lands after `windup` seconds.
local function fireball(a: Attempt, target: Vector3, windup: number)
	local flight = math.min(0.55, windup * 0.6)
	task.delay(windup - flight, function()
		local head = a.dragon:FindFirstChild("Head", true)
		if not a.dragon.Parent or not stillActive(a) then return end
		local from = if head and head:IsA("BasePart") then head.Position elseif head and head:IsA("Bone") then head.WorldPosition else a.dragon:GetPivot().Position + Vector3.yAxis * 5
		local ball = effectPart(Vector3.one * 2.4, CFrame.new(from), Color3.fromRGB(255, 120, 20))
		ball.Shape = Enum.PartType.Ball
		local flame = Instance.new("Fire")
		flame.Size, flame.Heat = 8, 0
		flame.Parent = ball
		tween(ball, flight, {CFrame = CFrame.new(target)}, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
		task.delay(flight, ball.Destroy, ball)
	end)
end

-- One attack. The press counts only close to the hit, and only the right button counts.
-- A feint starts the same way and stops halfway. True = the player handled it.
local function attack(p: Player, a: Attempt, dash: boolean, windup: number, window: number, feint: boolean, fooled: boolean): boolean
	local impact = os.clock() + windup
	local shown = workspace:GetServerTimeNow() + windup
	act(a.dragon, if dash then "Sweep" else "Swipe", shown, windup)
	glow(a, if dash then ORANGE else WHITE)
	local cancelled = false
	strike(a, dash, windup, function() return cancelled or not stillActive(a) end)
	local character = a.character
	if feint then
		local stop = os.clock() + windup * 0.55
		if character then Combat.armTrialSwipe(character, stop, windup, nil) end
		repeat coroutine.yield() until os.clock() >= stop
		cancelled = true
		glow(a, nil)
		act(a.dragon, "Watch")
		return not (fooled and character and Combat.avoidTrialSwipe(character, stop))
	end
	local deadline = impact + C.SwipeDelay
	if character then Combat.armTrialSwipe(character, deadline, window + C.SwipeDelay, dash) end
	p:SetAttribute("SwipeDash", dash)
	p:SetAttribute("SwipeWindow", window)
	p:SetAttribute("SwipeAt", shown)
	repeat coroutine.yield() until os.clock() >= deadline
	p:SetAttribute("SwipeAt", nil)
	glow(a, nil)
	if not character or not Combat.avoidTrialSwipe(character, deadline) then return false end
	effect(if dash then Net.FX.Dodge else Net.FX.Parry, a)
	return true
end

-- Fire circles that burn while the task goes on.
local function burn(p: Player, a: Attempt, count: number, windup: number): () -> boolean
	local circles: {Part} = {}
	for i = 1, count do
		local offset = if i == 1 then Vector3.zero
			else CFrame.Angles(0, rng:NextNumber(0, 2 * math.pi), 0).LookVector * C.FireRadius * rng:NextNumber(1.3, 1.9)
		local circle = disc(a, a.position + offset, C.FireRadius, FIRE)
		circle.Transparency = 0.65
		fireball(a, circle.Position, windup + C.FireDelay)
		table.insert(circles, circle)
	end
	local lit = os.clock() + windup + C.FireDelay
	local burning = false
	-- Call every tick; returns true once when the player stands in it at the moment it lights.
	return function(): boolean
		if burning or os.clock() < lit then return false end
		burning = true
		local hit = false
		for _, circle in circles do
			circle.Transparency = 0.2
			local fire = Instance.new("Fire")
			fire.Size, fire.Heat = 16, 12
			fire.Parent = circle
			hit = hit or distance(a, circle.Position) <= C.FireRadius
			task.delay(0.5, circle.Destroy, circle)
		end
		return hit
	end
end

local tasks: {[string]: (Player, Attempt, Task) -> ()} = {}

-- Chains of claw swipes (white: block) and tail sweeps (orange: dash), with an uneven rhythm and feints.
-- A missed hit costs a heart and ends the chain; the chain does not count.
function tasks.Attacks(p, a, t)
	local chain, quick = t.chain or {1, 1}, t.quick or {0.7, 0.9}
	local done = 0
	while done < t.count do
		say(p, a, string.format("%s  %d/%d", if (t.dash or 0) > 0 then "White: block. Orange: dash. Time it!" else "Block at the last moment!", done, t.count))
		if distance(a, a.center) > C.TrialRadius then
			say(p, a, "Come closer to the dragon!")
			coroutine.yield()
			continue
		end
		local clean = true
		local dashed = false
		for i = 1, rng:NextInteger(chain[1], chain[2]) do
			local windup = if i == 1 then t.windup or C.Windup else rng:NextNumber(quick[1], quick[2])
			-- Two sweeps in a row need time for the dash to come back.
			local dash = rng:NextNumber() < (t.dash or 0) and not (dashed and windup < C.DashAgain)
			dashed = dash
			local fooled = t.fooled == true
			if rng:NextNumber() < (t.feint or 0) then
				clean = attack(p, a, rng:NextNumber() < 0.5, math.max(windup, 0.8), 0, true, fooled)
				if not clean then break end
				pause(rng:NextNumber(0.1, 0.35))
			end
			local fire = if t.fire and rng:NextNumber() < t.fire then burn(p, a, 1, windup + 0.35) else nil
			clean = attack(p, a, dash, windup, t.window or C.DefenseWindow, false, false)
			if fire then
				local burned = false
				local untilTime = os.clock() + 0.45
				repeat
					burned = fire() or burned
					coroutine.yield()
				until os.clock() >= untilTime
				clean = clean and not burned
			end
			if not clean then break end
		end
		if clean then done += 1 else hurt(p, a) end
		pause(rng:NextNumber(C.Rest * 0.4, C.Rest))
	end
end

-- Pick up scales while the dragon sleeps, stand still while it watches.
function tasks.Sneak(p, a, t)
	local sleep = t.sleep or {1.8, 3.4}
	local scales: {Part} = {}
	for _, point in arc(a, t.count, 15, 260) do
		table.insert(scales, disc(a, point, 1.6, Color3.fromRGB(120, 255, 190)))
	end
	local function collect()
		for i = #scales, 1, -1 do
			if distance(a, scales[i].Position) <= 3 then
				scales[i].Transparency = 1
				table.remove(scales, i)
			end
		end
		say(p, a, string.format("Take the scales while it sleeps. Freeze when it wakes!  %d/%d", t.count - #scales, t.count))
	end
	while #scales > 0 do
		act(a.dragon, "Sleep")
		p:SetAttribute("TrialCue", nil)
		local wake = os.clock() + rng:NextNumber(sleep[1], sleep[2])
		while os.clock() < wake and #scales > 0 do
			collect()
			coroutine.yield()
		end
		if #scales == 0 then break end
		act(a.dragon, "Watch")
		glow(a, ORANGE)
		p:SetAttribute("TrialCue", "FREEZE!")
		pause(t.grace or C.FreezeGrace)
		local still = a.position
		local calm = os.clock() + rng:NextNumber(0.9, 2.4)
		while os.clock() < calm do
			coroutine.yield()
			if distance(a, still) > C.FreezeSlack then
				hurt(p, a)
				break
			end
		end
		glow(a, nil)
	end
	p:SetAttribute("TrialCue", nil)
end

-- Fire lands where the player stood, wave after wave, faster each time. Keep moving.
function tasks.Fire(p, a, t)
	local windup = t.windup or C.Windup
	for i = 1, t.count do
		say(p, a, string.format("Get out of the fire circles!  %d/%d", i, t.count))
		local time = windup * (1.15 - 0.3 * (i / t.count))
		face(a)
		act(a.dragon, "Breath", workspace:GetServerTimeNow() + time, time)
		p:SetAttribute("TrialCue", "RUN!")
		local fire = burn(p, a, 1 + (t.extra or 0), time)
		local untilTime = os.clock() + time + C.FireDelay + 0.1
		local burned = false
		repeat
			coroutine.yield()
			burned = fire() or burned
		until os.clock() >= untilTime
		p:SetAttribute("TrialCue", nil)
		if burned then hurt(p, a) end
		pause(rng:NextNumber(0.1, 0.4))
	end
end

-- The stones light up in an order. Walk over them in the same order.
function tasks.Stones(p, a, t)
	local dim, bright = Color3.fromRGB(70, 90, 120), Color3.fromRGB(150, 230, 255)
	local stones: {Part} = {}
	for i, point in arc(a, 5, 16, 200) do stones[i] = disc(a, point, 3, dim) end
	local order: {number} = {}
	for i = 1, t.count do
		repeat order[i] = rng:NextInteger(1, #stones) until order[i] ~= order[i - 1]
	end
	local solved = false
	while not solved do
		say(p, a, "Watch which stones light up...")
		p:SetAttribute("TrialCue", "WATCH")
		pause(0.8)
		for _, index in order do
			stones[index].Color = bright
			pause(0.45)
			stones[index].Color = dim
			pause(0.2)
		end
		p:SetAttribute("TrialCue", nil)
		local step = 1
		local fire: (() -> boolean)? = nil
		local nextFire = os.clock() + 1.5
		local standing: number? = nil
		local touching: number? = nil
		local since = 0
		for index, stone in stones do
			if distance(a, stone.Position) <= 3 then standing = index end
		end
		-- Already on the first stone of the order: let it count, or waiting there never would.
		if standing == order[1] then standing = nil end
		while true do
			say(p, a, string.format("Stop on the stones in the same order  %d/%d", step - 1, t.count))
			coroutine.yield()
			if t.fire and os.clock() >= nextFire then
				nextFire = os.clock() + rng:NextNumber(2, 3.2)
				act(a.dragon, "Breath", workspace:GetServerTimeNow() + 1.2, 1.2)
				face(a)
				fire = burn(p, a, 1, 1.2)
			end
			if fire and fire() then hurt(p, a) end
			local on: number? = nil
			for index, stone in stones do
				if distance(a, stone.Position) <= 3 then on = index end
			end
			-- Running across a stone (away from fire) does not count, stopping on it does.
			if on ~= touching then touching, since = on, os.clock() end
			if on and on ~= standing and os.clock() - since < C.StoneHold then continue end
			if on and on ~= standing then
				if on == order[step] then
					stones[on].Color = bright
					step += 1
				else
					hurt(p, a)
					break
				end
			elseif not on and standing then
				stones[standing].Color = dim
			end
			standing = on
			if step > t.count then solved = true break end
		end
		for _, stone in stones do stone.Color = dim end
	end
	for _, stone in stones do stone:Destroy() end
end

local function begin(p: Player, a: Attempt)
	local trial = (C.Trials :: any)[Dragons[a.index].id]
	p:SetAttribute("TrialHearts", a.hearts)
	a.phase = "Run"
	a.run = coroutine.create(function()
		act(a.dragon, "Roar", workspace:GetServerTimeNow() + 0.6, 0.6)
		say(p, a, trial.title)
		pause(1.8)
		for _, entry: Task in trial.tasks do
			tasks[entry.kind](p, a, entry)
			glow(a, nil)
			say(p, a, "Well done!")
			pause(0.8)
		end
	end)
end

function Trial.step(p: Player, character: Model, position: Vector3): string?
	local a = active[p]
	if not a then
		local gate = World.getMarker("WoodsEntrance")
		if not gate then return nil end
		p:SetAttribute("QuestTarget", gate.Position)
		p:SetAttribute("QuestText", "Go to the woods. Failing the trial restarts your entire first year.")
		p:SetAttribute("TrialChoices", labels)
		p:SetAttribute("TrialChoosing", (position - gate.Position).Magnitude <= C.ChooseRadius)
		return nil
	end
	a.position, a.character = position, character
	local away = (position - a.center).Magnitude
	if a.phase == "Approach" then
		if away > C.TrialRadius then
			if os.clock() - a.picked > C.ApproachTimeout then Trial.clear(p) end
			return nil
		end
		if not a.landAt then
			local flat = (position - a.center) * FLAT
			local goal = if flat.Magnitude > 1 then CFrame.lookAt(a.center, a.center + flat) else a.home
			a.dragon:PivotTo(goal)
			a.landAt = land(a.dragon, goal, p)
			a.phase = "Landing"
			return nil
		end
		a.phase = "Warning"
		p:SetAttribute("TrialWarning", true)
	elseif a.phase == "Landing" then
		local since = workspace:GetServerTimeNow() - (a.landAt or 0)
		if not a.roared and since >= L.RoarAt - 0.6 then
			a.roared = true
			act(a.dragon, "Roar", (a.landAt or 0) + L.RoarAt, 0.6)
		end
		if since >= L.Settle + L.CardPause then
			act(a.dragon, "Watch")
			a.phase = "Approach" -- the card opens as soon as the player is close, which is normally right now
		end
	elseif a.phase == "Warning" then
		if away > C.TrialRadius then
			a.phase = "Approach"
			p:SetAttribute("TrialWarning", false)
		end
	elseif a.phase == "Ready" then
		begin(p, a)
	elseif a.phase == "Run" then
		if away > C.Leash then return "Fail" end
		local run = a.run :: thread
		local ok, problem = coroutine.resume(run)
		if a.failed then return "Fail" end
		if not ok then
			warn("[Trial]", Dragons[a.index].id, problem)
			Trial.clear(p)
		elseif coroutine.status(run) == "dead" then
			a.phase = "Bond"
			face(a)
			act(a.dragon, "Bow")
		end
	elseif a.phase == "Bond" then
		if away > C.Leash then return "Fail" end
		local close = away <= C.TrialRadius
		p:SetAttribute("BondReady", close)
		p:SetAttribute("QuestText", if close then "Hold to bond with your dragon" else "Move closer to your dragon")
		if not close then a.holding = nil end
		if a.holding and os.clock() - a.holding >= C.BondSeconds then
			Dragon.giveDragon(p, Dragons[a.index].id)
			return "Bonded"
		end
	end
	return nil
end

-- Each dragon rolls its own chance to be in the woods. Dragons in a trial stay.
local function roll()
	for index, dragon in Dragons do
		if busy[index] then continue end
		local spot = World.getMarker("DragonSpot" .. index)
		local here = spot ~= nil and ((C.ShowAllInStudio and RunService:IsStudio())
			or rng:NextNumber() < (C.Trials :: any)[dragon.id].chance)
		local current = wild[index]
		if here and spot and not current then
			wild[index] = Dragon.spawnWild(dragon.id, spot)
		elseif not here and current then
			current:Destroy()
			wild[index] = nil
		end
	end
	refreshLabels()
end

function Trial:Start()
	World.whenReady()
	roll()
	task.spawn(function()
		while task.wait(C.DragonRoll) do roll() end
	end)
end

return Trial
