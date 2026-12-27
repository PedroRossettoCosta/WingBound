--!strict
-- Tunable world geometry, palette, lighting, and marker layout for the vertical slice.
-- All world parts are built procedurally by WorldService from these constants so they travel through git.
-- Original place names only:
--   Highspire Citadel (war college courtyard around existing TrainingYard)
--   Stormspan Bridge  (beginner conscription obby, 60-90 s, 3 checkpoints, respawn on fall)
--   Eldervale Woods   (secluded ridge forest with 6 themed dragon clearings)
--   Cinderwatch Outpost (sky-mesa fortress ~1260 studs north, only reachable by flying)

export type BridgePlatformDef = {
	name: string,
	topCenter: Vector3,
	size: Vector3,
	style: "Terrace" | "Causeway" | "Beam" | "Pier" | "SteppingStone" | "Catwalk" | "Spine" | "Checkpoint",
	checkpointIndex: number?,
	trimColor: Color3?,
	hasPillars: boolean?,
	hasBanners: boolean?,
}

export type ClearingDef = {
	marker: string,
	name: string,
	center: Vector3,
	lookAt: Vector3,
	radius: number,
	difficulty: number,
	theme: "Meadow" | "Brook" | "Monoliths" | "Scorched" | "Crag" | "Obsidian",
	accentColor: Color3,
}

export type LightingPreset = {
	ClockTime: number,
	GeographicLatitude: number,
	Brightness: number,
	Ambient: Color3,
	OutdoorAmbient: Color3,
	ColorShift_Top: Color3,
	ColorShift_Bottom: Color3,
	ShadowSoftness: number,
	GlobalShadows: boolean,
	ExposureCompensation: number,
	AtmosphereDensity: number,
	AtmosphereOffset: number,
	AtmosphereColor: Color3,
	AtmosphereDecay: Color3,
	AtmosphereGlare: number,
	AtmosphereHaze: number,
	BloomIntensity: number,
	BloomSize: number,
	BloomThreshold: number,
	Contrast: number,
	Saturation: number,
	TintColor: Color3,
	SunRaysIntensity: number,
	SunRaysSpread: number,
	EnvironmentScale: number?,
	SunAngularSize: number?,
	CloudCover: number?,
	CloudDensity: number?,
	CloudColor: Color3?,
}

local ConfigWorld = {}

ConfigWorld.WORLD_FOLDER_NAME = "Slice"
ConfigWorld.MAX_PART_BUDGET = 3000
ConfigWorld.STONE_PHOTO_GAIN = 1.75 -- the stone photos are about half as bright as the built-in stone

-- Snow lies on every upward rock face above LINE, broken up by FADE studs of noise.
ConfigWorld.Snow = table.freeze({ LINE = 52, FADE = 16, OUTPOST_LINE = 60 })

-- Low rolling fog. Every bank stays below the path it lies next to, so it never hides a jump edge or an attack.
ConfigWorld.Fog = table.freeze({
	COLOR = Color3.fromRGB(255, 226, 192),
	CHASM_LAYERS = 4, -- thin sheets, LAYER_STEP apart: together they fade the canyon out with depth
	LAYER_STEP = 3.4,
	CHASM_BANKS = 8,
	CHASM_SIZE = 32,
	CHASM_RATE = 2.4,
	WOODS_SIZE = 13,
	WOODS_RATE = 1.2,
})

