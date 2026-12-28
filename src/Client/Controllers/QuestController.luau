--!strict
-- Quest objectives and trial flow UI. The server owns quest and bonding state.

local ContextActionService = game:GetService("ContextActionService")
local GuiService = game:GetService("GuiService")
local HttpService = game:GetService("HttpService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")

local C = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("ConfigQuest"))
local UISkin = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Modules"):WaitForChild("UISkin"))
local ConfigUI = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("ConfigUI"))
local BOND_HOLD_SECONDS = C.BondSeconds
local QuestController = {}
local _player = Players.LocalPlayer
local _questInput: RemoteEvent
local _choiceButtons: {TextButton} = {}
local _bondButton: TextButton
local _bondFill: Frame
local _bondActive = false
local _bondStartedAt = 0
local _bondInputObject: InputObject? = nil

local COLORS = {
	Text = Color3.fromRGB(240, 245, 248),
	Muted = Color3.fromRGB(166, 181, 194),
	Accent = Color3.fromRGB(98, 205, 189),
	Current = Color3.fromRGB(255, 202, 92),
	Warning = Color3.fromRGB(255, 145, 105),
}

local function addCorner(instance: GuiObject, radius: number)
	local corner = Instance.new("UICorner")
	corner.CornerRadius = UDim.new(0, radius)
	corner.Parent = instance
end

local function makeLabel(parent: Instance, name: string, text: string, position: UDim2, size: UDim2, textSize: number): TextLabel
	local label = Instance.new("TextLabel")
	label.Name = name
	label.Position = position
	label.Size = size
	label.BackgroundTransparency = 1
	label.Font = Enum.Font.GothamBold
	label.TextStrokeTransparency = 0.5
	label.Text = text
	label.TextColor3 = COLORS.Text
	label.TextSize = textSize
	label.TextWrapped = true
	label.ZIndex = if parent:IsA("GuiObject") then parent.ZIndex + 1 else 1
	label.Parent = parent
	return label
end

local function makeButton(parent: Instance, name: string, text: string, position: UDim2, size: UDim2): TextButton
	local button = Instance.new("TextButton")
	button.Name = name
	button.Position = position
	button.Size = size
	button.BackgroundColor3 = Color3.fromRGB(42, 58, 68)
	button.BorderSizePixel = 0
	button.AutoButtonColor = true
	button.Font = Enum.Font.GothamBold
	button.Text = text
	button.TextColor3 = COLORS.Text
	button.TextSize = 14
	button.TextWrapped = true
	button.Selectable = true
	button.ZIndex = if parent:IsA("GuiObject") then parent.ZIndex + 1 else 1
	button.Parent = parent
	addCorner(button, 8)
	return button
end

local function makePanel(parent: Instance, name: string, position: UDim2, size: UDim2): Frame
	local panel = Instance.new("Frame")
	panel.Name = name
	panel.Position = position
	panel.Size = size
	panel.BorderSizePixel = 0
	panel.Parent = parent
	addCorner(panel, 8)
	UISkin.plate(panel, 2)
	return panel
end

local function refreshChoices()
	local encoded = _player:GetAttribute("TrialChoices")
	local choices: { any } = {}
	if typeof(encoded) == "string" then
		local ok, decoded = pcall(function()
			return HttpService:JSONDecode(encoded)
		end)
		if ok and typeof(decoded) == "table" then
			choices = decoded
		end
	end

	for index, button in _choiceButtons do
		local label = choices[index]
		button.Text = if typeof(label) == "string" and label ~= "" then label else string.format("Trial %d", index)
		button.Visible = label ~= "" -- "" = this dragon is not in the woods right now
	end
end

local function setSelectedButton(button: GuiButton)
	local preferred = UserInputService.PreferredInput
	if preferred == Enum.PreferredInput.Gamepad then
		if GuiService.SelectedObject ~= button then
			GuiService.SelectedObject = button
		end
	end
end

local function sendQuestInput(action: string, value: number?)
	if value then
		_questInput:FireServer(action, value)
	else
		_questInput:FireServer(action)
	end
end

local function beginBond(inputObject: InputObject?)
	if _bondActive or _player:GetAttribute("BondReady") ~= true then
		return
	end

	_bondActive = true
	_bondStartedAt = os.clock()
	_bondInputObject = inputObject
	_bondButton.Text = "Keep holding to bond..."
	sendQuestInput("BeginBond")
end

