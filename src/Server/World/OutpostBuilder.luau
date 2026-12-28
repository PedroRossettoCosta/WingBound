--!strict
-- Builds Cinderwatch Outpost: a sheer sky-mesa fortress ~1260 studs north of the Training Yard,
-- reachable only by flying on a bonded dragon, plus distant aerial sky-crag beacons guiding the flight.
-- Includes OutpostLanding, Outer Garrison Courtyard (RaiderSpawn1..4), and stepped Inner Keep Boss Arena (CaptainSpawn).

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local ConfigWorld = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("ConfigWorld"))
local WorldParts = require(script.Parent:WaitForChild("WorldParts"))
local WorldTerrain = require(script.Parent:WaitForChild("WorldTerrain"))

local PALETTE = ConfigWorld.Palette
local OUTPOST = ConfigWorld.Outpost

local OutpostBuilder = {}

local function buildPalisadeRow(
	ctx: WorldParts.BuilderContext,
	parent: Instance,
	name: string,
	startPos: Vector3,
	endPos: Vector3,
	spacing: number,
	postHeight: number
)
	local delta = endPos - startPos
	local len = delta.Magnitude
	if len < 1 then
		return
	end
	local count = math.max(1, math.floor(len / spacing))
	local tipH = 2.0
	for i = 0, count do
		local t = if count == 0 then 0.5 else i / count
		local base = startPos:Lerp(endPos, t)
		WorldParts.part(ctx, {
			name = `{name}_Post_{i + 1}`,
			size = Vector3.new(1.2, postHeight, 1.2),
			cframe = CFrame.new(base + Vector3.new(0, postHeight * 0.5, 0)),
			color = PALETTE.TimberDark,
			material = Enum.Material.Wood,
			canCollide = false,
			canQuery = false,
			canTouch = false,
			castShadow = false,
			parent = parent,
		})
		WorldParts.wedge(
			ctx,
			parent,
			`{name}_Tip_{i + 1}`,
			Vector3.new(1.2, tipH, 1.2),
			CFrame.new(base + Vector3.new(0, postHeight + tipH * 0.5, 0))
				* CFrame.Angles(0, math.rad((i % 4) * 90), 0),
			PALETTE.TimberDark,
			Enum.Material.Wood,
			false,
			false
		)
	end
end

local function buildPyramidRoof(
	ctx: WorldParts.BuilderContext,
	parent: Instance,
	name: string,
	baseCenter: Vector3,
	baseWidth: number,
	height: number
)
	local mid = baseCenter + Vector3.new(0, height * 0.5, 0)
	local half = baseWidth * 0.5
	for quarter = 0, 3 do
		local c = Instance.new("CornerWedgePart")
		c.Name = `{name}_Face{quarter + 1}`
		c.Size = Vector3.new(half, height, half)
		c.CFrame = CFrame.new(mid) * CFrame.Angles(0, math.rad(quarter * 90), 0) * CFrame.new(-half * 0.5, 0, half * 0.5)
		c.Color = PALETTE.RoofSlate
		c.Material = Enum.Material.RoofShingles
		c.Anchored = true
		c.CanCollide = false
		c.CanQuery = false
		c.CanTouch = false
		c.CastShadow = false
		c.Parent = parent
		ctx.partCount += 1
	end
end

local function buildSmokeColumn(ctx: WorldParts.BuilderContext, parent: Instance, name: string, pos: Vector3)
	local vent = WorldParts.part(ctx, {
		name = name,
		size = Vector3.new(4, 2, 4),
		cframe = CFrame.new(pos),
		color = PALETTE.StoneDark,
		transparency = 1,
		canCollide = false,
		canQuery = false,
		canTouch = false,
		castShadow = false,
		parent = parent,
	})
	local smoke = Instance.new("ParticleEmitter")
	smoke.Name = "SmokeColumn"
	smoke.Texture = "rbxasset://textures/particles/smoke_main.dds"
	smoke.Size = NumberSequence.new(8, 20)
	smoke.Transparency = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 0.7),
		NumberSequenceKeypoint.new(0.35, 0.55),
		NumberSequenceKeypoint.new(1, 1),
	})
	smoke.Color = ColorSequence.new(Color3.fromRGB(64, 58, 56), Color3.fromRGB(110, 102, 98))
	smoke.Rate = 2
	smoke.Lifetime = NumberRange.new(8, 12)
	smoke.Speed = NumberRange.new(4, 6)
	smoke.SpreadAngle = Vector2.new(12, 12)
	smoke.RotSpeed = NumberRange.new(-6, 6)
	smoke.Parent = vent
