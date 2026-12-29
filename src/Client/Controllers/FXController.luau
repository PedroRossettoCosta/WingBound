--!strict
-- World effects for combat events from the server, plus health/posture bars over NPCs.
-- Windup flash = the telegraph: white = parry it, red = unparryable, dodge it.
-- Fixed effect pools and one render step for all overlapping impacts.

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Config = require(Shared:WaitForChild("Config"))
local DangerSign = require(Shared:WaitForChild("Modules"):WaitForChild("DangerSign"))
local Net = require(Shared:WaitForChild("Modules"):WaitForChild("Net"))

local NPC_TAG = "CombatNPC"
local COLORS = {
	Windup = Config.Impact.WindupColor,
	Unparryable = Config.Impact.UnparryableColor,
	Sparks = Color3.fromRGB(255, 202, 99),
	Hit = Config.Impact.HitColor,
	Block = Config.Impact.BlockColor,
	Parry = Config.Impact.ParryGold,
	Break = Color3.fromRGB(255, 120, 30),
}

local FXController = {}
local Impact = Config.Impact
local touch = game:GetService("UserInputService").TouchEnabled
local emissions: {{time: number, count: number}} = {}
local used = 0

-- One sliding second across all nearby fighters, glints and dragon fire.
function FXController.emit(emitter: ParticleEmitter, count: number)
	if touch then
		local now = os.clock()
		while emissions[1] and emissions[1].time <= now - 1 do
			used -= emissions[1].count
			table.remove(emissions, 1)
		end
		count = math.min(count, Impact.PhoneParticlesPerSecond - used)
		if count <= 0 then return end
		used += count
		table.insert(emissions, {time = now, count = count})
	end
	emitter:Emit(count)
end

local Mocap = require(Shared:WaitForChild("Modules"):WaitForChild("MocapPlayer"))
export type Reaction = {release: number, strong: boolean, down: boolean, side: number, variant: number?}

-- The server owns displacement and the downed interval. These clips only
-- change joint poses, including a short crossfade between prone poses.
function FXController.sampleReaction(hit: Reaction, clock: number): ({[string]: CFrame}?, number)
	local elapsed = clock - hit.release
	local duration = if hit.down then Impact.FallTime + Impact.FloorBlend + Impact.RiseTime
		elseif hit.strong then Impact.StaggerTime else Impact.BodyTime
	if elapsed >= duration then return nil, 0 end
	local weight = math.clamp(math.min(elapsed / Impact.BlendIn, (duration - elapsed) / Impact.BlendOut), 0, 1)
	local name = if hit.down then "HitKnockdown" elseif hit.strong then "HitStagger" else "HitBody"
	local clip = Mocap.get(name)
	if not clip then return nil, 0 end
	local pose
	if hit.down then
		local rise = Mocap.get("HitGetUp")
		if not rise then return nil, 0 end
		local time = elapsed - Impact.FallTime
		if time <= 0 then
			pose = Mocap.sample(clip, clip.length * elapsed / Impact.FallTime)
		elseif time < Impact.FloorBlend then
			pose = Mocap.blend(Mocap.sample(clip, clip.length), Mocap.sample(rise, 0), time / Impact.FloorBlend)
		else
			pose = Mocap.sample(rise, rise.length * (time - Impact.FloorBlend) / Impact.RiseTime)
		end
	else
		if hit.side < 0 then clip = Mocap.mirrored(clip) end
		pose = Mocap.sample(clip, clip.length * elapsed / duration)
		local pulse = math.sin(math.pi * elapsed / duration)
		local pitch, twist, roll = 0, 0, Impact.FlinchRoll
		if not hit.strong then
			local bend = Impact.LightFlinches[hit.variant or 1]
			pitch, twist, roll = bend.X, bend.Y, bend.Z
		end
		pose.Waist = CFrame.Angles(
			math.rad(pitch) * pulse,
			math.rad(twist) * hit.side * pulse,
			math.rad(roll) * hit.side * pulse
		) * pose.Waist
	end
	return pose, weight
end

local _player = Players.LocalPlayer
local _fxFolder: Folder