local function finishBond()
	if not _bondActive then
		return
	end

	local heldFor = os.clock() - _bondStartedAt
	_bondActive = false
	_bondInputObject = nil
	_bondButton.Text = "Hold to bond"
	_bondFill.Size = UDim2.fromScale(0, 1)
	if heldFor < BOND_HOLD_SECONDS then
		sendQuestInput("CancelBond")
	end
end

local function onBondAction(_: string, inputState: Enum.UserInputState): Enum.ContextActionResult
	if _player:GetAttribute("BondReady") ~= true or GuiService.SelectedObject ~= _bondButton then
		return Enum.ContextActionResult.Pass
	end

	if inputState == Enum.UserInputState.Begin then
		beginBond(nil)
	elseif inputState == Enum.UserInputState.End or inputState == Enum.UserInputState.Cancel then
		finishBond()
	end
	return Enum.ContextActionResult.Sink
end

local function bindBondButton(button: TextButton)
	button.InputBegan:Connect(function(input)
		if input.UserInputType == Enum.UserInputType.MouseButton1 or input.UserInputType == Enum.UserInputType.Touch then
			beginBond(input)
		end
	end)
	button.InputEnded:Connect(function(input)
		if _bondActive and input == _bondInputObject then
			finishBond()
		end
	end)
end

local touch = UserInputService.TouchEnabled
local Tags = game:GetService("CollectionService")
local Tween = game:GetService("TweenService")
local gold = Color3.fromRGB(255,228,164)
local center = Vector2.new(.5,.5)
local titles: {[string]: string} = {
	Bridge = "Cross the bridge", Yard = "Train in the yard", Trial = "Earn your dragon",
	Fly = "Fly to the outpost", Raiders = "Defeat the raiders", Captain = "Defeat the Raider Captain",
	Done = "First year complete",
}

local function screen(name: string, order: number): ScreenGui
	local gui = Instance.new("ScreenGui")
	gui.Name, gui.DisplayOrder = name, order
	gui.ResetOnSpawn = false
	gui.IgnoreGuiInset = true
	gui.ScreenInsets = Enum.ScreenInsets.DeviceSafeInsets
	gui.Parent = _player:WaitForChild("PlayerGui")
	return gui
end

local function dot(parent: Instance, size: number, color: Color3): Frame
	local d = Instance.new("Frame")
	d.AnchorPoint = center
	d.Size = UDim2.fromOffset(size,size)
	d.BackgroundColor3 = color
	d.BorderSizePixel = 0
	d.Parent = parent
	addCorner(d, size)
	return d
end

