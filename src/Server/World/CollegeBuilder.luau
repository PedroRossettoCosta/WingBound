--!strict
-- Frames Highspire Citadel around the existing Workspace.TrainingYard near the origin.
-- Leaves the TrainingYard interior, WeaponRack, SpawnLocation, and RaiderTestArea completely untouched.
-- Adds four corner watchtowers, curtain walls, East Woods Gate, North Sky Overlook, and YardCenter marker.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local ConfigWorld = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("ConfigWorld"))
local WorldParts = require(script.Parent:WaitForChild("WorldParts"))
local WorldTerrain = require(script.Parent:WaitForChild("WorldTerrain"))

local PALETTE = ConfigWorld.Palette
local COLLEGE = ConfigWorld.College

local CollegeBuilder = {}

-- Meadow outside the North Gate: a dirt road through the raider field, with pines and rocks around it.
-- The fighting area itself (X -65..65, Z -195..-95) stays free of props.
local function buildNorthMeadow(ctx: WorldParts.BuilderContext, parent: Instance)
	local meadow = COLLEGE.NORTH_MEADOW
	local folder = Instance.new("Folder")
	folder.Name = "NorthMeadow"
	folder.Parent = parent
	WorldTerrain.forestFloor(meadow.LOW, meadow.HIGH, meadow.TOP, {
		{ a = Vector2.new(0, -78), b = Vector2.new(-6, -150), width = 13 },
		{ a = Vector2.new(-6, -150), b = Vector2.new(10, -260), width = 11 },
		{ a = Vector2.new(10, -260), b = Vector2.new(-10, -400), width = 9 },
	}, {})
	local rng = Random.new(1227)
	for i = 1, meadow.TREES do
		local x = rng:NextNumber(meadow.LOW.X + 12, meadow.HIGH.X - 12)
		local z = rng:NextNumber(meadow.LOW.Y + 12, -100)
		local scale, yaw = rng:NextNumber(0.9, 1.7), rng:NextNumber(0, 360)
		if math.abs(x) < 74 and z > -210 or math.abs(x) < 16 then
			continue
		end
		WorldParts.pineTree(ctx, folder, `MeadowPine_{i}`, Vector3.new(x, meadow.TOP, z), scale, yaw, PALETTE.PineMid)
	end
	for i, spot in meadow.ROCKS do
		WorldParts.rockCluster(ctx, folder, `MeadowRock_{i}`, Vector3.new(spot.X, meadow.TOP, spot.Y), 1.1 + (i % 3) * 0.4, i * 67, PALETTE.StoneMid, true)
	end
	for i, spot in { Vector2.new(-50, -230), Vector2.new(50, -250), Vector2.new(0, -330) } do
		WorldTerrain.fogBank(folder, `MeadowFog_{i}`, Vector3.new(spot.X, 3, spot.Y), Vector3.new(90, 3, 50), ConfigWorld.Fog.WOODS_SIZE, ConfigWorld.Fog.WOODS_RATE)
	end
end

local function detectYardCenter(): Vector3
	local yard = Workspace:FindFirstChild("TrainingYard")
	if yard then
		if yard:IsA("Model") then
			local cf, size = yard:GetBoundingBox()
			local bottomY = cf.Position.Y - size.Y * 0.5
			-- Keep ground Y sensible if TrainingYard includes buried or tall props.
			local groundY = if math.abs(bottomY) <= 4 then math.max(0, bottomY) else 0
			return Vector3.new(cf.Position.X, groundY, cf.Position.Z)
		else
			local sum = Vector3.zero
			local count = 0
			for _, desc in yard:GetDescendants() do
				if desc:IsA("BasePart") then
					sum += desc.Position
					count += 1
				end
			end
			if count > 0 then
				local avg = sum / count
				return Vector3.new(avg.X, 0, avg.Z)
			end
		end
	end
	return COLLEGE.YARD_FALLBACK_CENTER
end

local WINDOW_WARM_COLOR = Color3.fromRGB(255, 150, 60)

