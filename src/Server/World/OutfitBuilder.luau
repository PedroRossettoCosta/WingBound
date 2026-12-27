--!strict
-- Dresses a plain R15 figure with simple armour and cloth pieces. Everything is welded, weightless and
-- invisible to hit checks, so it never changes how a fighter moves or gets hit.
local OutfitBuilder = {}

local rgb = Color3.fromRGB
type Outfit = {
	cloth: Color3, dark: Color3, trim: Color3, legs: Color3,
	hood: boolean?, cape: boolean?, helmet: boolean?, horns: boolean?, mask: boolean?, plates: number?, fur: boolean?, tabard: boolean?,
	hair: Color3?, beard: boolean?, skin: Color3?, -- skin only for figures that were painted one colour
}
local OUTFITS: {[string]: Outfit} = {
	Warden = {cloth = rgb(52, 66, 96), dark = rgb(34, 40, 56), trim = rgb(196, 148, 62), legs = rgb(44, 42, 46), hood = true, cape = true, fur = true, plates = 1},
	Instructor = {cloth = rgb(118, 46, 40), dark = rgb(66, 34, 30), trim = rgb(196, 148, 62), legs = rgb(58, 46, 38), plates = 2, tabard = true, fur = true, hair = rgb(92, 84, 78), beard = true},
	Keeper = {cloth = rgb(56, 84, 58), dark = rgb(38, 54, 40), trim = rgb(170, 134, 80), legs = rgb(66, 54, 42), hood = true, cape = true, tabard = true},
	Scout = {cloth = rgb(120, 92, 58), dark = rgb(70, 52, 36), trim = rgb(150, 156, 164), legs = rgb(52, 50, 48), hood = true, plates = 1},
	Sparring = {cloth = rgb(58, 84, 140), dark = rgb(40, 50, 78), trim = rgb(196, 148, 62), legs = rgb(58, 50, 44), tabard = true, plates = 1, hair = rgb(74, 48, 30), skin = rgb(206, 158, 120)},
	Raider = {cloth = rgb(92, 32, 30), dark = rgb(38, 32, 32), trim = rgb(112, 112, 116), legs = rgb(44, 38, 36), hood = true, mask = true, plates = 1, skin = rgb(186, 138, 104)},
	Captain = {cloth = rgb(46, 34, 40), dark = rgb(26, 24, 28), trim = rgb(178, 62, 40), legs = rgb(32, 30, 34), helmet = true, horns = true, cape = true, fur = true, plates = 2, beard = true, hair = rgb(60, 34, 24), skin = rgb(176, 128, 98)},
}

local function piece(host: BasePart, name: string, size: Vector3, offset: CFrame, color: Color3, material: Enum.Material, round: boolean?): Part
	local p = Instance.new("Part")
	p.Name = name
	p.Size = size
	p.Color = color
	p.Material = material
	if material == Enum.Material.Metal then p.MaterialVariant = "WB_WornSteel"
	elseif material == Enum.Material.Leather then p.MaterialVariant = "WB_OldLeather" end
	p.TopSurface, p.BottomSurface = Enum.SurfaceType.Smooth, Enum.SurfaceType.Smooth
	p.CanCollide, p.CanQuery, p.CanTouch, p.Massless = false, false, false, true
	if round then
		local mesh = Instance.new("SpecialMesh")
		mesh.MeshType = Enum.MeshType.Sphere
		mesh.Parent = p
	end
	p.CFrame = host.CFrame * offset
	local weld = Instance.new("Weld")
	weld.Part0, weld.Part1, weld.C0 = host, p, offset
	weld.Parent = p
	p.Parent = host.Parent
	return p
end

local function at(x: number, y: number, z: number, pitch: number?, roll: number?): CFrame
	return CFrame.new(x, y, z) * CFrame.Angles(math.rad(pitch or 0), 0, math.rad(roll or 0))
end

