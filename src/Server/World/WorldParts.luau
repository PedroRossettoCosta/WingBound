--!strict
-- Reusable anchored-part builders for procedural world greyboxing.
-- Every helper sets all properties before setting Parent last, keeps Anchored = true,
-- tracks total part count against ConfigWorld.MAX_PART_BUDGET, and disables CastShadow/CanQuery
-- on decorative trim for smooth mobile performance.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local ConfigWorld = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("ConfigWorld"))

local PALETTE = ConfigWorld.Palette

-- Models made with ForgeGUI live in the place (ServerStorage.WorldModels, one MeshPart each). A missing one falls
-- back to the old plain parts, so the world always builds.
local models = game:GetService("ServerStorage"):FindFirstChild("WorldModels")

-- Real stone and ground photos (MaterialService in the place). The photos are darker than the built-in materials.
local function dress(p: BasePart)
	if p.Material == Enum.Material.Cobblestone then
		local flat = p.Size.Y < math.min(p.Size.X, p.Size.Z)
		p.MaterialVariant = if flat or p:IsA("WedgePart") then "WB_Flagstone" else "WB_CitadelStone"
		p.Color = Color3.new(
			math.min(p.Color.R * ConfigWorld.STONE_PHOTO_GAIN, 1),
			math.min(p.Color.G * ConfigWorld.STONE_PHOTO_GAIN, 1),
			math.min(p.Color.B * ConfigWorld.STONE_PHOTO_GAIN, 1)
		)
	end
end

local STONE = {
	[Enum.Material.Cobblestone] = true,
	[Enum.Material.Slate] = true,
	[Enum.Material.Rock] = true,
}

export type PartSpec = {
	name: string,
	size: Vector3,
	cframe: CFrame,
	color: Color3,
	material: Enum.Material?,
	shape: Enum.PartType?,
	transparency: number?,
	canCollide: boolean?,
	canQuery: boolean?,
	canTouch: boolean?,
	castShadow: boolean?,
	parent: Instance,
}

export type BuilderContext = {
	partCount: number,
	markers: { [string]: CFrame },
	markersFolder: Folder,
}

local WorldParts = {}

function WorldParts.newContext(markersFolder: Folder): BuilderContext
	return {
		partCount = 0,
		markers = {},
		markersFolder = markersFolder,
	}
end

function WorldParts.folder(parent: Instance, name: string): Folder
	local f = Instance.new("Folder")
	f.Name = name
	f.Parent = parent
	return f
end

function WorldParts.part(ctx: BuilderContext, spec: PartSpec): Part
	local p = Instance.new("Part")
	p.Name = spec.name
	p.Size = spec.size
	p.CFrame = spec.cframe
	p.Material = spec.material or Enum.Material.SmoothPlastic
	-- Neighbouring stones differ a little (0 to 6% darker), the same way on every server.
	p.Color = if STONE[p.Material] then spec.color:Lerp(Color3.new(), (ctx.partCount * 5 % 7) / 100) else spec.color
	if spec.shape then
		p.Shape = spec.shape
	end
	dress(p)
	p.Transparency = spec.transparency or 0
	p.Anchored = true
	p.TopSurface = Enum.SurfaceType.Smooth
	p.BottomSurface = Enum.SurfaceType.Smooth

	local collide = if spec.canCollide ~= nil then spec.canCollide else true
	p.CanCollide = collide
	p.CanQuery = if spec.canQuery ~= nil then spec.canQuery else collide
	p.CanTouch = if spec.canTouch ~= nil then spec.canTouch else false
	p.CastShadow = if spec.castShadow ~= nil then spec.castShadow else collide

	p.Parent = spec.parent
	ctx.partCount += 1
	return p
end

