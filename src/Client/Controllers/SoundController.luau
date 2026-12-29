--!strict
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local SoundService = game:GetService("SoundService")
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local S = require(Shared:WaitForChild("ConfigSound"))
local FX = require(script.Parent:WaitForChild("FXController"))
local Net = require(Shared:WaitForChild("Modules"):WaitForChild("Net"))
local Rig = require(Shared:WaitForChild("Modules"):WaitForChild("DragonRig"))
local Tags = game:GetService("CollectionService")
local World = require(Shared:WaitForChild("ConfigWorld"))
local player = Players.LocalPlayer
local SoundController = {}
local groups: {[string]: number} = table.clone(S.Groups)
local cues: {[string]: S.Cue} = S.Cues :: any
local rng = Random.new()
local folder = Instance.new("Folder")
folder.Name = "WB_Audio"
local output = Instance.new("AudioDeviceOutput")
output.Parent = folder
local warm: {[string]: AudioPlayer} = {}
local last: {[string]: string} = {}
local heavyBand = 0
local generation = 0
local duckUntil = 0
type Source = Instance | Vector3

local function load(id: string): AudioPlayer?
	if not id:match("^%d+$") then return nil end
	local audio = Instance.new("AudioPlayer")
	audio.AutoLoad = true
	audio.Parent = folder
	if not pcall(function() audio.Asset = "rbxassetid://" .. id end) then
		audio:Destroy()
		return nil
	end
	return audio
end

local function wire(target: Instance): Wire
	local link = Instance.new("Wire")
	link.TargetInstance = target
	link.Parent = folder
	return link
end

type Slot = {point: Attachment, emitter: AudioEmitter, link: Wire, spare: AudioPlayer,
	audio: AudioPlayer?, source: Source?, cue: S.Cue?, boost: number}
local slots: {Slot} = {}

local function position(source: Source?): Vector3?
	if typeof(source) == "Vector3" then return source end
	if not source or not source:IsDescendantOf(workspace) then return nil end
	if source:IsA("BasePart") then return source.Position end
	if source:IsA("Model") then return source:GetPivot().Position end
	return nil
end

local function gain(cue: S.Cue): number
	return cue.volume * groups[cue.group or "Effects"]
end

local function level(cue: S.Cue, pos: Vector3?): number
	local camera = workspace.CurrentCamera
	if not pos or not camera then return gain(cue) end
	local distance = (camera.CFrame.Position - pos).Magnitude
	return gain(cue) * math.clamp((S.Far - distance) / (S.Far - S.Near), 0, 1)
end

local function release(slot: Slot)
	if slot.audio then slot.audio:Stop() end
	slot.link.SourceInstance = nil
	slot.audio, slot.source, slot.cue = nil, nil, nil
end

local function reserve(volume: number): Slot?
	local quietest: Slot? = nil
	for _, slot in slots do
		if not slot.audio or not slot.audio.IsPlaying or not slot.cue then return slot end
		local score = level(slot.cue, if slot.source then slot.point.WorldPosition else nil)
		if score < volume then quietest, volume = slot, score end
	end
	return quietest
end