local function rootOf(model: Instance?): BasePart?
	if not model or not model:IsA("Model") then
		return nil
	end
	local root = model:FindFirstChild("HumanoidRootPart")
	return if root and root:IsA("BasePart") then root else nil
end

-- The first argument is an existing Net.FX key. No audio asset is needed.
local soundCue = Instance.new("BindableEvent")
FXController.SoundCue = soundCue.Event

type Flash = {highlight: Highlight, started: number, duration: number, fill: number, rim: number, breakStart: number?, breakDuration: number?}
type Burst = {anchor: Attachment, light: PointLight, brightness: number, sparks: ParticleEmitter,
	dust: ParticleEmitter, lines: {Part}, start: number, direction: Vector3}
local flashes: {Flash} = {}
local bursts: {Burst} = {}
local cursor = 0
local kickStart = -math.huge
local kickOffset = Vector3.zero
local previousCamera: CFrame? = nil
local previousBase = CFrame.identity

local function flash(model: Instance?, color: Color3, duration: number, fill: number)
	if not model or not model:IsA("Model") then return end
	local now = os.clock()
	local slot = flashes[1]
	for _, candidate in flashes do
		if candidate.highlight.Adornee == model then
			if color == COLORS.Break and candidate.highlight.FillColor == COLORS.Hit then
				candidate.breakStart, candidate.breakDuration = now, duration
				candidate.highlight.OutlineColor = color
				candidate.rim = 0
				return
			end
			slot = candidate
			break
		end
		if candidate.started < slot.started then slot = candidate end
	end
	-- Sweep warning = crimson rim. Damage = saturated red fill with no rim.
	local h = slot.highlight
	if h.Adornee ~= model then slot.breakStart, slot.breakDuration = nil, nil end
	if color == COLORS.Break then slot.breakStart, slot.breakDuration = now, duration end
	slot.started, slot.duration, slot.fill = now, duration, fill
	slot.rim = if color == COLORS.Hit then 1 else 0
	h.FillColor, h.OutlineColor = color, color
	h.FillTransparency, h.OutlineTransparency = fill, slot.rim
	h.Adornee, h.Enabled = model, true
end

local ring: {{anchor: Attachment, spark: ParticleEmitter}} = {}
local punchStart = -math.huge
local punchCamera: Camera? = nil
local baseFov = 0
local appliedFov = 0

local function buildRing()
	for _ = 1, Impact.RingCount do
		local anchor = Instance.new("Attachment")
		anchor.Name = "WB_Parry"
		anchor.Parent = Workspace.Terrain
		local spark = Instance.new("ParticleEmitter")
		spark.Rate = 0
		spark.Texture = "rbxasset://textures/particles/sparkles_main.dds"
		spark.EmissionDirection = Enum.NormalId.Front
		spark.Color = ColorSequence.new(Impact.ParryBurstColor)
		spark.Speed = NumberRange.new(Impact.RingSpeed * Impact.ParryBurstScale)
		spark.Lifetime = NumberRange.new(Impact.RingLifetime)
		spark.Size = NumberSequence.new(Impact.RingSize * Impact.ParryBurstScale, 0)
		spark.LightEmission = Impact.ParryEmission
		spark.Parent = anchor
		table.insert(ring, {anchor = anchor, spark = spark})
	end
end

local function parryRing(frame: CFrame, center: Vector3)
	for i, ray in ring do
		local angle = i * math.pi * 2 / #ring
		local spoke = frame.RightVector * math.cos(angle) + frame.UpVector * math.sin(angle)
		local point = center + spoke * Impact.RingRadius * Impact.ParryBurstScale
		ray.anchor.WorldCFrame = CFrame.lookAt(point, point + spoke, frame.LookVector)
		FXController.emit(ray.spark, 1)
	end
end

local function updatePunch(camera: Camera?, now: number)
	-- Remove only our offset, preserving changes by other camera controllers.
	if punchCamera and punchCamera.FieldOfView == appliedFov then punchCamera.FieldOfView = baseFov end
	punchCamera = nil
	local u = (now - punchStart) / Impact.ParryFovTime
	if not camera or u >= 1 or Impact.ReducedMotion then return end
	baseFov = camera.FieldOfView
	camera.FieldOfView = math.max(1, baseFov - Impact.ParryFov * (1 - u)^2)
	appliedFov = camera.FieldOfView
	punchCamera = camera