end

local function addEmbersToBrazier(parent: Instance, brazierName: string)
	local flame = parent:FindFirstChild(brazierName .. "_Flame")
	if not flame or not flame:IsA("BasePart") then
		return
	end
	local embers = Instance.new("ParticleEmitter")
	embers.Name = "Embers"
	embers.Texture = "rbxasset://textures/particles/sparkles_main.dds"
	embers.Size = NumberSequence.new(0.35, 0)
	embers.Transparency = NumberSequence.new(0.1, 1)
	embers.Color = ColorSequence.new(PALETTE.FlameGold, PALETTE.EmberGlow)
	embers.Rate = 6
	embers.Lifetime = NumberRange.new(0.9, 1.5)
	embers.Speed = NumberRange.new(5, 8)
	embers.SpreadAngle = Vector2.new(18, 18)
	embers.LightEmission = 1
	embers.Parent = flame
end

local function buildFlightWaypoints(ctx: WorldParts.BuilderContext, parent: Instance)
	-- Dramatic solid sea-stack spires spaced 250+ studs apart over the chasm so the flight feels epic and guided.
	for i, wp in OUTPOST.FLIGHT_WAYPOINTS do
		local pos = wp.pos
		local h = wp.height
		local r = wp.radius

		WorldTerrain.cliff(
			CFrame.new(pos.X, pos.Y - h * 0.5, pos.Z) * CFrame.Angles(0, math.rad(i * 23), 0),
			Vector3.new(r * 1.2, h, r * 1.2),
			{ seed = 400 + i, bulge = 5, rise = 0 }
		)
		WorldTerrain.cliff(
			CFrame.new(pos.X + (if i % 2 == 0 then -r * 0.65 else r * 0.65), pos.Y - h * 0.64, pos.Z + 6)
				* CFrame.Angles(0, math.rad(i * 41), 0),
			Vector3.new(r * 0.9, h * 0.72, r * 0.9),
			{ seed = 410 + i, bulge = 4, rise = 0, grass = true }
		)
		-- Glowing sky-beacon at the spire crown so mobile players always see the flight line north.
		WorldParts.part(ctx, {
			name = `SkyCrag_{i}_Beacon`,
			size = Vector3.new(3.2, 6.5, 3.2),
			cframe = CFrame.new(pos.X, pos.Y + 3.2, pos.Z) * CFrame.Angles(0, math.rad(45), 0),
			color = PALETTE.BeaconCyan,
			material = Enum.Material.Neon,
			canCollide = false,
			canQuery = false,
			castShadow = false,
			parent = parent,
		})
	end
end