-- Visual palette: deep slate stonework, sunlit limestone trim, crimson/gold college banners, rich pine canopy.
ConfigWorld.Palette = table.freeze({
	StoneDark = Color3.fromRGB(82, 76, 72),
	StoneMid = Color3.fromRGB(122, 112, 100),
	StoneLight = Color3.fromRGB(158, 146, 128),
	LimestoneCap = Color3.fromRGB(184, 166, 136),
	BasaltCliff = Color3.fromRGB(104, 94, 86),
	CliffSlate = Color3.fromRGB(84, 80, 84),
	CliffGrass = Color3.fromRGB(84, 100, 52),
	ObsidianRock = Color3.fromRGB(36, 38, 48),
	CharredEarth = Color3.fromRGB(74, 62, 60),
	RoofSlate = Color3.fromRGB(58, 62, 74),
	TimberDark = Color3.fromRGB(78, 54, 38),
	TimberWarm = Color3.fromRGB(128, 88, 54),
	IronDark = Color3.fromRGB(44, 46, 52),
	BannerBlue = Color3.fromRGB(41, 92, 158),
	BannerGold = Color3.fromRGB(227, 182, 75),
	FlameAmber = Color3.fromRGB(255, 158, 72),
	FlameGold = Color3.fromRGB(255, 176, 84),
	BeaconCyan = Color3.fromRGB(98, 224, 245),
	CheckpointGlow = Color3.fromRGB(255, 206, 84),
	ChasmMist = Color3.fromRGB(240, 210, 180),
	ChasmDeep = Color3.fromRGB(232, 198, 168),
	ForestGrass = Color3.fromRGB(70, 86, 46),
	ForestMoss = Color3.fromRGB(82, 100, 54),
	ForestPath = Color3.fromRGB(122, 104, 80),
	PineDark = Color3.fromRGB(44, 70, 42),
	PineMid = Color3.fromRGB(51, 77, 44),
	PineBright = Color3.fromRGB(58, 84, 46),
	BarkBrown = Color3.fromRGB(72, 52, 38),
	BrookWater = Color3.fromRGB(68, 138, 176),
	EmberGlow = Color3.fromRGB(240, 96, 42),
	OutpostStone = Color3.fromRGB(134, 114, 88),
	OutpostTrim = Color3.fromRGB(122, 100, 76),
	OutpostBanner = Color3.fromRGB(181, 46, 42),
	LandingGold = Color3.fromRGB(212, 168, 74),
})