end

local function createBurst(): Burst
	local anchor = Instance.new("Attachment")
	anchor.Name = "WB_Burst"
	anchor.Parent = Workspace.Terrain
	local light = Instance.new("PointLight")
	light.Range, light.Enabled, light.Shadows = Impact.LightRange, false, false
	light.Parent = anchor
	local sparks = Instance.new("ParticleEmitter")
	sparks.Rate = 0
	sparks.Texture = "rbxasset://textures/particles/sparkles_main.dds"
	sparks.EmissionDirection = Enum.NormalId.Front
	sparks.SpreadAngle = Vector2.new(Impact.SparkSpread, Impact.SparkSpread)
	sparks.Lifetime = Impact.SparkLife
	sparks.LightEmission = 1
	sparks.Drag = 5
	sparks.Acceleration = Vector3.new(0,-36,0)
	sparks.Parent = anchor
	local foot = Instance.new("Attachment")
	foot.Name = "WB_Dust"
	foot.Parent = Workspace.Terrain
	local dust = Instance.new("ParticleEmitter")
	dust.Texture = "rbxasset://textures/particles/smoke_main.dds"
	dust.Rate = 0
	dust.Color = ColorSequence.new(Color3.fromRGB(196,175,145))
	dust.Lifetime = Impact.DustLife
	dust.Speed = NumberRange.new(3,7)
	dust.Drag = 6
	dust.SpreadAngle = Vector2.new(75,75)
	dust.Size = Impact.DustSize
	dust.Transparency = NumberSequence.new(0.53,1)
	dust.Parent = foot
	local lines: {Part} = {}
	for i=1,Impact.SpeedLines do
		local line = Instance.new("Part")
		line.Name = "CutLine"
		line.CanTouch, line.CanQuery, line.CanCollide = false,false,false
		line.CastShadow, line.Anchored = false,true
		line.Material = Enum.Material.Neon
		line.Size = Vector3.new(Impact.LineThickness, Impact.LineThickness, Impact.LineLengths[i])
		line.Transparency = 1
		line.Parent = _fxFolder
		table.insert(lines,line)
	end
	return {anchor=anchor,light=light,brightness=0,sparks=sparks,dust=dust,lines=lines,start=-math.huge,direction=Vector3.zero}
end

local function blade(model: Instance?): (Vector3?, Vector3?)
	local sword = model and model:FindFirstChild("WB_Sword")
	local base = sword and sword:FindFirstChild("WB_TrailBase", true)
	local tip = sword and sword:FindFirstChild("WB_TrailTip", true)
	if base and base:IsA("Attachment") and tip and tip:IsA("Attachment") then
		return base.WorldPosition, tip.WorldPosition
	end
	return nil, nil
end

-- Midpoint of the closest pair on two finite segments, including parallel blades.
local function contact(target: BasePart, attacker: Instance?): Vector3
	local a, b = blade(target.Parent)
	local c, d = blade(attacker)
	if a and b and c and d then
		local u, v, w = b - a, d - c, a - c
		local uu, vv, uv = u:Dot(u), v:Dot(v), u:Dot(v)
		if uu > 0 and vv > 0 then
			local uw, vw = u:Dot(w), v:Dot(w)
			local det = uu * vv - uv * uv
			local s = if det > 0 then math.clamp((uv * vw - vv * uw) / det, 0, 1) else 0
			local t = math.clamp((uv * s + vw) / vv, 0, 1)
			s = math.clamp((uv * t - uw) / uu, 0, 1)
			return (a + u * s + c + v * t) / 2
		end
	end
	local other = rootOf(attacker) or target
	return (target.Position + other.Position) / 2 + Vector3.yAxis * Impact.RingHeight
end