function WorldParts.wedge(
	ctx: BuilderContext,
	parent: Instance,
	name: string,
	size: Vector3,
	cframe: CFrame,
	color: Color3,
	material: Enum.Material?,
	canCollide: boolean?,
	castShadow: boolean?
): WedgePart
	local w = Instance.new("WedgePart")
	w.Name = name
	w.Size = size
	w.CFrame = cframe
	w.Color = color
	w.Material = material or Enum.Material.Slate
	dress(w)
	w.Anchored = true
	w.TopSurface = Enum.SurfaceType.Smooth
	w.BottomSurface = Enum.SurfaceType.Smooth

	local collide = if canCollide ~= nil then canCollide else true
	w.CanCollide = collide
	w.CanQuery = collide
	w.CanTouch = false
	w.CastShadow = if castShadow ~= nil then castShadow else collide

	w.Parent = parent
	ctx.partCount += 1
	return w
end

-- One modelled prop standing on ground. `height` is its size in studs along Y. Returns nil when the model is missing.
function WorldParts.prop(
	ctx: BuilderContext,
	parent: Instance,
	name: string,
	model: string,
	ground: CFrame,
	height: number,
	solid: boolean?
): MeshPart?
	local template = models and models:FindFirstChild(model)
	if not template or not template:IsA("MeshPart") then
		return nil
	end
	local p = template:Clone()
	p.Name = name
	p.Size = template.Size * (height / template.Size.Y)
	p.CFrame = ground * CFrame.new(0, height * 0.5, 0)
	p.Anchored = true
	p.CanCollide = solid == true
	p.CanQuery = solid == true
	p.CanTouch = false
	p.Parent = parent
	ctx.partCount += 1
	return p
end

-- Place a rectangular block given its TOP-CENTER position so walkable floor elevations are exact.
function WorldParts.topBlock(
	ctx: BuilderContext,
	parent: Instance,
	name: string,
	topCenter: Vector3,
	size: Vector3,
	color: Color3,
	material: Enum.Material?,
	canCollide: boolean?,
	castShadow: boolean?
): Part
	local center = Vector3.new(topCenter.X, topCenter.Y - size.Y * 0.5, topCenter.Z)
	return WorldParts.part(ctx, {
		name = name,
		size = size,
		cframe = CFrame.new(center),
		color = color,
		material = material or Enum.Material.Cobblestone,
		canCollide = canCollide,
		castShadow = castShadow,
		parent = parent,
	})
end

-- Vertical cylinder resting on basePos (bottom center at basePos.Y).
function WorldParts.cylinder(
	ctx: BuilderContext,
	parent: Instance,
	name: string,
	basePos: Vector3,
	radius: number,
	height: number,
	color: Color3,
	material: Enum.Material?,
	canCollide: boolean?,
	castShadow: boolean?
): Part
	-- Roblox Cylinder axis is local X; rotate Z by 90 deg so the cylinder stands vertically along Y.
	local center = Vector3.new(basePos.X, basePos.Y + height * 0.5, basePos.Z)
	return WorldParts.part(ctx, {
		name = name,
		size = Vector3.new(height, radius * 2, radius * 2),
		cframe = CFrame.new(center) * CFrame.Angles(0, 0, math.rad(90)),
		color = color,
		material = material or Enum.Material.Slate,
		shape = Enum.PartType.Cylinder,
		canCollide = canCollide,
		castShadow = castShadow,
		parent = parent,
	})
end

-- Record a named marker at exact ground surface CFrame and spawn an invisible anchored reference pad in Markers/.
function WorldParts.registerMarker(ctx: BuilderContext, name: string, groundPos: Vector3, lookAtPos: Vector3): CFrame
	local flatLook = Vector3.new(lookAtPos.X, groundPos.Y, lookAtPos.Z)
	local cf = if (flatLook - groundPos).Magnitude > 0.05
		then CFrame.lookAt(groundPos, flatLook)
		else CFrame.new(groundPos)

	ctx.markers[name] = cf

	WorldParts.part(ctx, {
		name = name,
		size = Vector3.new(2, 0.2, 2),
		cframe = cf * CFrame.new(0, 0.1, 0),
		color = PALETTE.BeaconCyan,
		material = Enum.Material.Neon,
		transparency = 1,
		canCollide = false,
		canQuery = false,
		canTouch = false,
		castShadow = false,
		parent = ctx.markersFolder,
	})

	return cf