-- Lighting presets: "Default" is balanced for mobile readability and parry telegraph contrast;
-- "CapiHighContrast" preserves the 2026-12-10 reminder from progress.md so Pedro can A/B compare in one flip.
ConfigWorld.Lighting = table.freeze({
	ACTIVE_PRESET = "Epic",
	Presets = table.freeze({
		-- Late golden afternoon (docs/style-guide.md, item 1). Needs Lighting.LightingStyle = Realistic in the place file.
		Epic = table.freeze({
			-- Golden hour. This latitude puts the low sun ahead and to the left while crossing the bridge.
			ClockTime = 17.0,
			GeographicLatitude = -12,
			Brightness = 3.2,
			Ambient = Color3.fromRGB(98, 94, 102),
			OutdoorAmbient = Color3.fromRGB(160, 150, 154),
			ColorShift_Top = Color3.fromRGB(255, 198, 134),
			ColorShift_Bottom = Color3.fromRGB(0, 0, 0),
			ShadowSoftness = 0.2,
			GlobalShadows = true,
			ExposureCompensation = 0.15,
			AtmosphereDensity = 0.34,
			AtmosphereOffset = 0.05,
			AtmosphereColor = Color3.fromRGB(250, 214, 174),
			AtmosphereDecay = Color3.fromRGB(188, 146, 112),
			AtmosphereGlare = 0.6,
			AtmosphereHaze = 2.1,
			BloomIntensity = 0.35,
			BloomSize = 20,
			BloomThreshold = 1.8,
			Contrast = 0.12,
			Saturation = 0.04,
			TintColor = Color3.fromRGB(255, 247, 234),
			SunRaysIntensity = 0.12,
			SunRaysSpread = 0.8,
			EnvironmentScale = 1,
			SunAngularSize = 16,
			CloudCover = 0.62,
			CloudDensity = 0.35,
			CloudColor = Color3.fromRGB(255, 224, 190),
		}) :: LightingPreset,
		-- Studio comparison, docs/art/demo2-look.md section 2.
		Bright = table.freeze({
			ClockTime = 14.2,
			GeographicLatitude = 38,
			Brightness = 3.4,
			Ambient = Color3.fromRGB(124, 145, 170),
			OutdoorAmbient = Color3.fromRGB(160, 175, 220),
			ColorShift_Top = Color3.fromRGB(255, 242, 222),
			ColorShift_Bottom = Color3.fromRGB(90, 100, 120),
			ShadowSoftness = 0.6,
			GlobalShadows = true,
			ExposureCompensation = 0,
			AtmosphereDensity = 0.24,
			AtmosphereOffset = 0.15,
			AtmosphereColor = Color3.fromRGB(190, 210, 240),
			AtmosphereDecay = Color3.fromRGB(126, 148, 188),
			AtmosphereGlare = 0.15,
			AtmosphereHaze = 1.0,
			BloomIntensity = 0.6,
			BloomSize = 24,
			BloomThreshold = 2.0,
			Contrast = 0.2,
			Saturation = 0.22,
			TintColor = Color3.fromRGB(250, 246, 255),
			SunRaysIntensity = 0.06,
			SunRaysSpread = 0.65,
			EnvironmentScale = 1,
			SunAngularSize = 12,
			CloudCover = 0.5,
			CloudDensity = 0.3,
			CloudColor = Color3.fromRGB(255, 255, 255),
		}) :: LightingPreset,
		Default = table.freeze({
			ClockTime = 15.2,
			GeographicLatitude = 38,
			Brightness = 2.8,
			Ambient = Color3.fromRGB(110, 130, 158),
			OutdoorAmbient = Color3.fromRGB(145, 165, 210),
			ColorShift_Top = Color3.fromRGB(255, 236, 208),
			ColorShift_Bottom = Color3.fromRGB(80, 98, 130),
			ShadowSoftness = 0.35,
			GlobalShadows = true,
			ExposureCompensation = 0.05,
			AtmosphereDensity = 0.26,
			AtmosphereOffset = 0.15,
			AtmosphereColor = Color3.fromRGB(184, 205, 232),
			AtmosphereDecay = Color3.fromRGB(118, 140, 176),
			AtmosphereGlare = 0.22,
			AtmosphereHaze = 1.35,
			BloomIntensity = 0.42,
			BloomSize = 24,
			BloomThreshold = 1.6,
			Contrast = 0.12,
			Saturation = 0.16,
			TintColor = Color3.fromRGB(250, 246, 255),
			SunRaysIntensity = 0.08,
			SunRaysSpread = 0.65,
		}) :: LightingPreset,
		CapiHighContrast = table.freeze({
			ClockTime = 14.5,
			GeographicLatitude = 38,
			Brightness = 4.0,
			Ambient = Color3.fromRGB(124, 155, 184),
			OutdoorAmbient = Color3.fromRGB(157, 178, 255),
			ColorShift_Top = Color3.fromRGB(255, 240, 220),
			ColorShift_Bottom = Color3.fromRGB(95, 115, 150),
			ShadowSoftness = 1.0,
			GlobalShadows = true,
			ExposureCompensation = 0.0,
			AtmosphereDensity = 0.24,
			AtmosphereOffset = 0.15,
			AtmosphereColor = Color3.fromRGB(188, 206, 236),
			AtmosphereDecay = Color3.fromRGB(124, 144, 182),
			AtmosphereGlare = 0.25,
			AtmosphereHaze = 1.2,
			BloomIntensity = 1.0,
			BloomSize = 24,
			BloomThreshold = 2.0,
			Contrast = 0.5,
			Saturation = 0.5,
			TintColor = Color3.fromRGB(245, 234, 255),
			SunRaysIntensity = 0.1,
			SunRaysSpread = 0.7,
		}) :: LightingPreset,
	}),
})

