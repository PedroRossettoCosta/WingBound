--!strict
-- Weapon displays: any Model tagged "WeaponDisplay" with a `Weapon` attribute and a ProximityPrompt inside
-- (WeaponRack next to the spawn). Players start with nothing (fists); triggering the prompt picks the weapon
-- up and opens the style picker. Using it again allows changing style or returning the sword.
-- Only "Sword" exists for now.

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")

local CombatService = require(script.Parent:WaitForChild("CombatService"))

local TAG = "WeaponDisplay"
local Sword = require(game:GetService("ReplicatedStorage"):WaitForChild("Shared"):WaitForChild("Config")).Sword

local Modules = game:GetService("ReplicatedStorage"):WaitForChild("Shared"):WaitForChild("Modules")
local Net = require(Modules:WaitForChild("Net"))
local Sets = require(Modules:WaitForChild("SwordSets"))
local studio = game:GetService("RunService"):IsStudio()
local styleRemote: RemoteEvent
local lastStyle: {[Player]: number} = {}
local choices: {[Player]: string} = {}
local openRack: {[Player]: Model} = {}
local WeaponService = {}

local _lastUse: { [Player]: number } = {}

local function promptPosition(display: Model, prompt: ProximityPrompt): Vector3?
	if not prompt.Enabled or not prompt:IsDescendantOf(display) or not display:IsDescendantOf(workspace) then return nil end
	local parent = prompt.Parent
	if not parent then return nil end
	if parent:IsA("Attachment") then return parent.WorldPosition end
	if parent:IsA("BasePart") then return parent.Position end
	if parent:IsA("Model") and parent.PrimaryPart then return parent.PrimaryPart.Position end
	return nil
end

local function atRack(display: Model, prompt: ProximityPrompt, player: Player): Model?
	local character = player.Character
	if not character or player:GetAttribute("Mounted") or display:GetAttribute("Weapon") ~= "Sword"
		or not CollectionService:HasTag(display, TAG) then return nil end
	local hum = character:FindFirstChildOfClass("Humanoid")
	local root = character:FindFirstChild("HumanoidRootPart")
	local position = promptPosition(display, prompt)
	if not hum or hum.Health <= 0 or not root or not root:IsA("BasePart") or not position
		or not ((root.Position - position).Magnitude <= prompt.MaxActivationDistance + Sword.PROMPT_MARGIN) then
		return nil
	end
	return character
end

local function onTriggered(display: Model, prompt: ProximityPrompt, player: Player)
	local t = os.clock()
	if t - (_lastUse[player] or -math.huge) < Sword.PROMPT_DEBOUNCE then return end
	_lastUse[player] = t
	local character = atRack(display, prompt, player)
	if not character then return end
	if not character:FindFirstChild("WB_Sword") and not CombatService.equipSword(character) then return end
	openRack[player] = display
	styleRemote:FireClient(player)
end

-- Only advertise prompts that actually have a server pickup handler.
local connected: {[Instance]: {prompt: ProximityPrompt, connection: RBXScriptConnection}} = {}

function WeaponService.nearestSwordRack(from: Vector3): Vector3?
	local nearest: Vector3? = nil
	local best = math.huge
	for display, entry in connected do
		if not display:IsA("Model") or display:GetAttribute("Weapon") ~= "Sword" then continue end
		if not entry.connection.Connected or entry.prompt.MaxActivationDistance <= 0 then continue end
		local pos = promptPosition(display, entry.prompt)
		if pos and (from - pos).Magnitude < best then
			nearest, best = pos, (from - pos).Magnitude
		end
	end
	return nearest
end

local function setupDisplay(display: Instance)
	if connected[display] or not display:IsA("Model") then
		return
	end
	local prompt = display:FindFirstChildWhichIsA("ProximityPrompt", true)
	if not prompt then
		warn("[WeaponService] " .. display:GetFullName() .. " has no ProximityPrompt")
		return
	end
	if display:GetAttribute("Weapon") == "Sword" then prompt.HoldDuration = Sword.STYLE_HOLD end
	local connection = prompt.Triggered:Connect(function(player: Player)
		onTriggered(display, prompt, player)
	end)
	connected[display] = {prompt = prompt, connection = connection}
end

local function selectStyle(player: Player, name: unknown)
	local t = os.clock()
	if t - (lastStyle[player] or -math.huge) < Sword.STYLE_DEBOUNCE then return end
	lastStyle[player] = t
	local character = player.Character
	if not character or type(name) ~= "string" then return end
	local choice = name
	if studio and name == "Cycle" then
		local index = table.find(Sets.order, choices[player] or Sets.order[1]) or 1
		choice = Sets.order[index % #Sets.order + 1]
	else
		local display = openRack[player]
		local entry = display and connected[display]
		if not display or not entry or atRack(display, entry.prompt, player) ~= character
			or not character:FindFirstChild("WB_Sword") then return end
		if name == "Return" then
			openRack[player] = nil
			CombatService.unequipSword(character)
			return
		end
	end
	if not table.find(Sets.order, choice) then return end
	openRack[player] = nil
	choices[player] = choice
	character:SetAttribute("SwordStyle", choice)
end

local function watch(player: Player)
	local function spawnStyle(character: Model)
		openRack[player] = nil
		character:SetAttribute("SwordStyle", choices[player] or Sets.order[1])
	end
	player.CharacterAdded:Connect(spawnStyle)
	if player.Character then spawnStyle(player.Character) end
end

function WeaponService:Init()
	styleRemote = Net.get("SwordStyle")
	styleRemote.OnServerEvent:Connect(selectStyle)
end

function WeaponService:Start()
	Players.PlayerAdded:Connect(watch)
	for _, player in Players:GetPlayers() do watch(player) end
	for _, display in CollectionService:GetTagged(TAG) do
		setupDisplay(display)
	end
	CollectionService:GetInstanceAddedSignal(TAG):Connect(setupDisplay)
	CollectionService:GetInstanceRemovedSignal(TAG):Connect(function(display)
		local entry = connected[display]
		if entry then entry.connection:Disconnect() end
		connected[display] = nil
	end)
	Players.PlayerRemoving:Connect(function(player)
		_lastUse[player] = nil
		lastStyle[player], choices[player], openRack[player] = nil, nil, nil
	end)
end

return WeaponService
