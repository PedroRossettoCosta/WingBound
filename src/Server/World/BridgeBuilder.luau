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

-- T-078 small parapet look constants (docs/art/parapet-look.md).
-- Beam width, thickness, stone length, bend and gap are read directly from ConfigParapet.
local STONE_MIN_LENGTH = 2.0
local STONE_MAX_LENGTH = 2.6
local STONE_JOINT = 0.08
local WORN_THICKNESS = 0.05
local WORN_LIFT = 0.02 -- raised 0.02 above deck top so surfaces never flicker, no collision
local WORN_MARGIN = 0.2
local GAP_LAMP_OFFSET = 6.0
local GAP_FLAME_ABOVE = 0.5
local EDGE_CHIP_COUNTS = { 2, 5, 8, 9 } -- 24 total: calmest stretch 1, more ruined on 3 and 4
local MOSS_PER_STRETCH = 3 -- 12 total
local CHECKPOINT_PILLAR_HEIGHTS = {
	{ 6.4, 4.3 },
	{ 4.6, 6.8 },
	{ 5.8, 4.1 },
}
local RUIN_STUMPS = {
	{ x = -14, z = 248, w = 4.6, d = 4.2, topY = 18 },
	{ x = 22, z = 236, w = 5.4, d = 4.8, topY = 15 },
	{ x = -26, z = 226, w = 5.8, d = 5.2, topY = 21 },
	{ x = 11, z = 206, w = 3.6, d = 3.4, topY = 16 },
	{ x = -18, z = 196, w = 4.8, d = 4.4, topY = 20 },
	{ x = 28, z = 188, w = 5.6, d = 5.0, topY = 13 },
	{ x = -11, z = 168, w = 3.4, d = 3.2, topY = 17 },
	{ x = 19, z = 160, w = 4.4, d = 4.6, topY = 22 },
	{ x = -24, z = 150, w = 5.2, d = 4.8, topY = 14 },
	{ x = 13, z = 132, w = 3.8, d = 3.6, topY = 19 },
	{ x = -16, z = 122, w = 4.2, d = 4.0, topY = 15 },
	{ x = 25, z = 114, w = 5.0, d = 4.6, topY = 21 },
}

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
		local idx = def.checkpointIndex
		buildSupportPier(ctx, parent, def.name, def.topCenter, def.size.Y, 7.2)
		-- Glowing inlaid checkpoint pad in the clear middle lane.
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

		-- Two broken uneven pillars at the back (north) corners, one with a LimestoneCap top.
		-- Keeps the middle 6+ studs clear front to back.
		local heights = CHECKPOINT_PILLAR_HEIGHTS[idx] or { 5.8, 4.4 }
		local capSide = if heights[1] >= heights[2] then -1 else 1
		for pIdx, side in { -1, 1 } do
			local suffix = if side < 0 then "L" else "R"
			local h = heights[pIdx]
			local pillarPos = def.topCenter + Vector3.new(side * 3.7, h * 0.5, -3.2)
			WorldParts.part(ctx, {
				name = def.name .. "_Pillar" .. suffix,
				size = Vector3.new(1.2, h, 1.2),
				cframe = CFrame.new(pillarPos),
				color = PALETTE.StoneDark,
				material = Enum.Material.Cobblestone,
				canCollide = false,
				canQuery = false,
				canTouch = false,
				castShadow = false,
				parent = parent,
			})
			if side == capSide then
				WorldParts.part(ctx, {
					name = def.name .. "_PillarCap",
					size = Vector3.new(1.5, 0.55, 1.5),
					cframe = CFrame.new(def.topCenter + Vector3.new(side * 3.7, h + 0.275, -3.2)),
					color = PALETTE.LimestoneCap,
					material = Enum.Material.Slate,
					canCollide = false,
					canQuery = false,
					canTouch = false,
					castShadow = false,
					parent = parent,
				})
			end
		end

		-- One small FlameGold brazier and one torn BannerBlue banner at opposite front (south) corners.
		local brazierSide = if idx % 2 == 1 then -1 else 1
		local brazierBase = def.topCenter + Vector3.new(brazierSide * 3.55, 0, 2.95)
		WorldParts.part(ctx, {
			name = def.name .. "_BrazierBase",
			size = Vector3.new(1.2, 1.8, 1.2),
			cframe = CFrame.new(brazierBase + Vector3.new(0, 0.9, 0)),
			color = PALETTE.StoneDark,
			material = Enum.Material.Cobblestone,
			canCollide = false,
			canQuery = false,
			canTouch = false,
			castShadow = false,
			parent = parent,
		})
		WorldParts.part(ctx, {
			name = def.name .. "_BrazierBowl",
			size = Vector3.new(1.6, 0.55, 1.6),
			cframe = CFrame.new(brazierBase + Vector3.new(0, 2.05, 0)),
			color = PALETTE.IronDark,
			material = Enum.Material.Metal,
			canCollide = false,
			canQuery = false,
			canTouch = false,
			castShadow = false,
			parent = parent,
		})
		local flame = WorldParts.part(ctx, {
			name = def.name .. "_BrazierFlame",
			size = Vector3.new(0.65, 0.5, 0.65),
			cframe = CFrame.new(brazierBase + Vector3.new(0, 2.55, 0)) * CFrame.Angles(0, math.rad(45), 0),
			color = PALETTE.FlameGold,
			material = Enum.Material.Neon,
			canCollide = false,
			canQuery = false,
			canTouch = false,
			castShadow = false,
			parent = parent,
		})
		WorldParts.fire(flame, PALETTE.FlameGold, 0.65)
		local light = Instance.new("PointLight")
		light.Color = PALETTE.FlameGold
		light.Brightness = 1.3
		light.Range = 20
		light.Shadows = false
		light.Parent = flame

		local bannerSide = -brazierSide
		local bannerBase = def.topCenter + Vector3.new(bannerSide * 3.75, 0, 3.05)
		WorldParts.part(ctx, {
			name = def.name .. "_BannerPole",
			size = Vector3.new(0.5, 9.2, 0.5),
			cframe = CFrame.new(bannerBase + Vector3.new(0, 4.6, 0)),
			color = PALETTE.IronDark,
			material = Enum.Material.Metal,
			canCollide = false,
			canQuery = false,
			canTouch = false,
			castShadow = false,
			parent = parent,
		})
		WorldParts.part(ctx, {
			name = def.name .. "_BannerBar",
			size = Vector3.new(2.4, 0.35, 0.35),
			cframe = CFrame.new(bannerBase + Vector3.new(bannerSide * 1.1, 8.6, 0)),
			color = PALETTE.BannerGold,
			material = Enum.Material.Metal,
			canCollide = false,
			canQuery = false,
			canTouch = false,
			castShadow = false,
			parent = parent,
		})
		WorldParts.part(ctx, {
			name = def.name .. "_BannerCloth",
			size = Vector3.new(2.0, 3.8, 0.2),
			cframe = CFrame.new(bannerBase + Vector3.new(bannerSide * 1.15, 6.5, 0))
				* CFrame.Angles(0, 0, math.rad(bannerSide * 8)),
			color = PALETTE.BannerBlue,
			material = Enum.Material.Fabric,
			canCollide = false,
			canQuery = false,
			canTouch = false,
			castShadow = false,
			parent = parent,
		})

		local markerName = "BridgeCheckpoint" .. tostring(idx)
		WorldParts.registerMarker(ctx, markerName, def.topCenter, def.topCenter + Vector3.new(0, 0, -40))
	elseif def.style == "Terrace" then
		buildSupportPier(ctx, parent, def.name, def.topCenter, def.size.Y, 18)
		if def.hasBanners then
			local bx = def.size.X * 0.5 - 1.6
			WorldParts.bannerPole(ctx, parent, def.name .. "_BannerL", def.topCenter + Vector3.new(-bx, 0, 0), 90, PALETTE.BannerBlue, 12)
			WorldParts.bannerPole(ctx, parent, def.name .. "_BannerR", def.topCenter + Vector3.new(bx, 0, 0), -90, PALETTE.BannerBlue, 12)
		end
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

	-- 12 dark ruin stumps poking out of the golden mist for chasm depth (all tops Y 12-22, 8-30 studs to the sides).
	local stumpBottom = BRIDGE.MIST_Y - 12
	for i, stump in RUIN_STUMPS do
		local h = math.max(4, stump.topY - stumpBottom)
		WorldParts.part(ctx, {
			name = "RuinStump_" .. tostring(i),
			size = Vector3.new(stump.w, h, stump.d),
			cframe = CFrame.new(stump.x, stumpBottom + h * 0.5, stump.z) * CFrame.Angles(0, math.rad((i * 29) % 360), 0),
			color = PALETTE.CliffSlate,
			material = Enum.Material.Slate,
			canCollide = false,
			canQuery = false,
			canTouch = false,
			castShadow = false,
			parent = parent,
		})
	end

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

