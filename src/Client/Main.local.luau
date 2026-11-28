--!strict
-- Client entry point. Requires every ModuleScript in Client/Controllers and calls :Init() then :Start().

local Controllers = script.Parent:WaitForChild("Controllers")

local loaded = {}
for _, module in Controllers:GetChildren() do
	if module:IsA("ModuleScript") then
		local ok, controller = pcall(require, module)
		if ok then
			table.insert(loaded, controller)
		else
			warn(`[WingBound] Failed to load controller {module.Name}: {controller}`)
		end
	end
end

for _, controller in loaded do
	if type(controller) == "table" and controller.Init then
		controller:Init()
	end
end
for _, controller in loaded do
	if type(controller) == "table" and controller.Start then
		task.spawn(controller.Start, controller)
	end
end

print(`[WingBound] Client started with {#loaded} controllers`)
