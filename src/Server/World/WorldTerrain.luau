--!strict
-- Rock cliffs shaped from Terrain. One call replaces one plain slab: a solid core, rock balls on the four sides and
-- an optional grass top. Shapes are seeded, so every server builds the same world. No parts are used.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

local ConfigWorld = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("ConfigWorld"))

local PALETTE = ConfigWorld.Palette
local terrain = workspace.Terrain

export type CliffOptions = {
	seed: number,
	bulge: number, -- most studs the rock may stick out past the sides of the slab
	rise: number, -- most studs the rock may stick out above the slab
	grass: boolean?,
}

local WorldTerrain = {}

-- Rock colors for the whole game. Call once before the first cliff.
function WorldTerrain.setup()
	terrain:SetMaterialColor(Enum.Material.Rock, PALETTE.BasaltCliff)
	terrain:SetMaterialColor(Enum.Material.Slate, PALETTE.CliffSlate)
	terrain:SetMaterialColor(Enum.Material.Grass, PALETTE.CliffGrass)
	-- Terrain.GrassLength (0.2, short so it never hides attack marks) is saved in the place: scripts may not write it.
end

function WorldTerrain.cliff(cf: CFrame, size: Vector3, options: CliffOptions)
	local rng = Random.new(options.seed)
	local half = size * 0.5
	terrain:FillBlock(cf, Vector3.new(size.X - 6, size.Y - 4, size.Z - 6), Enum.Material.Rock)

	local function ball(x: number, y: number, z: number, r: number, material: Enum.Material)
		terrain:FillBall(cf:PointToWorldSpace(Vector3.new(x, y, z)), r, material)
	end
	local function rock(): Enum.Material
		return if rng:NextNumber() < 0.25 then Enum.Material.Slate else Enum.Material.Rock
	end

	for side = 1, 4 do
		local alongX = side <= 2 -- sides 1 and 2 face local Z, 3 and 4 face local X
		local sign = if side % 2 == 0 then 1 else -1
		local depth = if alongX then half.Z else half.X
		local length = if alongX then half.X else half.Z
		local count = math.clamp(math.floor(length * 2 * size.Y / 420), 3, 28)
		for _ = 1, count do
			local r = math.min(rng:NextNumber(8, 18), depth, length)
			local out = sign * (depth - r + rng:NextNumber(0, options.bulge))
			local reach = length + options.bulge - r
			local along = rng:NextNumber(-reach, reach)
			local y = math.min(rng:NextNumber(-half.Y, half.Y), half.Y + options.rise - r)
			if alongX then
				ball(along, y, out, r, rock())
			else
				ball(out, y, along, r, rock())
			end
		end
	end

	if options.grass then
		-- Low humps so the skyline is never a straight line, then a thin green top.
		for _ = 1, math.clamp(math.floor(math.max(size.X, size.Z) / 16), 2, 14) do
			local r = math.min(rng:NextNumber(9, 16), half.X, half.Z)
			local y = half.Y + rng:NextNumber(0, options.rise) - r
			ball(rng:NextNumber(-1, 1) * (half.X - r), y, rng:NextNumber(-1, 1) * (half.Z - r), r, Enum.Material.Grass)
		end
		terrain:FillBlock(cf * CFrame.new(0, half.Y - 3, 0), Vector3.new(size.X - 8, 4, size.Z - 8), Enum.Material.Grass)
	end
end

-- Snow on top of rock and grass, soft at the edge. Only the material of top voxels changes, never the shape.
function WorldTerrain.snow(low: Vector3, high: Vector3, line: number)
	local region = Region3.new(low, high):ExpandToGrid(4)
	local origin = region.CFrame.Position - region.Size * 0.5
	local materials, occupancy = terrain:ReadVoxels(region, 4)
	local size = materials.Size
	local fade = ConfigWorld.Snow.FADE
	for x = 1, size.X do
		for z = 1, size.Z do
			local patch = math.noise(x * 0.17 + 0.5, z * 0.17 + 0.5, 7.3) * fade
			for y = size.Y - 1, 1, -1 do
				if origin.Y + y * 4 < line + patch then
					break
				end
				if occupancy[x][y][z] > 0 and occupancy[x][y + 1][z] < 0.4 then
					materials[x][y][z] = Enum.Material.Snow
				end
			end
		end
	end
	terrain:WriteVoxels(region, 4, materials, occupancy)
end