local function navigation(gui: ScreenGui)
	local size = if touch then ConfigUI.HUD.Phone else ConfigUI.HUD.Desktop
	local textSize = ConfigUI.HUD.TEXT
	-- One line saying what to do; the panel only grows when the text wraps.
	local tracker = makePanel(gui,"Tasks",UDim2.fromOffset(size.TaskX,size.TaskY),UDim2.fromOffset(size.TaskWidth,0))
	tracker.AutomaticSize = Enum.AutomaticSize.Y
	local padding = Instance.new("UIPadding")
	padding.PaddingTop, padding.PaddingBottom = UDim.new(0,4), UDim.new(0,4)
	padding.PaddingLeft, padding.PaddingRight = UDim.new(0,4), UDim.new(0,4)
	padding.Parent = tracker
	local objective = makeLabel(tracker,"Step","",UDim2.new(),UDim2.fromScale(1,0),ConfigUI.HUD.TASK_TEXT)
	objective.AutomaticSize = Enum.AutomaticSize.Y
	objective.TextColor3 = gold
	local compass = makePanel(gui,"Compass",UDim2.new(.5,0,0,8),
		UDim2.fromOffset(size.CompassWidth,size.CompassHeight))
	compass.AnchorPoint = Vector2.new(.5,0)
	local points = {}
	for _, name in {"N","E","S","W"} do
		local label = makeLabel(compass,name,name,UDim2.new(),UDim2.fromOffset(20,14),textSize)
		label.AnchorPoint = center
		table.insert(points,label)
	end
	local pin = dot(compass,8,gold)
	pin:ClearAllChildren()
	pin.Rotation = 45
	local distance = makeLabel(compass,"Distance","",UDim2.new(1,6,.5,0),UDim2.fromOffset(60,14),textSize)
	distance.AnchorPoint = Vector2.new(0,.5)
	distance.TextXAlignment = Enum.TextXAlignment.Left
	local map = makePanel(gui,"Map",UDim2.new(1,-size.MapMargin,0,size.MapMargin),UDim2.fromOffset(size.MapSize,size.MapSize))
	map.AnchorPoint = Vector2.new(1,0)
	local corner = map:FindFirstChildOfClass("UICorner")
	if corner then corner.CornerRadius = UDim.new(1,0) end
	local playerDot = makeLabel(map,"You","\u{25B2}",UDim2.fromScale(.5,.5),UDim2.fromOffset(14,14),textSize)
	playerDot.AnchorPoint = center
	local targetDot = dot(map,8,gold)
	local enemies: {Frame} = {}
	local arrow = makeLabel(gui,"Arrow","\u{25B2}",UDim2.new(),UDim2.fromOffset(40,40),32)
	arrow.TextColor3, arrow.AnchorPoint = gold, center
	local anchor = Instance.new("Part")
	anchor.Name = "LocalObjective"
	anchor.Anchored, anchor.Transparency = true, 1
	anchor.CanQuery, anchor.CanTouch, anchor.CanCollide = false,false,false
	anchor.Parent = Workspace
	local marker = Instance.new("BillboardGui")
	marker.Size = UDim2.fromOffset(28,28)
	marker.AlwaysOnTop = true
	marker.Adornee, marker.Parent = anchor, anchor
	local diamond = makeLabel(marker,"Target","\u{25C6}",UDim2.new(),UDim2.fromScale(1,1),26)
	diamond.TextColor3 = gold
	local function yaw(v: Vector3): number
		return math.atan2(v.X,-v.Z)
	end
	local function wrap(a: number): number
		return (a + math.pi) % (2*math.pi) - math.pi
	end
	local function mapPoint(v: Vector3): UDim2
		local flat = Vector2.new(v.X,v.Z)
		local offset = flat * (.45/math.max(250,flat.Magnitude))
		return UDim2.fromScale(.5+offset.X,.5+offset.Y)
	end
	return function(step: string, modal: boolean)
		local target = _player:GetAttribute("QuestTarget")
		local char = _player.Character
		local root = char and char:FindFirstChild("HumanoidRootPart")
		local camera = Workspace.CurrentCamera
		local visible = not modal and step ~= "Done"
		tracker.Visible = visible
		local text = _player:GetAttribute("QuestText")
		-- the server's line already names the task, so the title is only a fallback
		objective.Text = if typeof(text) == "string" and text ~= "" then text else titles[step] or ""
		local show = visible and typeof(target) == "Vector3"
		map.Visible, compass.Visible = show, show
		arrow.Visible, marker.Enabled = false,false
		if not show or not camera or not root or not root:IsA("BasePart") then return end
		local offset = target - root.Position
		local heading = yaw(camera.CFrame.LookVector)
		local angle = wrap(yaw(offset) - heading)
		for i, label in points do
			local x = .5 + wrap((i-1)*math.pi/2 - heading)/math.pi
			label.Visible = x >= .06 and x <= .94
			label.Position = UDim2.fromScale(x,.4)
		end
		local x = math.clamp(.5+angle/math.pi,.025,.975)
		pin.Position = UDim2.fromScale(x,.9)
		distance.Text = math.floor(offset.Magnitude) .. " st"
		targetDot.Position = mapPoint(offset)
		playerDot.Rotation = math.deg(yaw(root.CFrame.LookVector))
		local count = 0
		for _, m in Tags:GetTagged("CombatNPC") do
			if not m:IsA("Model") or not m:IsDescendantOf(Workspace) then continue end
			local owner = m:GetAttribute("QuestOwner")
			if owner and owner ~= _player.UserId then continue end
			local delta = m:GetPivot().Position-root.Position
			if delta.Magnitude > 250 or m:GetAttribute("Behavior") == "Dummy" then continue end
			count += 1
			local d = enemies[count] or dot(map,6,Color3.fromRGB(255,80,70))
			enemies[count] = d
			d.Visible, d.Position = true,mapPoint(delta)
		end
		for i=count+1,#enemies do enemies[i].Visible = false end
		if offset.Magnitude <= 15 then return end
		anchor.Position = target + Vector3.yAxis*4
		local _, onScreen = camera:WorldToViewportPoint(anchor.Position)
		marker.Enabled = onScreen
		arrow.Visible = not onScreen
		arrow.Position = UDim2.fromScale(.48+.18*math.sin(angle),.46-.18*math.cos(angle))
		arrow.Rotation = math.deg(angle)
	end
end

local CARD = ConfigUI.Card