-- Map u in (0, 1) onto solid deck distance along stretch i, skipping any gap and end margins.
local function solidDistance(length: number, gap: number, gapLen: number, u: number): number?
	local margin = 1.0
	if gap >= length then
		local usable = length - 2 * margin
		if usable <= 0 then
			return nil
		end
		return margin + math.clamp(u, 0, 1) * usable
	end
	local a0, a1 = margin, gap - 0.9
	local b0, b1 = gap + gapLen + 0.9, length - margin
	local lenA = math.max(0, a1 - a0)
	local lenB = math.max(0, b1 - b0)
	local total = lenA + lenB
	if total <= 0 then
		return nil
	end
	local pick = math.clamp(u, 0, 1) * total
	if pick <= lenA then
		return a0 + pick
	end
	return b0 + (pick - lenA)
end

local function buildWalls(ctx: WorldParts.BuilderContext, parent: Folder)
	local rng = Random.new(20261228)
	local dark = PALETTE.StoneDark

	local function part(name: string, size: Vector3, cf: CFrame, color: Color3, mat: Enum.Material, isDeck: boolean): Part
		return WorldParts.part(ctx, {
			name = name,
			parent = parent,
			size = size,
			cframe = cf,
			color = color,
			material = mat,
			canCollide = isDeck,
			canQuery = isDeck,
			canTouch = false,
			castShadow = isDeck,
		})
	end

	local function buildDeckSpan(stretchIdx: number, first: number, last: number)
		local spanLen = last - first
		if spanLen <= 0.2 then
			return
		end
		local beamW, beamT = C.Width, C.Thickness
		local wornW = math.min(0.55, beamW * 0.46)
		local n = math.max(1, math.round(spanLen / C.StoneLength))
		local avg = spanLen / n
		-- Pair-shift adjacent lengths so sum == spanLen exactly and every stone stays inside [2.0, 2.6] when feasible.
		local maxDelta = math.max(0, math.min(avg - (STONE_MIN_LENGTH + STONE_JOINT), (STONE_MAX_LENGTH + STONE_JOINT) - avg))
			* (if stretchIdx == 1 then 0.35 else 0.85)
		local segLens: { number } = table.create(n, avg)
		for j = 1, n - 1, 2 do
			local delta = rng:NextNumber(-maxDelta, maxDelta)
			segLens[j] = avg + delta
			segLens[j + 1] = avg - delta
		end

		local yawMaxDeg = if stretchIdx == 1 then 0.6 else 2.0
		local dropMax = if stretchIdx == 1 then 0.12 else 0.40
		local cursor = first
		for j = 1, n do
			local segLen = segLens[j]
			local a = Path.frame(stretchIdx, cursor).Position
			local b = Path.frame(stretchIdx, cursor + segLen).Position
			cursor += segLen

			local cf = CFrame.lookAt((a + b) * 0.5, b)
			local chord = (b - a).Magnitude
			local stoneLen = math.max(0.4, chord - STONE_JOINT)
			-- Lower faces vary by up to 0.4; yaw is around local Y so all tops sit coplanar on the path line.
			local thick = beamT - rng:NextNumber(0, dropMax)
			local yaw = math.rad(rng:NextNumber(-yawMaxDeg, yawMaxDeg))
			local deckCf = cf * CFrame.Angles(0, yaw, 0) * CFrame.new(0, -thick * 0.5, 0)
			local deck = part("Deck", Vector3.new(beamW, thick, stoneLen), deckCf, PALETTE.StoneMid, Enum.Material.Slate, true)
			deck:AddTag("ParapetDeck")

			local wornLen = math.max(0.2, stoneLen - WORN_MARGIN)
			local worn = part(
				"WornPath",
				Vector3.new(wornW, WORN_THICKNESS, wornLen),
				cf * CFrame.new(0, -WORN_THICKNESS * 0.5 + WORN_LIFT, 0),
				PALETTE.StoneLight,
				Enum.Material.Slate,
				false
			)
			worn:AddTag("ParapetDeck")
		end
	end

	local function buildOpenArch(stretchIdx: number, length: number, gap: number, gapLen: number)
		-- Thin open arch (never wider than the deck), 2 wedges at each end + 1 keystone, no middle pier, no arch under a gap.
		local beamT = C.Thickness
		local archW = math.min(1.0, math.max(0.4, C.Width - 0.2))
		local hasGap = gap < length
		local lenS = if hasGap then math.min(8, math.max(2.5, gap - 0.5)) else 8
		local lenN = if hasGap then math.min(8, math.max(2.2, length - (gap + gapLen) - 0.2)) else 8

		-- South haunch springing from stand i (local +Z tall back, local -Z thin tip -> Rz(pi)).
		local cfS1 = Path.frame(stretchIdx, lenS * 0.5)
		WorldParts.wedge(ctx, parent, "ArchWedge", Vector3.new(archW, 5, lenS),
			cfS1 * CFrame.new(0, -beamT - 2.5, 0) * CFrame.Angles(0, 0, math.pi),
			dark, Enum.Material.Cobblestone, false, false)
		local lenS2 = lenS * 0.55
		local cfS2 = Path.frame(stretchIdx, lenS2 * 0.5)
		WorldParts.wedge(ctx, parent, "ArchWedge", Vector3.new(archW, 5, lenS2),
			cfS2 * CFrame.new(0, -beamT - 6.8, 0) * CFrame.Angles(0, 0, math.pi),
			dark, Enum.Material.Cobblestone, false, false)

		-- North haunch springing from stand i + 1 (local -Z tall back, local +Z thin tip -> Rx(pi)).
		local cfN1 = Path.frame(stretchIdx, length - lenN * 0.5)
		WorldParts.wedge(ctx, parent, "ArchWedge", Vector3.new(archW, 5, lenN),
			cfN1 * CFrame.new(0, -beamT - 2.5, 0) * CFrame.Angles(math.pi, 0, 0),
			dark, Enum.Material.Cobblestone, false, false)
		local lenN2 = lenN * 0.55
		local cfN2 = Path.frame(stretchIdx, length - lenN2 * 0.5)
		WorldParts.wedge(ctx, parent, "ArchWedge", Vector3.new(archW, 5, lenN2),
			cfN2 * CFrame.new(0, -beamT - 6.8, 0) * CFrame.Angles(math.pi, 0, 0),
			dark, Enum.Material.Cobblestone, false, false)

		-- Keystone centered under solid deck (never under a gap).
		local keyD = if hasGap then math.min(gap - 2.0, 9.0) else length * 0.5
		local cfK = Path.frame(stretchIdx, keyD)
		part("ArchKeystone", Vector3.new(archW, 1.2, 2.0),
			cfK * CFrame.new(0, -beamT - 0.6, 0), dark, Enum.Material.Cobblestone, false)
	end

	local function buildGapDetails(stretchIdx: number, gap: number, gapLen: number)
		local beamW, beamT = C.Width, C.Thickness
		local cfSouth = Path.frame(stretchIdx, gap)
		local cfNorth = Path.frame(stretchIdx, gap + gapLen)

		-- Two gold lips (Width x 0.15 x 0.4) clearly above the +0.02 worn path (top ~+0.065, >=0.03 above worn path even on slopes).
		part("Lip", Vector3.new(beamW, 0.15, 0.4),
			cfSouth * CFrame.new(0, -0.01, 0.2), PALETTE.CheckpointGlow, Enum.Material.Neon, false)
		part("Lip", Vector3.new(beamW, 0.15, 0.4),
			cfNorth * CFrame.new(0, -0.01, -0.2), PALETTE.CheckpointGlow, Enum.Material.Neon, false)

		-- One downward-biting rock wedge (Width x 2 x 1.5) per break side, strictly below deck height.
		WorldParts.wedge(ctx, parent, "Break", Vector3.new(beamW, 2.0, 1.5),
			cfSouth * CFrame.new(0, -beamT - 1.0, 0.35) * CFrame.Angles(0, 0, math.pi),
			dark, Enum.Material.Rock, false, false)
		WorldParts.wedge(ctx, parent, "Break", Vector3.new(beamW, 2.0, 1.5),
			cfNorth * CFrame.new(0, -beamT - 1.0, -0.35) * CFrame.Angles(math.pi, 0, 0),
			dark, Enum.Material.Rock, false, false)

		-- Three tilted rock shards (0.5 x 1.2 x 0.8) hanging 2 to 5 studs below the break, shared between sides.
		part("Shard", Vector3.new(0.5, 1.2, 0.8),
			cfSouth * CFrame.new(-0.32, -2.6, 0.25) * CFrame.Angles(math.rad(14), math.rad(-10), math.rad(18)),
			dark, Enum.Material.Rock, false)
		part("Shard", Vector3.new(0.5, 1.2, 0.8),
			cfSouth * CFrame.new(0.28, -4.2, -0.15) * CFrame.Angles(math.rad(-16), math.rad(12), math.rad(-22)),
			dark, Enum.Material.Rock, false)
		part("Shard", Vector3.new(0.5, 1.2, 0.8),
			cfNorth * CFrame.new(-0.18, -3.3, -0.20) * CFrame.Angles(math.rad(18), math.rad(8), math.rad(-15)),
			dark, Enum.Material.Rock, false)

		-- One lamp per gap on a broken column 6 studs to the side, flame top 0.5 above deck height (4 parts, 1 PointLight).
		local lampSide = if stretchIdx % 2 == 0 then 1 else -1
		local edgePos = Path.frame(stretchIdx, math.max(0.5, gap - 0.6)).Position
		local deckY = edgePos.Y
		local colX = edgePos.X + lampSide * GAP_LAMP_OFFSET
		local colZ = edgePos.Z
		local colBottom = BRIDGE.MIST_Y - 12
		local colTop = deckY - 0.9
		local colH = math.max(6, colTop - colBottom)
		part("GapColumn", Vector3.new(1.5, colH, 1.5),
			CFrame.new(colX, colBottom + colH * 0.5, colZ), dark, Enum.Material.Cobblestone, false)
		part("GapColumnCap", Vector3.new(1.8, 0.35, 1.8),
			CFrame.new(colX, colTop - 0.15, colZ), PALETTE.LimestoneCap, Enum.Material.Slate, false)
		part("GapLampBase", Vector3.new(0.5, 0.8, 0.5),
			CFrame.new(colX, colTop + 0.4, colZ), PALETTE.IronDark, Enum.Material.Metal, false)
		local flame = part("GapLampFlame", Vector3.new(0.65, 0.65, 0.65),
			CFrame.new(colX, deckY + GAP_FLAME_ABOVE - 0.325, colZ) * CFrame.Angles(0, math.rad(45), 0),
			PALETTE.FlameGold, Enum.Material.Neon, false)
		local light = Instance.new("PointLight")
		light.Color = PALETTE.FlameGold
		light.Range = 20
		light.Brightness = 1.4
		light.Shadows = false
		light.Parent = flame
	end

	local function buildEdgeChipsAndMoss(stretchIdx: number, length: number, gap: number, gapLen: number)
		local halfW = C.Width * 0.5
		local chipCount = EDGE_CHIP_COUNTS[stretchIdx] or 6
		for c = 1, chipCount do
			local u = (c - 0.5 + rng:NextNumber(-0.3, 0.3)) / chipCount
			local d = solidDistance(length, gap, gapLen, u)
			if not d then
				continue
			end
			local side = if (c + stretchIdx) % 2 == 0 then 1 else -1
			local cw = rng:NextNumber(0.25, 0.45)
			local ch = rng:NextNumber(0.4, 0.9)
			local cl = rng:NextNumber(0.6, 1.4)
			local topDrop = rng:NextNumber(0.15, 0.50)
			local cf = Path.frame(stretchIdx, d)
			WorldParts.wedge(ctx, parent, "EdgeChip", Vector3.new(cw, ch, cl),
				cf * CFrame.new(side * (halfW + cw * 0.22), -(topDrop + ch * 0.5), 0)
					* CFrame.Angles(math.pi, if side == 1 then 0 else math.pi, 0),
				dark, Enum.Material.Rock, false, false)
		end

		for m = 1, MOSS_PER_STRETCH do
			local u = (m - 0.5 + rng:NextNumber(-0.25, 0.25)) / MOSS_PER_STRETCH
			local d = solidDistance(length, gap, gapLen, u)
			if not d then
				continue
			end
			local side = if (m + stretchIdx) % 2 == 1 then 1 else -1
			local mh = rng:NextNumber(0.5, 1.0)
			local ml = rng:NextNumber(1.0, 2.0)
			local topDrop = rng:NextNumber(0.14, 0.35)
			local cf = Path.frame(stretchIdx, d)
			part("Moss", Vector3.new(0.1, mh, ml),
				cf * CFrame.new(side * (halfW + 0.04), -(topDrop + mh * 0.5), 0),
				PALETTE.ForestMoss, Enum.Material.Grass, false)
		end
	end

	for i = 1, #C.Bend do
		local length, gap = Path.length(i), Path.gap(i)
		local gapLen = C.Gap
		if i == 1 then
			buildDeckSpan(i, 0, length)
		else
			buildDeckSpan(i, 0, gap)
			buildDeckSpan(i, gap + gapLen, length)
			buildGapDetails(i, gap, gapLen)
		end
		buildOpenArch(i, length, gap, gapLen)
		buildEdgeChipsAndMoss(i, length, gap, gapLen)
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
