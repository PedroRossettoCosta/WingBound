--!strict
-- Applies WingBound's atmospheric lighting and post-processing from ConfigWorld.Lighting.
-- Idempotent: reuses existing effects by class (and disables duplicate PostEffects of the same class)
-- so place-authored effects never stack, without deleting anything we did not create.

local Lighting = game:GetService("Lighting")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local ConfigWorld = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("ConfigWorld"))

local WorldLighting = {}

local function findOrCreateByClass(className: string, defaultName: string): Instance
	local chosen: Instance? = nil
	for _, child in Lighting:GetChildren() do
		if child.ClassName == className then
			if not chosen then
				chosen = child
			elseif child:IsA("PostEffect") then
				child.Enabled = false
			end
		end
	end
	if chosen then
		return chosen
	end
	local inst = Instance.new(className)
	inst.Name = defaultName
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

	if preset.EnvironmentScale then
		Lighting.EnvironmentDiffuseScale = preset.EnvironmentScale
		Lighting.EnvironmentSpecularScale = preset.EnvironmentScale
	end
	local sky = Lighting:FindFirstChildOfClass("Sky")
	if sky and preset.SunAngularSize then
		sky.SunAngularSize = preset.SunAngularSize
	end
	local terrain = workspace.Terrain
	local clouds = terrain:FindFirstChildOfClass("Clouds")
	if preset.CloudCover then
		local sheet = clouds or Instance.new("Clouds")
		sheet.Enabled = true
		sheet.Cover = preset.CloudCover
		sheet.Density = preset.CloudDensity or 0.35
		sheet.Color = preset.CloudColor or Color3.new(1, 1, 1)
		sheet.Parent = terrain
	elseif clouds then
		clouds.Enabled = false
	end

	-- Fallback only: the place file already has the Realistic style saved.
	pcall(function()
		(Lighting :: any).LightingStyle = (Enum :: any).LightingStyle.Realistic
	end)

	-- Atmosphere gives clear aerial depth between Highspire Citadel, Eldervale Woods, and Cinderwatch Outpost.
	local atmosphere = findOrCreateByClass("Atmosphere", "WB_Atmosphere") :: Atmosphere
	atmosphere.Density = preset.AtmosphereDensity
	atmosphere.Offset = preset.AtmosphereOffset
	atmosphere.Color = preset.AtmosphereColor
	atmosphere.Decay = preset.AtmosphereDecay
	atmosphere.Glare = preset.AtmosphereGlare
	atmosphere.Haze = preset.AtmosphereHaze

	local bloom = findOrCreateByClass("BloomEffect", "WB_Bloom") :: BloomEffect
	bloom.Enabled = true
	bloom.Intensity = preset.BloomIntensity
	bloom.Size = preset.BloomSize
	bloom.Threshold = preset.BloomThreshold

	local cc = findOrCreateByClass("ColorCorrectionEffect", "WB_ColorCorrection") :: ColorCorrectionEffect
	cc.Enabled = true
	cc.Contrast = preset.Contrast
	cc.Saturation = preset.Saturation
	cc.TintColor = preset.TintColor

	local sunRays = findOrCreateByClass("SunRaysEffect", "WB_SunRays") :: SunRaysEffect
	sunRays.Enabled = true
	sunRays.Intensity = preset.SunRaysIntensity
	sunRays.Spread = preset.SunRaysSpread
end

return WorldLighting
