--!strict
-- The server opens the picker after validating the weapon rack prompt.

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")

local GuiService = game:GetService("GuiService")
local Modules = game:GetService("ReplicatedStorage"):WaitForChild("Shared"):WaitForChild("Modules")
local Sets = require(Modules:WaitForChild("SwordSets"))
local Net = require(Modules:WaitForChild("Net"))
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
			prompt.ActionText = if holds(weapon) then "Choose style" else "Pick up"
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

local function bindPicker()
	local gui = Instance.new("ScreenGui")
	gui.Name = "SwordStyles"
	gui.ResetOnSpawn = false
	gui.DisplayOrder = 60
	gui.Enabled = false
	local panel = Instance.new("Frame")
	panel.AnchorPoint = Vector2.new(0.5, 0.5)
	panel.Position = UDim2.fromScale(0.5, 0.5)
	panel.Size = UDim2.fromScale(0.94, 0.9)
	panel.BackgroundColor3 = Color3.fromRGB(19, 30, 48)
	panel.SelectionGroup = true
	panel.Parent = gui
	local limit = Instance.new("UISizeConstraint")
	limit.MaxSize = Vector2.new(460, 292)
	limit.Parent = panel
	Instance.new("UICorner", panel)
	local title = Instance.new("TextLabel")
	title.BackgroundTransparency = 1
	title.Size = UDim2.fromScale(1, 0.2)
	title.Text = "Choose your sword style"
	title.TextColor3 = Color3.fromRGB(255, 226, 147)
	title.Font = Enum.Font.GothamBold
	title.TextSize = 19
	title.Parent = panel

	local remote = Net.get("SwordStyle")
	local buttons: {TextButton} = {}
	local function close()
		if not gui.Enabled then return end
		if GuiService.SelectedObject and GuiService.SelectedObject:IsDescendantOf(gui) then
			GuiService.SelectedObject = nil
		end
		gui.Enabled = false
		_player:SetAttribute("ChoosingStyle", nil)
	end
	local function button(text: string, choice: string?)
		local i = #buttons
		local b = Instance.new("TextButton")
		b.Name = choice or "Close"
		b.Position = UDim2.fromScale(0.035 + i % 2 * 0.475, 0.21 + math.floor(i / 2) * 0.26)
		b.Size = UDim2.fromScale(0.455, if i < 4 then 0.225 else 0.19)
		b.Text = text
		b.Font = Enum.Font.GothamBold
		b.TextSize = if i < 4 then 18 else 14
		b.TextColor3 = Color3.new(1, 1, 1)
		b.BackgroundColor3 = Color3.fromRGB(41, 58, 82)
		b.Selectable = true
		b.Modal = true
		b.Parent = panel
		Instance.new("UICorner", b)
		b.Activated:Connect(function()
			if not gui.Enabled then return end
			if choice then remote:FireServer(choice) end
			close()
		end)
		table.insert(buttons, b)
	end
	for _, style in Sets.order do button(Sets.sets[style].label, style) end
	button("Return sword", "Return")
	button("Keep style", nil)
	for i, b in buttons do
		if i > 2 then b.NextSelectionUp = buttons[i - 2] end
		if i + 2 <= #buttons then b.NextSelectionDown = buttons[i + 2] end
		if i % 2 == 0 then b.NextSelectionLeft = buttons[i - 1] else b.NextSelectionRight = buttons[i + 1] end
	end
	gui.Parent = _player:WaitForChild("PlayerGui")
	_player.CharacterRemoving:Connect(close)
	remote.OnClientEvent:Connect(function()
		local current = Sets.current(_player.Character)
		local selected = buttons[1]
		for i, name in Sets.order do
			local active = Sets.sets[name] == current
			if active then selected = buttons[i] end
			buttons[i].BackgroundColor3 = if active then Color3.fromRGB(130, 91, 30) else Color3.fromRGB(47, 74, 107)
		end
		_player:SetAttribute("ChoosingStyle", true)
		gui.Enabled = true
		GuiService.SelectedObject = selected
	end)
end

function WeaponController:Init() end

function WeaponController:Start()
	bindPicker()
	CollectionService:GetInstanceAddedSignal(TAG):Connect(refresh)
	_player.CharacterAdded:Connect(watchCharacter)
	if _player.Character then
		watchCharacter(_player.Character)
	end
end

return WeaponController