local function buildPyramidRoof(
	ctx: WorldParts.BuilderContext,
	parent: Instance,
	name: string,
	baseCenter: Vector3,
	baseWidth: number,
	height: number,
	color: Color3,
	material: Enum.Material
)
	-- Four CornerWedgeParts meeting at the apex form a watertight pyramid (matches pine canopy pattern).
	local mid = baseCenter + Vector3.new(0, height * 0.5, 0)
	local half = baseWidth * 0.5
	for quarter = 0, 3 do
		local c = Instance.new("CornerWedgePart")
		c.Name = `{name}_Face{quarter + 1}`
		c.Size = Vector3.new(half, height, half)
		c.CFrame = CFrame.new(mid) * CFrame.Angles(0, math.rad(quarter * 90), 0) * CFrame.new(-half * 0.5, 0, half * 0.5)
		c.Color = color
		c.Material = material
		c.Anchored = true
		c.CanCollide = false
		c.CanQuery = false
		c.CanTouch = false
		c.CastShadow = false
		c.Parent = parent
		ctx.partCount += 1
	end
end

local function buildWatchtower(ctx: WorldParts.BuilderContext, parent: Instance, name: string, basePos: Vector3)
	local s = COLLEGE.TOWER_SIZE
	local h = COLLEGE.TOWER_HEIGHT

	-- Plinth + tower shaft + wider crenellated battlement crown + slate spire cap + beacon brazier.
	WorldParts.part(ctx, {
		name = name .. "_Plinth",
		size = Vector3.new(s + 2.5, 5, s + 2.5),
		cframe = CFrame.new(basePos + Vector3.new(0, 2.5, 0)),
		color = PALETTE.StoneDark,
		material = Enum.Material.Cobblestone,
		parent = parent,
	})
	WorldParts.part(ctx, {
		name = name .. "_Shaft",
		size = Vector3.new(s, h - 5, s),
		cframe = CFrame.new(basePos + Vector3.new(0, 5 + (h - 5) * 0.5, 0)),
		color = PALETTE.StoneMid,
		material = Enum.Material.Cobblestone,
		parent = parent,
	})
	WorldParts.part(ctx, {
		name = name .. "_Crown",
		size = Vector3.new(s + 3, 3.2, s + 3),
		cframe = CFrame.new(basePos + Vector3.new(0, h + 1.6, 0)),
		color = PALETTE.LimestoneCap,
		material = Enum.Material.Slate,
		castShadow = false,
		parent = parent,
	})
	-- Four corner merlons + pitched slate pyramid roof cap for a strong war-college silhouette.
	local merlonOff = (s + 2) * 0.5 - 1.2
	for _, sx in { -1, 1 } do
		for _, sz in { -1, 1 } do
			WorldParts.part(ctx, {
				name = `{name}_Merlon_{sx}_{sz}`,
				size = Vector3.new(2.6, 3.2, 2.6),
				cframe = CFrame.new(basePos + Vector3.new(sx * merlonOff, h + 4.8, sz * merlonOff)),
				color = PALETTE.StoneDark,
				material = Enum.Material.Cobblestone,
				canCollide = false,
				castShadow = false,
				parent = parent,
			})
		end
	end
	-- 4-sided pyramid roof from CornerWedgeParts (height 12) for a strong war-college silhouette.
	buildPyramidRoof(
		ctx,
		parent,
		name .. "_Roof",
		basePos + Vector3.new(0, h + 3.2, 0),
		s + 2.4,
		12,
		PALETTE.RoofSlate,
		Enum.Material.RoofShingles
	)
	-- 4 exterior stone buttresses (one per face) with sloped wedge caps.
	local buttressH = h * 0.72
	local faceDirs = {
		{ suffix = "N", dir = Vector3.new(0, 0, -1), yaw = 0 },
		{ suffix = "S", dir = Vector3.new(0, 0, 1), yaw = 180 },
		{ suffix = "E", dir = Vector3.new(1, 0, 0), yaw = -90 },
		{ suffix = "W", dir = Vector3.new(-1, 0, 0), yaw = 90 },
	}
	for _, face in faceDirs do
		local bCenter = basePos + face.dir * (s * 0.5 + 1.0) + Vector3.new(0, buttressH * 0.5, 0)
		local bCF = CFrame.new(bCenter) * CFrame.Angles(0, math.rad(face.yaw), 0)
		WorldParts.part(ctx, {
			name = `{name}_Buttress_{face.suffix}`,
			size = Vector3.new(2.8, buttressH, 2.2),
			cframe = bCF,
			color = PALETTE.StoneDark,
			material = Enum.Material.Cobblestone,
			canCollide = false,
			canQuery = false,
			canTouch = false,
			castShadow = false,
			parent = parent,
		})
		-- Sloped top cap leaning inward toward the tower shaft (wedge high edge at +Z, local -Z faces outward).
		WorldParts.wedge(
			ctx,
			parent,
			`{name}_ButtressCap_{face.suffix}`,
			Vector3.new(2.8, 3.0, 2.2),
			CFrame.new(basePos + face.dir * (s * 0.5 + 1.0) + Vector3.new(0, buttressH + 1.5, 0))
				* CFrame.Angles(0, math.rad(face.yaw), 0),
			PALETTE.LimestoneCap,
			Enum.Material.Slate,
			false,
			false
		)
		-- Two warm arrow-slit windows (0.6 x 3) on each tower face.
		for wIdx, wy in { h * 0.52, h * 0.78 } do
			WorldParts.part(ctx, {
				name = `{name}_Window_{face.suffix}{wIdx}`,
				size = Vector3.new(0.6, 3, 0.5),
				cframe = CFrame.new(basePos + face.dir * (s * 0.5 + 0.02) + Vector3.new(0, wy, 0))
					* CFrame.Angles(0, math.rad(face.yaw), 0)
					* CFrame.new(3.5, 0, 0), -- beside the buttress
				color = WINDOW_WARM_COLOR,
				material = Enum.Material.Neon,
				canCollide = false,
				canQuery = false,
				canTouch = false,
				castShadow = false,
				parent = parent,
			})
		end
	end
	WorldParts.brazier(ctx, parent, name .. "_Beacon", basePos + Vector3.new(0, h + 15.2, 0), PALETTE.FlameGold, 0.9, 40)