local function burst(target: BasePart, cut: Vector3, color: Color3, strong: boolean, attacker: Instance?)
	cursor = cursor % #bursts + 1
	local slot = bursts[cursor]
	local point = target.Position + Vector3.yAxis * 0.7
	local up = if math.abs(cut.Y) > 0.98 then Vector3.xAxis else Vector3.yAxis
	slot.anchor.WorldCFrame = CFrame.lookAt(point, point + cut, up)
	slot.start = os.clock()
	slot.direction = if strong and not Impact.ReducedMotion then cut else Vector3.zero
	local block, parry = color == COLORS.Block, color == COLORS.Parry
	slot.sparks.Color = if block then ColorSequence.new(color) else ColorSequence.new(Color3.new(1,1,1),color)
	slot.sparks.Speed = if block then Impact.BlockSpeed elseif strong then Impact.HeavySparkSpeed else Impact.SparkSpeed
	if parry then
		-- Keep the small bright core at blade contact, away from the face.
		local center = contact(target, attacker)
		slot.anchor.WorldPosition = center
		parryRing(target.CFrame, center)
	else
		slot.sparks.Size = NumberSequence.new(if strong then Impact.HeavySparkSize else Impact.SparkSize, 0)
		FXController.emit(slot.sparks, if block then Impact.BlockSparks elseif strong then Impact.HeavySparks else Impact.Sparks)
	end
	slot.brightness = if parry then Impact.ParryBrightness elseif block then Impact.BlockBrightness
		elseif strong then Impact.HeavyBrightness else Impact.Brightness
	slot.light.Enabled = not Impact.ReducedMotion
	slot.light.Range = if parry then Impact.LightRange * Impact.ParryBurstScale
		elseif strong then Impact.HeavyLightRange else Impact.LightRange
	slot.light.Color = if parry then Impact.ParryBurstColor else color
	slot.light.Brightness = slot.brightness
	if strong then
		local feet = slot.dust.Parent :: Attachment
		local hum = target.Parent and target.Parent:FindFirstChildOfClass("Humanoid")
		feet.WorldPosition = target.Position - Vector3.yAxis * (target.Size.Y/2 + (if hum then hum.HipHeight else 0))
		FXController.emit(slot.dust, Impact.DustCount)
	end
	for i,line in slot.lines do
		line.Transparency = 1
		if slot.direction ~= Vector3.zero then
			line.Color = color
			line.CFrame = slot.anchor.WorldCFrame * CFrame.new(0,(i-2)*0.32,-0.6)
		end
	end
end

-- Measure the blade locally so a different sword set can reverse a cut.
-- This affects presentation only. Damage and displacement never use it.
type Cut = {tip: Attachment, last: Vector3, untilTime: number, vector: Vector3?}
local cuts: {[Instance]: Cut} = {}
function FXController.direction(source: Instance?, info: any): Vector3
	local root = rootOf(source)
	local frame = if root then root.CFrame else CFrame.identity
	if type(info) == "table" and info.finisher then return frame.LookVector end
	local cut = source and cuts[source]
	if cut and cut.vector then return cut.vector end
	local side = if type(info) == "table" and info.side == -1 then -1 else 1
	return (frame.RightVector * side + frame.LookVector * 0.4 - Vector3.yAxis * 0.24).Unit
end

local function render(dt: number)
	local now = os.clock()
	for actor, cut in cuts do
		if now > cut.untilTime or not actor.Parent or not cut.tip.Parent then
			cuts[actor] = nil
		else
			local point = cut.tip.WorldPosition
			local delta = point - cut.last
			cut.last = point
			if delta.Magnitude > Impact.MinCutSpeed * dt then cut.vector = delta.Unit end
		end
	end
	for _, slot in flashes do
		local h = slot.highlight
		if not h.Enabled then continue end
		local start, duration = slot.breakStart, slot.breakDuration
		if start and duration and now < start + duration and now >= slot.started + slot.duration then
			-- Resume the original fade without extending the break.
			slot.started, slot.duration, slot.fill, slot.rim = start, duration, 0.45, 0
			h.FillColor, h.OutlineColor = COLORS.Break, COLORS.Break
		end
		local k = math.clamp((now-slot.started)/slot.duration,0,1)
		if k < 1 and (h.FillColor == COLORS.Windup or h.FillColor == COLORS.Unparryable) then continue end
		h.FillTransparency = slot.fill + (1-slot.fill)*k*k
		h.OutlineTransparency = slot.rim + (1-slot.rim)*k*k
		if k >= 1 then h.Enabled = false h.Adornee = nil end
	end
	for _, slot in bursts do
		local age = now-slot.start
		if slot.light.Enabled then
			if age >= Impact.LightTime then slot.light.Enabled = false
			else slot.light.Brightness = slot.brightness * (1-age/Impact.LightTime) end
		end
		if slot.direction ~= Vector3.zero then
			local alpha = math.min(1,age/Impact.LineTime)
			for _, line in slot.lines do
				line.CFrame += slot.direction * dt * Impact.LineSpeed
				line.Transparency = alpha
			end
			if alpha >= 1 then slot.direction = Vector3.zero end
		end
	end
	local camera = Workspace.CurrentCamera
	updatePunch(camera, now)
	if not camera then return end
	if previousCamera and camera.CFrame == previousCamera then camera.CFrame = previousBase end
	previousCamera = nil
	local u = (now-kickStart)/Impact.KickTime
	if u >= 1 or Impact.ReducedMotion then return end
	previousBase = camera.CFrame
	camera.CFrame += kickOffset * ((1-u)^2 * math.cos(math.pi*u))
	previousCamera = camera.CFrame
