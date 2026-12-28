--!strict
-- Builds Stormspan Bridge: the parapet balance run leading north into Highspire Citadel.
-- Features 4 paced acts, 3 glowing checkpoint piers, chasm cliff walls, mist sheets below the deck,
-- the monumental Citadel Gatehouse arch, and a safe walled ramp down into the Training Yard.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local ConfigWorld = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("ConfigWorld"))
local WorldParts = require(script.Parent:WaitForChild("WorldParts"))
local WorldTerrain = require(script.Parent:WaitForChild("WorldTerrain"))

local PALETTE = ConfigWorld.Palette
local BRIDGE = ConfigWorld.Bridge

local BridgeBuilder = {}

local function buildSupportPier(
	ctx: WorldParts.BuilderContext,
	parent: Instance,
	name: string,
	topCenter: Vector3,
	slabThick: number,
	width: number
)
	local pierTop = topCenter.Y - slabThick
	local pierBottom = BRIDGE.MIST_Y - 12
	local pierH = math.max(8, pierTop - pierBottom)
	WorldParts.part(ctx, {
		name = name .. "_Support",
		size = Vector3.new(math.min(width * 0.72, 8), pierH, math.min(width * 0.72, 8)),
		cframe = CFrame.new(topCenter.X, pierBottom + pierH * 0.5, topCenter.Z),
		color = PALETTE.StoneDark,
		material = Enum.Material.Slate,
		canCollide = false,
		canQuery = false,
		castShadow = false,
		parent = parent,
	})
end

local function buildUnderDeckStructure(ctx: WorldParts.BuilderContext, parent: Instance, def: ConfigWorld.BridgePlatformDef)
	-- Under every deck 4 studs or wider: a keel and two 45-degree angled braces.
	local narrowW = math.min(def.size.X, def.size.Z)
	if narrowW < 4 then
		return
	end

	local alongZ = def.size.Z >= def.size.X
	local longLen = if alongZ then def.size.Z else def.size.X
	local bottomY = def.topCenter.Y - def.size.Y
	local structColor, structMat = PALETTE.StoneDark, Enum.Material.Slate

	do
		local keelH = math.clamp(def.size.Y * 1.1, 3.0, 5.5)
		local keelThick = math.clamp(narrowW * 0.22, 1.4, 2.2)
		local keelLen = math.max(2, longLen - 2)
		local keelSize = if alongZ then Vector3.new(keelThick, keelH, keelLen) else Vector3.new(keelLen, keelH, keelThick)
		WorldParts.part(ctx, {
			name = def.name .. "_Keel",
			size = keelSize,
			cframe = CFrame.new(def.topCenter.X, bottomY - keelH * 0.5, def.topCenter.Z),
			color = structColor,
			material = structMat,
			canCollide = false,
			canQuery = false,
			canTouch = false,
			castShadow = false,
			parent = parent,
		})
	end

	-- Two 2x2 angled braces at 45 degrees flaring from the keel bottom up to the deck underside.
	-- Never wider than the deck: a brace that sticks out looks like a ledge, but has no collision.
	local braceLen = math.min(math.clamp(narrowW * 0.55, 4.0, 8.0), (narrowW * 0.5 - 0.71) / 0.7071)
	local halfProj = braceLen * 0.5 * 0.70710678
	for _, side in { -1, 1 } do
		local suffix = if side < 0 then "L" else "R"
		local cf: CFrame
		if alongZ then
			cf = CFrame.new(def.topCenter.X + side * halfProj, bottomY - halfProj, def.topCenter.Z)
				* CFrame.Angles(0, 0, math.rad(-side * 45))
		else
			cf = CFrame.new(def.topCenter.X, bottomY - halfProj, def.topCenter.Z + side * halfProj)
				* CFrame.Angles(math.rad(side * 45), 0, 0)
		end
		WorldParts.part(ctx, {
			name = `{def.name}_Brace{suffix}`,
			size = Vector3.new(2, braceLen, 2),
			cframe = cf,
			color = structColor,
			material = structMat,
			canCollide = false,
			canQuery = false,
			canTouch = false,
			castShadow = false,
			parent = parent,
		})
	end
end