local function buildMesaCliffs()
	local topY = OUTPOST.MESA_TOP_Y
	local cliffH = 128

	-- Massive basalt mesa core plunging straight down to Y = -13 so it reads as an unscalable cliff island.
	-- Terrain is solid, so dragon flight raycasts still collide with the rock.
	WorldTerrain.cliff(
		CFrame.new(0, topY - 12 - cliffH * 0.5, -1290),
		Vector3.new(146, cliffH, 232),
		{ seed = 420, bulge = 8, rise = 0 }
	)

	-- Craggy stepped cliff buttresses around the mesa silhouette for rich aerial geometry.
	local buttresses = {
		{ pos = Vector3.new(-74, topY - 46, -1220), size = Vector3.new(26, 98, 66), yaw = 8 },
		{ pos = Vector3.new(74, topY - 46, -1220), size = Vector3.new(26, 98, 66), yaw = -8 },
		{ pos = Vector3.new(-78, topY - 50, -1330), size = Vector3.new(28, 108, 92), yaw = -6 },
		{ pos = Vector3.new(78, topY - 50, -1330), size = Vector3.new(28, 108, 92), yaw = 6 },
		{ pos = Vector3.new(0, topY - 54, -1404), size = Vector3.new(112, 118, 28), yaw = 0 },
		{ pos = Vector3.new(0, topY - 52, -1172), size = Vector3.new(78, 106, 24), yaw = 0 },
	}
	for i, b in buttresses do
		-- Lowered 8 studs so no rock ever pokes through the walkable floors above.
		WorldTerrain.cliff(
			CFrame.new(b.pos - Vector3.new(0, 8, 0)) * CFrame.Angles(0, math.rad(b.yaw), 0),
			b.size,
			{ seed = 420 + i, bulge = 6, rise = 0 }
		)
	end
end

local function buildLandingPad(ctx: WorldParts.BuilderContext, parent: Instance)
	local pos = OUTPOST.LANDING_POS
	local r = OUTPOST.LANDING_RADIUS

	-- Wide generous dragon landing pad (radius 32, raised 0.08 studs cleanly above GarrisonFloor to prevent Z-fighting).
	WorldParts.cylinder(
		ctx,
		parent,
		"LandingDeck",
		Vector3.new(pos.X, pos.Y - 12, pos.Z),
		r,
		12,
		PALETTE.OutpostStone,
		Enum.Material.Cobblestone,
		true,
		true
	)

	-- Inlaid gold landing cross & beacon ring visible from far away during the flight approach.
	WorldParts.part(ctx, {
		name = "LandingRingCrossA",
		size = Vector3.new(26, 0.2, 2.4),
		cframe = CFrame.new(pos + Vector3.new(0, 0.1, 0)),
		color = PALETTE.LandingGold,
		material = Enum.Material.Metal,
		canCollide = false,
		canQuery = false,
		castShadow = false,
		parent = parent,
	})
	WorldParts.part(ctx, {
		name = "LandingRingCrossB",
		size = Vector3.new(2.4, 0.2, 26),
		cframe = CFrame.new(pos + Vector3.new(0, 0.1, 0)),
		color = PALETTE.LandingGold,
		material = Enum.Material.Metal,
		canCollide = false,
		canQuery = false,
		castShadow = false,
		parent = parent,
	})
	WorldParts.cylinder(
		ctx,
		parent,
		"LandingCenterSeal",
		Vector3.new(pos.X, pos.Y + 0.02, pos.Z),
		7.5,
		0.18,
		PALETTE.OutpostTrim,
		Enum.Material.Slate,
		false,
		false
	)

	-- Four tall beacon braziers flanking the pad so the Outpost glows on the northern horizon from Highspire Citadel.
	for _, offset in {
		Vector3.new(-24, 0, -14),
		Vector3.new(24, 0, -14),
		Vector3.new(-24, 0, 14),
		Vector3.new(24, 0, 14),
	} do
		WorldParts.brazier(ctx, parent, `LandingBeacon_{offset.X}_{offset.Z}`, pos + offset, PALETTE.FlameGold, 1.35, 48)
	end

	WorldParts.registerMarker(ctx, "OutpostLanding", pos, OUTPOST.LANDING_LOOK)
end