end

local function buildCurtainSegment(
	ctx: WorldParts.BuilderContext,
	parent: Instance,
	name: string,
	center: Vector3,
	size: Vector3,
	outDir: Vector3
)
	WorldParts.part(ctx, {
		name = name,
		size = size,
		cframe = CFrame.new(center),
		color = PALETTE.StoneDark,
		material = Enum.Material.Cobblestone,
		parent = parent,
	})
	-- Limestone coping cap along the top of the curtain wall.
	WorldParts.part(ctx, {
		name = name .. "_Cap",
		size = Vector3.new(size.X + 0.8, 1.4, size.Z + 0.8),
		cframe = CFrame.new(center + Vector3.new(0, size.Y * 0.5 + 0.7, 0)),
		color = PALETTE.LimestoneCap,
		material = Enum.Material.Slate,
		canCollide = false,
		castShadow = false,
		parent = parent,
	})

	local alongX = size.X >= size.Z
	local wallLen = if alongX then size.X else size.Z
	local wallThick = if alongX then size.Z else size.X
	local merlonY = center.Y + size.Y * 0.5 + 1.4 + 1.5
	local merlonSize = if alongX then Vector3.new(5, 3, 2.5) else Vector3.new(2.5, 3, 5)
	local halfSpan = wallLen * 0.5 - 3.5

	-- Merlons (2.5 x 3 x 5) every 6 studs along the wall coping.
	local mIdx = 0
	for offset = -halfSpan, halfSpan, 6 do
		mIdx += 1
		local mPos = if alongX
			then Vector3.new(center.X + offset, merlonY, center.Z)
			else Vector3.new(center.X, merlonY, center.Z + offset)
		WorldParts.part(ctx, {
			name = `{name}_Merlon_{mIdx}`,
			size = merlonSize,
			cframe = CFrame.new(mPos),
			color = PALETTE.StoneMid,
			material = Enum.Material.Cobblestone,
			canCollide = false,
			canQuery = false,
			canTouch = false,
			castShadow = false,
			parent = parent,
		})
	end

	-- Exterior stone buttresses every 20 studs (strictly on the outer face away from TrainingYard).
	local buttressH = size.Y * 0.86
	local buttressSize = if alongX then Vector3.new(3.0, buttressH, 2.6) else Vector3.new(2.6, buttressH, 3.0)
	local buttressY = center.Y - size.Y * 0.5 + buttressH * 0.5
	local bHalfSpan = wallLen * 0.5 - 10
	local bIdx = 0
	for offset = -bHalfSpan, bHalfSpan, 20 do
		bIdx += 1
		local alongVec = if alongX then Vector3.new(offset, 0, 0) else Vector3.new(0, 0, offset)
		local bPos = Vector3.new(center.X, buttressY, center.Z) + alongVec + outDir * (wallThick * 0.5 + 1.1)
		WorldParts.part(ctx, {
			name = `{name}_Buttress_{bIdx}`,
			size = buttressSize,
			cframe = CFrame.new(bPos),
			color = PALETTE.StoneDark,
			material = Enum.Material.Cobblestone,
			canCollide = false,
			canQuery = false,
			canTouch = false,
			castShadow = false,
			parent = parent,
		})
	end