end

local function onFx(kind: string, a: Instance?, b: Instance?, extra: any)
	local me = _player.Character
	if kind == Net.FX.Windup then
		local owner = a and a:GetAttribute("QuestOwner")
		if owner ~= nil and owner ~= _player.UserId then return end
		soundCue:Fire(kind,a,b,extra)
		local def = (Config.Attacks :: any)[extra and extra.attack] :: Config.AttackDef?
		if def and a then
			local sword = a:FindFirstChild("WB_Sword")
			local tip = sword and sword:FindFirstChild("WB_TrailTip", true)
			if tip and tip:IsA("Attachment") then
				cuts[a] = {tip = tip, last = tip.WorldPosition, untilTime = os.clock() + def.windup + Impact.HeavyStop, vector = nil}
			end
		end
		if def and a ~= me then
			local remaining = extra.t + def.windup - Workspace:GetServerTimeNow()
			if remaining > 0 then
				-- Combat FX are broadcast. Only warn players close enough to be fighting this captain.
				if def.unparryable and a and a:IsA("Model") and me
					and (a:GetPivot().Position - me:GetPivot().Position).Magnitude <= Config.NPC.AGGRO_RANGE.Captain then
					DangerSign.show(a, remaining)
					soundCue:Fire("Danger", a)
				end
				flash(a, if def.unparryable then COLORS.Unparryable else COLORS.Windup,
					remaining, if def.unparryable then Impact.UnparryableFill else Impact.WindupFill)
			end
		end
		return
	end
	if a and (kind == Net.FX.PostureBreak or kind == Net.FX.Stagger) then
		DangerSign.hide(a)
	end
	if kind == Net.FX.PostureBreak then
		flash(a, COLORS.Break, (extra :: number?) or Config.Combat.POSTURE_BREAK_WINDOW, 0.45)
		soundCue:Fire(kind,a,b,extra)
		return
	end
	if kind == Net.FX.Swing or kind == Net.FX.Dash or kind == Net.FX.Escape then
		soundCue:Fire(kind,a,b,extra)
		return
	end
	local hit = kind == Net.FX.Hit
	if not hit and kind ~= Net.FX.Parry and kind ~= Net.FX.Block then return end
	soundCue:Fire(kind,a,b,extra)
	local target = rootOf(a)
	if not target then return end
	if kind == Net.FX.Parry then
		flash(a, COLORS.Parry, Impact.ParryFlash, if Impact.ReducedMotion then Impact.ParryReducedFill else Impact.ParryFill)
		burst(target, target.CFrame.LookVector, COLORS.Parry, false, b)
		if not Impact.ReducedMotion and me and (a == me or b == me) then
			kickStart = -math.huge
			punchStart = os.clock()
		end
		return
	end
	local strong = hit and type(extra) == "table" and extra.strong == true
	local cut = FXController.direction(b, extra)
	if hit then
		flash(a, COLORS.Hit, if strong then Impact.HeavyFlash else Impact.Flash,
			if strong then Impact.HeavyFlashFill else Impact.FlashFill)
	end
	local color = if hit then COLORS.Sparks else COLORS.Block
	burst(target,cut,color,strong)
	if hit and me and (a == me or b == me) and not Impact.ReducedMotion then
		kickStart = os.clock()
		kickOffset = cut * (if a == me then 1 else -0.65) * (if strong then Impact.HeavyKick else Impact.LightKick)
	end
