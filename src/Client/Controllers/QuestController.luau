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
	Panel = Color3.fromRGB(25, 25, 30),
	PanelEdge = Color3.fromRGB(101, 130, 151),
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

local function addStroke(instance: GuiObject, color: Color3, transparency: number)
	local stroke = Instance.new("UIStroke")
	stroke.Color = color
	stroke.Transparency = transparency
	stroke.Thickness = 1
	stroke.Parent = instance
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
	panel.BackgroundColor3 = COLORS.Panel
	panel.BackgroundTransparency = 0.25
	panel.BorderSizePixel = 0
	panel.Parent = parent
	addCorner(panel, 8)
	addStroke(panel, COLORS.PanelEdge, 0.35)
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
	local tracker = makePanel(gui,"Tasks",if touch then UDim2.fromOffset(8,134) else UDim2.fromOffset(12,70),
		if touch then UDim2.fromOffset(190,84) else UDim2.fromOffset(260,96))
	makeLabel(tracker,"Year","Year 1",UDim2.fromOffset(0,3),UDim2.new(1,0,0,17),13)
	local taskLabel = makeLabel(tracker,"Step","",UDim2.fromOffset(0,20),UDim2.new(1,0,0,19),14)
	taskLabel.TextColor3 = gold
	local objective = makeLabel(tracker,"Progress","",UDim2.fromOffset(5,39),UDim2.new(1,-10,1,-42),13)
	objective.TextScaled = true
	local cap = Instance.new("UITextSizeConstraint")
	cap.MaxTextSize = 14
	cap.Parent = objective
	local compass = makePanel(gui,"Compass",UDim2.new(.5,0,0,8),
		if touch then UDim2.fromOffset(260,28) else UDim2.fromOffset(360,32))
	compass.AnchorPoint = Vector2.new(.5,0)
	local points = {}
	for _, name in {"N","E","S","W"} do
		local label = makeLabel(compass,name,name,UDim2.new(),UDim2.fromOffset(20,16),12)
		label.AnchorPoint = center
		table.insert(points,label)
	end
	local pin = dot(compass,12,gold)
	pin:ClearAllChildren()
	pin.Rotation = 45
	local distance = makeLabel(compass,"Distance","",UDim2.new(),UDim2.fromOffset(60,14),12)
	distance.AnchorPoint = Vector2.new(.5,0)
	local size = if touch then 96 else 160
	local map = makePanel(gui,"Map",if touch then UDim2.new(1,-8,0,8) else UDim2.new(1,-12,0,12),UDim2.fromOffset(size,size))
	map.AnchorPoint = Vector2.new(1,0)
	local corner = map:FindFirstChildOfClass("UICorner")
	if corner then corner.CornerRadius = UDim.new(1,0) end
	local playerDot = makeLabel(map,"You","\u{25B2}",UDim2.fromScale(.5,.5),UDim2.fromOffset(14,14),10)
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
		taskLabel.Text = titles[step] or ""
		objective.Text = _player:GetAttribute("QuestText") or ""
		local show = visible and typeof(target) == "Vector3"
		map.Visible, compass.Visible = show, show
		arrow.Visible, marker.Enabled = false,false
		if not show or not camera or not root or not root:IsA("BasePart") then return end
		local offset = target - root.Position
		local heading = yaw(camera.CFrame.LookVector)
		local angle = wrap(yaw(offset) - heading)
		for i, label in points do
			local x = .5 + wrap((i-1)*math.pi/2 - heading)/math.pi
			label.Visible = x >= 0 and x <= 1
			label.Position = UDim2.fromScale(x,.32)
		end
		local x = math.clamp(.5+angle/math.pi,.025,.975)
		pin.Position = UDim2.fromScale(x,.74)
		distance.Position = UDim2.new(x,0,1,2)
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

local function dialog(gui: ScreenGui, title: string, body: string)
	local overlay = Instance.new("Frame")
	overlay.Size = UDim2.fromScale(1,1)
	overlay.BackgroundColor3 = Color3.new()
	overlay.Active = true
	overlay.Visible = false
	overlay.Parent = gui
	local panel = makePanel(overlay,"Panel",UDim2.fromScale(.5,.5),UDim2.fromScale(.8,.75))
	panel.AnchorPoint = center
	local limit = Instance.new("UISizeConstraint")
	limit.MaxSize = Vector2.new(460,280)
	limit.Parent = panel
	local heading = makeLabel(panel,"Title",title,UDim2.fromOffset(16,12),UDim2.new(1,-32,0,44),26)
	heading.TextScaled = true
	local cap = Instance.new("UITextSizeConstraint")
	cap.MaxTextSize = 26
	cap.Parent = heading
	makeLabel(panel,"Body",body,UDim2.fromOffset(16,64),UDim2.new(1,-32,1,-132),16)
	return overlay,panel
end

local function option(panel: Frame, title: string, x: number, click: () -> ()): TextButton
	local b = makeButton(panel,title,title,UDim2.new(x,0,1,-12),
		if x == .5 then UDim2.fromOffset(200,55) else UDim2.new(.42,0,0,55))
	b.AnchorPoint = Vector2.new(.5,1)
	b.Activated:Connect(click)
	return b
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
	local pick, grid = dialog(modals,"Choose a dragon","")
	local naming, names = dialog(modals,"Name your dragon","")
	for i, name in C.Names do
		local pos = UDim2.new(if i%2 == 1 then .04 else .52,0,.24+math.floor((i-1)/2)*.25,0)
		local size = UDim2.new(.44,0,0,55)
		local b = makeButton(grid,"Dragon"..i,"",pos,size)
		b.Activated:Connect(function() sendQuestInput("Pick",i) end)
		_choiceButtons[i] = b
		local n = makeButton(names,"Name"..i,name,pos,size)
		n.Activated:Connect(function() sendQuestInput("Name",i) end)
	end
	refreshChoices()
	_player:GetAttributeChangedSignal("TrialChoices"):Connect(refreshChoices)
	local warning, trial = dialog(modals,"The bonding trial",
		"Parry or dodge the swipes, then hold to bond.\n\nIf you fail, your first year begins again from the bridge. You lose all progress.")
	local decline = option(trial,"Not yet",.27,function() sendQuestInput("Decline") end)
	option(trial,"I am ready",.73,function() sendQuestInput("Ready") end)
	local failure, year = dialog(modals,"Your first year begins again",
		"The dragon was not convinced. Cross the bridge and try once more.")
	local dismiss = option(year,"Continue",.5,function() sendQuestInput("Dismiss") end)
	local done, ending = dialog(modals,"To be continued","You finished your first year with your dragon.")
	local exploring = false
	local keep = option(ending,"Keep exploring",.27,function() exploring = true end)
	option(ending,"Play again",.73,function() sendQuestInput("Replay") end)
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
	local cue = makeLabel(gui,"Swipe","",UDim2.fromScale(.5,.33),UDim2.fromOffset(240,35),20)
	cue.AnchorPoint = center
	cue.Visible = false
	local last = 0
	RunService.RenderStepped:Connect(function()
		local now = os.clock()
		local swipe = _player:GetAttribute("SwipeAt")
		cue.Visible = typeof(swipe) == "number"
		if cue.Visible then
			local left = swipe - Workspace:GetServerTimeNow()
			local ready = left <= C.DefenseCue
			cue.TextColor3 = if ready then gold else Color3.new(1,1,1)
			cue.Text = if ready then "PARRY OR DASH!" else string.format("Swipe in %.1f", left)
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
		navigate(step,modal ~= nil)
	end)
end

return QuestController
