--!strict
-- Frames Highspire Citadel around the existing Workspace.TrainingYard near the origin.
-- Leaves the TrainingYard interior, WeaponRack, SpawnLocation, and RaiderTestArea completely untouched.
-- Adds four corner watchtowers, curtain walls, East Woods Gate, North Sky Overlook, and YardCenter marker.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local ConfigWorld = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("ConfigWorld"))
local WorldParts = require(script.Parent:WaitForChild("WorldParts"))

local PALETTE = ConfigWorld.Palette
local COLLEGE = ConfigWorld.College

local CollegeBuilder = {}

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
	WorldParts.part(ctx, {
		name = name .. "_RoofLower",
		size = Vector3.new(s * 0.85, 5.5, s * 0.85),
		cframe = CFrame.new(basePos + Vector3.new(0, h + 5.8, 0)),
		color = PALETTE.RoofSlate,
		material = Enum.Material.Slate,
		canCollide = false,
		castShadow = false,
		parent = parent,
	})
	WorldParts.part(ctx, {
		name = name .. "_RoofSpire",
		size = Vector3.new(s * 0.42, 7.5, s * 0.42),
		cframe = CFrame.new(basePos + Vector3.new(0, h + 11.8, 0)),
		color = PALETTE.RoofSlate,
		material = Enum.Material.Slate,
		canCollide = false,
		castShadow = false,
		parent = parent,
	})
	WorldParts.brazier(ctx, parent, name .. "_Beacon", basePos + Vector3.new(0, h + 15.5, 0), PALETTE.FlameGold, 0.9, 40)
end

local function buildCurtainSegment(
	ctx: WorldParts.BuilderContext,
	parent: Instance,
	name: string,
	center: Vector3,
	size: Vector3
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
	buildCurtainSegment(ctx, collegeFolder, "WestWall", Vector3.new(-halfX, wallH * 0.5, midZ), Vector3.new(wallT, wallH, spanZ))

	-- South curtain wall split around the Gatehouse Ramp entrance (X in [-12, +12]).
	local southSegW = halfX - COLLEGE.SOUTH_GATE_HALF_WIDTH
	local southSegCenterX = COLLEGE.SOUTH_GATE_HALF_WIDTH + southSegW * 0.5
	buildCurtainSegment(ctx, collegeFolder, "SouthWallW", Vector3.new(-southSegCenterX, wallH * 0.5, southZ), Vector3.new(southSegW, wallH, wallT))
	buildCurtainSegment(ctx, collegeFolder, "SouthWallE", Vector3.new(southSegCenterX, wallH * 0.5, southZ), Vector3.new(southSegW, wallH, wallT))

	-- East curtain wall split around the East Woods Gate (Z in [-12, +12]) leading to Eldervale Woods.
	local eastNorthLen = math.abs(northZ) - COLLEGE.EAST_GATE_HALF_WIDTH
	local eastNorthMidZ = -COLLEGE.EAST_GATE_HALF_WIDTH - eastNorthLen * 0.5
	local eastSouthLen = southZ - COLLEGE.EAST_GATE_HALF_WIDTH
	local eastSouthMidZ = COLLEGE.EAST_GATE_HALF_WIDTH + eastSouthLen * 0.5
	buildCurtainSegment(ctx, collegeFolder, "EastWallN", Vector3.new(halfX, wallH * 0.5, eastNorthMidZ), Vector3.new(wallT, wallH, eastNorthLen))
	buildCurtainSegment(ctx, collegeFolder, "EastWallS", Vector3.new(halfX, wallH * 0.5, eastSouthMidZ), Vector3.new(wallT, wallH, eastSouthLen))

	-- Grand East Woods Gate archway + guiding banners & braziers pointing straight toward Eldervale Woods.
	WorldParts.stoneArch(ctx, collegeFolder, "EastWoodsGate", Vector3.new(halfX, 0, 0), 90, 20, 17, 3.6, PALETTE.StoneDark, PALETTE.LimestoneCap)
	WorldParts.brazier(ctx, collegeFolder, "EastGateBrazierN", Vector3.new(halfX - 4, 0, -13), PALETTE.FlameAmber, 1.0, 30)
	WorldParts.brazier(ctx, collegeFolder, "EastGateBrazierS", Vector3.new(halfX - 4, 0, 13), PALETTE.FlameAmber, 1.0, 30)
	WorldParts.bannerPole(ctx, collegeFolder, "EastGateBannerN", Vector3.new(halfX + 4, 0, -13), 0, PALETTE.BannerCrimson, 14)
	WorldParts.bannerPole(ctx, collegeFolder, "EastGateBannerS", Vector3.new(halfX + 4, 0, 13), 180, PALETTE.BannerCrimson, 14)

	-- North curtain wall wings + wide open Sky Overlook framing the northern vista toward Cinderwatch Outpost.
	local northGapHalf = 22
	local northWingW = halfX - northGapHalf
	local northWingCenterX = northGapHalf + northWingW * 0.5
	buildCurtainSegment(ctx, collegeFolder, "NorthWallW", Vector3.new(-northWingCenterX, wallH * 0.5, northZ), Vector3.new(northWingW, wallH, wallT))
	buildCurtainSegment(ctx, collegeFolder, "NorthWallE", Vector3.new(northWingCenterX, wallH * 0.5, northZ), Vector3.new(northWingW, wallH, wallT))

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
		WorldParts.bannerPole(ctx, collegeFolder, `WestCourtyardBanner_{z}`, Vector3.new(-halfX + 5, 0, z), 90, PALETTE.BannerCrimson, 13)
	end

	-- Register YardCenter at the real TrainingYard center (or fallback near origin).
	local yardPos = detectYardCenter()
	WorldParts.registerMarker(ctx, "YardCenter", yardPos, yardPos + Vector3.new(0, 0, -50))

	return collegeFolder
end

return CollegeBuilder