-- Highspire Citadel courtyard framing around existing Workspace.TrainingYard.
-- Keeps X in [-55, 55], Z in [-55, 34] untouched for existing TrainingYard, WeaponRack, SpawnLocation,
-- and keeps X in [-65, 65], Z in [-195, -95] clear for existing RaiderTestArea.
ConfigWorld.College = table.freeze({
	YARD_FALLBACK_CENTER = Vector3.new(0, 0, -10),
	YARD_FALLBACK_LOOK = Vector3.new(0, 0, -60),
	WALL_HALF_X = 68,
	WALL_SOUTH_Z = 40,
	WALL_NORTH_Z = -68,
	WALL_HEIGHT = 16,
	WALL_THICKNESS = 5,
	TOWER_SIZE = 14,
	TOWER_HEIGHT = 34,
	SOUTH_GATE_HALF_WIDTH = 12,
	EAST_GATE_HALF_WIDTH = 12,
	NORTH_OVERLOOK_CENTER = Vector3.new(0, 0.25, -74),
	NORTH_MEADOW = {
		LOW = Vector2.new(-180, -420),
		HIGH = Vector2.new(112, -80),
		TOP = 0.23,
		TREES = 46,
		ROCKS = { Vector2.new(-72, -120), Vector2.new(74, -112), Vector2.new(-70, -188), Vector2.new(70, -205), Vector2.new(-24, -240), Vector2.new(34, -300) },
	},
})

-- Stormspan Bridge: beginner obby running South (+Z) -> North (-Z) into Highspire Citadel.
-- Jump metrics: JumpHeight = 7.2, WalkSpeed = 16 -> max flat reach ~8.67 studs (plus foot forgiveness).
-- Design limits: edge-to-edge gap <= 4.5 studs, step-up <= 1.5 studs, path ~905-920 studs center-to-center (~58-85 s).
local function plat(def: BridgePlatformDef): BridgePlatformDef
	return table.freeze(def)
end

