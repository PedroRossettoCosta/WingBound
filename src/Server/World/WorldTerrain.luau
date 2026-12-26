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

return WorldTerrain