local function buildPlatform(ctx: WorldParts.BuilderContext, parent: Instance, def: ConfigWorld.BridgePlatformDef)
	local mainColor = PALETTE.StoneMid
	local mainMat = Enum.Material.Cobblestone
	-- Main solid walkable deck (exact top surface at def.topCenter.Y).
	WorldParts.topBlock(ctx, parent, def.name, def.topCenter, def.size, mainColor, mainMat, true, true)
	buildUnderDeckStructure(ctx, parent, def)

	if def.style == "Checkpoint" and def.checkpointIndex then
		buildSupportPier(ctx, parent, def.name, def.topCenter, def.size.Y, 12)
		-- Glowing inlaid checkpoint pad + archway + twin braziers so checkpoints feel unmistakable.
		WorldParts.topBlock(
			ctx,
			parent,
			def.name .. "_Pad",
			def.topCenter + Vector3.new(0, 0.12, 0),
			Vector3.new(3, 0.25, 3),
			PALETTE.CheckpointGlow,
			Enum.Material.Neon,
			false,
			false
		)
		WorldParts.stoneArch(
			ctx,
			parent,
			def.name .. "_Arch",
			def.topCenter + Vector3.new(0, 0, -def.size.Z * 0.35),
			0,
			9.5,
			12,
			2.4,
			PALETTE.StoneDark,
			PALETTE.LimestoneCap
		)
		WorldParts.brazier(ctx, parent, def.name .. "_BrazierL", def.topCenter + Vector3.new(-7.2, 0, 5.2), PALETTE.FlameGold, 0.9, 28)
		WorldParts.brazier(ctx, parent, def.name .. "_BrazierR", def.topCenter + Vector3.new(7.2, 0, 5.2), PALETTE.FlameGold, 0.9, 28)

		local markerName = `BridgeCheckpoint{def.checkpointIndex}`
		WorldParts.registerMarker(ctx, markerName, def.topCenter, def.topCenter + Vector3.new(0, 0, -40))
	elseif def.style == "Terrace" then
		buildSupportPier(ctx, parent, def.name, def.topCenter, def.size.Y, 18)
	end

	if def.hasBanners then
		local bx = def.size.X * 0.5 - 1.6
		WorldParts.bannerPole(ctx, parent, def.name .. "_BannerL", def.topCenter + Vector3.new(-bx, 0, 0), 90, PALETTE.BannerBlue, 12)
		WorldParts.bannerPole(ctx, parent, def.name .. "_BannerR", def.topCenter + Vector3.new(bx, 0, 0), -90, PALETTE.BannerBlue, 12)
	end
end