end

-- Small particle fire on a glowing core. One emitter, about 7 particles alive.
function WorldParts.fire(core: BasePart, color: Color3, scale: number)
	local e = Instance.new("ParticleEmitter")
	e.Name = "Fire"
	e.Texture = "rbxasset://textures/particles/fire_main.dds"
	e.Size = NumberSequence.new(2.8 * scale, 0)
	e.Transparency = NumberSequence.new(0.1, 1)
	e.Lifetime = NumberRange.new(0.5, 0.7)
	e.Rate = 12
	e.Speed = NumberRange.new(3 * scale, 4 * scale)
	e.SpreadAngle = Vector2.new(10, 10)
	e.Rotation = NumberRange.new(-20, 20)
	e.Color = ColorSequence.new(color, color:Lerp(Color3.fromRGB(200, 50, 20), 0.6))
	e.LightEmission = 0.8
	e.Parent = core
end

-- Warm glowing iron-and-stone brazier stand (3 parts + PointLight). Base sits on groundPos.
function WorldParts.brazier(
	ctx: BuilderContext,
	parent: Instance,
	name: string,
	groundPos: Vector3,
	flameColor: Color3?,
	scale: number?,
	lightRange: number?
)
	local s = scale or 1
	local glow = flameColor or PALETTE.FlameAmber
	local modelled = WorldParts.prop(ctx, parent, name .. "_Model", "Brazier", CFrame.new(groundPos), 4.1 * s)
	local pedestal = WorldParts.part(ctx, {
		name = name .. "_Pedestal",
		size = Vector3.new(2.4 * s, 3.2 * s, 2.4 * s),
		cframe = CFrame.new(groundPos + Vector3.new(0, 1.6 * s, 0)),
		color = PALETTE.StoneDark,
		material = Enum.Material.Cobblestone,
		castShadow = false,
		parent = parent,
	})
	if modelled then
		pedestal.Transparency = 1 -- still the solid part
	else
		WorldParts.part(ctx, {
			name = name .. "_Bowl",
			size = Vector3.new(3.2 * s, 1.1 * s, 3.2 * s),
			cframe = CFrame.new(groundPos + Vector3.new(0, 3.65 * s, 0)),
			color = PALETTE.IronDark,
			material = Enum.Material.Metal,
			castShadow = false,
			parent = parent,
		})
	end
	local flame = WorldParts.part(ctx, {
		name = name .. "_Flame",
		size = Vector3.new(0.9 * s, 0.6 * s, 0.9 * s),
		cframe = CFrame.new(groundPos + Vector3.new(0, 4.4 * s, 0)) * CFrame.Angles(0, math.rad(45), 0),
		color = glow:Lerp(Color3.fromRGB(255, 90, 20), 0.5),
		material = Enum.Material.Neon,
		transparency = if modelled then 1 else 0,
		canCollide = false,
		canQuery = false,
		castShadow = false,
		parent = parent,
	})
	WorldParts.fire(flame, glow, s)
	local light = Instance.new("PointLight")
	light.Color = glow
	light.Brightness = 1.3
	light.Range = lightRange or (26 * s)
	light.Shadows = false
	light.Parent = flame
end

