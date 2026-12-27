--!strict
-- Builds Eldervale Woods: the secluded bonding forest east of Highspire Citadel.
-- Includes the Ridge Pass (WoodsEntrance), branching dirt trails, lantern guideposts,
-- valley rim cliffs, deterministic stylized pine groves, and 6 distinct themed dragon clearings (DragonSpot1..6).

local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local ConfigWorld = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("ConfigWorld"))
local WorldParts = require(script.Parent:WaitForChild("WorldParts"))
local WorldTerrain = require(script.Parent:WaitForChild("WorldTerrain"))

local PALETTE = ConfigWorld.Palette
local WOODS = ConfigWorld.Woods

type Segment2D = { a: Vector2, b: Vector2 }
type TrailSpec = { from: Vector3, to: Vector3, width: number }

local WoodsBuilder = {}

-- Shortest distance from point P to line segment AB in XZ plane (keeps trees off forest trails).
local function pointToSegmentDist(p: Vector2, seg: Segment2D): number
	local ab = seg.b - seg.a
	local lenSq = ab:Dot(ab)
	if lenSq < 0.0001 then
		return (p - seg.a).Magnitude
	end
	local t = math.clamp((p - seg.a):Dot(ab) / lenSq, 0, 1)
	local proj = seg.a + ab * t
	return (p - proj).Magnitude
end

local LANTERN_HEIGHT = 9
local LANTERN_LAMP = Vector3.new(1.45, 0.6, 0)

local function buildTrailLantern(ctx: WorldParts.BuilderContext, parent: Instance, name: string, pos: Vector3)
	-- The model's lamp hangs from an arm: this is where its glass is when the post is LANTERN_HEIGHT tall.
	local post = WorldParts.prop(ctx, parent, name .. "_Post", "Lantern", CFrame.new(pos), LANTERN_HEIGHT, true)
	if post then
		local lampAt = Instance.new("Attachment")
		lampAt.Position = LANTERN_LAMP
		lampAt.Parent = post
		local light = Instance.new("PointLight")
		light.Color = PALETTE.FlameAmber
		light.Brightness = 1.8
		light.Range = 24
		light.Shadows = false
		light.Parent = lampAt
		return
	end
	WorldParts.part(ctx, {
		name = name .. "_Post",
		size = Vector3.new(0.9, 7.5, 0.9),
		cframe = CFrame.new(pos + Vector3.new(0, 3.75, 0)),
		color = PALETTE.TimberDark,
		material = Enum.Material.Wood,
		castShadow = false,
		parent = parent,
	})
	local lamp = WorldParts.part(ctx, {
		name = name .. "_Lamp",
		size = Vector3.new(0.9, 1.1, 0.9),
		cframe = CFrame.new(pos + Vector3.new(0, 8.1, 0)),
		color = PALETTE.FlameAmber,
		material = Enum.Material.Neon,
		canCollide = false,
		canQuery = false,
		castShadow = false,
		parent = parent,
	})
	local light = Instance.new("PointLight")
	light.Color = PALETTE.FlameAmber
	light.Brightness = 1.4
	light.Range = 22
	light.Shadows = false
	light.Parent = lamp
end