-- Gold-framed button for the story cards; it sinks a little while pressed.
local function cardButton(parent: Instance, name: string, text: string, primary: boolean): TextButton
	local button = makeButton(parent, name, text, UDim2.new(), UDim2.new())
	button.BackgroundColor3 = if primary then CARD.Primary else CARD.Face
	button.TextColor3 = if primary then ConfigUI.Colors.Outline else Color3.new(1, 1, 1)
	button.TextSize = CARD.ButtonText
	local corner = button:FindFirstChildOfClass("UICorner")
	if corner then
		corner.CornerRadius = UDim.new(0, 12)
	end
	local stroke = Instance.new("UIStroke")
	stroke.ApplyStrokeMode = Enum.ApplyStrokeMode.Border
	stroke.Color = if primary then ConfigUI.Colors.Outline else ConfigUI.Colors.Gold
	stroke.Thickness = 2
	stroke.Parent = button
	UISkin.shine(button)
	local scale = Instance.new("UIScale")
	scale.Parent = button
	button.InputBegan:Connect(function(input)
		if input.UserInputType == Enum.UserInputType.MouseButton1 or input.UserInputType == Enum.UserInputType.Touch
			or input.KeyCode == Enum.KeyCode.ButtonA then
			scale.Scale = CARD.PressedScale
			-- the finger may slide off before lifting, so follow the press itself
			local lifted: RBXScriptConnection
			lifted = input:GetPropertyChangedSignal("UserInputState"):Connect(function()
				if input.UserInputState == Enum.UserInputState.End or input.UserInputState == Enum.UserInputState.Cancel then
					lifted:Disconnect()
					scale.Scale = 1
				end
			end)
		end
	end)
	button.InputEnded:Connect(function()
		scale.Scale = 1
	end)
	return button
end

local function stack(parent: Instance, order: number, height: number): Frame
	local frame = Instance.new("Frame")
	frame.BackgroundTransparency = 1
	frame.LayoutOrder = order
	frame.Size = UDim2.new(1, 0, 0, height)
	frame.ZIndex = 3
	frame.Parent = parent
	return frame
end

-- A card only as tall as its content: title, gold line, optional text, then a grid or a row of buttons.
local function dialog(gui: ScreenGui, title: string, body: string, grid: boolean): (Frame, Frame)
	local overlay = Instance.new("Frame")
	overlay.Size = UDim2.fromScale(1,1)
	overlay.BackgroundColor3 = Color3.new()
	overlay.Active = true
	overlay.Visible = false
	overlay.Parent = gui
	local panel = makePanel(overlay,"Panel",UDim2.fromScale(.5,.5),UDim2.fromOffset(CARD.Width,0))
	panel.AnchorPoint = center
	panel.AutomaticSize = Enum.AutomaticSize.Y
	panel.BackgroundTransparency = CARD.Transparency
	local appear = Instance.new("UIScale")
	appear.Name = "Appear"
	appear.Parent = panel
	local padding = Instance.new("UIPadding")
	padding.PaddingTop, padding.PaddingBottom = UDim.new(0,CARD.Padding), UDim.new(0,CARD.Padding)
	padding.PaddingLeft, padding.PaddingRight = UDim.new(0,CARD.Padding), UDim.new(0,CARD.Padding)
	padding.Parent = panel
	local layout = Instance.new("UIListLayout")
	layout.Padding = UDim.new(0,CARD.Gap)
	layout.HorizontalAlignment = Enum.HorizontalAlignment.Center
	layout.SortOrder = Enum.SortOrder.LayoutOrder
	layout.Parent = panel
	local heading = makeLabel(panel,"Title",title,UDim2.new(),UDim2.fromScale(1,0),CARD.TitleSize)
	heading.AutomaticSize = Enum.AutomaticSize.Y
	heading.Font = Enum.Font.GothamBlack
	heading.TextColor3 = gold
	heading.LayoutOrder = 1
	local line = stack(panel,2,3)
	line.Size = UDim2.fromOffset(120,3)
	line.BackgroundTransparency = 0
	line.BackgroundColor3 = ConfigUI.Colors.Gold
	line.BorderSizePixel = 0
	if body ~= "" then
		local words = makeLabel(panel,"Body",body,UDim2.new(),UDim2.fromScale(1,0),CARD.BodySize)
		words.AutomaticSize = Enum.AutomaticSize.Y
		words.LayoutOrder = 3
	end
	local content = stack(panel,4,CARD.ButtonHeight)
	if grid then
		content.Size = UDim2.fromScale(1,0)
		content.AutomaticSize = Enum.AutomaticSize.Y
		local cells = Instance.new("UIGridLayout")
		cells.CellSize = UDim2.new(.5,-CARD.Gap/2-1,0,CARD.ButtonHeight)
		cells.CellPadding = UDim2.fromOffset(CARD.Gap,CARD.Gap)
		cells.SortOrder = Enum.SortOrder.LayoutOrder
		cells.Parent = content
	else
		local row = Instance.new("UIListLayout")
		row.FillDirection = Enum.FillDirection.Horizontal
		row.HorizontalAlignment = Enum.HorizontalAlignment.Center
		row.Padding = UDim.new(0,CARD.Gap)
		row.SortOrder = Enum.SortOrder.LayoutOrder
		row.Parent = content
	end
	return overlay,content