local BRIDGE_PLATFORMS: { BridgePlatformDef } = {
	-- Act 1: The Old Causeway (teach basic jump rhythm on wide broken flagstones)
	plat({ name = "StartTerrace", topCenter = Vector3.new(0, 32, 956), size = Vector3.new(22, 6, 20), style = "Terrace", hasBanners = true }),
	plat({ name = "Act1_Approach", topCenter = Vector3.new(0, 32, 931), size = Vector3.new(12, 4, 24), style = "Causeway", hasPillars = true }),
	plat({ name = "Act1_Causeway1", topCenter = Vector3.new(0, 32, 899), size = Vector3.new(10, 4, 32), style = "Causeway" }),
	plat({ name = "Act1_Causeway2", topCenter = Vector3.new(-3, 32.5, 864), size = Vector3.new(9, 4, 30), style = "Causeway", hasPillars = true }),
	plat({ name = "Act1_BrokenPier", topCenter = Vector3.new(3, 33, 832), size = Vector3.new(9, 4, 26), style = "Causeway" }),
	plat({ name = "Act1_Span1", topCenter = Vector3.new(-2, 32, 804), size = Vector3.new(8, 4, 22), style = "Causeway", hasPillars = true }),
	plat({ name = "Act1_Span2", topCenter = Vector3.new(2, 33, 777), size = Vector3.new(8, 4, 24), style = "Causeway" }),
	plat({ name = "Act1_GuardSlab", topCenter = Vector3.new(0, 33, 752), size = Vector3.new(8, 4, 18), style = "Causeway" }),
	plat({ name = "Checkpoint1", topCenter = Vector3.new(0, 33, 731), size = Vector3.new(18, 6, 16), style = "Checkpoint", checkpointIndex = 1, hasBanners = true }),

	-- Act 2: The Twin Arches & Narrow Beams (develop balance and lateral turns)
	plat({ name = "Act2_WestBeam", topCenter = Vector3.new(-5, 33, 705), size = Vector3.new(4.2, 3, 28), style = "Beam" }),
	plat({ name = "Act2_WestPier", topCenter = Vector3.new(-12, 34, 678), size = Vector3.new(10, 4, 18), style = "Pier", hasPillars = true }),
	plat({ name = "Act2_EastCrossRib", topCenter = Vector3.new(0, 35, 663), size = Vector3.new(28, 3, 4.5), style = "Beam" }),
	plat({ name = "Act2_EastPier", topCenter = Vector3.new(14, 36.5, 648), size = Vector3.new(10, 4, 18), style = "Pier", hasPillars = true }),
	plat({ name = "Act2_RisingSpine", topCenter = Vector3.new(14, 38, 619), size = Vector3.new(3.6, 3, 32), style = "Beam" }),
	plat({ name = "Act2_ApexArch", topCenter = Vector3.new(6, 39.5, 591), size = Vector3.new(18, 5, 16), style = "Pier", hasBanners = true }),
	plat({ name = "Act2_WestCrossRib", topCenter = Vector3.new(-6, 38, 576.5), size = Vector3.new(22, 3, 4.5), style = "Beam" }),
	plat({ name = "Act2_DescendBeam", topCenter = Vector3.new(-14, 37, 553), size = Vector3.new(3.8, 3, 34), style = "Beam" }),
	plat({ name = "Act2_ApproachSlab", topCenter = Vector3.new(-7, 36, 522), size = Vector3.new(14, 4, 20), style = "Causeway", hasPillars = true }),
	plat({ name = "Checkpoint2", topCenter = Vector3.new(0, 35, 499), size = Vector3.new(18, 6, 18), style = "Checkpoint", checkpointIndex = 2, hasBanners = true }),

	-- Act 3: Shattered Basalt Stepping Pillars (S-curve stone hops over canyon mist)
	plat({ name = "Act3_Step01", topCenter = Vector3.new(0, 35, 479), size = Vector3.new(9, 5, 13), style = "SteppingStone" }),
	plat({ name = "Act3_Step02", topCenter = Vector3.new(9, 35.5, 463), size = Vector3.new(10, 5, 10), style = "SteppingStone" }),
	plat({ name = "Act3_Step03", topCenter = Vector3.new(18, 36.5, 449), size = Vector3.new(10, 5, 10), style = "SteppingStone" }),
	plat({ name = "Act3_EastCrag", topCenter = Vector3.new(22, 38, 428), size = Vector3.new(11, 6, 24), style = "Pier", hasPillars = true }),
	plat({ name = "Act3_Step04", topCenter = Vector3.new(13, 37.5, 407), size = Vector3.new(10, 5, 10), style = "SteppingStone" }),
	plat({ name = "Act3_Step05", topCenter = Vector3.new(3, 36.5, 393), size = Vector3.new(10, 5, 10), style = "SteppingStone" }),
	plat({ name = "Act3_Step06", topCenter = Vector3.new(-7, 36, 379), size = Vector3.new(10, 5, 10), style = "SteppingStone" }),
	plat({ name = "Act3_WestCrag", topCenter = Vector3.new(-17, 37, 357), size = Vector3.new(12, 6, 26), style = "Pier", hasPillars = true }),
	plat({ name = "Act3_Step07", topCenter = Vector3.new(-10, 36, 335), size = Vector3.new(10, 5, 10), style = "SteppingStone" }),
	plat({ name = "Act3_Step08", topCenter = Vector3.new(-2, 35, 321), size = Vector3.new(10, 5, 10), style = "SteppingStone" }),
	plat({ name = "Act3_CausewayReturn", topCenter = Vector3.new(0, 34, 297), size = Vector3.new(9, 4, 29), style = "Causeway", hasPillars = true }),
	plat({ name = "Checkpoint3", topCenter = Vector3.new(0, 34, 270), size = Vector3.new(18, 6, 16), style = "Checkpoint", checkpointIndex = 3, hasBanners = true }),

	-- Act 4: The Razor Span & Gatehouse Ascent (catwalks + iconic narrow stone spine into Highspire Citadel)
	plat({ name = "Act4_Catwalk1", topCenter = Vector3.new(-3, 34, 246), size = Vector3.new(4.2, 2.5, 24), style = "Catwalk" }),
	plat({ name = "Act4_WestLedge", topCenter = Vector3.new(-10, 34.5, 224), size = Vector3.new(10, 4, 12), style = "Pier" }),
	plat({ name = "Act4_EastCrossPlank", topCenter = Vector3.new(0, 35, 211.5), size = Vector3.new(20, 2.5, 4.5), style = "Catwalk" }),
	plat({ name = "Act4_Catwalk2", topCenter = Vector3.new(6, 35, 196), size = Vector3.new(4.2, 2.5, 18.5), style = "Catwalk" }),
	plat({ name = "Act4_IronPier", topCenter = Vector3.new(0, 35, 177), size = Vector3.new(12, 5, 12), style = "Pier", hasBanners = true }),
	plat({ name = "Act4_RazorSpine", topCenter = Vector3.new(0, 35, 144), size = Vector3.new(2.8, 4, 46), style = "Spine" }),
	plat({ name = "Act4_ThresholdStep", topCenter = Vector3.new(0, 33.5, 114), size = Vector3.new(14, 5, 8), style = "Causeway" }),
	plat({ name = "GatehousePlaza", topCenter = Vector3.new(0, 32, 99), size = Vector3.new(28, 6, 18), style = "Terrace", hasBanners = true }),
}