local function buildStartAndGatehouse(ctx: WorldParts.BuilderContext, parent: Instance)
	-- Start Terrace arrival arch + warm guiding braziers + rear safety stone wall (T-078 layout, Z = 262).
	local startPos = BRIDGE.START_MARKER_POS
	WorldParts.part(ctx, {
		name = "StartBackWall",
		size = Vector3.new(22, 4.5, 2.2),
		cframe = CFrame.new(0, startPos.Y + 2.25, 271.2),
		color = PALETTE.StoneDark,
		material = Enum.Material.Cobblestone,
		parent = parent,
	})
	WorldParts.stoneArch(ctx, parent, "StartEntryArch", Vector3.new(0, 32, 253), 0, 12, 14, 2.8, PALETTE.StoneDark, PALETTE.LimestoneCap)
	WorldParts.brazier(ctx, parent, "StartBrazierL", Vector3.new(-8.5, 32, 256), PALETTE.FlameAmber, 1.0, 30)
	WorldParts.brazier(ctx, parent, "StartBrazierR", Vector3.new(8.5, 32, 256), PALETTE.FlameAmber, 1.0, 30)
	WorldParts.registerMarker(ctx, "BridgeStart", startPos, startPos + Vector3.new(0, 0, -60))

	-- Citadel Gatehouse monumental archway at BridgeEnd (Z = 98, Y = 32).
	local endPos = BRIDGE.END_MARKER_POS
	WorldParts.stoneArch(ctx, parent, "CitadelGateArch", Vector3.new(0, 32, 95), 0, 16, 19, 4.2, PALETTE.StoneDark, PALETTE.LimestoneCap)
	WorldParts.brazier(ctx, parent, "GateBrazierL", Vector3.new(-11.5, 32, 104), PALETTE.FlameGold, 1.2, 36)
	WorldParts.brazier(ctx, parent, "GateBrazierR", Vector3.new(11.5, 32, 104), PALETTE.FlameGold, 1.2, 36)
	-- Two stone dragons on their own piers watch everyone who crosses.
	for _, side in { -1, 1 } do
		local suffix = if side < 0 then "L" else "R"
		local foot = CFrame.new(side * 20, 32, 103) * CFrame.Angles(0, math.rad(180 - side * 12), 0)
		if WorldParts.prop(ctx, parent, "GateGuardian_" .. suffix, "Guardian", foot, 20) then
			WorldParts.part(ctx, {
				name = "GateGuardianPier_" .. suffix,
				size = Vector3.new(11, 34, 11),
				cframe = CFrame.new(side * 20, 15, 103) * CFrame.Angles(0, math.rad(-side * 12), 0),
				color = PALETTE.StoneDark,
				material = Enum.Material.Cobblestone,
				parent = parent,
			})
		end
	end
	WorldParts.registerMarker(ctx, "BridgeEnd", endPos, Vector3.new(0, 32, 0))

	-- Wide monumental stone ramp descending from GatehousePlaza (Z = 90, Y = 32) to TrainingYard edge (Z = 34, Y = 0).
	-- Unrotated WedgePart has its low edge at -Z (Z = 34, Y = 0) and tall edge at +Z (Z = 90, Y = 32): 29.7 deg walkable slope.
	local rampLen = BRIDGE.RAMP_START_Z - BRIDGE.RAMP_END_Z
	local rampH = BRIDGE.RAMP_TOP_Y - BRIDGE.RAMP_BOTTOM_Y
	local rampMidZ = (BRIDGE.RAMP_START_Z + BRIDGE.RAMP_END_Z) * 0.5
	local rampMidY = (BRIDGE.RAMP_TOP_Y + BRIDGE.RAMP_BOTTOM_Y) * 0.5

	WorldParts.wedge(
		ctx,
		parent,
		"GatehouseRamp",
		Vector3.new(BRIDGE.RAMP_WIDTH, rampH, rampLen),
		CFrame.new(0, rampMidY, rampMidZ),
		PALETTE.StoneMid,
		Enum.Material.Cobblestone,
		true,
		true
	)

	-- Sloped stone guard walls flanking the ramp so players cannot accidentally slip off while walking down.
	local wallOffset = BRIDGE.RAMP_WIDTH * 0.5 + 1.5
	for _, side in { -1, 1 } do
		local suffix = if side < 0 then "L" else "R"
		WorldParts.wedge(
			ctx,
			parent,
			"RampGuardWall_" .. suffix,
			Vector3.new(3.0, rampH + 4.5, rampLen),
			CFrame.new(side * wallOffset, rampMidY + 2.25, rampMidZ),
			PALETTE.StoneDark,
			Enum.Material.Cobblestone,
			true,
			false
		)
		-- Level stone pier and torch beacon halfway down the ramp framing the sightline into TrainingYard.
		WorldParts.part(ctx, {
			name = "RampMidPier_" .. suffix,
			size = Vector3.new(3.6, rampMidY + 5, 3.6),
			cframe = CFrame.new(side * wallOffset, (rampMidY + 5) * 0.5, rampMidZ),
			color = PALETTE.StoneDark,
			material = Enum.Material.Cobblestone,
			castShadow = false,
			parent = parent,
		})
		WorldParts.brazier(ctx, parent, "RampMidBrazier_" .. suffix, Vector3.new(side * wallOffset, rampMidY + 5, rampMidZ), PALETTE.FlameAmber, 0.85, 24)
		WorldParts.brazier(ctx, parent, "RampFootBrazier_" .. suffix, Vector3.new(side * wallOffset, 0, BRIDGE.RAMP_END_Z + 1.5), PALETTE.FlameAmber, 0.95, 28)
	end
end