local function buildClearingLandmark(ctx: WorldParts.BuilderContext, parent: Instance, clearing: ConfigWorld.ClearingDef)
	local c = clearing.center
	local r = clearing.radius

	-- Raised clearings (Difficulty 3) sit atop a natural stone shelf with a wide walkable ramp on the west side.
	if c.Y > WOODS.FLOOR_Y + 0.5 then
		local shelfH = c.Y - WOODS.FLOOR_Y + 1.0
		WorldParts.cylinder(
			ctx,
			parent,
			clearing.name .. "_Plateau",
			Vector3.new(c.X, WOODS.FLOOR_Y - 1.0, c.Z),
			r + 4,
			shelfH,
			if clearing.theme == "Obsidian" then PALETTE.ObsidianRock else PALETTE.BasaltCliff,
			Enum.Material.Slate,
			true,
			true
		)
		-- Walkable west approach ramp: rotated +90 deg around Y so local -Z (low) is West (-X) and local +Z (tall) is East (+X).
		local rampRise = c.Y - WOODS.FLOOR_Y
		local rampLen = 22
		local rampCenterX = c.X - (r + 1) - rampLen * 0.5 + 4
		WorldParts.wedge(
			ctx,
			parent,
			clearing.name .. "_Ramp",
			Vector3.new(16, rampRise, rampLen),
			CFrame.new(rampCenterX, WOODS.FLOOR_Y + rampRise * 0.5, c.Z) * CFrame.Angles(0, math.rad(90), 0),
			PALETTE.StoneMid,
			Enum.Material.Slate,
			true,
			false
		)
	end -- low clearings are painted into the ground (WorldTerrain.forestFloor)

	-- Theme landmarks arranged cleanly around the outer perimeter (radius ~ r - 4) so the center stays clear for combat.
	local ringR = r - 4
	if clearing.theme == "Meadow" then
		for i = 0, 5 do
			local angle = math.rad(i * 60 + 20)
			local pos = c + Vector3.new(math.cos(angle) * ringR, 0, math.sin(angle) * ringR)
			WorldParts.rockCluster(ctx, parent, `{clearing.name}_MossRock{i}`, pos, 1.0, i * 47, PALETTE.StoneLight, true)
		end
	elseif clearing.theme == "Brook" then
		-- Reflective blue brookstone stream curving along the east edge of the clearing.
		WorldParts.part(ctx, {
			name = clearing.name .. "_Brook",
			size = Vector3.new(12, 0.25, r * 1.45),
			cframe = CFrame.new(c + Vector3.new(ringR - 4, 0.08, 0)) * CFrame.Angles(0, math.rad(12), 0),
			color = PALETTE.BrookWater,
			material = Enum.Material.Glass,
			transparency = 0.25,
			canCollide = false,
			canQuery = false,
			castShadow = false,
			parent = parent,
		})
		for _, dz in { -18, 0, 18 } do
			WorldParts.rockCluster(ctx, parent, `{clearing.name}_BankRock_{dz}`, c + Vector3.new(ringR + 1, 0, dz), 1.15, dz * 3, PALETTE.StoneMid, true)
		end
	elseif clearing.theme == "Monoliths" then
		-- Circle of 6 tall weathered standing stones framing the clearing.
		for i = 0, 5 do
			local angle = math.rad(i * 60 + 15)
			local pos = c + Vector3.new(math.cos(angle) * ringR, 0, math.sin(angle) * ringR)
			local stoneH = 12 + (i % 3) * 4
			local face = CFrame.lookAt(pos, Vector3.new(c.X, pos.Y, c.Z))
			if WorldParts.prop(ctx, parent, `{clearing.name}_Monolith{i}`, "Monolith", face * CFrame.new(0, -0.6, 0), stoneH, true) then
				continue
			end
			WorldParts.part(ctx, {
				name = `{clearing.name}_Monolith{i}`,
				size = Vector3.new(3.4, stoneH, 2.4),
				cframe = CFrame.new(pos + Vector3.new(0, stoneH * 0.48, 0))
					* CFrame.Angles(math.rad((i % 2 * 2 - 1) * 6), angle, math.rad(4)),
				color = PALETTE.StoneMid,
				material = Enum.Material.Slate,
				parent = parent,
			})
		end
	elseif clearing.theme == "Scorched" then
		-- Glowing ember-cracked basalt rocks around a charred clearing perimeter.
		for i = 0, 5 do
			local angle = math.rad(i * 60 + 10)
			local pos = c + Vector3.new(math.cos(angle) * ringR, 0, math.sin(angle) * ringR)
			WorldParts.rockCluster(ctx, parent, `{clearing.name}_CharRock{i}`, pos, 1.2, i * 55, PALETTE.ObsidianRock, true)
			WorldParts.part(ctx, {
				name = `{clearing.name}_Ember{i}`,
				size = Vector3.new(2.2, 0.5, 2.2),
				cframe = CFrame.new(pos + Vector3.new(0, 0.35, 0)),
				color = PALETTE.EmberGlow,
				material = Enum.Material.Neon,
				canCollide = false,
				canQuery = false,
				castShadow = false,
				parent = parent,
			})
		end
	elseif clearing.theme == "Crag" then
		-- Jagged alpine spires ringing the eastern cliff back of the amphitheater.
		for i = -2, 2 do
			local angle = math.rad(i * 34)
			local pos = c + Vector3.new(math.cos(angle) * ringR, 0, math.sin(angle) * ringR)
			local spireH = 16 + (2 - math.abs(i)) * 6
			WorldParts.part(ctx, {
				name = `{clearing.name}_Spire{i}`,
				size = Vector3.new(6, spireH, 6),
				cframe = CFrame.new(pos + Vector3.new(0, spireH * 0.45, 0)) * CFrame.Angles(math.rad(8), angle, math.rad(-6)),
				color = PALETTE.StoneLight,
				material = Enum.Material.Rock,
				parent = parent,
			})
		end
	elseif clearing.theme == "Obsidian" then
		-- Deep mystic sanctuary: twin dark stone arches + subtle glowing crystal braziers.
		WorldParts.stoneArch(ctx, parent, clearing.name .. "_BackArch", c + Vector3.new(ringR - 4, 0, 0), 90, 16, 18, 3.6, PALETTE.ObsidianRock, clearing.accentColor)
		WorldParts.brazier(ctx, parent, clearing.name .. "_BrazierN", c + Vector3.new(ringR - 6, 0, -14), clearing.accentColor, 1.0, 30)
		WorldParts.brazier(ctx, parent, clearing.name .. "_BrazierS", c + Vector3.new(ringR - 6, 0, 14), clearing.accentColor, 1.0, 30)
	end

	WorldParts.registerMarker(ctx, clearing.marker, c, clearing.lookAt)