ConfigWorld.Bridge = table.freeze({
	PLATFORMS = table.freeze(BRIDGE_PLATFORMS),
	-- Fall-respawn corridor: sits above Y=0 so fallen players respawn cleanly before touching any Baseplate.
	FALL_Y = 18,
	MIST_Y = 14,
	CORRIDOR_MIN_X = -105,
	CORRIDOR_MAX_X = 105,
	CORRIDOR_MIN_Z = 92,
	CORRIDOR_MAX_Z = 990,
	CHECKPOINT_RADIUS = 11.5,
	CHECKPOINT_MAX_SPEED = 45, -- average studs/s, above sprint plus dashes
	RESPAWN_HEIGHT_OFFSET = 3.5,
	RESPAWN_DEBOUNCE = 0.5,
	CHECK_INTERVAL = 0.15,
	-- Gatehouse descending ramp connecting GatehousePlaza (Z=90, Y=32) smoothly to TrainingYard edge (Z=34, Y=0)
	RAMP_WIDTH = 18,
	RAMP_START_Z = 90,
	RAMP_END_Z = 34,
	RAMP_TOP_Y = 32,
	RAMP_BOTTOM_Y = 0,
	-- Markers on exact solid ground top surface
	START_MARKER_POS = Vector3.new(0, 32, 960),
	END_MARKER_POS = Vector3.new(0, 32, 98),
})

-- Eldervale Woods: secluded valley east of Highspire Citadel with 6 themed dragon clearings.
local WOODS_CLEARINGS: { ClearingDef } = {
	table.freeze({
		marker = "DragonSpot1",
		name = "SunlitMeadowGlade",
		center = Vector3.new(196, 0.25, -68),
		lookAt = Vector3.new(148, 0.25, -24),
		radius = 34,
		difficulty = 1,
		theme = "Meadow",
		accentColor = Color3.fromRGB(98, 152, 74),
	}),
	table.freeze({
		marker = "DragonSpot2",
		name = "MossbrookClearing",
		center = Vector3.new(206, 0.25, 76),
		lookAt = Vector3.new(152, 0.25, 24),
		radius = 34,
		difficulty = 1,
		theme = "Brook",
		accentColor = Color3.fromRGB(68, 138, 176),
	}),
	table.freeze({
		marker = "DragonSpot3",
		name = "StandingStonesHollow",
		center = Vector3.new(318, 0.25, -124),
		lookAt = Vector3.new(258, 0.25, -64),
		radius = 36,
		difficulty = 2,
		theme = "Monoliths",
		accentColor = Color3.fromRGB(116, 128, 148),
	}),
	table.freeze({
		marker = "DragonSpot4",
		name = "ScorchedRidgeClearing",
		center = Vector3.new(326, 0.25, 118),
		lookAt = Vector3.new(262, 0.25, 58),
		radius = 36,
		difficulty = 2,
		theme = "Scorched",
		accentColor = Color3.fromRGB(228, 92, 40),
	}),
	table.freeze({
		marker = "DragonSpot5",
		name = "HighCragBasin",
		center = Vector3.new(444, 4.25, -56),
		lookAt = Vector3.new(380, 4.25, -28),
		radius = 38,
		difficulty = 3,
		theme = "Crag",
		accentColor = Color3.fromRGB(172, 186, 208),
	}),
	table.freeze({
		marker = "DragonSpot6",
		name = "ObsidianSanctuary",
		center = Vector3.new(448, 4.25, 64),
		lookAt = Vector3.new(380, 4.25, 32),
		radius = 38,
		difficulty = 3,
		theme = "Obsidian",
		accentColor = Color3.fromRGB(142, 92, 212),
	}),
}