end

function CollegeBuilder.build(ctx: WorldParts.BuilderContext, rootFolder: Folder): Folder
	local collegeFolder = WorldParts.folder(rootFolder, "HighspireCitadel")
	local halfX = COLLEGE.WALL_HALF_X
	local southZ = COLLEGE.WALL_SOUTH_Z
	local northZ = COLLEGE.WALL_NORTH_Z
	local wallH = COLLEGE.WALL_HEIGHT
	local wallT = COLLEGE.WALL_THICKNESS
	local midZ = (southZ + northZ) * 0.5
	local spanZ = southZ - northZ

	-- Only add a fallback yard floor if Workspace has neither Baseplate nor TrainingYard (e.g., blank place test).
	if not Workspace:FindFirstChild("Baseplate") and not Workspace:FindFirstChild("TrainingYard") then
		WorldParts.topBlock(
			ctx,
			collegeFolder,
			"FallbackYardFloor",
			Vector3.new(0, 0, midZ),
			Vector3.new(halfX * 2 + 12, 4, spanZ + 12),
			PALETTE.StoneMid,
			Enum.Material.Cobblestone,
			true,
			false
		)
	end

	-- Four corner watchtowers defining the Highspire Citadel silhouette from both the Bridge and the sky.
	buildWatchtower(ctx, collegeFolder, "TowerSW", Vector3.new(-halfX, 0, southZ))
	buildWatchtower(ctx, collegeFolder, "TowerSE", Vector3.new(halfX, 0, southZ))
	buildWatchtower(ctx, collegeFolder, "TowerNW", Vector3.new(-halfX, 0, northZ))
	buildWatchtower(ctx, collegeFolder, "TowerNE", Vector3.new(halfX, 0, northZ))

	-- West curtain wall (solid fortress boundary).
	buildCurtainSegment(ctx, collegeFolder, "WestWall", Vector3.new(-halfX, wallH * 0.5, midZ), Vector3.new(wallT, wallH, spanZ), Vector3.new(-1, 0, 0))

	-- South curtain wall split around the Gatehouse Ramp entrance (X in [-12, +12]).
	local southSegW = halfX - COLLEGE.SOUTH_GATE_HALF_WIDTH
	local southSegCenterX = COLLEGE.SOUTH_GATE_HALF_WIDTH + southSegW * 0.5
	buildCurtainSegment(ctx, collegeFolder, "SouthWallW", Vector3.new(-southSegCenterX, wallH * 0.5, southZ), Vector3.new(southSegW, wallH, wallT), Vector3.new(0, 0, 1))
	buildCurtainSegment(ctx, collegeFolder, "SouthWallE", Vector3.new(southSegCenterX, wallH * 0.5, southZ), Vector3.new(southSegW, wallH, wallT), Vector3.new(0, 0, 1))

	-- East curtain wall split around the East Woods Gate (Z in [-12, +12]) leading to Eldervale Woods.
	local eastNorthLen = math.abs(northZ) - COLLEGE.EAST_GATE_HALF_WIDTH
	local eastNorthMidZ = -COLLEGE.EAST_GATE_HALF_WIDTH - eastNorthLen * 0.5
	local eastSouthLen = southZ - COLLEGE.EAST_GATE_HALF_WIDTH
	local eastSouthMidZ = COLLEGE.EAST_GATE_HALF_WIDTH + eastSouthLen * 0.5
	buildCurtainSegment(ctx, collegeFolder, "EastWallN", Vector3.new(halfX, wallH * 0.5, eastNorthMidZ), Vector3.new(wallT, wallH, eastNorthLen), Vector3.new(1, 0, 0))
	buildCurtainSegment(ctx, collegeFolder, "EastWallS", Vector3.new(halfX, wallH * 0.5, eastSouthMidZ), Vector3.new(wallT, wallH, eastSouthLen), Vector3.new(1, 0, 0))

	-- Grand East Woods Gate archway + guiding banners & braziers pointing straight toward Eldervale Woods.
	WorldParts.stoneArch(ctx, collegeFolder, "EastWoodsGate", Vector3.new(halfX, 0, 0), 90, 20, 17, 3.6, PALETTE.StoneDark, PALETTE.LimestoneCap)
	WorldParts.brazier(ctx, collegeFolder, "EastGateBrazierN", Vector3.new(halfX - 4, 0, -13), PALETTE.FlameAmber, 1.0, 30)
	WorldParts.brazier(ctx, collegeFolder, "EastGateBrazierS", Vector3.new(halfX - 4, 0, 13), PALETTE.FlameAmber, 1.0, 30)
	WorldParts.bannerPole(ctx, collegeFolder, "EastGateBannerN", Vector3.new(halfX + 4, 0, -13), 0, PALETTE.BannerBlue, 14)
	WorldParts.bannerPole(ctx, collegeFolder, "EastGateBannerS", Vector3.new(halfX + 4, 0, 13), 180, PALETTE.BannerBlue, 14)

	-- North curtain wall wings + wide open Sky Overlook framing the northern vista toward Cinderwatch Outpost.
	local northGapHalf = 22
	local northWingW = halfX - northGapHalf
	local northWingCenterX = northGapHalf + northWingW * 0.5
	buildCurtainSegment(ctx, collegeFolder, "NorthWallW", Vector3.new(-northWingCenterX, wallH * 0.5, northZ), Vector3.new(northWingW, wallH, wallT), Vector3.new(0, 0, -1))
	buildCurtainSegment(ctx, collegeFolder, "NorthWallE", Vector3.new(northWingCenterX, wallH * 0.5, northZ), Vector3.new(northWingW, wallH, wallT), Vector3.new(0, 0, -1))

	-- Elevated dragon launch/overlook threshold trim along North Gate (does not block path to RaiderTestArea).
	WorldParts.topBlock(
		ctx,
		collegeFolder,
		"NorthLaunchThreshold",
		COLLEGE.NORTH_OVERLOOK_CENTER,
		Vector3.new(40, 0.5, 16),
		PALETTE.StoneLight,
		Enum.Material.Slate,
		true,
		false
	)
	WorldParts.topBlock(
		ctx,
		collegeFolder,
		"NorthLaunchInlay",
		COLLEGE.NORTH_OVERLOOK_CENTER + Vector3.new(0, 0.08, 0),
		Vector3.new(26, 0.2, 6),
		PALETTE.LandingGold,
		Enum.Material.Metal,
		false,
		false
	)
	for _, side in { -1, 1 } do
		local suffix = if side < 0 then "W" else "E"
		WorldParts.brazier(ctx, collegeFolder, "NorthLaunchBrazier_" .. suffix, Vector3.new(side * 20, 0, northZ), PALETTE.BeaconCyan, 1.1, 34)
		WorldParts.bannerPole(ctx, collegeFolder, "NorthLaunchBanner_" .. suffix, Vector3.new(side * 24, 0, northZ + 4), if side < 0 then 90 else -90, PALETTE.BannerGold, 15)
	end

	-- Interior decorative war-college banners along the west wall so the TrainingYard feels grounded inside a fortress.
	for _, z in { -40, -10, 20 } do
		WorldParts.bannerPole(ctx, collegeFolder, `WestCourtyardBanner_{z}`, Vector3.new(-halfX + 5, 0, z), 90, PALETTE.BannerBlue, 13)
	end

	buildNorthMeadow(ctx, collegeFolder)

	-- Register YardCenter at the real TrainingYard center (or fallback near origin).
	local yardPos = detectYardCenter()
	WorldParts.registerMarker(ctx, "YardCenter", yardPos, yardPos + Vector3.new(0, 0, -50))

	return collegeFolder
end

return CollegeBuilder