-- Vertical banner pole with cloth pennant (3 parts, non-collidable cloth). Base sits on groundPos.
function WorldParts.bannerPole(
	ctx: BuilderContext,
	parent: Instance,
	name: string,
	groundPos: Vector3,
	yawDeg: number,
	clothColor: Color3?,
	height: number?
)
	local h = height or 13
	local cf = CFrame.new(groundPos) * CFrame.Angles(0, math.rad(yawDeg), 0)
	WorldParts.part(ctx, {
		name = name .. "_Pole",
		size = Vector3.new(0.6, h, 0.6),
		cframe = cf * CFrame.new(0, h * 0.5, 0),
		color = PALETTE.IronDark,
		material = Enum.Material.Metal,
		castShadow = false,
		parent = parent,
	})
	WorldParts.part(ctx, {
		name = name .. "_Bar",
		size = Vector3.new(3.6, 0.45, 0.45),
		cframe = cf * CFrame.new(1.6, h - 0.8, 0),
		color = PALETTE.BannerGold,
		material = Enum.Material.Metal,
		canCollide = false,
		castShadow = false,
		parent = parent,
	})
	WorldParts.part(ctx, {
		name = name .. "_Cloth",
		size = Vector3.new(2.8, 6.2, 0.2),
		cframe = cf * CFrame.new(1.7, h - 4.1, 0),
		color = clothColor or PALETTE.BannerBlue,
		material = Enum.Material.Fabric,
		canCollide = false,
		canQuery = false,
		castShadow = false,
		parent = parent,
	})
end

-- Stone archway spanning local X (width), base centered at groundPos, facing local -Z (yawDeg around Y).
function WorldParts.stoneArch(
	ctx: BuilderContext,
	parent: Instance,
	name: string,
	groundPos: Vector3,
	yawDeg: number,
	spanWidth: number,
	archHeight: number,
	pillarThick: number,
	stoneColor: Color3?,
	trimColor: Color3?
)
	local base = CFrame.new(groundPos) * CFrame.Angles(0, math.rad(yawDeg), 0)
	local mainCol = stoneColor or PALETTE.StoneDark
	local trimCol = trimColor or PALETTE.LimestoneCap
	local halfSpan = spanWidth * 0.5 + pillarThick * 0.5

	for _, side in { -1, 1 } do
		local suffix = if side < 0 then "_L" else "_R"
		WorldParts.part(ctx, {
			name = name .. "_Pillar" .. suffix,
			size = Vector3.new(pillarThick, archHeight, pillarThick * 1.15),
			cframe = base * CFrame.new(side * halfSpan, archHeight * 0.5, 0),
			color = mainCol,
			material = Enum.Material.Cobblestone,
			parent = parent,
		})
		WorldParts.part(ctx, {
			name = name .. "_Cap" .. suffix,
			size = Vector3.new(pillarThick + 1.2, 1.8, pillarThick * 1.15 + 1.2),
			cframe = base * CFrame.new(side * halfSpan, archHeight + 0.9, 0),
			color = trimCol,
			material = Enum.Material.Slate,
			castShadow = false,
			parent = parent,
		})
	end

	-- Lintel + angled keystone brow
	local totalW = spanWidth + pillarThick * 2 + 1.6
	WorldParts.part(ctx, {
		name = name .. "_Lintel",
		size = Vector3.new(totalW, 3.2, pillarThick * 1.2),
		cframe = base * CFrame.new(0, archHeight + 2.6, 0),
		color = mainCol,
		material = Enum.Material.Cobblestone,
		parent = parent,
	})
	WorldParts.part(ctx, {
		name = name .. "_Keystone",
		size = Vector3.new(4.2, 4.4, pillarThick * 1.35),
		cframe = base * CFrame.new(0, archHeight + 3.2, 0),
		color = trimCol,
		material = Enum.Material.Slate,
		castShadow = false,
		parent = parent,
	})
end

