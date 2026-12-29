--!strict
-- The bonding trial. Every dragon has its own list of tasks (ConfigQuest.Trials). A task runs as a
-- coroutine that Trial.step resumes once per quest tick, so a task can simply wait for something.
-- The dragon shows what comes: attributes Act / ActAt / ActFor drive its pose (DragonRig), its glow is
-- blue for "block" and red for "dash". A mistake costs a heart, no hearts = failed.
-- Each new kind of task starts with a card and slow practice that costs nothing, again until it went right once.
-- What the player sees (rings, ground marks, hearts, cards) is drawn by TrialController from the remote TrialShow and
-- the player attributes TrialHearts, TrialDone, TrialGoal, TrialCard, TrialPractice and TrialCue. Only this script decides.
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local Http = game:GetService("HttpService")
local RunService = game:GetService("RunService")
local TweenService = game:GetService("TweenService")
local C = require(Shared.ConfigQuest)
local D = require(Shared.ConfigDragon)
local Dragons = D.Dragons
local L = require(Shared.ConfigDragon).Landing
local Net = require(Shared.Modules.Net)
local Dragon = require(script.Parent.DragonService)
local World = require(script.Parent.WorldService)
local Combat = require(script.Parent.CombatService)

local Trial = {}
type Task = {
	kind: string, count: number, windup: number?, extra: number?, -- all kinds
	window: number?, dash: number?, feint: number?, fooled: boolean?, fire: number?, -- Attacks, Stones
	sleep: {number}?, grace: number?, -- Sneak
}
type Attempt = {
	index: number, ring: number, leash: number, home: CFrame, center: Vector3, dragon: Model, hearts: number, phase: string,
	position: Vector3, character: Model?, run: thread?, holding: number?, picked: number,
	failed: boolean, practice: boolean, realStarted: boolean?, missed: number?, -- when the practice try went wrong
	props: {Instance}, glow: Highlight,
	returnAt: number?, sampleFire: (() -> ())?,
	strikeAt: number?, -- server time of the newest hit
	landAt: number?, roared: boolean, -- server time of the touchdown; nil while it circles
}
local WHITE = Color3.fromRGB(255, 255, 255)
local BLUE = Color3.fromRGB(90, 170, 255) -- Block, same as ConfigUI.Ring
local DASH_RED = Color3.fromRGB(235, 25, 65)
local YELLOW = Color3.fromRGB(255, 220, 60)
local GREEN = Color3.fromRGB(90, 255, 140)
local RED = Color3.fromRGB(255, 50, 40)
local FLAT = Vector3.new(1, 0, 1)

local active: {[Player]: Attempt} = {}
local wild: {[number]: Model} = {}
local busy: {[number]: Player} = {}
local Debris = game:GetService("Debris")
local rng = Random.new()
local labels = "[]"
-- (player in the trial, kind, data): short-lived things to draw. Everyone nearby sees the marks, only the player the ring.
local showRemote = Instance.new("RemoteEvent")
showRemote.Name = "TrialShow"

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
			else dragon.id .. " / " .. trial.level
	end
	labels = Http:JSONEncode(choices)
end

local function act(dragon: Model, name: string?, at: number?, windup: number?)
	if name ~= "Swipe" and name ~= "Sweep" then
		dragon:SetAttribute("ActHold", nil)
		dragon:SetAttribute("ActWindow", nil)
	end
	dragon:SetAttribute("ActAt", at or workspace:GetServerTimeNow())
	dragon:SetAttribute("ActFor", windup or 0)
	dragon:SetAttribute("Act", name)
end

local function glow(a: Attempt, color: Color3?)
	a.glow.Enabled = color ~= nil
	if color then a.glow.FillColor, a.glow.OutlineColor = color, color end
end