function OutfitBuilder.dress(model: Model, name: string)
	local o = OUTFITS[name]
	if not o or model:GetAttribute("Outfit") then return end
	local parts: {[string]: BasePart} = {}
	for _, child in model:GetChildren() do
		if child:IsA("BasePart") then parts[child.Name] = child end
	end
	local head, chest, hips = parts.Head, parts.UpperTorso, parts.LowerTorso
	if not head or not chest or not hips then return end
	model:SetAttribute("Outfit", name)
	local fabric, metal, leather = Enum.Material.Fabric, Enum.Material.Metal, Enum.Material.Leather

	local colors = model:FindFirstChildOfClass("BodyColors")
	local skin = o.skin or (if colors then colors.HeadColor3 else head.Color)
	local body = colors or Instance.new("BodyColors")
	body.HeadColor3 = skin
	body.TorsoColor3, body.LeftArmColor3, body.RightArmColor3 = o.cloth, o.cloth, o.cloth
	body.LeftLegColor3, body.RightLegColor3 = o.legs, o.legs
	body.Parent = model

	local c, h, w = chest.Size, head.Size, hips.Size
	piece(hips, "Belt", Vector3.new(w.X * 1.06, 0.3, w.Z * 1.12), at(0, w.Y * 0.3, 0), o.dark, leather)
	piece(hips, "Buckle", Vector3.new(0.34, 0.34, 0.08), at(0, w.Y * 0.3, -w.Z * 0.57), o.trim, metal)
	piece(chest, "Strap", Vector3.new(0.3, c.Y * 1.25, c.Z * 1.08), at(0, 0, 0, 0, 38), o.dark, leather)
	for side, sign in {Left = -1, Right = 1} do
		local arm, fore, shin = parts[side .. "UpperArm"], parts[side .. "LowerArm"], parts[side .. "LowerLeg"]
		if fore then piece(fore, "Bracer", Vector3.new(fore.Size.X * 1.12, fore.Size.Y * 0.55, fore.Size.Z * 1.12), at(0, -fore.Size.Y * 0.1, 0), o.dark, leather) end
		if shin then piece(shin, "Boot", Vector3.new(shin.Size.X * 1.1, shin.Size.Y * 0.6, shin.Size.Z * 1.1), at(0, -shin.Size.Y * 0.2, 0), o.dark, leather) end
		if arm then
			for i = 1, o.plates or 0 do
				local s = arm.Size
				piece(arm, "Shoulder", Vector3.new(s.X * (1.6 - i * 0.12), 0.62, s.Z * (1.5 - i * 0.1)),
					at(sign * 0.1 * i, s.Y * (0.62 - i * 0.24), 0, 0, -sign * 16), if i == 1 then o.trim else o.dark, metal, true)
			end
		end
	end
	if o.tabard then
		piece(hips, "TabardFront", Vector3.new(w.X * 0.52, 1.5, 0.08), at(0, -0.72, -w.Z * 0.58, -5), o.cloth, fabric)
		piece(hips, "TabardTrim", Vector3.new(w.X * 0.52, 0.12, 0.1), at(0, -1.42, -w.Z * 0.64, -5), o.trim, fabric)
		piece(hips, "TabardBack", Vector3.new(w.X * 0.7, 1.5, 0.08), at(0, -0.72, w.Z * 0.58, 5), o.cloth, fabric)
	end
	if o.hood then
		piece(head, "Hood", Vector3.new(h.X * 1.36, h.Y * 1.36, h.Z * 1.3), at(0, h.Y * 0.08, h.Z * 0.24), o.dark, fabric, true)
		piece(chest, "HoodCollar", Vector3.new(c.X * 0.78, 0.6, c.Z * 1.35), at(0, c.Y * 0.5, 0.06), o.dark, fabric, true)
	end
	if o.fur then
		piece(chest, "Fur", Vector3.new(c.X * 1.12, 0.62, c.Z * 1.6), at(0, c.Y * 0.43, 0.08), rgb(120, 104, 88), fabric, true)
	end
	if o.cape then
		piece(chest, "CapeTop", Vector3.new(c.X * 1.02, 1.9, 0.1), at(0, -c.Y * 0.12, c.Z * 0.66, 8), o.cloth, fabric)
		piece(chest, "CapeLow", Vector3.new(c.X * 1.16, 1.9, 0.1), at(0, -c.Y * 0.12 - 1.78, c.Z * 0.66 + 0.4, 16), o.cloth, fabric)
		piece(chest, "CapeHem", Vector3.new(c.X * 1.18, 0.16, 0.12), at(0, -c.Y * 0.12 - 2.62, c.Z * 0.66 + 0.65, 16), o.trim, fabric)
	end
	if o.hair and not o.helmet then
		piece(head, "Hair", Vector3.new(h.X * 1.16, h.Y * 0.86, h.Z * 1.14), at(0, h.Y * 0.32, h.Z * 0.14), o.hair, fabric, true)
	end
	if o.hair and o.beard then
		piece(head, "Beard", Vector3.new(h.X * 0.84, h.Y * 0.5, h.Z * 0.56), at(0, -h.Y * 0.42, -h.Z * 0.26), o.hair, fabric, true)
	end
	if o.mask then
		piece(head, "Mask", Vector3.new(h.X * 0.9, h.Y * 0.44, h.Z * 0.5), at(0, -h.Y * 0.24, -h.Z * 0.3), o.dark, fabric, true)
	end
	if o.helmet then
		piece(head, "Helmet", Vector3.new(h.X * 1.24, h.Y * 1.12, h.Z * 1.24), at(0, h.Y * 0.2, h.Z * 0.1), rgb(70, 70, 76), metal, true)
		piece(head, "Brow", Vector3.new(h.X * 1.08, 0.18, 0.2), at(0, h.Y * 0.22, -h.Z * 0.5), o.trim, metal)
		piece(head, "NoseGuard", Vector3.new(0.16, h.Y * 0.5, 0.14), at(0, 0, -h.Z * 0.54), o.trim, metal)
	end
	if o.horns then
		for _, sign in {-1, 1} do
			piece(head, "HornBase", Vector3.new(0.62, 0.34, 0.34), at(sign * h.X * 0.72, h.Y * 0.42, 0, 0, sign * 24), rgb(196, 182, 156), Enum.Material.SmoothPlastic, true)
			piece(head, "HornTip", Vector3.new(0.24, 0.86, 0.24), at(sign * h.X * 0.98, h.Y * 0.8, 0, 0, -sign * 14), rgb(222, 210, 184), Enum.Material.SmoothPlastic, true)
		end
	end
end

return OutfitBuilder