end

local function option(row: Frame, title: string, order: number, primary: boolean, click: () -> ()): TextButton
	local b = cardButton(row,title,title,primary)
	b.LayoutOrder = order
	b.Size = UDim2.new(.5,-CARD.Gap/2,1,0)
	b.Activated:Connect(click)
	return b
end

-- Pops the card in, scaled for the screen (bigger on tablets and PC, never taller than a small one).
local function popIn(overlay: Frame)
	local panel = overlay:FindFirstChild("Panel")
	local appear = panel and panel:FindFirstChild("Appear")
	if not appear or not appear:IsA("UIScale") then
		return
	end
	local height = overlay.AbsoluteSize.Y
	local scale = if height > 0
		then math.clamp(height / CARD.ScaleFromHeight, math.min(1, height / CARD.FitHeight), CARD.MaxScale)
		else 1
	-- never wider than the screen either
	local width = overlay.AbsoluteSize.X
	if width > 0 then
		scale *= math.min(1, width / ((CARD.Width + 20) * scale))
	end
	appear.Scale = scale * CARD.AppearFrom
	Tween:Create(appear,TweenInfo.new(CARD.AppearTime,Enum.EasingStyle.Back),{Scale=scale}):Play()
end

local function blockActions(block: boolean)
	_player:SetAttribute("QuestModal",block)
	if block then
		ContextActionService:BindActionAtPriority("QuestModal", function(_, state)
			return if state == Enum.UserInputState.End then Enum.ContextActionResult.Pass else Enum.ContextActionResult.Sink
		end,false,10000,Enum.KeyCode.M,Enum.KeyCode.G,Enum.KeyCode.E,Enum.KeyCode.C,Enum.KeyCode.Space,
			Enum.KeyCode.LeftControl,Enum.KeyCode.ButtonX,Enum.KeyCode.ButtonR2,Enum.KeyCode.ButtonL2,
			Enum.KeyCode.ButtonR1,Enum.KeyCode.ButtonB,Enum.KeyCode.F,Enum.KeyCode.Q,Enum.KeyCode.R,Enum.KeyCode.X)
	else
		ContextActionService:UnbindAction("QuestModal")
		GuiService.SelectedObject = nil
	end
end

function QuestController:Init()
	_questInput = ReplicatedStorage:WaitForChild("QuestInput") :: RemoteEvent
end