-- Pine tree: trunk + 2 four-sided pyramids (9 parts). Base sits on groundPos.
function WorldParts.pineTree(
	ctx: BuilderContext,
	parent: Instance,
	name: string,
	groundPos: Vector3,
	scale: number,
	yawDeg: number,
	foliageColor: Color3
)
	local base = CFrame.new(groundPos) * CFrame.Angles(0, math.rad(yawDeg), 0)
	local trunkH = 9 * scale
	local pine = WorldParts.prop(ctx, parent, name, "Pine", base, 27 * scale)
	if pine then
		pine.CastShadow = true
	end
	WorldParts.part(ctx, {
		name = name .. "_Trunk",
		size = Vector3.new(2.0 * scale, trunkH, 2.0 * scale),
		cframe = base * CFrame.new(0, trunkH * 0.5, 0),
		color = PALETTE.BarkBrown,
		material = Enum.Material.Wood,
		transparency = if pine then 1 else 0,
		canCollide = true,
		castShadow = not pine,
		parent = parent,
	})
	if pine then
		return
	end

	local tiers = {
		{ y = trunkH * 0.95, w = 12 * scale, h = 11 * scale, rot = 0 },
		{ y = trunkH * 1.65, w = 8 * scale, h = 10 * scale, rot = 35 },
	}
	for i, tier in tiers do
		local mid = base * CFrame.new(0, tier.y, 0) * CFrame.Angles(0, math.rad(tier.rot), 0)
		for quarter = 0, 3 do
			-- A corner wedge peaks at its +X, -Z corner; four of them around the trunk make a pyramid.
			local c = Instance.new("CornerWedgePart")
			c.Name = `{name}_Canopy{i}`
			c.Size = Vector3.new(tier.w * 0.5, tier.h, tier.w * 0.5)
			c.CFrame = mid * CFrame.Angles(0, math.rad(quarter * 90), 0) * CFrame.new(-tier.w * 0.25, 0, tier.w * 0.25)
			c.Color = foliageColor
			c.Material = Enum.Material.Grass
			c.Anchored = true
			c.CanCollide = false
			c.CanQuery = false
			c.CanTouch = false
			c.CastShadow = false
			c.Parent = parent
			ctx.partCount += 1
		end
	end
end

-- Stylized craggy boulder cluster (2-3 rotated slate blocks). Base sits on groundPos.
function WorldParts.rockCluster(
	ctx: BuilderContext,
	parent: Instance,
	name: string,
	groundPos: Vector3,
	scale: number,
	yawDeg: number,
	color: Color3?,
	canCollide: boolean?
)
	local base = CFrame.new(groundPos) * CFrame.Angles(0, math.rad(yawDeg), 0)
	local col = color or PALETTE.BasaltCliff
	local big = WorldParts.prop(ctx, parent, name .. "_A", "Boulder", base * CFrame.new(0, -0.5 * scale, 0), 5 * scale, canCollide)
	if big then
		local small = WorldParts.prop(
			ctx,
			parent,
			name .. "_B",
			"Boulder",
			base * CFrame.new(3.2 * scale, -0.4 * scale, 1.6 * scale) * CFrame.Angles(0, math.rad(130), 0),
			2.8 * scale,
			canCollide
		)
		if col == PALETTE.ObsidianRock and small then
			-- Burnt rock: the same shapes without the grey photo.
			for _, rock in { big, small } do
				rock:ClearAllChildren()
				rock.TextureID = ""
				rock.Material = Enum.Material.Basalt
				rock.Color = col
			end
		end
		return
	end
	WorldParts.part(ctx, {
		name = name .. "_A",
		size = Vector3.new(5.5 * scale, 4.2 * scale, 4.8 * scale),
		cframe = base * CFrame.new(0, 1.7 * scale, 0) * CFrame.Angles(math.rad(6), math.rad(14), math.rad(-8)),
		color = col,
		material = Enum.Material.Slate,
		canCollide = canCollide,
		castShadow = false,
		parent = parent,
	})
	WorldParts.part(ctx, {
		name = name .. "_B",
		size = Vector3.new(3.6 * scale, 2.8 * scale, 3.8 * scale),
		cframe = base * CFrame.new(2.8 * scale, 1.1 * scale, 1.4 * scale) * CFrame.Angles(math.rad(-10), math.rad(38), math.rad(12)),
		color = col,
		material = Enum.Material.Rock,
		canCollide = canCollide,
		castShadow = false,
		parent = parent,
	})
end

return WorldParts