end

-- ===== bars over NPCs =====

local function attachBars(model: Instance)
	if not model:IsA("Model") or model:FindFirstChild("WB_Bars") then
		return
	end
	local head = model:FindFirstChild("Head") or model:FindFirstChild("HumanoidRootPart")
	local humanoid = model:FindFirstChildOfClass("Humanoid")
	if not head or not head:IsA("BasePart") or not humanoid then
		return
	end
	humanoid.DisplayDistanceType = Enum.HumanoidDisplayDistanceType.None

	local gui = Instance.new("BillboardGui")
	gui.Name = "WB_Bars"
	gui.Adornee = head
	gui.Size = UDim2.fromOffset(110, 26)
	gui.StudsOffset = Vector3.new(0, 2.6, 0)
	gui.AlwaysOnTop = true
	gui.MaxDistance = 60

	local nameLabel = Instance.new("TextLabel")
	nameLabel.BackgroundTransparency = 1
	nameLabel.Size = UDim2.new(1, 0, 0, 12)
	nameLabel.Font = Enum.Font.GothamBold
	nameLabel.TextSize = 12
	nameLabel.TextColor3 = Color3.new(1, 1, 1)
	nameLabel.TextStrokeTransparency = 0.4
	nameLabel.Text = model.Name
	nameLabel.Parent = gui

	local function bar(y: number, color: Color3): Frame
		local back = Instance.new("Frame")
		back.Position = UDim2.fromOffset(0, y)
		back.Size = UDim2.new(1, 0, 0, 5)
		back.BackgroundColor3 = Color3.fromRGB(25, 25, 30)
		back.BorderSizePixel = 0
		back.Parent = gui
		local fill = Instance.new("Frame")
		fill.Size = UDim2.fromScale(1, 1)
		fill.BackgroundColor3 = color
		fill.BorderSizePixel = 0
		fill.Parent = back
		return fill
	end
	local healthFill = bar(14, Color3.fromRGB(220, 60, 60))
	local postureFill = bar(21, Color3.fromRGB(240, 190, 50))

	local function refresh()
		healthFill.Size = UDim2.fromScale(math.clamp(humanoid.Health / math.max(humanoid.MaxHealth, 1), 0, 1), 1)
		local posture = (model:GetAttribute("Posture") :: number?) or 100
		local maxPosture = (model:GetAttribute("MaxPosture") :: number?) or 100
		postureFill.Size = UDim2.fromScale(math.clamp(posture / maxPosture, 0, 1), 1)
		postureFill.BackgroundColor3 = if model:GetAttribute("Broken")
			then Color3.fromRGB(255, 110, 30)
			else Color3.fromRGB(240, 190, 50)
	end
	humanoid.HealthChanged:Connect(refresh)
	model:GetAttributeChangedSignal("Posture"):Connect(refresh)
	model:GetAttributeChangedSignal("Broken"):Connect(refresh)
	refresh()
	gui.Parent = model
end

function FXController:Init()
	_fxFolder = Instance.new("Folder")
	_fxFolder.Name = "WB_FX"
	_fxFolder.Parent = Workspace
	for _=1,Impact.FlashPool do
		local h = Instance.new("Highlight")
		h.Enabled = false
		h.DepthMode = Enum.HighlightDepthMode.Occluded
		h.Parent = _fxFolder
		table.insert(flashes,{highlight=h,started=-math.huge,duration=1,fill=1,rim=1})
	end
	buildRing()
	for _=1,Impact.BurstPool do table.insert(bursts,createBurst()) end
end

function FXController:Start()
	RunService:BindToRenderStep("WB_Impact",Enum.RenderPriority.Camera.Value+2,render)
	Net.get("CombatFX").OnClientEvent:Connect(onFx)
	CollectionService:GetInstanceAddedSignal(NPC_TAG):Connect(attachBars)
	for _, model in CollectionService:GetTagged(NPC_TAG) do
		attachBars(model)
	end
end

return FXController
