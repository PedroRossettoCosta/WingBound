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
local Net = require(Shared.Modules.Net)
local Dragon = require(script.Parent.DragonService)
local World = require(script.Parent.WorldService)
local Combat = require(script.Parent.CombatService)

local Trial = {}
type Task = {kind: string, count: number, windup: number?, dash: number?, extra: number?}
type Attempt = {
	index: number, home: CFrame, center: Vector3, dragon: Model, hearts: number, phase: string,
	position: Vector3, character: Model?, run: thread?, holding: number?, picked: number,
	failed: boolean, props: {Instance}, glow: Highlight,
}
local WHITE = Color3.fromRGB(255, 255, 255)
local ORANGE = Color3.fromRGB(255, 150, 0)
local FLAT = Vector3.new(1, 0, 1)

local active: {[Player]: Attempt} = {}
local wild: {[number]: Model} = {}
local busy: {[number]: Player} = {}
local rng = Random.new()
local labels = "[]"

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

function Trial.clear(p: Player)
	local a = active[p]
	if a then
		if a.run and coroutine.status(a.run) == "suspended" then coroutine.close(a.run) end
		for _, prop in a.props do prop:Destroy() end
		a.glow:Destroy()
		if a.dragon.Parent then
			act(a.dragon, nil)
			a.dragon:PivotTo(a.home)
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
		highlight.FillTransparency = 0.6
		highlight.DepthMode = Enum.HighlightDepthMode.Occluded
		highlight.Parent = dragon
		busy[value] = p
		active[p] = {
			index = value, home = home, center = home.Position, dragon = dragon, phase = "Approach",
			hearts = (C.Trials :: any)[Dragons[value].id].hearts, position = position, character = nil,
			run = nil, holding = nil, picked = os.clock(), failed = false, props = {}, glow = highlight,
		}
		refreshLabels()
		p:SetAttribute("TrialChoosing", false)
		p:SetAttribute("QuestTarget", home.Position)
		p:SetAttribute("QuestText", "Reach the " .. Dragons[value].id .. " dragon.")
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

local function attack(p: Player, a: Attempt, dash: boolean, windup: number)
	while distance(a, a.center) > C.TrialRadius do
		say(p, a, "Come closer to the dragon!")
		coroutine.yield()
	end
	local impact = os.clock() + windup
	local shown = workspace:GetServerTimeNow() + windup
	face(a)
	act(a.dragon, if dash then "Sweep" else "Swipe", shown, windup)
	glow(a, if dash then ORANGE else WHITE)
	local deadline = impact + C.SwipeDelay
	if a.character then Combat.armTrialSwipe(a.character, deadline, C.DefenseWindow, dash) end
	p:SetAttribute("SwipeDash", dash)
	p:SetAttribute("SwipeAt", shown)
	repeat coroutine.yield() until os.clock() >= deadline
	p:SetAttribute("SwipeAt", nil)
	glow(a, nil)
	if a.character and Combat.avoidTrialSwipe(a.character, deadline) then
		effect(if dash then Net.FX.Dodge else Net.FX.Parry, a)
	else
		hurt(p, a)
	end
end

local tasks: {[string]: (Player, Attempt, Task) -> ()} = {}

-- Claw swipes (white: block or dash) mixed with tail sweeps (orange: dash only).
function tasks.Attacks(p, a, t)
	local dashes: {boolean} = {}
	for i = 1, t.count do dashes[i] = i <= math.round(t.count * (t.dash or 0)) end
	rng:Shuffle(dashes)
	for i, dash in dashes do
		say(p, a, string.format("%s  %d/%d", if (t.dash or 0) > 0 then "White glow: block. Orange glow: dash!" else "Block when it swipes!", i, t.count))
		attack(p, a, dash, t.windup or C.Windup)
		pause(rng:NextNumber(C.Rest * 0.5, C.Rest))
	end
end

-- Pick up scales while the dragon sleeps, stand still while it watches.
function tasks.Sneak(p, a, t)
	local scales: {Part} = {}
	for _, point in arc(a, t.count, 13, 200) do
		local part = disc(a, point, 1.6, Color3.fromRGB(120, 255, 190))
		table.insert(scales, part)
	end
	local function collect()
		for i = #scales, 1, -1 do
			if distance(a, scales[i].Position) <= 3.5 then
				scales[i].Transparency = 1
				table.remove(scales, i)
			end
		end
		say(p, a, string.format("Pick up the scales while it sleeps. Freeze when it wakes!  %d/%d", t.count - #scales, t.count))
	end
	while #scales > 0 do
		act(a.dragon, "Sleep")
		p:SetAttribute("TrialCue", nil)
		local wake = os.clock() + rng:NextNumber(1.8, 3.4)
		while os.clock() < wake and #scales > 0 do
			collect()
			coroutine.yield()
		end
		if #scales == 0 then break end
		act(a.dragon, "Watch")
		glow(a, ORANGE)
		p:SetAttribute("TrialCue", "FREEZE!")
		pause(C.FreezeGrace)
		local still = a.position
		local calm = os.clock() + rng:NextNumber(1.2, 2.2)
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

-- Fire lands where the player stood. Leave the circle in time.
function tasks.Fire(p, a, t)
	local windup = t.windup or C.Windup
	for i = 1, t.count do
		say(p, a, string.format("Run out of the fire circles!  %d/%d", i, t.count))
		local circles = {disc(a, a.position, C.FireRadius, ORANGE)}
		for _ = 1, t.extra or 0 do
			local offset = CFrame.Angles(0, rng:NextNumber(0, 2 * math.pi), 0).LookVector * C.FireRadius * 1.6
			table.insert(circles, disc(a, a.position + offset, C.FireRadius, ORANGE))
		end
		for _, circle in circles do circle.Transparency = 0.65 end
		face(a)
		act(a.dragon, "Breath", workspace:GetServerTimeNow() + windup, windup)
		p:SetAttribute("TrialCue", "RUN!")
		pause(windup + C.FireDelay)
		p:SetAttribute("TrialCue", nil)
		local burned = false
		for _, circle in circles do
			circle.Transparency = 0.2
			local fire = Instance.new("Fire")
			fire.Size, fire.Heat = 16, 12
			fire.Parent = circle
			burned = burned or distance(a, circle.Position) <= C.FireRadius
		end
		if burned then hurt(p, a) end
		pause(0.5)
		for _, circle in circles do circle:Destroy() end
		pause(0.4)
	end
end

-- The stones light up in an order. Walk over them in the same order.
function tasks.Stones(p, a, t)
	local dim, bright = Color3.fromRGB(70, 90, 120), Color3.fromRGB(150, 230, 255)
	local stones: {Part} = {}
	for i, point in arc(a, 4, 15, 150) do stones[i] = disc(a, point, 3, dim) end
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
			pause(0.7)
			stones[index].Color = dim
			pause(0.25)
		end
		p:SetAttribute("TrialCue", nil)
		local step = 1
		local standing: number? = nil
		for index, stone in stones do
			if distance(a, stone.Position) <= 3 then standing = index end
		end
		while true do
			say(p, a, string.format("Walk over the stones in the same order  %d/%d", step - 1, t.count))
			coroutine.yield()
			local on: number? = nil
			for index, stone in stones do
				if distance(a, stone.Position) <= 3 then on = index end
			end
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
		a.phase = "Warning"
		p:SetAttribute("TrialWarning", true)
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
