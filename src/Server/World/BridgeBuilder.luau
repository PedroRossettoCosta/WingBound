--!strict
-- Builds Stormspan Bridge: the beginner conscription obby leading north into Highspire Citadel.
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
	local isWood = def.style == "Catwalk"
	local structColor = if isWood then PALETTE.TimberDark else PALETTE.StoneDark
	local structMat = if isWood then Enum.Material.Wood else Enum.Material.Slate

	if def.style ~= "Spine" then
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

local function buildCausewayDetails(ctx: WorldParts.BuilderContext, parent: Instance, def: ConfigWorld.BridgePlatformDef, capColor: Color3)
	-- Seeded per platform name so every server builds identical broken post gaps and edge rubble.
	local seed = 0
	for i = 1, #def.name do
		seed = (seed * 31 + string.byte(def.name, i)) % 100000
	end
	local rng = Random.new(seed + 600)

	local edgeX = def.size.X * 0.5 - 0.6
	local halfZ = def.size.Z * 0.5 - 1.5

	-- 1.2-stud posts every 8 studs along both edges with broken gaps (decor only, never blocks the path).
	local idx = 0
	for dz = -halfZ, halfZ, 8 do
		idx += 1
		for _, side in { -1, 1 } do
			local roll = rng:NextNumber()
			if roll < 0.28 then
				continue
			end
			local isBroken = roll < 0.55
			local postH = if isBroken then rng:NextNumber(1.3, 2.2) else rng:NextNumber(3.0, 3.6)
			local suffix = if side < 0 then "L" else "R"
			WorldParts.part(ctx, {
				name = `{def.name}_Post{suffix}_{idx}`,
				size = Vector3.new(1.2, postH, 1.2),
				cframe = CFrame.new(def.topCenter.X + side * edgeX, def.topCenter.Y + postH * 0.5, def.topCenter.Z + dz),
				color = capColor,
				material = Enum.Material.Slate,
				canCollide = false,
				canQuery = false,
				canTouch = false,
				castShadow = false,
				parent = parent,
			})
		end
	end

	-- A few small rubble wedges tucked right at the outer edge (strictly outside walkable center).
	local rubbleCount = math.clamp(math.floor(def.size.Z / 14), 1, 2)
	for r = 1, rubbleCount do
		local side = if rng:NextNumber() < 0.5 then -1 else 1
		local rx = def.topCenter.X + side * (def.size.X * 0.5 - 0.55)
		local rz = def.topCenter.Z + rng:NextNumber(-halfZ, halfZ)
		local rw = rng:NextNumber(0.8, 1.2)
		local rh = rng:NextNumber(0.6, 1.1)
		local rl = rng:NextNumber(1.2, 2.0)
		local yaw = rng:NextNumber(-20, 20)
		WorldParts.wedge(
			ctx,
			parent,
			`{def.name}_Rubble_{r}`,
			Vector3.new(rw, rh, rl),
			CFrame.new(rx, def.topCenter.Y + rh * 0.5, rz) * CFrame.Angles(0, math.rad(yaw), 0),
			PALETTE.StoneDark,
			Enum.Material.Rock,
			false,
			false
		)
	end
end