end

local function buildMossyBoulder(
	ctx: WorldParts.BuilderContext,
	parent: Instance,
	name: string,
	groundPos: Vector3,
	scale: number,
	yawDeg: number
)
	local base = CFrame.new(groundPos) * CFrame.Angles(0, math.rad(yawDeg), 0)
	if WorldParts.prop(ctx, parent, name, "Boulder", base * CFrame.new(0, -0.6 * scale, 0), 4.2 * scale) then
		WorldParts.prop(ctx, parent, name .. "_Fern", "Fern", base * CFrame.new(3.4 * scale, 0, 1.5 * scale), 2.2 * scale)
		return
	end
	WorldParts.part(ctx, {
		name = name .. "_Rock",
		size = Vector3.new(5.0 * scale, 3.2 * scale, 4.4 * scale),
		cframe = base * CFrame.new(0, 1.3 * scale, 0) * CFrame.Angles(math.rad(6), math.rad(12), math.rad(-5)),
		color = PALETTE.StoneMid,
		material = Enum.Material.Rock,
		canCollide = false,
		canQuery = false,
		canTouch = false,
		castShadow = false,
		parent = parent,
	})
	WorldParts.part(ctx, {
		name = name .. "_Moss",
		size = Vector3.new(4.2 * scale, 0.8 * scale, 3.6 * scale),
		cframe = base * CFrame.new(0, 2.75 * scale, 0) * CFrame.Angles(math.rad(6), math.rad(12), math.rad(-5)),
		color = PALETTE.ForestMoss,
		material = Enum.Material.LeafyGrass,
		canCollide = false,
		canQuery = false,
		canTouch = false,
		castShadow = false,
		parent = parent,
	})
end

local function buildFallenLog(
	ctx: WorldParts.BuilderContext,
	parent: Instance,
	name: string,
	groundPos: Vector3,
	length: number,
	diameter: number,
	yawDeg: number
)
	local cf = CFrame.new(groundPos + Vector3.new(0, diameter * 0.42, 0)) * CFrame.Angles(0, math.rad(yawDeg), 0)
	if WorldParts.prop(ctx, parent, name, "Log", cf * CFrame.new(0, -diameter * 0.55, 0), diameter * 2.6) then
		return
	end
	WorldParts.part(ctx, {
		name = name .. "_Trunk",
		size = Vector3.new(length, diameter, diameter),
		cframe = cf,
		color = PALETTE.BarkBrown,
		material = Enum.Material.Wood,
		shape = Enum.PartType.Cylinder,
		canCollide = false,
		canQuery = false,
		canTouch = false,
		castShadow = false,
		parent = parent,
	})
	WorldParts.part(ctx, {
		name = name .. "_Moss",
		size = Vector3.new(length * 0.72, 0.5, diameter * 0.6),
		cframe = cf * CFrame.new(0, diameter * 0.48, 0),
		color = PALETTE.ForestMoss,
		material = Enum.Material.LeafyGrass,
		canCollide = false,
		canQuery = false,
		canTouch = false,
		castShadow = false,
		parent = parent,
	})