local function buildGarrisonCourtyard(ctx: WorldParts.BuilderContext, parent: Instance)
	local c = OUTPOST.COURTYARD_CENTER
	local s = OUTPOST.COURTYARD_SIZE
	local floorY = OUTPOST.MESA_TOP_Y

	-- Main flat fighting floor (zero floor clutter in the center so dodging and parrying feel crisp).
	WorldParts.topBlock(ctx, parent, "GarrisonFloor", c, s, PALETTE.OutpostStone, Enum.Material.Cobblestone, true, true)

	-- Entry gateway arch framing the transition from Dragon Landing Pad into the Raider Garrison.
	WorldParts.stoneArch(ctx, parent, "OutpostEntryArch", Vector3.new(0, floorY, -1232), 0, 24, 18, 4.2, PALETTE.StoneDark, PALETTE.OutpostTrim)

	-- Perimeter fortress walls keeping combat enclosed safely away from sheer cliff drops.
	local halfW = s.X * 0.5 - 3
	local wallH = 14
	for _, side in { -1, 1 } do
		local suffix = if side < 0 then "W" else "E"
		WorldParts.part(ctx, {
			name = "CourtyardWall_" .. suffix,
			size = Vector3.new(5, wallH, s.Z),
			cframe = CFrame.new(side * halfW, floorY + wallH * 0.5, c.Z),
			color = PALETTE.StoneDark,
			material = Enum.Material.Cobblestone,
			parent = parent,
		})
		-- Watchtower bastions at the south-west and south-east corners of the garrison.
		WorldParts.part(ctx, {
			name = "OutpostTower_" .. suffix,
			size = Vector3.new(14, 28, 14),
			cframe = CFrame.new(side * (halfW - 1), floorY + 14, -1232),
			color = PALETTE.StoneDark,
			material = Enum.Material.Cobblestone,
			parent = parent,
		})
		WorldParts.part(ctx, {
			name = "OutpostTowerCap_" .. suffix,
			size = Vector3.new(16, 2.4, 16),
			cframe = CFrame.new(side * (halfW - 1), floorY + 29.2, -1232),
			color = PALETTE.OutpostTrim,
			material = Enum.Material.Slate,
			castShadow = false,
			parent = parent,
		})
		buildPyramidRoof(
			ctx,
			parent,
			"OutpostTowerRoof_" .. suffix,
			Vector3.new(side * (halfW - 1), floorY + 30.4, -1232),
			16.4,
			10
		)
		WorldParts.brazier(ctx, parent, "OutpostTowerFlame_" .. suffix, Vector3.new(side * (halfW - 1), floorY + 40.4, -1232), PALETTE.FlameAmber, 1.15, 42)
		buildPalisadeRow(
			ctx,
			parent,
			"CourtyardPalisade_" .. suffix,
			Vector3.new(side * halfW, floorY + wallH, -1244),
			Vector3.new(side * halfW, floorY + wallH, -1330),
			6,
			3.2
		)
		WorldParts.bannerPole(ctx, parent, "CourtyardBanner_" .. suffix, Vector3.new(side * (halfW - 6), floorY, -1274), if side < 0 then 90 else -90, PALETTE.OutpostBanner, 14)

		-- Perimeter supply crates & timber barricades tucked neatly against the outer walls (clear of combat lanes).
		WorldParts.part(ctx, {
			name = "SupplyCrateA_" .. suffix,
			size = Vector3.new(5, 4.5, 5),
			cframe = CFrame.new(side * (halfW - 7), floorY + 2.25, -1252) * CFrame.Angles(0, math.rad(14 * side), 0),
			color = PALETTE.TimberDark,
			material = Enum.Material.WoodPlanks,
			castShadow = false,
			parent = parent,
		})
		WorldParts.part(ctx, {
			name = "SupplyCrateB_" .. suffix,
			size = Vector3.new(4, 3.6, 4),
			cframe = CFrame.new(side * (halfW - 8), floorY + 1.8, -1258) * CFrame.Angles(0, math.rad(-18 * side), 0),
			color = PALETTE.TimberWarm,
			material = Enum.Material.WoodPlanks,
			castShadow = false,
			parent = parent,
		})
		WorldParts.part(ctx, {
			name = "TimberBarricade_" .. suffix,
			size = Vector3.new(12, 3.8, 2.2),
			cframe = CFrame.new(side * (halfW - 14), floorY + 1.9, -1286) * CFrame.Angles(0, math.rad(22 * side), 0),
			color = PALETTE.TimberDark,
			material = Enum.Material.Wood,
			castShadow = false,
			parent = parent,
		})
	end

	-- South perimeter wall wings joining the entry arch pillars flush with the outer fortress walls.
	for _, side in { -1, 1 } do
		local suffix = if side < 0 then "W" else "E"
		WorldParts.part(ctx, {
			name = "SouthCourtyardWing_" .. suffix,
			size = Vector3.new(48, 8, 4),
			cframe = CFrame.new(side * 40, floorY + 4, -1232),
			color = PALETTE.StoneDark,
			material = Enum.Material.Cobblestone,
			parent = parent,
		})
		buildPalisadeRow(
			ctx,
			parent,
			"SouthWingPalisade_" .. suffix,
			Vector3.new(side * 19, floorY + 8, -1232),
			Vector3.new(side * 58, floorY + 8, -1232),
			6,
			3.0
		)
	end

	-- Register all 4 RaiderSpawn markers on the flat courtyard floor.
	for _, rSpawn in OUTPOST.RAIDER_SPAWNS do
		WorldParts.registerMarker(ctx, rSpawn.marker, rSpawn.pos, rSpawn.lookAt)
	end
