--!strict
-- Server entry point. Requires every ModuleScript in Server/Services and calls :Init() then :Start().

local Services = script.Parent:WaitForChild("Services")

local loaded = {}
for _, module in Services:GetChildren() do
	if module:IsA("ModuleScript") then
		local ok, service = pcall(require, module)
		if ok then
			table.insert(loaded, service)
		else
			warn(`[WingBound] Failed to load service {module.Name}: {service}`)
		end
	end
end

for _, service in loaded do
	if type(service) == "table" and service.Init then
		service:Init()
	end
end
for _, service in loaded do
	if type(service) == "table" and service.Start then
		task.spawn(service.Start, service)
	end
end

print(`[WingBound] Server started with {#loaded} services`)