local function buildChasmScenery(ctx: WorldParts.BuilderContext, parent: Instance)
	-- A solid bottom hides the baseplate; thin sheets above it fade cliffs and piers into the fog.
	local mistLayers = { { y = BRIDGE.MIST_Y - 11, trans = 0, col = PALETTE.ChasmDeep } }
	for i = 1, ConfigWorld.Fog.CHASM_LAYERS do
		table.insert(mistLayers, { y = BRIDGE.MIST_Y - 8 + (i - 1) * ConfigWorld.Fog.LAYER_STEP, trans = 0.72, col = PALETTE.ChasmMist })
	end
	for i, layer in mistLayers do
		WorldParts.part(ctx, {
			name = `ChasmMist_{i}`,
			size = Vector3.new(260, 0.2, 320),
			cframe = CFrame.new(0, layer.y, 245),
			color = layer.col,
			material = Enum.Material.SmoothPlastic,
			transparency = layer.trans,
			canCollide = false,
			canQuery = false,
			castShadow = false,
			parent = parent,
		})
	end

	-- Rolling fog between Z 110 and 250. Tops stay under Y 28 so the beam stands clear against it.
	local fog = ConfigWorld.Fog
	local fogZ = { 133, 180, 227 }
	for i, z in fogZ do
		WorldTerrain.fogBank(parent, `ChasmFog_{i}`, Vector3.new(0, BRIDGE.MIST_Y - 2, z), Vector3.new(120, 2, 56), fog.CHASM_SIZE, fog.CHASM_RATE)
		ctx.partCount += 1
	end

	-- Canyon cliffs on both sides of the shorter chasm, shaped from Terrain. Solid: dragons can land on them.
	-- Inner rock edges stay well outside the 8-stud camera-safe space along every stretch.
	local cliffZ = { 340, 240, 150 }
	for i, z in cliffZ do
		local heightL = 56 + ((i * 17) % 34)
		local heightR = 60 + ((i * 23) % 30)
		local offsetL = -78 - ((i * 11) % 14)
		local offsetR = 78 + ((i * 13) % 14)

		WorldTerrain.cliff(
			CFrame.new(offsetL, heightL * 0.5 - 10, z) * CFrame.Angles(0, math.rad((i % 3 - 1) * 7), 0),
			Vector3.new(44, heightL, 112),
			{ seed = 100 + i, bulge = 10, rise = 8, grass = true }
		)
		WorldTerrain.cliff(
			CFrame.new(offsetR, heightR * 0.5 - 10, z) * CFrame.Angles(0, math.rad((1 - i % 3) * 7), 0),
			Vector3.new(44, heightR, 112),
			{ seed = 200 + i, bulge = 10, rise = 8, grass = true }
		)
	end

	WorldTerrain.snow(Vector3.new(-150, 40, 90), Vector3.new(150, 110, 420), ConfigWorld.Snow.LINE)

	-- Broken outer banner spires framing the final stretch, kept well outside the 8-stud camera-safe space.
	for _, side in { -1, 1 } do
		local suffix = if side < 0 then "L" else "R"
		local basePos = Vector3.new(side * 22, 32, 123)
		WorldParts.part(ctx, {
			name = "SpineSpire_" .. suffix,
			size = Vector3.new(5.5, 44, 5.5),
			cframe = CFrame.new(basePos.X, basePos.Y - 12, basePos.Z),
			color = PALETTE.StoneDark,
			material = Enum.Material.Slate,
			canCollide = false,
			canQuery = false,
			castShadow = false,
			parent = parent,
		})
		WorldParts.bannerPole(ctx, parent, "SpineBanner_" .. suffix, Vector3.new(basePos.X, basePos.Y + 10, basePos.Z), if side < 0 then 180 else 0, PALETTE.BannerBlue, 14)
	end
end

local C = require(ReplicatedStorage.Shared.ConfigParapet)
local Path = require(ReplicatedStorage.Shared.Modules.ParapetPath)

