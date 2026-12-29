--!strict
-- Only the server resolves published ids. Cache an unparented, normalized
-- visual template so spawning a mount never depends on another asset request.
local Storage = game:GetService("ReplicatedStorage")
local Shared = Storage:WaitForChild("Shared")
local C = require(Shared:WaitForChild("ConfigDragon"))
local Rig = require(Shared:WaitForChild("Modules"):WaitForChild("DragonRig"))
local templates: {[string]: Model} = {}
local Models = {}

local function bone(model: Instance, name: string): Bone
	local part = model:FindFirstChild(name, true)
	assert(part and part:IsA("Bone"), "Missing dragon bone " .. name)
	return part
end

local function normalize(mesh: MeshPart, id: string, back: number): Model
	-- The V4 export has one skinned MeshPart. Never parent an inserted asset
	-- container, scripts, joints or other behaviour into the live game.
	for _, item in mesh:GetDescendants() do
		if not item:IsA("Bone") and not item:IsA("SurfaceAppearance") then item:Destroy() end
	end
	for _, name in {"Body","Chest","Hips","Neck","Neck2","Neck3","Head","Jaw"} do bone(mesh,name) end
	for i = 1, 6 do bone(mesh, "Tail" .. i) end
	for _, side in {"L", "R"} do
		local wing = "Wing" .. side .. "_"
		for _, joint in {"Shoulder","Forearm","Outer"} do bone(mesh, wing .. joint) end
		for i = 1, 4 do
			bone(mesh, wing .. "Finger" .. i)
			bone(mesh, wing .. "Finger" .. i .. "_Tip")
		end
		for _, leg in {"LegF", "LegB"} do
			for _, joint in {"","_Shin","_Foot"} do bone(mesh, leg .. side .. joint) end
		end
	end
	local base = bone(mesh, "Root").WorldPosition
	local front = (bone(mesh, "Head").WorldPosition - base) * Vector3.new(1,0,1)
	local height = bone(mesh, "Chest").WorldPosition.Y - base.Y
	assert(height > 0 and front.Magnitude > 0, "Expected upright V4 with Root between feet")
	local frame = CFrame.lookAt(base, base + front)
	local model = Instance.new("Model")
	local root = Instance.new("Part")
	root.Name, root.Anchored, root.Transparency = "Root", true, 1
	root.CanCollide, root.CanTouch, root.CanQuery = false, false, false
	root.Size, root.CFrame = Vector3.one, CFrame.identity
	root.Parent = model
	model.PrimaryPart = root
	mesh.CFrame = frame:ToObjectSpace(mesh.CFrame)
	mesh.Anchored, mesh.Massless = false, true
	mesh.CanCollide, mesh.CanTouch, mesh.CanQuery = false, false, false
	mesh.Parent = model
	local weld = Instance.new("WeldConstraint")
	weld.Part0, weld.Part1, weld.Parent = root, mesh, root
	local field = C.Fields[id]
	model:ScaleTo(back * (field.chestRatio or 0.88) / height)
	model:SetAttribute("HasDragonBones", true)
	model:SetAttribute("GiantV4", true)
	return model
end

local function make(id: string, color: Color3, size: number, back: number): Model
	local field = C.Fields[id]
	local assetId = field.assetId or 0
	if assetId > 0 then
		local container: Model? = nil
		local ok, result = pcall(function()
			local asset = game:GetService("InsertService"):LoadAsset(assetId)
			container = asset
			local mesh = asset:FindFirstChildWhichIsA("MeshPart", true)
			assert(mesh, "No skinned MeshPart")
			return normalize(mesh, id, back)
		end)
		if container then container:Destroy() end
		if ok then return result end
		warn("[GiantModels] " .. id .. " using stand-in: " .. tostring(result))
	end
	local old = Rig.build(color, size, id)
	-- Calibrate against the existing imports. The V2 back sits above
	-- the neck joint. The simple part fallback has a 3.3 stud back.
	local neck = old:FindFirstChild("Neck", true)
	local height = if neck and neck:IsA("Bone") then
		old:GetPivot():PointToObjectSpace(neck.WorldPosition).Y / (field.neckRatio or 1)
		else 3.3 * size
	old:ScaleTo(old:GetScale() * back / height)
	return old
end

function Models.build(id: string, color: Color3, size: number): Model
	local field = C.Fields[id]
	local back = field.back
	if not back then return Rig.build(color, size, id) end
	local template = templates[id]
	if not template then
		template = make(id, color, size, back)
		template.Name = "Dragon"
		template.ModelStreamingMode = Enum.ModelStreamingMode.Atomic
		template:SetAttribute("DragonPose", id)
		local motion = field.motion or size
		template:SetAttribute("DragonScale", motion)
		template:SetAttribute("FlightTimeScale", math.sqrt(motion / 1.08))
		template:SetAttribute("BackHeight", back)
		local v4 = template:GetAttribute("GiantV4")
		local height = if v4 then field.saddle or back * 1.13 + 1.1 else back + 1.1
		local forward = if v4 then field.forward or back * 0.42 else back * 0.06
		template:SetAttribute("RiderHeight", height)
		template:SetAttribute("RiderForward", forward)
		templates[id] = template
	end
	return template:Clone()
end

return Models
