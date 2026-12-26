--!strict
-- Applies WingBound's atmospheric lighting and post-processing from ConfigWorld.Lighting.
-- Idempotent: updates existing WB_* effects in place instead of duplicating them.

local Lighting = game:GetService("Lighting")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local ConfigWorld = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("ConfigWorld"))

local WorldLighting = {}

local function getOrCreate(className: string, name: string): Instance
	local existing = Lighting:FindFirstChild(name)
	if existing and existing.ClassName == className then
		return existing
	end
	if existing then
		existing:Destroy()
	end
	local inst = Instance.new(className)
	inst.Name = name
	inst.Parent = Lighting
	return inst
end

function WorldLighting.apply(presetName: string?)
	local cfg = ConfigWorld.Lighting
	local key = presetName or cfg.ACTIVE_PRESET
	local preset = (cfg.Presets :: any)[key] or cfg.Presets.Default

	Lighting.ClockTime = preset.ClockTime
	Lighting.GeographicLatitude = preset.GeographicLatitude
	Lighting.Brightness = preset.Brightness
	Lighting.Ambient = preset.Ambient
	Lighting.OutdoorAmbient = preset.OutdoorAmbient
	Lighting.ColorShift_Top = preset.ColorShift_Top
	Lighting.ColorShift_Bottom = preset.ColorShift_Bottom
	Lighting.ShadowSoftness = preset.ShadowSoftness
	Lighting.GlobalShadows = preset.GlobalShadows
	Lighting.ExposureCompensation = preset.ExposureCompensation

	-- Use Realistic lighting style where supported (newer Roblox API; pcall keeps older engines clean).
	pcall(function()
		(Lighting :: any).LightingStyle = (Enum :: any).LightingStyle.Realistic
	end)

	-- Atmosphere gives clear aerial depth between Highspire Citadel, Eldervale Woods, and Cinderwatch Outpost.
	local atmosphere = getOrCreate("Atmosphere", "WB_Atmosphere") :: Atmosphere
	atmosphere.Density = preset.AtmosphereDensity
	atmosphere.Offset = preset.AtmosphereOffset
	atmosphere.Color = preset.AtmosphereColor
	atmosphere.Decay = preset.AtmosphereDecay
	atmosphere.Glare = preset.AtmosphereGlare
	atmosphere.Haze = preset.AtmosphereHaze

	local bloom = getOrCreate("BloomEffect", "WB_Bloom") :: BloomEffect
	bloom.Enabled = true
	bloom.Intensity = preset.BloomIntensity
	bloom.Size = preset.BloomSize
	bloom.Threshold = preset.BloomThreshold

	local cc = getOrCreate("ColorCorrectionEffect", "WB_ColorCorrection") :: ColorCorrectionEffect
	cc.Enabled = true
	cc.Contrast = preset.Contrast
	cc.Saturation = preset.Saturation
	cc.TintColor = preset.TintColor

	local sunRays = getOrCreate("SunRaysEffect", "WB_SunRays") :: SunRaysEffect
	sunRays.Enabled = true
	sunRays.Intensity = preset.SunRaysIntensity
	sunRays.Spread = preset.SunRaysSpread
end

return WorldLighting