local function buildWalls(ctx: WorldParts.BuilderContext, parent: Folder)
	local lights = 0
	local dark = PALETTE.StoneDark
	local function block(name: string, size: Vector3, cf: CFrame, color: Color3, mat: Enum.Material)
		return WorldParts.part(ctx, {
			name = name, parent = parent, size = size, cframe = cf,
			color = color, material = mat, canCollide = name == "Deck",
		})
	end
	local function lamp(cf: CFrame)
		block("Bracket",Vector3.new(2.4,0.4,0.5),cf*CFrame.new(1.6,-1.9,0),PALETTE.IronDark,Enum.Material.Metal)
		block("Post", Vector3.new(0.4,4,0.4), cf*CFrame.new(2.5,0,0), PALETTE.IronDark, Enum.Material.Metal)
		local flame = block("Lamp", Vector3.one*0.9, cf*CFrame.new(2.5,2.4,0), PALETTE.FlameGold, Enum.Material.Neon)
		block("Cap", Vector3.new(1,0.2,1), cf*CFrame.new(2.5,2.95,0), PALETTE.IronDark, Enum.Material.Metal)
		if lights < C.LightLimit then
			local light = Instance.new("PointLight")
			light.Color, light.Range, light.Brightness = flame.Color, 16, 1.2
			light.Parent = flame
			lights += 1
		end
	end
	for i = 1, #C.Bend do
		local length, gap = Path.length(i), Path.gap(i)
		local function span(first: number, last: number)
			local n = math.ceil((last-first)/C.StoneLength)
			local step = (last-first)/n
			for j = 1, n do
				local a = Path.frame(i, first+(j-1)*step).Position
				local b = Path.frame(i, first+j*step).Position
				local cf = CFrame.lookAt((a+b)/2,b)
				local depth = (a-b).Magnitude+C.Overlap
				local deck = block("Deck", Vector3.new(C.Width,C.Thickness,depth),
					cf*CFrame.new(0,-C.Thickness/2,0), PALETTE.StoneMid, Enum.Material.Slate)
				deck:AddTag("ParapetDeck")
				if j == 1 or j == n then
					block("Course", Vector3.new(1.8,1,depth), cf*CFrame.new(0,-C.Thickness-0.5,0), dark, Enum.Material.Cobblestone)
				end
			end
			local arches = math.max(1,math.round((last-first)/C.ArchSpacing))
			for j = 1, arches do
				local cf = Path.frame(i, first+(j-0.5)*(last-first)/arches)
				local h = cf.Y-BRIDGE.MIST_Y+12-C.Thickness
				block("Pier", Vector3.new(3,h,3), cf*CFrame.new(0,-h/2-C.Thickness,0), dark, Enum.Material.Cobblestone)
				for _, side in {-1,1} do
					WorldParts.wedge(ctx,parent,"Arch",Vector3.new(2,7,8),
						cf*CFrame.new(0,-5,side*5)*CFrame.Angles(math.pi,if side == 1 then 0 else math.pi,0),
						dark,Enum.Material.Cobblestone,false,false)
				end
				if first == 0 and j == math.ceil(arches/2) then lamp(cf) end
			end
		end
		lamp(Path.frame(i,1))
		if i == 1 then
			span(0,length)
			continue
		end
		span(0,gap)
		span(gap+C.Gap,length)
		lamp(Path.frame(i,gap-C.Approach))
		for _, side in {-1,1} do
			local cf = Path.frame(i,if side == 1 then gap else gap+C.Gap)
			block("Lip",Vector3.new(C.Width,0.2,0.6),cf*CFrame.new(0,0,side*0.3),PALETTE.CheckpointGlow,Enum.Material.Neon)
			for j = -1,1 do
				block("Shards",Vector3.new(0.7,2,1),cf*CFrame.new(j*0.75,-3-j,side)*CFrame.Angles(0,0,j*0.25),dark,Enum.Material.Rock)
				if j ~= 0 then
					WorldParts.wedge(ctx,parent,"Break",Vector3.new(1,3,3),cf*CFrame.new(j*0.55,-2,side*1.5)
						*CFrame.Angles(math.pi,if side == 1 then math.pi else 0,0),dark,Enum.Material.Rock,false,false)
				end
			end
		end
	end
end

function BridgeBuilder.build(ctx: WorldParts.BuilderContext, rootFolder: Folder): Folder
	local bridgeFolder = WorldParts.folder(rootFolder, "StormspanBridge")
	local platformsFolder = WorldParts.folder(bridgeFolder, "Platforms")
	local sceneryFolder = WorldParts.folder(bridgeFolder, "ChasmScenery")

	for _, def in BRIDGE.PLATFORMS do
		buildPlatform(ctx, platformsFolder, def)
	end

	buildWalls(ctx, WorldParts.folder(bridgeFolder, "Parapets"))
	buildStartAndGatehouse(ctx, bridgeFolder)
	buildChasmScenery(ctx, sceneryFolder)

	return bridgeFolder
end

return BridgeBuilder
