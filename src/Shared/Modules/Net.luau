--!strict
-- Remote events shared by server and client. The server creates them; clients wait for them.
-- Clients only ever send button actions (Net.Actions). The server decides every outcome.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")

local FOLDER_NAME = "Net"

local Net = {}

-- Everything the client is allowed to ask for.
Net.Actions = table.freeze({
	DefendDown = "DefendDown", -- optional press number echoed for guard visuals
	DefendUp = "DefendUp",
	Light = "Light",
	Heavy = "Heavy",
	SprintOn = "SprintOn",
	SprintOff = "SprintOff",
	Dash = "Dash",
	ToggleSheath = "ToggleSheath", -- X: sheathe / draw the sword
})

-- Feedback the server broadcasts so clients can show effects.
Net.FX = table.freeze({
	Windup = "Windup", -- an attack started (attacker, nil, { attack, t = server time, combo })
	Dash = "Dash", -- someone dashed (model)
	Swing = "Swing", -- an attack's hit moment (attacker)
	Hit = "Hit", -- clean hit (target, attacker, {attack, strong, finisher, down, side})
	Block = "Block", -- blocked hit (target, attacker)
	Parry = "Parry", -- parried (defender, attacker)
	PostureBreak = "PostureBreak", -- posture broken (target)
	Stagger = "Stagger", -- hit during its own windup: attack cancelled, staggered (target, attacker, seconds)
	Escape = "Escape", -- dashed out of someone's combo (model, nil, cooldown seconds)
	Dodge = "Dodge", -- hit avoided with dash i-frames (target)
	Sheath = "Sheath", -- draw/sheathe animation started (model, nil, { draw = bool, t = server time })
})

local REMOTES = { "Action", "CombatFX", "SwordStyle" }

local function getFolder(): Folder
	if RunService:IsServer() then
		local folder = ReplicatedStorage:FindFirstChild(FOLDER_NAME)
		if not folder then
			folder = Instance.new("Folder")
			folder.Name = FOLDER_NAME
			folder.Parent = ReplicatedStorage
		end
		for _, name in REMOTES do
			if not folder:FindFirstChild(name) then
				local remote = Instance.new("RemoteEvent")
				remote.Name = name
				remote.Parent = folder
			end
		end
		return folder :: Folder
	end
	return ReplicatedStorage:WaitForChild(FOLDER_NAME) :: Folder
end

function Net.get(name: string): RemoteEvent
	assert(table.find(REMOTES, name), `Unknown remote {name}`)
	return getFolder():WaitForChild(name) :: RemoteEvent
end

return table.freeze(Net)
