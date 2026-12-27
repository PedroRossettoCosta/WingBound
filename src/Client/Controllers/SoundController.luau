--!strict
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local SoundService = game:GetService("SoundService")
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local S = require(Shared:WaitForChild("ConfigSound"))
local FX = require(script.Parent:WaitForChild("FXController"))
local Net = require(Shared:WaitForChild("Modules"):WaitForChild("Net"))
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
local generation = 0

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
	audio: AudioPlayer?, source: Instance?, cue: S.Cue?}
local slots: {Slot} = {}

local function position(source: Instance?): Vector3?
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

local function play(name: string, source: Instance?, contact: number?)
	local cue = cues[name]
	local pos = position(source)
	if (source and not pos) or level(cue, pos) <= 0 then return end
	local options = {}
	for _, id in cue.ids do
		local audio = warm[id]
		if audio and audio.IsReady and audio.TimeLength > 0 then table.insert(options, id) end
	end
	if #options == 0 then return end
	local previous = table.find(options, last[name])
	if #options > 1 and previous then table.remove(options, previous) end
	local id = options[rng:NextInteger(1, #options)]
	local pitch = (cue.pitch or 1) * rng:NextNumber(S.Pitch.Min, S.Pitch.Max)
	local token = generation
	local function start()
		if token ~= generation then return end
		local here = position(source)
		if source and not here then return end
		local volume = level(cue, here)
		if volume <= 0 then return end
		local slot = reserve(volume)
		if not slot then return end
		local audio = warm[id]
		local offset = if contact then math.max(0, audio.TimeLength - (contact - workspace:GetServerTimeNow()) * pitch) else 0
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
		slot.audio, slot.source, slot.cue = audio, source, cue
		audio.Volume, audio.PlaybackSpeed, audio.TimePosition = gain(cue), pitch, offset
		audio:Play()
		last[name] = id
	end
	local delay = if contact then contact - workspace:GetServerTimeNow() - warm[id].TimeLength / pitch else 0
	local function safeStart() pcall(start) end
	if delay > 0 then task.delay(delay, safeStart) else safeStart() end
end

local function onCue(kind: string, a: Instance?, _b: Instance?, extra: any)
	if not a then return end
	if kind == Net.FX.Windup then
		local def = (Config.Attacks :: any)[extra.attack]
		if def then
			local heavy = def.unparryable or string.find(extra.attack, "Heavy")
			play(if heavy then "HeavySwing" else "Swing", a, extra.t + def.windup)
		end
	elseif kind == Net.FX.Hit then
		if extra.strong then
			play("HeavyHit", a)
			play("HeavyLayer", a)
		else
			play("LightHit", a)
		end
	elseif kind == Net.FX.Parry then
		play("Parry", a)
		play("Ring", a)
	elseif kind == Net.FX.Block then
		play("Block", a)
	end
end

function SoundController.setVolume(group: string, volume: number)
	if groups[group] then groups[group] = math.clamp(volume, 0, 1) end
end

function SoundController:Start()
	SoundService.DefaultListenerLocation = Enum.ListenerLocation.Camera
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
		table.insert(slots, {point = point, emitter = emitter, link = wire(emitter), spare = spare})
	end
	FX.SoundCue:Connect(onCue)
	player.CharacterRemoving:Connect(function()
		generation += 1
		for _, slot in slots do release(slot) end
	end)
	RunService.Heartbeat:Connect(function()
		for _, slot in slots do
			local audio, cue = slot.audio, slot.cue
			if audio and cue then
				local pos = position(slot.source)
				if not audio.IsPlaying or (slot.source and not pos) then
					release(slot)
				else
					if pos then slot.point.WorldPosition = pos end
					audio.Volume = gain(cue)
				end
			end
		end
	end)
end

return SoundController
