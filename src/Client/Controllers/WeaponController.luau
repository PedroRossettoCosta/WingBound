--!strict
-- Weapon display prompts (see Server/Services/WeaponService): shows "Pick up" or "Put back" depending on
-- whether YOUR character already holds that weapon. Text only; the server decides what happens.

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")

local TAG = "WeaponDisplay"

local WeaponController = {}

local _player = Players.LocalPlayer

local function holds(weapon: string): boolean
	local character = _player.Character
	return weapon == "Sword" and character ~= nil and character:FindFirstChild("WB_Sword") ~= nil
end

local function refresh()
	for _, display in CollectionService:GetTagged(TAG) do
		local prompt = display:FindFirstChildWhichIsA("ProximityPrompt", true)
		local weapon = display:GetAttribute("Weapon")
		if prompt and type(weapon) == "string" then
			prompt.ActionText = if holds(weapon) then "Put back" else "Pick up"
		end
	end
end

local function watchCharacter(character: Model)
	character.ChildAdded:Connect(function(child)
		if child.Name == "WB_Sword" then
			refresh()
		end
	end)
	character.ChildRemoved:Connect(function(child)
		if child.Name == "WB_Sword" then
			refresh()
		end
	end)
	refresh()
end

function WeaponController:Init() end

function WeaponController:Start()
	CollectionService:GetInstanceAddedSignal(TAG):Connect(refresh)
	_player.CharacterAdded:Connect(watchCharacter)
	if _player.Character then
		watchCharacter(_player.Character)
	end
end

return WeaponController