local function buildPlatform(ctx: WorldParts.BuilderContext, parent: Instance, def: ConfigWorld.BridgePlatformDef)
	local mainColor = PALETTE.StoneMid
	local mainMat = Enum.Material.Cobblestone
	local capColor = def.trimColor or PALETTE.LimestoneCap

	if def.style == "Beam" then
		mainColor = PALETTE.StoneLight
		mainMat = Enum.Material.Slate
	elseif def.style == "SteppingStone" then
		mainColor = PALETTE.BasaltCliff
		mainMat = Enum.Material.Rock
	elseif def.style == "Catwalk" then
		mainColor = PALETTE.TimberWarm
		mainMat = Enum.Material.WoodPlanks
	elseif def.style == "Spine" then
		mainColor = PALETTE.StoneLight
		mainMat = Enum.Material.Concrete
	elseif def.style == "Checkpoint" or def.style == "Terrace" then
		mainColor = PALETTE.StoneMid
		mainMat = Enum.Material.Cobblestone
	end

	-- Main solid walkable deck (exact top surface at def.topCenter.Y).
	WorldParts.topBlock(ctx, parent, def.name, def.topCenter, def.size, mainColor, mainMat, true, true)
	buildUnderDeckStructure(ctx, parent, def)

	-- Readable edge trim / sunlit cap strip so platform edges pop on small phone screens.
	if def.style == "SteppingStone" then
		-- Wide craggy basalt pillar plunging into the mist + lighter top cap ring for contrast.
		buildSupportPier(ctx, parent, def.name, def.topCenter, def.size.Y, def.size.X * 0.9)
		WorldParts.topBlock(
			ctx,
			parent,
			def.name .. "_Cap",
			def.topCenter + Vector3.new(0, 0.08, 0),
			Vector3.new(def.size.X - 1.2, 0.35, def.size.Z - 1.2),
			capColor,
			Enum.Material.Slate,
			false,
			false
		)
	elseif def.style == "Causeway" then
		-- Low broken side curbs along the edges (purely visual trim outside walkable center).
		local curbX = def.size.X * 0.5 - 0.55
		for _, side in { -1, 1 } do
			WorldParts.part(ctx, {
				name = `{def.name}_Curb{if side < 0 then "L" else "R"}`,
				size = Vector3.new(1.1, 1.0, def.size.Z * 0.85),
				cframe = CFrame.new(def.topCenter.X + side * curbX, def.topCenter.Y + 0.5, def.topCenter.Z),
				color = capColor,
				material = Enum.Material.Slate,
				canCollide = false,
				castShadow = false,
				parent = parent,
			})
		end
		buildCausewayDetails(ctx, parent, def, capColor)
	elseif def.style == "Catwalk" then
		-- Iron side rails flush with the deck sides so timber planks read cleanly.
		local alongZ = def.size.Z >= def.size.X
		if alongZ then
			for _, side in { -1, 1 } do
				WorldParts.part(ctx, {
					name = `{def.name}_Rail{if side < 0 then "L" else "R"}`,
					size = Vector3.new(0.35, 0.7, def.size.Z),
					cframe = CFrame.new(def.topCenter.X + side * (def.size.X * 0.5), def.topCenter.Y - 0.4, def.topCenter.Z),
					color = PALETTE.IronDark,
					material = Enum.Material.Metal,
					canCollide = false,
					castShadow = false,
					parent = parent,
				})
			end
		end
	elseif def.style == "Spine" then
		-- Tapered deep stone keel underneath the iconic Razor Spine so it looks like a dramatic viaduct rib.
		WorldParts.part(ctx, {
			name = def.name .. "_Keel",
			size = Vector3.new(1.8, 12, def.size.Z - 4),
			cframe = CFrame.new(def.topCenter.X, def.topCenter.Y - def.size.Y - 6, def.topCenter.Z),
			color = PALETTE.StoneDark,
			material = Enum.Material.Slate,
			canCollide = false,
			canQuery = false,
			castShadow = false,
			parent = parent,
		})
	elseif def.style == "Checkpoint" and def.checkpointIndex then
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

	if def.hasPillars then
		buildSupportPier(ctx, parent, def.name, def.topCenter, def.size.Y, math.min(def.size.X, def.size.Z))
	end

	if def.hasBanners then
		local bx = def.size.X * 0.5 - 1.6
		WorldParts.bannerPole(ctx, parent, def.name .. "_BannerL", def.topCenter + Vector3.new(-bx, 0, 0), 90, PALETTE.BannerBlue, 12)
		WorldParts.bannerPole(ctx, parent, def.name .. "_BannerR", def.topCenter + Vector3.new(bx, 0, 0), -90, PALETTE.BannerBlue, 12)
	end
