--!strict
assert(game.Name == "WingBound_dev.rbxl" and not game:GetService("RunService"):IsRunning(), "Dev edit mode only")
local roots: {[string]: Instance} = {
    Shared = game:GetService("ReplicatedStorage"),
    Server = game:GetService("ServerScriptService"),
    Client = game:GetService("StarterPlayer").StarterPlayerScripts,
}
local rows = game:GetService("HttpService"):JSONDecode([====[MANIFEST_JSON]====])
local changed = 0
local function checksum(source: string): number
    local sum = 0
    for i = 1, #source do
        sum = (sum * 31 + string.byte(source, i)) % 4294967296
    end
    return sum
end
-- The last batch only checks paths, classes and expected checksums.
local final = rows[1][3] == false
local total = 0
for pass = if final then 3 else 1, 3 do
    for _, row in rows do
        local path, kind, source, expected = row[1], row[2], row[3], row[4]
        local parent = roots[path[1]]
        if pass == 1 then assert(checksum(source) == expected, "Transfer mismatch") end
        for i, name in path do
            local class = if i == #path then kind else "Folder"
            local child = parent:FindFirstChild(name)
            if not child then
                if pass == 1 then break end
                assert(pass == 2, "Missing after sync")
                child = Instance.new(class)
                child.Name = name
                child.Parent = parent
            end
            assert(child.ClassName == class, child:GetFullName())
            if i == #path then
                local scriptObject = child :: LuaSourceContainer
                if pass == 2 and scriptObject.Source ~= source then
                    scriptObject.Source = source
                    changed += 1
                elseif pass == 3 then
                    local actual = scriptObject.Source
                    local digest = checksum(actual)
                    assert(digest == expected and (final or actual == source), child:GetFullName())
                    total = (total * 31 + digest) % 4294967296
                end
            end
            parent = child
        end
    end
end
if final then return string.format("ALL %d verified, checksum %.0f", #rows, total) end
return string.format("%d verified, %d changed", #rows, changed)