function QuestController:Start()
	local gui = screen("Quest",1)
	local modals = screen("QuestScreens",10)
	local navigate = navigation(gui)
	local pick, grid = dialog(modals,"Choose a dragon","",true)
	local naming, names = dialog(modals,"Name your dragon","",true)
	for i, name in C.Names do
		local b = cardButton(grid,"Dragon"..i,"",false)
		b.LayoutOrder = i
		b.Activated:Connect(function() sendQuestInput("Pick",i) end)
		_choiceButtons[i] = b
		local n = cardButton(names,"Name"..i,name,false)
		n.LayoutOrder = i
		n.Activated:Connect(function() sendQuestInput("Name",i) end)
	end
	refreshChoices()
	_player:GetAttributeChangedSignal("TrialChoices"):Connect(refreshChoices)
	local warning, trial = dialog(modals,"The bonding trial",
		"Earn its trust. White glow: block. Orange glow: dash.\nEvery mistake costs a heart.\n\nIf you fail, your first year begins again from the bridge. You lose all progress.",false)
	local decline = option(trial,"Not yet",1,false,function() sendQuestInput("Decline") end)
	option(trial,"I am ready",2,true,function() sendQuestInput("Ready") end)
	local failure, year = dialog(modals,"Your first year begins again",
		"The dragon was not convinced. Cross the bridge and try once more.",false)
	local dismiss = option(year,"Continue",1,true,function() sendQuestInput("Dismiss") end)
	local done, ending = dialog(modals,"To be continued","You finished your first year with your dragon.",false)
	local exploring = false
	local keep = option(ending,"Keep exploring",1,true,function() exploring = true end)
	option(ending,"Play again",2,false,function() sendQuestInput("Replay") end)
	_bondButton = makeButton(gui,"Hold","Hold to bond",UDim2.fromScale(.5,.72),UDim2.fromOffset(220,58))
	_bondButton.AnchorPoint = center
	_bondButton.Visible = false
	_bondFill = Instance.new("Frame")
	_bondFill.Size = UDim2.fromScale(0,1)
	_bondFill.BackgroundColor3 = gold
	_bondFill.BackgroundTransparency = .65
	_bondFill.Parent = _bondButton
	bindBondButton(_bondButton)
	UserInputService.InputEnded:Connect(function(input)
		if input == _bondInputObject then finishBond() end
	end)
	ContextActionService:BindAction("WB_QuestBond",onBondAction,false,Enum.KeyCode.ButtonA)
	local current: Frame? = nil
	local sinceDone, sinceFail = 0,0
	local cue = makeLabel(gui,"Swipe","",UDim2.fromScale(.5,.33),UDim2.fromOffset(240,56),20)
	cue.AnchorPoint = center
	cue.Visible = false
	local orange = Color3.fromRGB(255,150,0)
	local last = 0
	RunService.RenderStepped:Connect(function()
		local now = os.clock()
		local swipe = _player:GetAttribute("SwipeAt")
		local plain = _player:GetAttribute("TrialCue")
		cue.Visible = typeof(swipe) == "number" or typeof(plain) == "string"
		if typeof(swipe) ~= "number" then
			if typeof(plain) == "string" then
				cue.Text = plain
				cue.TextColor3 = orange
			end
		else
			local left = swipe - Workspace:GetServerTimeNow()
			local ready = left <= (_player:GetAttribute("SwipeWindow") or C.DefenseCue)
			local dash = _player:GetAttribute("SwipeDash") == true
			cue.TextColor3 = if dash then orange else Color3.new(1,1,1)
			cue.Text = (if dash then "DASH" else "BLOCK") .. (if ready then "!" else "...")
			cue.TextSize = if ready then 34 else 20
		end
		if _bondActive then
			_bondFill.Size = UDim2.fromScale(math.min(1,(now-_bondStartedAt)/BOND_HOLD_SECONDS),1)
		end
		if now-last < .1 then return end
		last = now
		local step = _player:GetAttribute("QuestStep") or ""
		local failed = _player:GetAttribute("TrialFailed")
		if step ~= "Done" then sinceDone,exploring = 0,false
		elseif sinceDone == 0 then sinceDone = now end
		if not failed then sinceFail = 0
		elseif sinceFail == 0 then sinceFail = now end
		local modal: Frame? = nil
		local safe: GuiButton? = nil
		if failed then
			modal = failure
			if now-sinceFail >= 8 then sendQuestInput("Dismiss") end
			if now-sinceFail >= 2 and not dismiss.Visible then
				dismiss.Visible = true
				setSelectedButton(dismiss)
			elseif now-sinceFail < 2 then dismiss.Visible = false end
		elseif _player:GetAttribute("TrialChoosing") then modal,safe = pick,_choiceButtons[1]
		elseif _player:GetAttribute("TrialWarning") then modal,safe = warning,decline
		elseif step == "Fly" and not _player:GetAttribute("DragonName") then
			modal,safe = naming,names:FindFirstChild("Name1") :: TextButton
		elseif step == "Done" and not exploring and now-sinceDone >= 2 then modal,safe = done,keep end
		if modal ~= current then
			if current then current.Visible = false end
			current = modal
			blockActions(modal ~= nil)
			if modal then
				modal.BackgroundTransparency = 1
				modal.Visible = true
				popIn(modal)
				local alpha = if modal == failure then 0 elseif modal == done then .2 else .4
				Tween:Create(modal,TweenInfo.new(.3),{BackgroundTransparency=alpha}):Play()
				if safe then setSelectedButton(safe) end
			end
		end
		local bond = _player:GetAttribute("BondReady") == true and not modal
		if bond ~= _bondButton.Visible then
			_bondButton.Visible = bond
			if bond then setSelectedButton(_bondButton) else finishBond() end
		end
		navigate(step,modal ~= nil or _player:GetAttribute("Cutscene") == true)
	end)
end

return QuestController