end

local function buildMossyBoulders(
	ctx: WorldParts.BuilderContext,
	parent: Instance,
	trailSegments: { Segment2D }
)
	local rng = Random.new(WOODS.TREE_SEED + 101)
	local placed: { Vector2 } = {}
	local targetCount = 40
	local attempts = 0
	local maxAttempts = targetCount * 16

	while #placed < targetCount and attempts < maxAttempts do
		attempts += 1
		local bx = rng:NextNumber(WOODS.MIN_X + 16, WOODS.MAX_X - 16)
		local bz = rng:NextNumber(WOODS.MIN_Z + 16, WOODS.MAX_Z - 16)
		local pt = Vector2.new(bx, bz)

		if (pt - Vector2.new(WOODS.ENTRANCE_POS.X, WOODS.ENTRANCE_POS.Z)).Magnitude < 26 then
			continue
		end

		local blocked = false
		for _, clearing in WOODS.CLEARINGS do
			local c2 = Vector2.new(clearing.center.X, clearing.center.Z)
			if (pt - c2).Magnitude < clearing.radius + 7 then
				blocked = true
				break
			end
		end
		if blocked then
			continue
		end

		for _, seg in trailSegments do
			if pointToSegmentDist(pt, seg) < 11 then
				blocked = true
				break
			end
		end
		if blocked then
			continue
		end

		for _, prev in placed do
			if (pt - prev).Magnitude < 16 then
				blocked = true
				break
			end
		end
		if blocked then
			continue
		end

		table.insert(placed, pt)
		local scale = rng:NextNumber(0.85, 1.45)
		local yaw = rng:NextNumber(0, 360)
		buildMossyBoulder(ctx, parent, `MossyBoulder_{#placed}`, Vector3.new(bx, WOODS.FLOOR_Y, bz), scale, yaw)
	end
end

local function buildFallenLogs(ctx: WorldParts.BuilderContext, parent: Instance)
	local logs = {
		{ pos = Vector3.new(235, WOODS.FLOOR_Y, -135), len = 18, diam = 2.6, yaw = 24 },
		{ pos = Vector3.new(245, WOODS.FLOOR_Y, 138), len = 16, diam = 2.4, yaw = -32 },
		{ pos = Vector3.new(385, WOODS.FLOOR_Y, -148), len = 20, diam = 2.8, yaw = 14 },
	}
	for i, log in logs do
		buildFallenLog(ctx, parent, `FallenLog_{i}`, log.pos, log.len, log.diam, log.yaw)
	end
end