end

local function buildStartAndGatehouse(ctx: WorldParts.BuilderContext, parent: Instance)
	-- Start Terrace arrival arch + warm guiding braziers + rear safety stone wall.
	local startPos = BRIDGE.START_MARKER_POS
	WorldParts.part(ctx, {
		name = "StartBackWall",
		size = Vector3.new(22, 4.5, 2.2),
		cframe = CFrame.new(0, startPos.Y + 2.25, 965.2),
		color = PALETTE.StoneDark,
		material = Enum.Material.Cobblestone,
		parent = parent,
	})
	WorldParts.stoneArch(ctx, parent, "StartEntryArch", Vector3.new(0, 32, 947), 0, 12, 14, 2.8, PALETTE.StoneDark, PALETTE.LimestoneCap)
	WorldParts.brazier(ctx, parent, "StartBrazierL", Vector3.new(-8.5, 32, 950), PALETTE.FlameAmber, 1.0, 30)
	WorldParts.brazier(ctx, parent, "StartBrazierR", Vector3.new(8.5, 32, 950), PALETTE.FlameAmber, 1.0, 30)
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
			size = Vector3.new(260, 0.2, 910),
			cframe = CFrame.new(0, layer.y, 540),
			color = layer.col,
			material = Enum.Material.SmoothPlastic,
			transparency = layer.trans,
			canCollide = false,
			canQuery = false,
			castShadow = false,
			parent = parent,
		})
	end

	-- Rolling fog along both cliff feet and down the middle. It tops out below the lowest jump edge (Y = 31).
	local fog = ConfigWorld.Fog
	for i = 1, fog.CHASM_BANKS do
		local z = 90 + (i - 0.5) * 900 / fog.CHASM_BANKS
		WorldTerrain.fogBank(parent, `ChasmFog_{i}`, Vector3.new(0, BRIDGE.MIST_Y - 2, z), Vector3.new(150, 2, 112), fog.CHASM_SIZE, fog.CHASM_RATE)
		ctx.partCount += 1
	end

	-- Canyon cliffs on both sides of the chasm, shaped from Terrain. Solid: dragons can land on them.
	local cliffZ = { 920, 810, 700, 590, 480, 370, 260, 160 }
	for i, z in cliffZ do
		local heightL = 56 + ((i * 17) % 34)
		local heightR = 60 + ((i * 23) % 30)
		local offsetL = -82 - ((i * 11) % 18)
		local offsetR = 82 + ((i * 13) % 18)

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

	WorldTerrain.snow(Vector3.new(-150, 40, 90), Vector3.new(150, 110, 1000), ConfigWorld.Snow.LINE)

	-- Broken outer banner spires flanking the final Razor Spine for heroic framing.
	for _, side in { -1, 1 } do
		local suffix = if side < 0 then "L" else "R"
		local basePos = Vector3.new(side * 16, 32, 146)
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
		WorldParts.bannerPole(ctx, parent, "SpineBanner_" .. suffix, Vector3.new(basePos.X, basePos.Y + 10, basePos.Z), if side < 0 then 90 else -90, PALETTE.BannerBlue, 14)
	end
end

function BridgeBuilder.build(ctx: WorldParts.BuilderContext, rootFolder: Folder): Folder
	local bridgeFolder = WorldParts.folder(rootFolder, "StormspanBridge")
	local platformsFolder = WorldParts.folder(bridgeFolder, "Platforms")
	local sceneryFolder = WorldParts.folder(bridgeFolder, "ChasmScenery")

	for _, def in BRIDGE.PLATFORMS do
		buildPlatform(ctx, platformsFolder, def)
	end

	buildStartAndGatehouse(ctx, bridgeFolder)
	buildChasmScenery(ctx, sceneryFolder)

	return bridgeFolder
end

return BridgeBuilder