ConfigWorld.Woods = table.freeze({
	FLOOR_Y = 0.25,
	MIN_X = 96,
	MAX_X = 524,
	MIN_Z = -205,
	MAX_Z = 205,
	ENTRANCE_POS = Vector3.new(106, 0.25, 0),
	ENTRANCE_LOOK = Vector3.new(180, 0.25, 0),
	CLEARINGS = table.freeze(WOODS_CLEARINGS),
	TREE_SEED = 20261226,
	TREE_COUNT = 82,
})

-- Cinderwatch Outpost: sheer sky-mesa ~1260 studs north of TrainingYard, reachable only by dragon flight.
ConfigWorld.Outpost = table.freeze({
	MESA_TOP_Y = 115,
	LANDING_TOP_Y = 115.08,
	DAIS_TOP_Y = 119,
	LANDING_POS = Vector3.new(0, 115.08, -1200),
	LANDING_LOOK = Vector3.new(0, 115.08, -1280),
	LANDING_RADIUS = 32,
	COURTYARD_CENTER = Vector3.new(0, 115, -1278),
	COURTYARD_SIZE = Vector3.new(136, 16, 112),
	DAIS_CENTER = Vector3.new(0, 119, -1358),
	DAIS_SIZE = Vector3.new(88, 20, 68),
	-- Raiders sit 66+ studs from OutpostLanding (> 35 aggro range) so players land safely before combat.
	RAIDER_SPAWNS = table.freeze({
		table.freeze({ marker = "RaiderSpawn1", pos = Vector3.new(-24, 115, -1262), lookAt = Vector3.new(-10, 115, -1210) }),
		table.freeze({ marker = "RaiderSpawn2", pos = Vector3.new(24, 115, -1262), lookAt = Vector3.new(10, 115, -1210) }),
		table.freeze({ marker = "RaiderSpawn3", pos = Vector3.new(-26, 115, -1294), lookAt = Vector3.new(0, 115, -1240) }),
		table.freeze({ marker = "RaiderSpawn4", pos = Vector3.new(26, 115, -1294), lookAt = Vector3.new(0, 115, -1240) }),
	}),
	-- Captain stands on the raised inner keep dais (69+ studs from raiders so courtyard fights don't pull him).
	CAPTAIN_POS = Vector3.new(0, 119, -1358),
	CAPTAIN_LOOK = Vector3.new(0, 119, -1310),
	-- Distant aerial sky-crag landmarks guiding the ~30 s dragon flight (250+ studs apart, solid: dragons can land on them).
	FLIGHT_WAYPOINTS = table.freeze({
		table.freeze({ pos = Vector3.new(-85, 58, -360), height = 84, radius = 26 }),
		table.freeze({ pos = Vector3.new(95, 76, -630), height = 104, radius = 30 }),
		table.freeze({ pos = Vector3.new(-75, 92, -910), height = 118, radius = 32 }),
		table.freeze({ pos = Vector3.new(78, 98, -1060), height = 110, radius = 24 }),
	}),
})

-- Canonical list of all 19 contract markers so WorldService can validate completeness at build time.
ConfigWorld.REQUIRED_MARKERS = table.freeze({
	"BridgeStart",
	"BridgeCheckpoint1",
	"BridgeCheckpoint2",
	"BridgeCheckpoint3",
	"BridgeEnd",
	"YardCenter",
	"WoodsEntrance",
	"DragonSpot1",
	"DragonSpot2",
	"DragonSpot3",
	"DragonSpot4",
	"DragonSpot5",
	"DragonSpot6",
	"OutpostLanding",
	"RaiderSpawn1",
	"RaiderSpawn2",
	"RaiderSpawn3",
	"RaiderSpawn4",
	"CaptainSpawn",
})

return table.freeze(ConfigWorld)