local function buildRimPines(ctx: WorldParts.BuilderContext, parent: Instance)
	local rng = Random.new(WOODS.TREE_SEED + 202)
	local foliageColors = { PALETTE.PineDark, PALETTE.PineMid, PALETTE.PineBright }
	local rimSpots: { Vector2 } = {}

	-- North and South valley rims just inside the cliff line.
	for x = WOODS.MIN_X + 24, WOODS.MAX_X - 24, 42 do
		table.insert(rimSpots, Vector2.new(x, WOODS.MIN_Z + 12))
		table.insert(rimSpots, Vector2.new(x, WOODS.MAX_Z - 12))
	end
	-- East valley rim.
	for z = WOODS.MIN_Z + 48, WOODS.MAX_Z - 48, 42 do
		table.insert(rimSpots, Vector2.new(WOODS.MAX_X - 12, z))
	end
	-- West ridge flanks, keeping the Ridge Pass gap (Z in [-28, 28]) wide open.
	for _, z in { -156, -110, -64, 64, 110, 156 } do
		table.insert(rimSpots, Vector2.new(WOODS.MIN_X + 20, z))
	end

	local count = 0
	for _, pt in rimSpots do
		local jx = pt.X + rng:NextNumber(-5, 5)
		local jz = pt.Y + rng:NextNumber(-5, 5)
		local jpt = Vector2.new(jx, jz)

		local blocked = false
		for _, clearing in WOODS.CLEARINGS do
			local c2 = Vector2.new(clearing.center.X, clearing.center.Z)
			if (jpt - c2).Magnitude < clearing.radius + 9 then
				blocked = true
				break
			end
		end
		if blocked then
			continue
		end

		count += 1
		local scale = rng:NextNumber(1.65, 1.9)
		local yaw = rng:NextNumber(0, 360)
		local color = foliageColors[rng:NextInteger(1, #foliageColors)]
		WorldParts.pineTree(ctx, parent, `RimPine_{count}`, Vector3.new(jx, WOODS.FLOOR_Y, jz), scale, yaw, color)
	end
end

local function buildValleyRidges(ctx: WorldParts.BuilderContext, parent: Instance)
	-- West ridge framing the pass between Highspire Citadel and Eldervale Woods (leaves Z in [-18, +18] open).
	local westRidgeBluffs = {
		{ pos = Vector3.new(98, 22, -110), size = Vector3.new(26, 48, 178) },
		{ pos = Vector3.new(98, 22, 110), size = Vector3.new(26, 48, 178) },
	}
	for i, bluff in westRidgeBluffs do
		WorldTerrain.cliff(CFrame.new(bluff.pos), bluff.size, { seed = 300 + i, bulge = 3, rise = 6, grass = true })
	end

	-- Surrounding valley cliff walls (North, South, East) creating a natural secluded forest bowl.
	local perimeterBluffs = {
		{ name = "NorthCliffW", pos = Vector3.new(210, 26, WOODS.MIN_Z - 14), size = Vector3.new(240, 58, 34) },
		{ name = "NorthCliffE", pos = Vector3.new(430, 30, WOODS.MIN_Z - 14), size = Vector3.new(210, 66, 34) },
		{ name = "SouthCliffW", pos = Vector3.new(210, 26, WOODS.MAX_Z + 14), size = Vector3.new(240, 58, 34) },
		{ name = "SouthCliffE", pos = Vector3.new(430, 30, WOODS.MAX_Z + 14), size = Vector3.new(210, 66, 34) },
		{ name = "EastCliffN", pos = Vector3.new(WOODS.MAX_X + 16, 34, -100), size = Vector3.new(38, 74, 230) },
		{ name = "EastCliffS", pos = Vector3.new(WOODS.MAX_X + 16, 34, 100), size = Vector3.new(38, 74, 230) },
	}
	for i, bluff in perimeterBluffs do
		WorldTerrain.cliff(CFrame.new(bluff.pos), bluff.size, { seed = 310 + i, bulge = 6, rise = 12, grass = true })
	end

	-- Rock has slopes, so invisible walls along the ridges keep players on foot inside.
	local westX, eastX, rimZ = 98, WOODS.MAX_X + 16, WOODS.MAX_Z + 14
	local passZ = 19 -- the open pass to the college
	local walls = {
		{ pos = Vector3.new((westX + eastX) * 0.5, 80, -rimZ), size = Vector3.new(eastX - westX + 2, 160, 2) },
		{ pos = Vector3.new((westX + eastX) * 0.5, 80, rimZ), size = Vector3.new(eastX - westX + 2, 160, 2) },
		{ pos = Vector3.new(eastX, 80, 0), size = Vector3.new(2, 160, rimZ * 2) },
		{ pos = Vector3.new(westX, 80, -(rimZ + passZ) * 0.5), size = Vector3.new(2, 160, rimZ - passZ) },
		{ pos = Vector3.new(westX, 80, (rimZ + passZ) * 0.5), size = Vector3.new(2, 160, rimZ - passZ) },
	}
	for i, wall in walls do
		local part = WorldParts.part(ctx, {
			name = `RidgeWall_{i}`,
			size = wall.size,
			cframe = CFrame.new(wall.pos),
			color = PALETTE.BasaltCliff,
			transparency = 1,
			canCollide = true,
			castShadow = false,
			parent = parent,
		})
		-- Stops people on foot only. CanQuery=false does nothing on a solid part, so
		-- DragonService leaves this tag out of its flight rays.
		CollectionService:AddTag(part, "DragonPass")
	end
end

function WoodsBuilder.build(ctx: WorldParts.BuilderContext, rootFolder: Folder): Folder
	local woodsFolder = WorldParts.folder(rootFolder, "EldervaleWoods")
	local trailsFolder = WorldParts.folder(woodsFolder, "Trails")
	local clearingsFolder = WorldParts.folder(woodsFolder, "Clearings")
	local treesFolder = WorldParts.folder(woodsFolder, "Trees")
	local decorFolder = WorldParts.folder(woodsFolder, "Decor")

	-- Continuous solid forest floor sitting cleanly at Y = 0.25 above any Baseplate (zero Z-fighting).
	local floorW = WOODS.MAX_X - WOODS.MIN_X + 8
	local floorD = WOODS.MAX_Z - WOODS.MIN_Z + 8
	local floorMidX = (WOODS.MIN_X + WOODS.MAX_X) * 0.5
	local floorMidZ = (WOODS.MIN_Z + WOODS.MAX_Z) * 0.5
	local solidFloor = WorldParts.topBlock(
		ctx,
		woodsFolder,
		"ForestFloor",
		Vector3.new(floorMidX, WOODS.FLOOR_Y, floorMidZ),
		Vector3.new(floorW, 4, floorD),
		PALETTE.ForestGrass,
		Enum.Material.Grass,
		true,
		false
	)

	solidFloor.Transparency = 1 -- the ground players see is Terrain (WorldTerrain.forestFloor)

	-- Smooth approach road connecting East Woods Gate (X=68) flush against ForestFloor west edge (X=92) with zero Z-fighting.
	WorldParts.topBlock(
		ctx,
		woodsFolder,
		"RidgePassFloor",
		Vector3.new(80, WOODS.FLOOR_Y, 0),
		Vector3.new(24, 0.5, 28),
		PALETTE.ForestPath,
		Enum.Material.Ground,
		true,
		false
	)

	-- WoodsEntrance rune arch & guiding braziers right inside the Ridge Pass.
	WorldParts.stoneArch(ctx, woodsFolder, "WoodsEntranceArch", Vector3.new(102, WOODS.FLOOR_Y, 0), 90, 18, 15, 3.4, PALETTE.BasaltCliff, PALETTE.StoneLight)
	WorldParts.brazier(ctx, woodsFolder, "WoodsEntranceBrazierN", Vector3.new(106, WOODS.FLOOR_Y, -11), PALETTE.FlameAmber, 0.95, 28)
	WorldParts.brazier(ctx, woodsFolder, "WoodsEntranceBrazierS", Vector3.new(106, WOODS.FLOOR_Y, 11), PALETTE.FlameAmber, 0.95, 28)
	WorldParts.registerMarker(ctx, "WoodsEntrance", WOODS.ENTRANCE_POS, WOODS.ENTRANCE_LOOK)

	-- Branching trail network from WoodsEntrance through central crossroads to all 6 clearings.
	local hub1 = Vector3.new(160, WOODS.FLOOR_Y, 0)
	local hub2 = Vector3.new(280, WOODS.FLOOR_Y, 0)
	local hub3 = Vector3.new(365, WOODS.FLOOR_Y, 0)

	local trailSpecs: { TrailSpec } = {
		{ from = WOODS.ENTRANCE_POS, to = hub1, width = 12 },
		{ from = hub1, to = hub2, width = 10 },
		{ from = hub2, to = hub3, width = 10 },
		{ from = hub1, to = WOODS.CLEARINGS[1].center, width = 9 },
		{ from = hub1, to = WOODS.CLEARINGS[2].center, width = 9 },
		{ from = hub2, to = WOODS.CLEARINGS[3].center, width = 9 },
		{ from = hub2, to = WOODS.CLEARINGS[4].center, width = 9 },
		{ from = hub3, to = Vector3.new(395, WOODS.FLOOR_Y, -56), width = 9 },
		{ from = hub3, to = Vector3.new(398, WOODS.FLOOR_Y, 64), width = 9 },
	}

	local trailSegments: { Segment2D } = {}
	local painted: { WorldTerrain.Trail } = {}
	for _, seg in trailSpecs do
		local a, b = Vector2.new(seg.from.X, seg.from.Z), Vector2.new(seg.to.X, seg.to.Z)
		table.insert(trailSegments, { a = a, b = b })
		table.insert(painted, { a = a, b = b, width = seg.width })
	end
	local glades: { WorldTerrain.Glade } = {}
	for _, clearing in WOODS.CLEARINGS do
		local center = Vector2.new(clearing.center.X, clearing.center.Z)
		table.insert(glades, { center = center, radius = clearing.radius - 1, burnt = clearing.theme == "Scorched" })
	end
	WorldTerrain.forestFloor(
		Vector2.new(WOODS.MIN_X - 4, WOODS.MIN_Z - 4),
		Vector2.new(WOODS.MAX_X + 4, WOODS.MAX_Z + 4),
		WOODS.FLOOR_Y,
		painted,
		glades
	)

	-- Warm lantern guideposts at trail junctions so the woods are atmospheric and easy to navigate.
	local lanternSpots = {
		Vector3.new(152, WOODS.FLOOR_Y, -10),
		Vector3.new(152, WOODS.FLOOR_Y, 10),
		Vector3.new(274, WOODS.FLOOR_Y, -10),
		Vector3.new(274, WOODS.FLOOR_Y, 10),
		Vector3.new(364, WOODS.FLOOR_Y, -10),
		Vector3.new(364, WOODS.FLOOR_Y, 10),
	}
	for i, pos in lanternSpots do
		buildTrailLantern(ctx, trailsFolder, `TrailLantern_{i}`, pos)
	end

	-- Build all 6 Dragon Clearings and register DragonSpot1..6.
	for _, clearing in WOODS.CLEARINGS do
		buildClearingLandmark(ctx, clearingsFolder, clearing)
	end

	-- Deterministic pine groves placed strictly outside all clearing radii and trail corridors.
	local rng = Random.new(WOODS.TREE_SEED)
	local foliageColors = { PALETTE.PineDark, PALETTE.PineMid, PALETTE.PineBright }
	local placedTrees: { Vector2 } = {}
	local attempts = 0
	local maxAttempts = WOODS.TREE_COUNT * 14

	while #placedTrees < WOODS.TREE_COUNT and attempts < maxAttempts do
		attempts += 1
		local tx = rng:NextNumber(WOODS.MIN_X + 18, WOODS.MAX_X - 18)
		local tz = rng:NextNumber(WOODS.MIN_Z + 18, WOODS.MAX_Z - 18)
		local pt = Vector2.new(tx, tz)

		-- Keep Ridge Pass entrance open.
		if (pt - Vector2.new(WOODS.ENTRANCE_POS.X, WOODS.ENTRANCE_POS.Z)).Magnitude < 26 then
			continue
		end

		local blocked = false
		for _, clearing in WOODS.CLEARINGS do
			local c2 = Vector2.new(clearing.center.X, clearing.center.Z)
			if (pt - c2).Magnitude < clearing.radius + 9 then
				blocked = true
				break
			end
		end
		if blocked then
			continue
		end

		for _, seg in trailSegments do
			if pointToSegmentDist(pt, seg) < 12 then
				blocked = true
				break
			end
		end
		if blocked then
			continue
		end

		for _, prev in placedTrees do
			if (pt - prev).Magnitude < 14 then
				blocked = true
				break
			end
		end
		if blocked then
			continue
		end

		table.insert(placedTrees, pt)
		local scale = rng:NextNumber(0.95, 1.55)
		local yaw = rng:NextNumber(0, 360)
		local color = foliageColors[rng:NextInteger(1, #foliageColors)]
		WorldParts.pineTree(ctx, treesFolder, `Pine_{#placedTrees}`, Vector3.new(tx, WOODS.FLOOR_Y, tz), scale, yaw, color)
	end

	buildMossyBoulders(ctx, decorFolder, trailSegments)
	buildFallenLogs(ctx, decorFolder)
	buildRimPines(ctx, treesFolder)
	buildValleyRidges(ctx, woodsFolder)
	WorldTerrain.snow(
		Vector3.new(WOODS.MIN_X - 40, 40, WOODS.MIN_Z - 60),
		Vector3.new(WOODS.MAX_X + 60, 110, WOODS.MAX_Z + 60),
		ConfigWorld.Snow.LINE
	)

	-- Knee-high fog between the trees, away from the clearings where people fight.
	local fog = ConfigWorld.Fog
	local fogFolder = WorldParts.folder(woodsFolder, "Fog")
	for i, spot in { Vector2.new(140, -50), Vector2.new(140, 55), Vector2.new(215, 0), Vector2.new(262, -70), Vector2.new(265, 70), Vector2.new(335, 0) } do
		WorldTerrain.fogBank(fogFolder, `WoodsFog_{i}`, Vector3.new(spot.X, 1, spot.Y), Vector3.new(48, 1, 40), fog.WOODS_SIZE, fog.WOODS_RATE)
		ctx.partCount += 1
	end

	return woodsFolder
end

return WoodsBuilder