local function face(a: Attempt)
	if a.dragon:GetAttribute("BackHeight") then return end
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
	local at = workspace:GetServerTimeNow() + L.Dive * (dragon:GetAttribute("FlightTimeScale") or 1)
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
		showRemote:FireAllClients(p, "Clear")
		a.glow:Destroy()
		if a.dragon.Parent then
			act(a.dragon, nil)
			-- Keep the committed approach and final facing when a player leaves mid-dive.
			if not a.landAt or a.landAt <= workspace:GetServerTimeNow() then a.dragon:PivotTo(a.home) end
			a.dragon:SetAttribute("LandFor", nil)
			if not a.landAt then
				land(a.dragon, a.home, nil) -- nobody came: it settles down again
			end
		end
		if busy[a.index] == p then busy[a.index] = nil end
		refreshLabels()
	end
	active[p] = nil
	p:SetAttribute("TrialWarning", false)
	for _, name in {"TrialView", "TrialReturnAt", "TrialCue", "TrialHearts", "TrialDone", "TrialGoal", "TrialCard", "TrialPractice"} do
		p:SetAttribute(name, nil)
	end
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
		local ring = D.Fields[Dragons[value].id].ring
		local marker = World.getMarker("DragonSpot" .. value)
		if not marker then return end
		local highlight = Instance.new("Highlight")
		highlight.Name = "TrialGlow"
		highlight.Enabled = false
		highlight.FillTransparency = 0.82
		highlight.DepthMode = Enum.HighlightDepthMode.Occluded
		highlight.Parent = dragon
		busy[value] = p
		active[p] = {
			index = value, ring = ring, leash = ring + C.LeashMargin, home = home, center = marker.Position, dragon = dragon, phase = "Approach",
			hearts = (C.Trials :: any)[Dragons[value].id].hearts, position = position, character = nil,
			run = nil, holding = nil, picked = os.clock(), failed = false, practice = false, props = {}, glow = highlight,
			landAt = nil, roared = false,
		}
		takeOff(dragon, home)
		refreshLabels()
		p:SetAttribute("TrialChoosing", false)
		p:SetAttribute("QuestTarget", marker.Position)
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
		elseif action == "Ready" and ((position - a.center) * FLAT).Magnitude <= a.ring then
			-- Keep the briefing visible until the trial HUD takes over on the next step.
			a.phase = "Ready"
		end
	elseif action == "CancelBond" then
		a.holding = nil
	elseif action == "BeginBond" and a.phase == "Bond" and ((position - a.center) * FLAT).Magnitude <= a.ring then
		a.holding = a.holding or os.clock()
	end
end

-- ===== helpers for tasks (only call these inside a task coroutine) =====

local function pause(seconds: number)
	local untilTime = os.clock() + seconds
	repeat coroutine.yield() until os.clock() >= untilTime
end

local function say(p: Player, text: string)
	p:SetAttribute("QuestText", text)
end

local function progress(p: Player, a: Attempt, done: number, goal: number)
	if a.practice then return end
	p:SetAttribute("TrialDone", done)
	p:SetAttribute("TrialGoal", goal)
end

-- result: "Good", "Early", "Late" or "Wrong". ring = it belongs to the timing ring, otherwise it is a big line of text.
local function tell(p: Player, result: string, text: string?, ring: boolean)
	showRemote:FireClient(p, p, "Result", {result = result, text = text, ring = ring})
end

local function effect(kind: string, a: Attempt, extra: any)
	if a.character then Net.get("CombatFX"):FireAllClients(kind, a.character, nil, extra) end
end