local function play(name: string, source: Source?, contact: number?)
	local cue = cues[name]
	local pos = position(source)
	if (source and not pos) or level(cue, pos) <= 0 then return end
	local options: {string} = {}
	for _, id in cue.ids do
		local audio = warm[id]
		if audio and audio.IsReady and audio.TimeLength > 0 then table.insert(options, id) end
	end
	if #options == 0 then return end
	local function choose(): string
		local index = rng:NextInteger(1, #options)
		if options[index] == last[name] then index = index % #options + 1 end
		return options[index]
	end
	local id = choose()
	local band = S.Pitch
	if name == "HeavyHit" then
		heavyBand = heavyBand % #S.HeavyPitchBands + 1
		band = S.HeavyPitchBands[heavyBand]
	end
	local pitch = (cue.pitch or 1) * rng:NextNumber(band.Min, band.Max)
	local token = generation
	local function start()
		if token ~= generation then return end
		local here = position(source)
		if source and not here then return end
		local volume = level(cue, here)
		if volume <= 0 then return end
		local slot = reserve(volume)
		if not slot then return end
		-- Another swing can start while this one is waiting for its cue.
		if last[name] == id and #options > 1 then id = choose() end
		local audio = warm[id]
		local offset = if contact then math.max(0, audio.TimeLength - (contact - workspace:GetServerTimeNow()) * pitch) else S.Skip[id] or 0
		if offset >= audio.TimeLength or not audio.IsReady then return end
		release(slot)
		-- Overlapping copies use the slot's own reusable player.
		if not audio.IsPlaying then
			for _, old in slots do
				if old.audio == audio then release(old) end
			end
		else
			slot.spare.Asset = audio.Asset
			audio = slot.spare
		end
		if here then slot.point.WorldPosition = here end
		slot.link.TargetInstance = if here then slot.emitter else output
		slot.link.SourceInstance = audio
		slot.audio, slot.source, slot.cue, slot.boost = audio, source, cue, S.Gain[id] or 1
		audio.Volume, audio.PlaybackSpeed, audio.TimePosition = gain(cue) * slot.boost, pitch, offset
		audio:Play()
		last[name] = id
	end
	local delay = if contact then contact - workspace:GetServerTimeNow() - warm[id].TimeLength / pitch else 0
	local function safeStart() pcall(start) end
	if delay > 0 then task.delay(delay, safeStart) else safeStart() end
end

-- For other controllers: a cue at a place, a part or a model.
function SoundController.play(name: string, source: Source?)
	play(name, source)
end

local function duck(source: Instance)
	local pos = position(source)
	if pos and level(cues.HeavyHit, pos) > 0 then duckUntil = os.clock() + S.DuckSeconds end
end

-- Areas sharing one asset also share one playhead.
local wind: {[string]: {audio: AudioPlayer, weight: number}} = {}
local function area(pos: Vector3): string?
	local b, w = World.Bridge, World.Woods
	if pos.X >= b.CORRIDOR_MIN_X and pos.X <= b.CORRIDOR_MAX_X
		and pos.Z >= b.CORRIDOR_MIN_Z and pos.Z <= b.CORRIDOR_MAX_Z then return S.Wind.Bridge end
	if pos.X >= w.MIN_X and pos.X <= w.MAX_X and pos.Z >= w.MIN_Z and pos.Z <= w.MAX_Z then
		return S.Wind.Woods
	end
	if (pos - World.Outpost.COURTYARD_CENTER).Magnitude <= S.OutpostRadius then return S.Wind.Outpost end
	local c = World.College
	if math.abs(pos.X) <= c.WALL_HALF_X and pos.Z <= c.WALL_SOUTH_Z and pos.Z >= c.WALL_NORTH_Z then return S.Wind.Yard end
	return nil
end

local rainId = cues.RainLoop.ids[1]
local raining = false

function SoundController.setRain(on: boolean)
	raining = on
end

local function updateWind(dt: number)
	local pos = position(player.Character)
	local active = if pos then area(pos) else nil
	local db = S.WindDb + (if os.clock() < duckUntil then S.DuckDb else 0)
	local mix = groups.Ambience * 10 ^ (db / 20)
	for id, loop in wind do
		local audio = loop.audio
		local delta = if id == active or (id == rainId and raining) then dt else -dt
		loop.weight = math.clamp(loop.weight + delta / S.Crossfade, 0, 1)
		if loop.weight > 0 and audio.IsReady then
			audio.Volume = loop.weight * (if id == rainId then gain(cues.RainLoop) else mix * (S.Gain[id] or 1))
			if not audio.IsPlaying then pcall(function() audio:Play() end) end
		elseif audio.IsPlaying then
			audio:Stop()
		end
	end
end

local function startWind()
	local ambience: {[string]: string} = {}
	for zone, id in S.Wind do ambience[zone] = id end
	ambience.Rain = rainId
	for _, id in ambience do
		if wind[id] then continue end
		local audio = load(id)
		if audio then
			audio.Looping = true
			audio.Volume = 0
			local link = wire(output)
			link.SourceInstance = audio
			wind[id] = {audio = audio, weight = 0}
		end
	end
end

-- Observe the final animated soles after simulation, including remote rigs.
local SOFT = {[Enum.Material.Grass] = true, [Enum.Material.LeafyGrass] = true, [Enum.Material.Ground] = true,
	[Enum.Material.Mud] = true, [Enum.Material.Snow] = true, [Enum.Material.Sand] = true}
type Feet = {left: boolean, right: boolean, airborne: number?}
local feet: {[Instance]: Feet} = setmetatable({}, {__mode = "k"}) :: any
local beats: {[Instance]: number} = setmetatable({}, {__mode = "k"}) :: any
local function movement(model: Instance, now: number)
	local root = model:FindFirstChild("HumanoidRootPart")
	local hum = model:FindFirstChildOfClass("Humanoid")
	if not root or not root:IsA("BasePart") or not hum or hum.Health <= 0
		or level(cues.Run, root.Position) <= 0 then
		feet[model] = nil
		return
	end
	local state: Feet = feet[model] or {left = false, right = false}
	feet[model] = state
	if hum.FloorMaterial == Enum.Material.Air then
		state.airborne = state.airborne or now
		state.left, state.right = false, false
		return
	end
	if state.airborne then
		if now - state.airborne >= S.MinAirTime then play("Land", root) end
		state.airborne = nil
	end
	local left, right = model:FindFirstChild("LeftFoot"), model:FindFirstChild("RightFoot")
	if not left or not left:IsA("BasePart") or not right or not right:IsA("BasePart") then return end
	local speed = (root.AssemblyLinearVelocity * Vector3.new(1, 0, 1)).Magnitude
	if speed < S.MinStepSpeed then
		state.left, state.right = false, false
		return
	end
	local style = (if speed > Config.Movement.WALK_SPEED + S.MinStepSpeed then "Run" else "Walk")
		.. (if SOFT[hum.FloorMaterial] then "Soft" else "")
	local dy = left.Position.Y - right.Position.Y
	if state.left and dy <= S.FootDown then
		state.left = false
		play(style, left)
	elseif state.right and -dy <= S.FootDown then
		state.right = false
		play(style, right)
	end
	if dy >= S.FootLift then state.left = true end
	if -dy >= S.FootLift then state.right = true end
end

local function configured(name: string): boolean
	for _, id in cues[name].ids do
		if warm[id] then return true end
	end
	return false
end

-- A trial dragon's strikes are announced ahead of time (ActAt = server time of the hit).
local acts: {[Instance]: number} = setmetatable({}, {__mode = "k"}) :: any
local function dragonAct(dragon: Instance, now: number)
	local at = dragon:GetAttribute("ActAt")
	local names = S.Acts[tostring(dragon:GetAttribute("Act"))]
	if typeof(at) ~= "number" or acts[dragon] == at or now < at - S.ActLead then return end
	acts[dragon] = at
	if not names or now > at + 0.3 then return end
	for _, name in names do play(name, dragon) end
end

local function updateMotion()
	local now = workspace:GetServerTimeNow()
	if configured("Walk") or configured("WalkSoft") or configured("Land") then
		for _, other in Players:GetPlayers() do
			if other.Character and not other:GetAttribute("Mounted") then movement(other.Character, now) end
		end
		for _, npc in Tags:GetTagged("CombatNPC") do movement(npc, now) end
	end
	for _, dragon in Tags:GetTagged("WingDragon") do
		dragonAct(dragon, now)
		if dragon:GetAttribute("Airborne") then
			local beat = Rig.beats(dragon)
			if not beat and not dragon:GetAttribute("SkyAt") then
				-- Legacy rides have no phase counter. A wild glide is silent.
				local rate = if dragon:GetAttribute("HasDragonBones") then S.BoneBeat else S.MotorBeat
				beat = math.floor((now * rate - math.pi / 2) / (2 * math.pi))
			end
			if beat and beats[dragon] ~= beat then
				if beats[dragon] ~= nil then play("Wing", dragon) end
				beats[dragon] = beat
			end
		else
			beats[dragon] = nil
		end
	end
end

local function bindInterface()
	local gui = player:WaitForChild("PlayerGui")
	local buttons: {[Instance]: RBXScriptConnection} = {}
	local function watch(child: Instance)
		if child:IsA("GuiButton") and not buttons[child] then
			buttons[child] = child.Activated:Connect(function() play("Click", nil) end)
		end
	end
	gui.DescendantAdded:Connect(watch)
	gui.DescendantRemoving:Connect(function(child)
		if buttons[child] then
			buttons[child]:Disconnect()
			buttons[child] = nil
		end
	end)
	for _, child in gui:GetDescendants() do watch(child) end
	local previous = player:GetAttribute("QuestStep")
	player:GetAttributeChangedSignal("QuestStep"):Connect(function()
		local step = player:GetAttribute("QuestStep")
		if previous and step and step ~= previous then
			play(if previous == "Trial" and step == "Fly" then "Bond" else "Quest", nil)
		end
		previous = step
	end)
end

local function onCue(kind: string, a: Instance?, b: Instance?, extra: any)
	if not a then return end
	if kind == "Danger" then
		play("Danger", nil)
	elseif kind == Net.FX.Windup then
		local def = (Config.Attacks :: any)[extra.attack]
		if def then
			local heavy = def.unparryable or string.find(extra.attack, "Heavy")
			play(if heavy then "HeavySwing" else "Swing", a, extra.t + def.windup)
		end
	elseif kind == Net.FX.Hit then
		if b and b:FindFirstChild("WB_Sword") and not string.find(extra.attack, "Fist") then
			play("BladeHit", a)
			play("BladeWet", a)
			play(if extra.strong then "BladeRipHeavy" else "BladeRip", a)
			if extra.strong then
				play("HeavyLayer", a)
				duck(a)
			end
		elseif extra.strong then
			play("HeavyHit", a)
			play("HeavyLayer", a)
			duck(a)
		else
			play("LightHit", a)
		end
		play("Hurt", a)
		if extra.down then
			local token = generation
			task.delay(Config.Impact.HeavyStop + Config.Impact.FallTime, function()
				if generation == token then play("Fall", a) end
			end)
		end
	elseif kind == Net.FX.Parry then
		duck(a)
		play("Parry", a)
		play("ParryClick", a)
		play("Ring", a)
	elseif kind == Net.FX.Block then
		play("Block", a)
	elseif kind == Net.FX.PostureBreak then
		play("PostureBreak", a)
	elseif kind == Net.FX.Dash then
		-- Escape is followed by Dash on the same frame.
		play("Dash", a)
	end
end

function SoundController.setVolume(group: string, volume: number)
	if groups[group] then groups[group] = math.clamp(volume, 0, 1) end
end

function SoundController:Start()
	-- The listener (SoundService.DefaultListenerLocation = Camera) is saved in the place: scripts may not write it.
	folder.Parent = SoundService
	for _, cue in cues do
		for _, id in cue.ids do
			if not warm[id] then warm[id] = load(id) end
		end
	end
	for _ = 1, S.MaxShots do
		local point = Instance.new("Attachment")
		point.Parent = workspace.Terrain
		local emitter = Instance.new("AudioEmitter")
		emitter:SetDistanceAttenuation({[S.Near] = 1, [S.Far] = 0})
		emitter.Parent = point
		local spare = Instance.new("AudioPlayer")
		spare.Parent = folder
		table.insert(slots, {point = point, emitter = emitter, link = wire(emitter), spare = spare, boost = 1})
	end
	startWind()
	FX.SoundCue:Connect(onCue)
	player.CharacterRemoving:Connect(function()
		generation += 1
		raining = false
		duckUntil = 0
		table.clear(feet)
		table.clear(beats)
		for _, loop in wind do
			loop.weight = 0
			loop.audio:Stop()
		end
		for _, slot in slots do release(slot) end
	end)
	RunService.Heartbeat:Connect(function(dt)
		updateWind(dt)
		updateMotion()
		for _, slot in slots do
			local audio, cue = slot.audio, slot.cue
			if audio and cue then
				local pos = position(slot.source)
				if not audio.IsPlaying or (slot.source and not pos) then
					release(slot)
				else
					if pos then slot.point.WorldPosition = pos end
					audio.Volume = gain(cue) * slot.boost
				end
			end
		end
	end)
	bindInterface()
	local dragonInput = Shared:WaitForChild("DragonInput") :: RemoteEvent
	dragonInput.OnClientEvent:Connect(function(origin: Vector3)
		if typeof(origin) == "Vector3" then play("Breath", origin) end
	end)
end

return SoundController
