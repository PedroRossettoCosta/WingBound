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
local DEBOUNCE = 0.5 -- seconds between pick-ups / put-backs per player

local WeaponService = {}

local _lastUse: { [Player]: number } = {}

local function onTriggered(display: Model, player: Player)
	local t = os.clock()
	if t - (_lastUse[player] or 0) < DEBOUNCE then
		return
	end
	_lastUse[player] = t
	local character = player.Character
	if not character then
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

local function setupDisplay(display: Instance)
	if not display:IsA("Model") then
		return
	end
	local prompt = display:FindFirstChildWhichIsA("ProximityPrompt", true)
	if not prompt then
		warn("[WeaponService] " .. display:GetFullName() .. " has no ProximityPrompt")
		return
	end
	prompt.Triggered:Connect(function(player: Player)
		onTriggered(display, player)
	end)
end

function WeaponService:Init() end

function WeaponService:Start()
	for _, display in CollectionService:GetTagged(TAG) do
		setupDisplay(display)
	end
	CollectionService:GetInstanceAddedSignal(TAG):Connect(setupDisplay)
	Players.PlayerRemoving:Connect(function(player)
		_lastUse[player] = nil
	end)
end

return WeaponService
