--!strict
-- Weapon displays: any Model tagged "WeaponDisplay" with a `Weapon` attribute and a ProximityPrompt inside
-- (WeaponRack next to the spawn). Players start with nothing (fists); triggering the prompt picks the weapon
-- up, triggering it again while holding that weapon puts it back. The client only changes the prompt's text
-- (WeaponController); the server decides everything here.
-- Only "Sword" exists for now.

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")

local CombatService = require(script.Parent:WaitForChild("CombatService"))

local TAG = "WeaponDisplay"
local Sword = require(game:GetService("ReplicatedStorage"):WaitForChild("Shared"):WaitForChild("Config")).Sword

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

local function onTriggered(display: Model, prompt: ProximityPrompt, player: Player)
	local t = os.clock()
	if t - (_lastUse[player] or -math.huge) < Sword.PROMPT_DEBOUNCE then
		return
	end
	_lastUse[player] = t
	local character = player.Character
	if not character or player:GetAttribute("Mounted") or not CollectionService:HasTag(display, TAG) then return end
	local hum = character:FindFirstChildOfClass("Humanoid")
	local root = character:FindFirstChild("HumanoidRootPart")
	local position = promptPosition(display, prompt)
	if not hum or hum.Health <= 0 or not root or not root:IsA("BasePart") or not position
		or not ((root.Position - position).Magnitude <= prompt.MaxActivationDistance + Sword.PROMPT_MARGIN) then
		return
	end
	if display:GetAttribute("Weapon") == "Sword" then
		if character:FindFirstChild("WB_Sword") then
			CombatService.unequipSword(character)
		else
			CombatService.equipSword(character)
		end
	end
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
	local connection = prompt.Triggered:Connect(function(player: Player)
		onTriggered(display, prompt, player)
	end)
	connected[display] = {prompt = prompt, connection = connection}
end

function WeaponService:Init() end

function WeaponService:Start()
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
	end)
end

return WeaponService
