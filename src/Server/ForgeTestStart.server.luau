--!strict
-- TEST ONLY (branch feat/forge-anim-test, Studio only): start in the yard with the sword in hand.
local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
if not RunService:IsStudio() then
	return
end
local Services = script.Parent:WaitForChild("Services")
local CombatService = require(Services:WaitForChild("CombatService")) :: any
local START = CFrame.new(11.8, 6, 8)

local function onCharacter(character: Model)
	task.wait(1.5)
	if character.Parent then
		character:PivotTo(START)
	end
	for _ = 1, 20 do
		if not character.Parent or character:FindFirstChild("WB_Sword") or CombatService.equipSword(character) then
			return
		end
		task.wait(0.5)
	end
	warn("[ForgeTest] could not hand out the sword")
end
local function onPlayer(player: Player)
	player.CharacterAdded:Connect(onCharacter)
	if player.Character then
		onCharacter(player.Character)
	end
end
Players.PlayerAdded:Connect(onPlayer)
for _, player in Players:GetPlayers() do
	task.spawn(onPlayer, player)
end