local function hurt(p: Player, a: Attempt, why: string?)
	if why then tell(p, "Wrong", why, false) end
	if a.practice then
		a.missed = os.clock()
		return
	end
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
local function strike(owner: Player, a: Attempt, dash: boolean, windup: number, window: number, hold: number, stopped: () -> boolean)
	local root = a.dragon.PrimaryPart
	if not root then return end
	local color = if dash then DASH_RED else BLUE
	local at = workspace:GetServerTimeNow() + windup
	local flat = (a.position - a.center) * FLAT
	local reach = math.clamp(flat.Magnitude - C.LungeGap, 0, C.LungeMax)
	local forward = if flat.Magnitude > 0.1 then flat.Unit else a.home.LookVector
	a.strikeAt = at
	showRemote:FireAllClients(owner, "Strike", {
		at = at, lead = windup, hold = hold, window = window, dash = dash, radius = a.ring, attacker = a.dragon, from = a.center, to = a.position,
	})
	-- Giants strike with the animated paw or tail. Their planted root stays beside the ring.
	if not a.dragon:GetAttribute("BackHeight") then
		local rest = CFrame.lookAt(a.center, a.center + forward)
		local lunge = math.min(0.18, windup * 0.3)
		local pull = windup - hold - lunge
		local back = rest - forward * 2.5
		if hold > 0 then
			local release = windup - (window + C.Rhythm.HoldAt)
			local stop = release - hold
			tween(root, stop, {CFrame = root.CFrame:Lerp(back, stop / pull)}, Enum.EasingStyle.Linear)
			task.delay(release, function()
				if stopped() or not root.Parent or a.strikeAt ~= at then return end
				tween(root, pull - stop, {CFrame = back}, Enum.EasingStyle.Linear)
			end)
		else
			tween(root, pull, {CFrame = back}, Enum.EasingStyle.Sine)
		end
		task.delay(windup - lunge, function()
			if stopped() or not root.Parent then return end
			if not dash then
				-- the claw lands where the player is now; a walk to the side does not dodge it
				flat = (a.position - a.center) * FLAT
				reach = math.clamp(flat.Magnitude - C.LungeGap, 0, C.LungeMax)
				forward = if flat.Magnitude > 0.1 then flat.Unit else forward
				rest = CFrame.lookAt(a.center, a.center + forward)
			end
			tween(root, lunge, {CFrame = rest + forward * reach}, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
		end)
	end
	task.delay(windup - 0.06, function()
		if stopped() or not root.Parent then return end
		local target = a.position
		if dash then
			-- tail: a low bar whips across the ground in front of the dragon
			local pivot = CFrame.lookAt(a.center + Vector3.yAxis * 1.2, a.center + Vector3.yAxis * 1.2 + forward)
			local length = a.ring + 4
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
				task.delay(0.06 + C.SwipeDelay, tween, slash, 0.22, {Transparency = 1, Size = Vector3.new(0.05, 7, 0.05)})
			end
		end
	end)
	if a.dragon:GetAttribute("BackHeight") then return end
	local rest = CFrame.lookAt(a.center, a.center + forward)
	task.delay(windup + C.SwipeDelay + 0.04, function()
		if root.Parent and not stopped() and a.strikeAt == at then tween(root, 0.25, {CFrame = rest}) end
	end)
end

-- A fireball flies from the dragon's mouth and lands after `windup` seconds.
local function fireball(a: Attempt, target: Vector3, windup: number)
	local flight = math.min(0.55, windup * 0.6)
	task.delay(windup - flight, function()
		local head = a.dragon:FindFirstChild("Head", true)
		if not a.dragon.Parent or not stillActive(a) then return end
		local from = if head and head:IsA("BasePart") then head.Position elseif head and head:IsA("Bone") then head.WorldPosition else a.dragon:GetPivot().Position + Vector3.yAxis * 5
		local ball = effectPart(Vector3.one * 2.4, CFrame.new(from), Color3.fromRGB(255, 70, 0))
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
local function attack(p: Player, a: Attempt, dash: boolean, windup: number, window: number, hold: number, feint: boolean, fooled: boolean): boolean
	local impact = os.clock() + windup
	a.dragon:SetAttribute("ActHold", hold)
	a.dragon:SetAttribute("ActWindow", window)
	act(a.dragon, if dash and (windup >= 1.5 or not a.dragon:GetAttribute("BackHeight")) then "Sweep" else "Swipe", workspace:GetServerTimeNow() + windup, windup)
	glow(a, if dash then DASH_RED else BLUE)
	local cancelled = false
	strike(p, a, dash, windup, window, hold, function() return cancelled or not stillActive(a) end)
	local character = a.character
	if feint then
		local stop = os.clock() + windup * 0.55
		if character then Combat.armTrialSwipe(character, stop, windup, nil) end
		repeat coroutine.yield() until os.clock() >= stop
		cancelled = true
		glow(a, nil)
		act(a.dragon, "Watch")
		showRemote:FireAllClients(p, "Stop")
		if fooled and character and Combat.avoidTrialSwipe(character, stop) then
			tell(p, "Wrong", "It was a fake! Wait.", false)
			return false
		end
		tell(p, "Good", "Fake!", false)
		return true
	end
	local deadline = impact + C.SwipeDelay
	if character then Combat.armTrialSwipe(character, deadline, window + C.SwipeDelay, dash) end
	local wrong = if dash then "Red means Dash!" else "Blue means Block!"
	local seen = 0
	local press: string? = nil
	local function look()
		if not character then return end
		local last, count = Combat.trialPress(character)
		if count > seen and last then
			seen, press = count, last
			tell(p, last, if last == "Early" then "Too early!" elseif last == "Wrong" then wrong else nil, true)
		end
	end
	local shown = false
	while true do
		look()
		-- a good press shows with the blow, it does not wait for late ones
		if press == "Good" and not shown and os.clock() >= impact then
			shown = true
			effect(if dash then Net.FX.Dodge else Net.FX.Parry, a)
		end
		if os.clock() >= deadline then break end
		coroutine.yield()
	end
	glow(a, nil)
	if not character or not Combat.avoidTrialSwipe(character, deadline) then
		-- the last word on the miss is its reason
		if press == "Early" then tell(p, "Early", "Too early!", true)
		elseif press == "Wrong" then tell(p, "Wrong", wrong, true)
		else tell(p, "Late", "Too late!", true) end
		return false
	end
	return true
end

local function fireLimit(a: Attempt): number
	return a.leash - C.FireRadius - C.FireEscape
end

-- Fire circles that burn while the task goes on.
local function burn(p: Player, a: Attempt, count: number, windup: number): () -> boolean
	local points: {Vector3} = {}
	for i = 1, count do
		local offset = if i == 1 then Vector3.zero
			else CFrame.Angles(0, rng:NextNumber(0, 2 * math.pi), 0).LookVector * C.FireRadius * rng:NextNumber(1.3, 1.9)
		local aim = (a.position + offset - a.center) * FLAT
		local limit = fireLimit(a)
		if aim.Magnitude > limit then aim = aim.Unit * limit end
		points[i] = floorAt(a, a.center + aim)
		fireball(a, points[i], windup)
	end
	showRemote:FireAllClients(p, "Fire", {at = workspace:GetServerTimeNow() + windup, lead = windup, points = points})
	local lit = os.clock() + windup
	local burned = false
	-- Sample independently of the task coroutine (it may be waiting for a swipe
	-- or for the player to return). Once clear, stepping back cannot undo it.
	a.sampleFire = function()
		local now = os.clock()
		if now < lit then return end
		for _, point in points do
			if distance(a, point) <= C.FireRadius then
				if now >= lit + C.FireDelay then
					burned = true
					a.sampleFire = nil
				end
				return
			end
		end
		a.sampleFire = nil
	end
	return function(): boolean
		local result = burned
		burned = false
		return result
	end
end

local tasks: {[string]: (Player, Attempt, Task) -> ()} = {}

type Beat = {kind: string, lead: number, hold: number, extra: number}
type Rhythm = {beats: {[string]: any}, patterns: {string}, dash: number?}

-- Draw uniformly from all patterns except the last, including after a miss.
local function chain(rhythm: Rhythm, previous: number): (number, {Beat})
	local index = rng:NextInteger(1, #rhythm.patterns - (if previous > 0 then 1 else 0))
	if previous > 0 and index >= previous then index += 1 end
	local pattern = rhythm.patterns[index]
	local hits: {Beat} = {}
	for i = 1, #pattern do
		local kind = string.sub(pattern, i, i)
		local timing = rhythm.beats[kind]
		if kind == "D" then
			table.insert(hits, {kind = kind, lead = timing[1], hold = 0, extra = 0})
			table.insert(hits, {kind = kind, lead = timing[2], hold = 0, extra = C.Rhythm.DoubleExtra})
		elseif kind == "W" then
			table.insert(hits, {kind = kind, lead = timing[1] + timing[2], hold = timing[2], extra = 0})
		else
			table.insert(hits, {kind = kind, lead = timing, hold = 0, extra = 0})
		end
	end
	return index, hits
end

-- Chains of claw swipes (blue: block) and tail sweeps (red: dash), with an uneven rhythm and feints.
-- A missed hit costs a heart and ends the chain; the chain does not count.
function tasks.Attacks(p, a, t)
	local rhythm: Rhythm = (C.Rhythm :: any)[Dragons[a.index].id]
	local previous = 0
	local done = 0
	while done < t.count do
		progress(p, a, done, t.count)
		if distance(a, a.center) > a.ring then
			say(p, "Come closer to the dragon!")
			coroutine.yield()
			continue
		end
		say(p, if (t.dash or 0) > 0 then "Blue: Block. Red: Dash." else "Block when the ring closes.")
		local clean = true
		local hits: {Beat}
		if a.practice then
			hits = {{kind = "N", lead = t.windup or C.Windup, hold = 0, extra = 0}}
		else
			previous, hits = chain(rhythm, previous)
		end
		for _, beat in hits do
			local windup, kind = beat.lead, beat.kind
			local chance = if a.practice then t.dash else rhythm.dash
			local dash = kind ~= "D" and windup >= C.Rhythm.MinSweep and rng:NextNumber() < (chance or 0)
			local window = (t.window or C.DefenseWindow) + beat.extra
			local plain = kind == "H" or kind == "N"
			if (plain or kind == "W") and rng:NextNumber() < (t.feint or 0) then
				clean = attack(p, a, rng:NextNumber() < 0.5, windup, window, beat.hold, true, t.fooled == true)
				if not clean then break end
				pause(rng:NextNumber(0.3, 0.6))
			end
			local fire = if plain and t.fire and rng:NextNumber() < t.fire then burn(p, a, 1, windup + 0.35) else nil
			clean = attack(p, a, dash, windup, window, beat.hold, false, false)
			if fire then
				local burned = false
				local untilTime = os.clock() + 0.35 + C.FireDelay - C.SwipeDelay + C.Tick
				repeat
					burned = fire() or burned
					coroutine.yield()
				until os.clock() >= untilTime and not a.sampleFire
				if burned and clean then tell(p, "Wrong", "Step out of the fire!", false) end
				clean = clean and not burned
			end
			if not clean then break end
		end
		if clean then done += 1 else hurt(p, a) end
		pause(rng:NextNumber(C.Rest * 0.6, C.Rest))
		if a.practice then return end
	end
	progress(p, a, done, t.count)
end

-- Green: pick up scales while the dragon sleeps. Yellow: it stirs. Red: stand still.
function tasks.Sneak(p, a, t)
	local sleep = t.sleep or {1.8, 3.4}
	local scales: {Part} = {}
	for _, point in arc(a, t.count, 15, 260) do
		table.insert(scales, disc(a, point, 2, GREEN))
	end
	local function collect(seconds: number)
		local untilTime = os.clock() + seconds
		while os.clock() < untilTime and #scales > 0 do
			for i = #scales, 1, -1 do
				if distance(a, scales[i].Position) <= 3 then
					scales[i].Transparency = 1
					table.remove(scales, i)
				end
			end
			progress(p, a, t.count - #scales, t.count)
			coroutine.yield()
		end
		-- in practice the one scale may be taken early; still show what waking looks like
		if a.practice then pause(math.max(0, untilTime - os.clock())) end
	end
	say(p, "Take the green scales. Freeze on red.")
	while #scales > 0 or a.practice do
		act(a.dragon, "Sleep")
		glow(a, GREEN)
		p:SetAttribute("TrialCue", "Go")
		collect(rng:NextNumber(sleep[1], sleep[2]))
		if #scales == 0 and not a.practice then break end
		glow(a, YELLOW)
		p:SetAttribute("TrialCue", "Stir")
		collect(C.StirTime)
		if #scales == 0 and not a.practice then break end
		act(a.dragon, "Watch")
		glow(a, RED)
		p:SetAttribute("TrialCue", "Freeze")
		pause(t.grace or C.FreezeGrace)
		local still = a.position
		local calm = os.clock() + rng:NextNumber(0.9, 2.4)
		while os.clock() < calm do
			coroutine.yield()
			if distance(a, still) > C.FreezeSlack then
				hurt(p, a, "You moved! Red means freeze.")
				break
			end
		end
		glow(a, nil)
		if a.practice then
			if #scales > 0 and not a.missed then hurt(p, a, "Take the green scale!") end
			break
		end
	end
	for _, scale in scales do scale.Transparency = 1 end
	glow(a, nil)
	p:SetAttribute("TrialCue", nil)
end

-- Fire lands where the player stood, wave after wave, faster each time. Keep moving.
function tasks.Fire(p, a, t)
	local windup = t.windup or C.Windup
	for i = 1, t.count do
		-- The outer lane is an escape route, not a place to wait out every wave.
		while distance(a, a.center) > fireLimit(a) do
			say(p, "Come closer to the dragon!")
			coroutine.yield()
		end
		say(p, "Leave the circles before they fill.")
		progress(p, a, i - 1, t.count)
		local time = if a.practice then windup else windup * (1.15 - 0.3 * (i / t.count))
		face(a)
		act(a.dragon, "Breath", workspace:GetServerTimeNow() + time, time)
		p:SetAttribute("TrialCue", "Run")
		local fire = burn(p, a, 1 + (t.extra or 0), time)
		local untilTime = os.clock() + time + C.FireDelay + 0.1
		local burned = false
		repeat
			coroutine.yield()
			burned = fire() or burned
		until os.clock() >= untilTime
		p:SetAttribute("TrialCue", nil)
		if burned then hurt(p, a, "Too slow! Leave the circle.") elseif a.practice then tell(p, "Good", "Just like that!", false) end
		pause(rng:NextNumber(0.3, 0.6))
	end
	progress(p, a, t.count, t.count)
end

type Stone = {base: Part, beam: Part, number: TextLabel}

local function newStone(a: Attempt, point: Vector3): Stone
	local base = disc(a, point, 3, C.StoneDim)
	local beam = Instance.new("Part")
	beam.Name = "Beam"
	beam.Shape = Enum.PartType.Cylinder
	beam.Size = Vector3.new(40, 2.6, 2.6)
	beam.CFrame = CFrame.new(base.Position + Vector3.yAxis * 20) * CFrame.Angles(0, 0, math.rad(90))
	beam.Anchored, beam.CanCollide, beam.CanQuery, beam.CanTouch, beam.CastShadow = true, false, false, false, false
	beam.Material = Enum.Material.Neon
	beam.Transparency = 1
	beam.Parent = workspace
	table.insert(a.props, beam)
	local gui = Instance.new("BillboardGui")
	gui.Size = UDim2.fromScale(6, 6)
	gui.StudsOffsetWorldSpace = Vector3.new(0, 6, 0)
	gui.AlwaysOnTop = true
	gui.Parent = base
	local number = Instance.new("TextLabel")
	number.Size = UDim2.fromScale(1, 1)
	number.BackgroundTransparency = 1
	number.Font = Enum.Font.GothamBlack
	number.TextScaled = true
	number.TextColor3 = WHITE
	number.TextStrokeTransparency = 0
	number.Text = ""
	number.Parent = gui
	return {base = base, beam = beam, number = number}
end

-- color nil = dark again
local function shine(stone: Stone, color: Color3?, text: string?)
	stone.base.Color = color or C.StoneDim
	stone.beam.Color = color or C.StoneDim
	stone.beam.Transparency = if color then 0.45 else 1
	stone.number.Text = text or ""
end

-- The stones light up in an order. Walk over them in the same order.
function tasks.Stones(p, a, t)
	local stones: {Stone} = {}
	for i, point in arc(a, 5, 16, 200) do stones[i] = newStone(a, point) end
	local order: {number} = {}
	for i = 1, t.count do
		repeat order[i] = rng:NextInteger(1, #stones) until order[i] ~= order[i - 1]
	end
	local solved = false
	while not solved do
		say(p, "Remember the order.")
		progress(p, a, 0, t.count)
		p:SetAttribute("TrialCue", "Watch")
		pause(0.9)
		for i, index in order do
			shine(stones[index], C.StoneBright, tostring(i))
			pause(C.StoneShow)
			shine(stones[index], nil)
			pause(C.StoneGap)
		end
		p:SetAttribute("TrialCue", "Walk")
		say(p, "Stand on the stones in that order.")
		local step = 1
		local fire: (() -> boolean)? = nil
		local nextFire = os.clock() + 1.5
		local standing: number? = nil
		local touching: number? = nil
		local since = 0
		for index, stone in stones do
			if distance(a, stone.base.Position) <= 3 then standing = index end
		end
		-- Already on the first stone of the order: let it count, or waiting there never would.
		if standing == order[1] then standing = nil end
		while true do
			progress(p, a, step - 1, t.count)
			coroutine.yield()
			if t.fire and os.clock() >= nextFire then
				nextFire = os.clock() + rng:NextNumber(C.StoneFire + 0.8, C.StoneFire + 2)
				act(a.dragon, "Breath", workspace:GetServerTimeNow() + C.StoneFire, C.StoneFire)
				face(a)
				fire = burn(p, a, 1, C.StoneFire)
			end
			if fire and fire() then hurt(p, a, "Step out of the fire!") end
			local on: number? = nil
			for index, stone in stones do
				if distance(a, stone.base.Position) <= 3 then on = index end
			end
			-- Running across a stone (away from fire) does not count, stopping on it does.
			if on ~= touching then touching, since = on, os.clock() end
			if on and on ~= standing and os.clock() - since < C.StoneHold then continue end
			-- A done stone stays green with its number, but one that comes again goes dark when the player leaves it.
			if on ~= standing and standing and table.find(order, standing, step) then shine(stones[standing], nil) end
			if on and on ~= standing then
				if on == order[step] then
					shine(stones[on], GREEN, tostring(step))
					step += 1
				else
					shine(stones[on], RED, "X")
					hurt(p, a, "Wrong stone! Watch again.")
					pause(0.8)
					break
				end
			end
			standing = on
			if step > t.count then solved = true break end
		end
		if solved then
			progress(p, a, t.count, t.count)
			pause(0.4)
		end
		for _, stone in stones do shine(stone, nil) end
		if a.practice then break end
	end
	p:SetAttribute("TrialCue", nil)
	for _, stone in stones do
		stone.base:Destroy()
		stone.beam:Destroy()
	end
end

local function card(p: Player, key: string)
	say(p, C.Cards[key].text)
	p:SetAttribute("TrialCard", key)
	pause(C.CardTime)
	p:SetAttribute("TrialCard", nil)
end

-- One practice entry, again until it went right once, at most PracticeTries times.
local function practise(p: Player, a: Attempt, entry: Task)
	for try = 1, C.PracticeTries do
		a.missed = nil
		tasks[entry.kind](p, a, entry)
		glow(a, nil)
		local missed = a.missed
		if not missed then return end
		-- first let the player read what went wrong
		pause(math.max(0, missed + C.PracticeReason - os.clock()))
		if try < C.PracticeTries then
			p:SetAttribute("TrialCue", "Again")
			pause(C.PracticeAgain)
			p:SetAttribute("TrialCue", nil)
		end
	end
end

-- Card and practice for everything in this task that the player has not met in this attempt.
local function teach(p: Player, a: Attempt, t: Task, known: {[string]: boolean})
	local key = t.kind
	if t.kind == "Attacks" and (t.dash or 0) > 0 then key = "AttacksDash" end
	if t.kind == "Stones" and t.fire then
		-- the plain stones first, if this trial did not have them yet
		if not known.Stones then teach(p, a, {kind = "Stones", count = 2}, known) end
		key = "StonesFire"
	end
	local lessons = {key}
	if t.fooled then table.insert(lessons, "Feint") end
	for _, lesson in lessons do
		if known[lesson] then continue end
		known[lesson] = true
		card(p, lesson)
		local practice = C.Practice[lesson]
		if practice then
			a.practice = true
			p:SetAttribute("TrialPractice", true)
			for _, entry in practice do
				practise(p, a, entry)
			end
			a.practice = false
			p:SetAttribute("TrialPractice", nil)
			pause(0.4)
		end
	end
end

local function begin(p: Player, a: Attempt)
	local trial = (C.Trials :: any)[Dragons[a.index].id]
	p:SetAttribute("TrialHearts", a.hearts)
	p:SetAttribute("TrialWarning", false)
	a.phase = "Run"
	showRemote:FireClient(p, p, "Boundary", {center = a.center, leash = a.leash})
	if D.Fields[Dragons[a.index].id].back then p:SetAttribute("TrialView", a.home.Position) end
	a.run = coroutine.create(function()
		act(a.dragon, "Roar", workspace:GetServerTimeNow() + 0.6, 0.6)
		say(p, trial.title)
		pause(1.8)
		local known: {[string]: boolean} = {}
		for _, entry: Task in trial.tasks do
			p:SetAttribute("TrialDone", nil)
			p:SetAttribute("TrialGoal", nil)
			teach(p, a, entry, known)
			progress(p, a, 0, entry.count)
			a.realStarted = true
			say(p, "Now for real!")
			p:SetAttribute("TrialCue", "Real")
			pause(1.1)
			p:SetAttribute("TrialCue", nil)
			tasks[entry.kind](p, a, entry)
			glow(a, nil)
			tell(p, "Good", "Well done!", false)
			pause(1.2)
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
	local away = distance(a, a.center)
	if a.sampleFire then a.sampleFire() end
	if a.phase == "Run" or a.phase == "Bond" then
		-- Use the same horizontal plane as the fire marks. Suspend the task
		-- outside so a timeout cannot stack with an attack or advance a wave.
		if distance(a, a.center) > a.leash then
			a.holding = nil
			p:SetAttribute("BondReady", false)
			local now = workspace:GetServerTimeNow()
			local deadline = a.returnAt
			if not deadline or now >= deadline then
				if deadline then
					if a.practice then
						-- Only the introductory lesson permits a free withdrawal.
						-- Later lessons retain the long grace period, but abandoning
						-- an ongoing trial must go through the usual quest restart.
						if a.realStarted then return "Fail" end
						Trial.clear(p)
						return nil
					end
					a.hearts -= 1
					p:SetAttribute("TrialHearts", a.hearts)
					if a.hearts <= 0 then return "Fail" end
				end
				a.returnAt = now + (if a.practice then C.PracticeReturnSeconds else C.ReturnSeconds)
				p:SetAttribute("TrialReturnAt", a.returnAt)
			end
			return nil
		elseif a.returnAt then
			a.returnAt = nil
			p:SetAttribute("TrialReturnAt", nil)
		end
	end
	if a.phase == "Approach" then
		if away > a.ring then
			if os.clock() - a.picked > C.ApproachTimeout then Trial.clear(p) end
			return nil
		end
		if not a.landAt then
			local flat = (position - a.center) * FLAT
			local goal = if a.dragon:GetAttribute("BackHeight") then a.home elseif flat.Magnitude > 1 then CFrame.lookAt(a.center, a.center + flat) else a.home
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
		if away > a.ring then
			a.phase = "Approach"
			p:SetAttribute("TrialWarning", false)
		end
	elseif a.phase == "Ready" then
		begin(p, a)
	elseif a.phase == "Run" then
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
		local close = away <= a.ring
		p:SetAttribute("BondReady", close)
		p:SetAttribute("QuestText", if close then "Hold to bond with your dragon" else "Move closer to your dragon")
		if not close then a.holding = nil end
		if a.holding and os.clock() - a.holding >= C.BondSeconds then
			Dragon.giveDragon(p, Dragons[a.index].id)
			if a.dragon:GetAttribute("BackHeight") then
				wild[a.index] = nil
				a.dragon:Destroy() -- leave room for the ridden model
				local index = a.index
				task.delay(C.WildReturn, function()
					local spot = World.getMarker("DragonSpot" .. index)
					if spot and not busy[index] and not wild[index] then
						wild[index] = Dragon.spawnWild(Dragons[index].id, spot)
						refreshLabels()
					end
				end)
			end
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
		local here = spot ~= nil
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
	showRemote.Parent = game:GetService("ReplicatedStorage")
	World.whenReady()
	roll()
	task.spawn(function()
		while task.wait(C.DragonRoll) do roll() end
	end)
end

return Trial