-- Fog bank: slow, wide, soft puffs that take the color of the light.
function WorldTerrain.fogBank(parent: Instance, name: string, pos: Vector3, area: Vector3, puff: number, rate: number)
	local bank = Instance.new("Part")
	bank.Name = name
	bank.Size = area
	bank.Position = pos
	bank.Transparency = 1
	bank.Anchored = true
	bank.CanCollide = false
	bank.CanQuery = false
	bank.CanTouch = false
	bank.CastShadow = false
	local fog = Instance.new("ParticleEmitter")
	fog.Texture = "rbxasset://textures/particles/smoke_main.dds"
	fog.Size = NumberSequence.new(puff * 0.7, puff)
	fog.Transparency = NumberSequence.new({
		NumberSequenceKeypoint.new(0, 1),
		NumberSequenceKeypoint.new(0.3, 0.72),
		NumberSequenceKeypoint.new(0.7, 0.72),
		NumberSequenceKeypoint.new(1, 1),
	})
	fog.Color = ColorSequence.new(ConfigWorld.Fog.COLOR)
	fog.LightInfluence = 0.6
	fog.Rate = rate
	fog.Lifetime = NumberRange.new(12, 16)
	fog.Speed = NumberRange.new(0, 0.3)
	fog.Acceleration = Vector3.new(0.16, 0, 0.08)
	fog.Rotation = NumberRange.new(0, 360)
	fog.RotSpeed = NumberRange.new(-5, 5)
	fog.Parent = bank
	bank.Parent = parent
end

export type Trail = { a: Vector2, b: Vector2, width: number }
export type Glade = { center: Vector2, radius: number, burnt: boolean }

-- Real ground for the woods: photo forest floor, worn dirt trails and loose needle patches that blend into each other.
-- `top` is the flat walking height. The solid ForestFloor part keeps the exact height for feet and markers.
-- Glades have no grass blades, so attack marks on the ground stay easy to see.
function WorldTerrain.forestFloor(low: Vector2, high: Vector2, top: number, trails: { Trail }, glades: { Glade })
	local FLOOR, PATH, NEEDLES, GLADE, BURNT = 30, 31, 32, 33, 34
	terrain:SetMaterialSlot(GLADE, Enum.Material.LeafyGrass, "", PALETTE.ForestMoss)
	-- Not Basalt: its surface is bumpy (1.4 studs) and pokes through the fire marks.
	terrain:SetMaterialSlot(BURNT, Enum.Material.Ground, "", PALETTE.CharredEarth)
	terrain:SetMaterialSlot(FLOOR, Enum.Material.Grass, "WB_ForestFloor", Color3.fromRGB(226, 220, 196))
	terrain:SetMaterialSlot(PATH, Enum.Material.Ground, "", PALETTE.ForestPath)
	terrain:SetMaterialSlot(NEEDLES, Enum.Material.Mud, "", Color3.fromRGB(96, 72, 50))
	-- 16 voxels thick, or streaming may drop it.
	local region = Region3.new(Vector3.new(low.X, -64, low.Y), Vector3.new(high.X, 4, high.Y)):ExpandToGrid(4)
	local origin = region.CFrame.Position - region.Size * 0.5
	local voxels = terrain:ReadVoxelChannels(region, 4, { "SolidMaterialIndex", "SolidOccupancy" })
	local index, occupancy = voxels.SolidMaterialIndex, voxels.SolidOccupancy
	local size = voxels.Size
	for x = 1, size.X do
		local wx = origin.X + x * 4 - 2
		for z = 1, size.Z do
			local wz = origin.Z + z * 4 - 2
			local rough = math.noise(wx * 0.09, wz * 0.09, 3.1)
			local slot = if math.noise(wx * 0.035, wz * 0.035, 11.7) > 0.22 then NEEDLES else FLOOR
			for _, trail in trails do
				local ab = trail.b - trail.a
				local p = Vector2.new(wx, wz)
				local t = math.clamp((p - trail.a):Dot(ab) / math.max(ab:Dot(ab), 0.01), 0, 1)
				if (p - trail.a - ab * t).Magnitude < trail.width * 0.5 + rough * 4 then
					slot = PATH
					break
				end
			end
			for _, glade in glades do
				if (Vector2.new(wx, wz) - glade.center).Magnitude < glade.radius + rough * 5 then
					slot = if glade.burnt then BURNT else GLADE
					break
				end
			end
			for y = 1, size.Y do
				if occupancy[x][y][z] < 0.99 then
					-- Measured: the surface lies at the voxel's top + (occupancy - 0.5) * 4.
					local fill = math.clamp((top - (origin.Y + y * 4)) / 4 + 0.5, 0, 1)
					if fill > occupancy[x][y][z] then
						index[x][y][z] = slot
						occupancy[x][y][z] = fill
					end
				end
			end
		end
	end
	terrain:WriteVoxelChannels(region, 4, { SolidMaterialIndex = index, SolidOccupancy = occupancy })
end

return WorldTerrain