end

local function buildCaptainKeep(ctx: WorldParts.BuilderContext, parent: Instance)
	local daisC = OUTPOST.DAIS_CENTER
	local daisS = OUTPOST.DAIS_SIZE
	local lowY = OUTPOST.MESA_TOP_Y
	local topY = OUTPOST.DAIS_TOP_Y
	local rise = topY - lowY

	-- Raised boss arena dais.
	WorldParts.topBlock(ctx, parent, "CaptainDaisFloor", daisC, daisS, PALETTE.StoneMid, Enum.Material.Slate, true, true)

	-- Wide smooth stone ramp rising North (-Z) from courtyard (Z = -1312, Y = 115) to Boss Dais (Z = -1324, Y = 119).
	-- Rotated 180 deg around Y so local -Z (low) is +Z (South) and local +Z (tall) is -Z (North).
	WorldParts.wedge(
		ctx,
		parent,
		"BossDaisRamp",
		Vector3.new(26, rise, 14),
		CFrame.new(0, lowY + rise * 0.5, -1317) * CFrame.Angles(0, math.rad(180), 0),
		PALETTE.OutpostTrim,
		Enum.Material.Cobblestone,
		true,
		false
	)

	-- Boss arena threshold archway + dramatic braziers.
	WorldParts.stoneArch(ctx, parent, "BossArenaArch", Vector3.new(0, topY, -1326), 0, 24, 19, 4.4, PALETTE.StoneDark, PALETTE.OutpostTrim)

	-- Enclosing safety battlement walls & ruined gothic bastion columns around the Boss Dais (keeps combat inside arena).
	local halfW = daisS.X * 0.5 - 2.5
	local backZ = daisC.Z - daisS.Z * 0.5 + 2.5
	WorldParts.part(ctx, {
		name = "KeepBackWall",
		size = Vector3.new(daisS.X, 16, 5),
		cframe = CFrame.new(0, topY + 8, backZ),
		color = PALETTE.StoneDark,
		material = Enum.Material.Cobblestone,
		parent = parent,
	})
	-- Dramatic raised gothic crest behind CaptainSpawn.
	WorldParts.part(ctx, {
		name = "KeepCrestTower",
		size = Vector3.new(20, 28, 7),
		cframe = CFrame.new(0, topY + 14, backZ - 1),
		color = PALETTE.ObsidianRock,
		material = Enum.Material.Slate,
		parent = parent,
	})
	-- Pitched gable roof crowning the KeepCrestTower.
	for _, side in { -1, 1 } do
		local suffix = if side < 0 then "W" else "E"
		WorldParts.wedge(
			ctx,
			parent,
			"KeepCrestRoof_" .. suffix,
			Vector3.new(9, 8, 11),
			CFrame.new(side * 5.5, topY + 32, backZ - 1) * CFrame.Angles(0, math.rad(side * -90), 0),
			PALETTE.RoofSlate,
			Enum.Material.RoofShingles,
			false,
			false
		)
	end
	-- Sharpened palisade along KeepBackWall flanking the crest tower.
	for _, side in { -1, 1 } do
		local suffix = if side < 0 then "W" else "E"
		buildPalisadeRow(
			ctx,
			parent,
			"KeepBackPalisade_" .. suffix,
			Vector3.new(side * 14, topY + 16, backZ),
			Vector3.new(side * 40, topY + 16, backZ),
			8,
			3.2
		)
	end
	-- Two rising smoke columns behind the keep.
	buildSmokeColumn(ctx, parent, "KeepSmoke_W", Vector3.new(-28, topY + 14, backZ - 14))
	buildSmokeColumn(ctx, parent, "KeepSmoke_E", Vector3.new(28, topY + 14, backZ - 14))

	for _, side in { -1, 1 } do
		local suffix = if side < 0 then "W" else "E"
		WorldParts.part(ctx, {
			name = "KeepSideWall_" .. suffix,
			size = Vector3.new(5, 11, daisS.Z),
			cframe = CFrame.new(side * halfW, topY + 5.5, daisC.Z),
			color = PALETTE.StoneDark,
			material = Enum.Material.Cobblestone,
			parent = parent,
		})
		buildPalisadeRow(
			ctx,
			parent,
			"KeepSidePalisade_" .. suffix,
			Vector3.new(side * halfW, topY + 11, daisC.Z + daisS.Z * 0.5 - 4),
			Vector3.new(side * halfW, topY + 11, daisC.Z - daisS.Z * 0.5 + 4),
			7,
			3.2
		)
		WorldParts.brazier(ctx, parent, "BossCornerBrazierFront_" .. suffix, Vector3.new(side * (halfW - 6), topY, -1332), PALETTE.EmberGlow, 1.25, 38)
		WorldParts.brazier(ctx, parent, "BossCornerBrazierBack_" .. suffix, Vector3.new(side * (halfW - 6), topY, -1382), PALETTE.EmberGlow, 1.25, 38)
		addEmbersToBrazier(parent, "BossCornerBrazierFront_" .. suffix)
		addEmbersToBrazier(parent, "BossCornerBrazierBack_" .. suffix)
		WorldParts.bannerPole(ctx, parent, "BossBanner_" .. suffix, Vector3.new(side * 16, topY, backZ + 4), 0, PALETTE.OutpostBanner, 16)
	end

	-- Inlaid circular dueling ring around CaptainSpawn for crisp spatial readability during sweep dodges.
	WorldParts.cylinder(
		ctx,
		parent,
		"BossArenaInlay",
		Vector3.new(OUTPOST.CAPTAIN_POS.X, topY + 0.02, OUTPOST.CAPTAIN_POS.Z),
		18,
		0.18,
		PALETTE.OutpostTrim,
		Enum.Material.Slate,
		false,
		false
	)

	WorldParts.registerMarker(ctx, "CaptainSpawn", OUTPOST.CAPTAIN_POS, OUTPOST.CAPTAIN_LOOK)
end

function OutpostBuilder.build(ctx: WorldParts.BuilderContext, rootFolder: Folder): Folder
	local outpostFolder = WorldParts.folder(rootFolder, "CinderwatchOutpost")
	local waypointsFolder = WorldParts.folder(outpostFolder, "FlightWaypoints")

	buildFlightWaypoints(ctx, waypointsFolder)
	buildMesaCliffs()
	WorldTerrain.snow(Vector3.new(-150, 40, -1460), Vector3.new(150, 130, -320), ConfigWorld.Snow.OUTPOST_LINE)
	buildLandingPad(ctx, outpostFolder)
	buildGarrisonCourtyard(ctx, outpostFolder)
	buildCaptainKeep(ctx, outpostFolder)

	return outpostFolder
end

return OutpostBuilder
