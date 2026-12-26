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

local QUEST_STEPS = { "Bridge", "Yard", "Trial", "Fly", "Raiders", "Captain", "Done" }
local STEP_LABELS = { "Bridge", "Training yard", "Bonding trial", "First flight", "Raiders", "Captain", "Done" }
local BOND_HOLD_SECONDS = 2
local MAP_RANGE = 100

local QuestController = {}

local _player = Players.LocalPlayer
local _questInput: RemoteEvent
local _stepRows: { TextLabel } = {}
local _choiceButtons: { TextButton } = {}
local _gui: ScreenGui
local _tracker: Frame
local _questText: TextLabel
local _compass: Frame
local _compassArrow: TextLabel
local _compassBearing: TextLabel
local _mapCard: Frame
local _mapTarget: Frame
local _worldAnchor: Part
local _trialModal: Frame
local _failureModal: Frame
local _doneModal: Frame
local _trialOverlay: Frame
local _failureOverlay: Frame
local _doneOverlay: Frame
local _bondButton: TextButton
local _bondFill: Frame
local _dismissButton: TextButton
local _replayButton: TextButton
local _trialFailedDismissed = false
local _bondActive = false
local _bondStartedAt = 0
local _bondInputType: Enum.UserInputType? = nil
local _bondInputObject: InputObject? = nil

local COLORS = {
	Panel = Color3.fromRGB(20, 25, 34),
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
	label.Font = Enum.Font.GothamMedium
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
	panel.BackgroundTransparency = 0.12
	panel.BorderSizePixel = 0
	panel.Parent = parent
	addCorner(panel, 10)
	addStroke(panel, COLORS.PanelEdge, 0.35)
	return panel
end

local function makeModal(parent: Instance, name: string, height: number): Frame
	local overlay = Instance.new("Frame")
	overlay.Name = name .. "Overlay"
	overlay.Size = UDim2.fromScale(1, 1)
	overlay.BackgroundColor3 = Color3.new(0, 0, 0)
	overlay.BackgroundTransparency = 0.4
	overlay.Visible = false
	overlay.ZIndex = 10
	overlay.Parent = parent

	local card = makePanel(overlay, name, UDim2.new(0.5, 0, 0.55, 0), UDim2.new(1, -28, 0, height))
	card.AnchorPoint = Vector2.new(0.5, 0.5)
	card.ZIndex = 11
	local sizeLimit = Instance.new("UISizeConstraint")
	sizeLimit.MaxSize = Vector2.new(420, height)
	sizeLimit.MinSize = Vector2.new(260, height)
	sizeLimit.Parent = card
	return card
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
	if preferred == Enum.PreferredInput.Gamepad or preferred == Enum.PreferredInput.MicroGamepad then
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

local function beginBond(inputType: Enum.UserInputType?, inputObject: InputObject?)
	if _bondActive or _player:GetAttribute("BondReady") ~= true then
		return
	end

	_bondActive = true
	_bondStartedAt = os.clock()
	_bondInputType = inputType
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
	_bondInputType = nil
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
		beginBond(Enum.UserInputType.Gamepad1, nil)
	elseif inputState == Enum.UserInputState.End or inputState == Enum.UserInputState.Cancel then
		finishBond()
	end
	return Enum.ContextActionResult.Sink
end

local function bindBondButton(button: TextButton)
	button.InputBegan:Connect(function(input)
		if input.UserInputType == Enum.UserInputType.MouseButton1 or input.UserInputType == Enum.UserInputType.Touch then
			beginBond(input.UserInputType, input)
		end
	end)
	button.InputEnded:Connect(function(input)
		if _bondActive and input.UserInputType == _bondInputType then
			finishBond()
		end
	end)
end

local function updateQuestList(step: string)
	local currentIndex = table.find(QUEST_STEPS, step) or 1
	for index, row in _stepRows do
		if index < currentIndex then
			row.Text = "✓  " .. STEP_LABELS[index]
			row.TextColor3 = COLORS.Accent
		elseif index == currentIndex then
			row.Text = "◆  " .. STEP_LABELS[index]
			row.TextColor3 = COLORS.Current
		else
			row.Text = "·  " .. STEP_LABELS[index]
			row.TextColor3 = COLORS.Muted
		end
	end
end

local function createGui()
	_gui = Instance.new("ScreenGui")
	_gui.Name = "WB_Quest"
	_gui.ResetOnSpawn = false
	_gui.IgnoreGuiInset = true
	_gui.ZIndexBehavior = Enum.ZIndexBehavior.Sibling
	_gui.Parent = _player:WaitForChild("PlayerGui")

	_compass = makePanel(_gui, "QuestCompass", UDim2.new(0.5, -94, 0, 6), UDim2.fromOffset(188, 44))
	_compass.BackgroundTransparency = 0.18
	_compassArrow = makeLabel(_compass, "Arrow", "▲", UDim2.new(0.5, -14, 0, 1), UDim2.fromOffset(28, 23), 19)
	_compassArrow.TextColor3 = COLORS.Current
	_compassBearing = makeLabel(_compass, "Bearing", "OBJECTIVE", UDim2.new(0, 4, 0, 23), UDim2.new(1, -8, 0, 17), 10)
	_compassBearing.TextColor3 = COLORS.Muted

	_tracker = makePanel(_gui, "QuestTracker", UDim2.new(0, 8, 0, 130), UDim2.fromOffset(176, 188))
	local trackerTitle = makeLabel(_tracker, "Title", "FIRST YEAR", UDim2.new(0, 9, 0, 5), UDim2.new(1, -18, 0, 18), 12)
	trackerTitle.Font = Enum.Font.GothamBold
	trackerTitle.TextXAlignment = Enum.TextXAlignment.Left
	for index, stepLabel in STEP_LABELS do
		local row = makeLabel(_tracker, "Step" .. tostring(index), "·  " .. stepLabel, UDim2.new(0, 9, 0, 24 + (index - 1) * 16), UDim2.new(1, -18, 0, 16), 11)
		row.TextXAlignment = Enum.TextXAlignment.Left
		_stepRows[index] = row
	end
	_questText = makeLabel(_tracker, "Objective", "", UDim2.new(0, 9, 0, 139), UDim2.new(1, -18, 0, 42), 10)
	_questText.TextXAlignment = Enum.TextXAlignment.Left
	_questText.TextYAlignment = Enum.TextYAlignment.Top
	_questText.TextColor3 = COLORS.Muted

	_mapCard = makePanel(_gui, "QuestMap", UDim2.new(1, -120, 0, 130), UDim2.fromOffset(112, 154))
	local mapTitle = makeLabel(_mapCard, "Title", "LOCAL MAP", UDim2.new(0, 4, 0, 4), UDim2.new(1, -8, 0, 17), 10)
	mapTitle.Font = Enum.Font.GothamBold
	local mapFace = Instance.new("Frame")
	mapFace.Name = "MapFace"
	mapFace.Position = UDim2.new(0.5, -48, 0, 25)
	mapFace.Size = UDim2.fromOffset(96, 96)
	mapFace.BackgroundColor3 = Color3.fromRGB(31, 43, 51)
	mapFace.BackgroundTransparency = 0.1
	mapFace.BorderSizePixel = 0
	mapFace.Parent = _mapCard
	addCorner(mapFace, 48)
	addStroke(mapFace, COLORS.PanelEdge, 0.3)
	local centerDot = Instance.new("Frame")
	centerDot.Name = "Player"
	centerDot.AnchorPoint = Vector2.new(0.5, 0.5)
	centerDot.Position = UDim2.fromScale(0.5, 0.5)
	centerDot.Size = UDim2.fromOffset(8, 8)
	centerDot.BackgroundColor3 = COLORS.Text
	centerDot.BorderSizePixel = 0
	centerDot.ZIndex = 2
	centerDot.Parent = mapFace
	addCorner(centerDot, 4)
	_mapTarget = Instance.new("Frame")
	_mapTarget.Name = "Objective"
	_mapTarget.AnchorPoint = Vector2.new(0.5, 0.5)
	_mapTarget.Position = UDim2.fromScale(0.5, 0.5)
	_mapTarget.Size = UDim2.fromOffset(10, 10)
	_mapTarget.BackgroundColor3 = COLORS.Current
	_mapTarget.BorderSizePixel = 0
	_mapTarget.ZIndex = 3
	_mapTarget.Parent = mapFace
	addCorner(_mapTarget, 5)
	local mapLegend = makeLabel(_mapCard, "Legend", "● YOU    ◆ GOAL", UDim2.new(0, 3, 0, 126), UDim2.new(1, -6, 0, 20), 9)
	mapLegend.TextColor3 = COLORS.Muted

	local markerPart = Instance.new("Part")
	markerPart.Name = "WB_QuestMarker"
	markerPart.Anchored = true
	markerPart.CanCollide = false
	markerPart.CanTouch = false
	markerPart.CanQuery = false
	markerPart.Transparency = 1
	markerPart.Size = Vector3.new(0.2, 0.2, 0.2)
	markerPart.Parent = Workspace
	_worldAnchor = markerPart
	local markerBillboard = Instance.new("BillboardGui")
	markerBillboard.Name = "QuestMarkerBillboard"
	markerBillboard.Adornee = markerPart
	markerBillboard.Size = UDim2.fromOffset(80, 64)
	markerBillboard.StudsOffsetWorldSpace = Vector3.new(0, 3, 0)
	markerBillboard.AlwaysOnTop = true
	markerBillboard.Enabled = false
	markerBillboard.Parent = markerPart
	local markerArrow = makeLabel(markerBillboard, "Arrow", "▼", UDim2.new(0.5, -22, 0, 0), UDim2.fromOffset(44, 36), 27)
	markerArrow.TextColor3 = COLORS.Current
	markerArrow.TextStrokeTransparency = 0.25
	local markerCaption = makeLabel(markerBillboard, "Caption", "OBJECTIVE", UDim2.new(0, 0, 0, 34), UDim2.new(1, 0, 0, 22), 10)
	markerCaption.Font = Enum.Font.GothamBold
	markerCaption.TextStrokeTransparency = 0.25

	_trialModal = makeModal(_gui, "TrialPicker", 294)
	_trialOverlay = _trialModal.Parent :: Frame
	local trialTitle = makeLabel(_trialModal, "Title", "CHOOSE YOUR TRIAL", UDim2.new(0, 12, 0, 12), UDim2.new(1, -24, 0, 25), 18)
	trialTitle.Font = Enum.Font.GothamBlack
	local warning = makeLabel(_trialModal, "Warning", "Failure resets your entire first year to the Bridge.", UDim2.new(0, 14, 0, 43), UDim2.new(1, -28, 0, 38), 12)
	warning.TextColor3 = COLORS.Warning
	local choiceGrid = Instance.new("Frame")
	choiceGrid.Name = "Choices"
	choiceGrid.Position = UDim2.new(0, 12, 0, 91)
	choiceGrid.Size = UDim2.new(1, -24, 0, 162)
	choiceGrid.BackgroundTransparency = 1
	choiceGrid.Parent = _trialModal
	for index = 1, 6 do
		local button = makeButton(choiceGrid, "TrialChoice" .. tostring(index), "Trial " .. tostring(index), UDim2.new(), UDim2.new())
		button.Size = UDim2.new(0.5, -4, 0, 48)
		local column = (index - 1) % 2
		local row = math.floor((index - 1) / 2)
		button.Position = UDim2.new(column * 0.5, column * 8, 0, row * 54)
		button.ZIndex = 12
		button.TextSize = 13
		button.Activated:Connect(function()
			sendQuestInput("Pick", index)
		end)
		table.insert(_choiceButtons, button)
	end

	_failureModal = makeModal(_gui, "TrialFailed", 230)
	_failureOverlay = _failureModal.Parent :: Frame
	local failureTitle = makeLabel(_failureModal, "Title", "Your first year begins again", UDim2.new(0, 14, 0, 26), UDim2.new(1, -28, 0, 45), 21)
	failureTitle.Font = Enum.Font.GothamBlack
	failureTitle.TextColor3 = COLORS.Warning
	local failureText = makeLabel(_failureModal, "Message", "The trial failed. Your progress returns to the Bridge.", UDim2.new(0, 18, 0, 82), UDim2.new(1, -36, 0, 44), 14)
	failureText.TextColor3 = COLORS.Muted
	_dismissButton = makeButton(_failureModal, "Dismiss", "Dismiss", UDim2.new(0, 18, 1, -62), UDim2.new(1, -36, 0, 44))
	_dismissButton.ZIndex = 12
	_dismissButton.Activated:Connect(function()
		_trialFailedDismissed = true
		_failureOverlay.Visible = false
	end)

	_doneModal = makeModal(_gui, "QuestDone", 210)
	_doneOverlay = _doneModal.Parent :: Frame
	local doneTitle = makeLabel(_doneModal, "Title", "To be continued", UDim2.new(0, 14, 0, 30), UDim2.new(1, -28, 0, 46), 26)
	doneTitle.Font = Enum.Font.GothamBlack
	_replayButton = makeButton(_doneModal, "Replay", "Replay", UDim2.new(0, 18, 1, -66), UDim2.new(1, -36, 0, 46))
	_replayButton.ZIndex = 12
	_replayButton.Activated:Connect(function()
		sendQuestInput("Replay")
	end)

	_bondButton = makeButton(_gui, "BeginBond", "Hold to bond", UDim2.new(0.5, -130, 0.72, 0), UDim2.fromOffset(260, 58))
	_bondButton.Visible = false
	_bondButton.ZIndex = 5
	_bondButton.TextSize = 17
	_bondButton.BackgroundTransparency = 1
	local bondBack = Instance.new("Frame")
	bondBack.Name = "HoldBackground"
	bondBack.Size = UDim2.fromScale(1, 1)
	bondBack.BackgroundColor3 = Color3.fromRGB(43, 91, 82)
	bondBack.BorderSizePixel = 0
	bondBack.ZIndex = 3
	bondBack.Parent = _bondButton
	addCorner(bondBack, 8)
	_bondFill = Instance.new("Frame")
	_bondFill.Name = "HoldProgress"
	_bondFill.Size = UDim2.fromScale(0, 1)
	_bondFill.BackgroundColor3 = COLORS.Accent
	_bondFill.BackgroundTransparency = 0.72
	_bondFill.BorderSizePixel = 0
	_bondFill.ZIndex = 4
	_bondFill.Parent = _bondButton
	addCorner(_bondFill, 8)
	bindBondButton(_bondButton)
end

local function updateWorldTarget(target: Vector3?, root: BasePart?)
	local marker = _worldAnchor:FindFirstChildOfClass("BillboardGui")
	if not marker then
		return
	end

	local validTarget = target ~= nil and root ~= nil
	marker.Enabled = validTarget
	_compass.Visible = validTarget
	_mapCard.Visible = validTarget
	if not target or not root then
		return
	end

	_worldAnchor.CFrame = CFrame.new(target + Vector3.new(0, 3, 0))
	local offset = target - root.Position
	local flatOffset = Vector3.new(offset.X, 0, offset.Z)
	local localOffset = root.CFrame:VectorToObjectSpace(flatOffset)
	local mapX = localOffset.X / MAP_RANGE
	local mapY = -localOffset.Z / MAP_RANGE
	local mapMagnitude = math.sqrt(mapX * mapX + mapY * mapY)
	if mapMagnitude > 0.42 then
		mapX *= 0.42 / mapMagnitude
		mapY *= 0.42 / mapMagnitude
	end
	_mapTarget.Position = UDim2.fromScale(0.5 + mapX, 0.5 + mapY)

	if flatOffset.Magnitude > 0.05 then
		local bearing = math.deg(math.atan2(localOffset.X, -localOffset.Z))
		bearing = (bearing + 360) % 360
		_compassArrow.Rotation = bearing
		_compassBearing.Text = string.format("OBJECTIVE  %03d°", math.floor(bearing + 0.5) % 360)
	else
		_compassArrow.Rotation = 0
		_compassBearing.Text = "OBJECTIVE  HERE"
	end
end

local function update()
	local stepValue = _player:GetAttribute("QuestStep")
	local step = if typeof(stepValue) == "string" then stepValue else "Bridge"
	updateQuestList(step)

	local textValue = _player:GetAttribute("QuestText")
	_questText.Text = if typeof(textValue) == "string" then textValue else "Follow the objective marker."

	local targetValue = _player:GetAttribute("QuestTarget")
	local target = if typeof(targetValue) == "Vector3" then targetValue else nil
	local character = _player.Character
	local rootCandidate = character and character:FindFirstChild("HumanoidRootPart")
	local root = if rootCandidate and rootCandidate:IsA("BasePart") then rootCandidate else nil
	updateWorldTarget(target, root)

	local trialFailed = _player:GetAttribute("TrialFailed") == true
	if not trialFailed then
		_trialFailedDismissed = false
	end
	local done = step == "Done"
	local choosing = _player:GetAttribute("TrialChoosing") == true
	local bondReady = _player:GetAttribute("BondReady") == true
	local showFailure = trialFailed and not _trialFailedDismissed
	local showTrial = choosing and not showFailure and not done
	local marker = _worldAnchor:FindFirstChildOfClass("BillboardGui")
	if marker then
		marker.Enabled = target ~= nil and root ~= nil and not done and not showFailure
	end
	_trialOverlay.Visible = showTrial
	_failureOverlay.Visible = showFailure
	_doneOverlay.Visible = done and not showFailure
	_tracker.Visible = not done and not showFailure
	_mapCard.Visible = target ~= nil and not done and not showFailure
	_compass.Visible = target ~= nil and not done and not showFailure
	_bondButton.Visible = bondReady and not showTrial and not showFailure and not done
	if showFailure then
		setSelectedButton(_dismissButton)
	elseif done then
		setSelectedButton(_replayButton)
	elseif choosing then
		setSelectedButton(_choiceButtons[1])
	elseif bondReady then
		setSelectedButton(_bondButton)
	end

	if not bondReady and _bondActive then
		_bondActive = false
		_bondInputType = nil
		_bondInputObject = nil
		_bondButton.Text = "Hold to bond"
		_bondFill.Size = UDim2.fromScale(0, 1)
	end
	if _bondActive then
		local progress = math.clamp((os.clock() - _bondStartedAt) / BOND_HOLD_SECONDS, 0, 1)
		_bondFill.Size = UDim2.fromScale(progress, 1)
	end
end

function QuestController:Init()
	local remote = ReplicatedStorage:WaitForChild("QuestInput")
	assert(remote:IsA("RemoteEvent"), "ReplicatedStorage.QuestInput must be a RemoteEvent")
	_questInput = remote
	createGui()
	refreshChoices()
end

function QuestController:Start()
	_player:GetAttributeChangedSignal("TrialChoices"):Connect(refreshChoices)
	_player:GetAttributeChangedSignal("BondReady"):Connect(function()
		if _player:GetAttribute("BondReady") == true then
			setSelectedButton(_bondButton)
		end
	end)
	_player:GetAttributeChangedSignal("TrialChoosing"):Connect(function()
		if _player:GetAttribute("TrialChoosing") == true and #_choiceButtons > 0 then
			setSelectedButton(_choiceButtons[1])
		end
	end)
	UserInputService.InputEnded:Connect(function(input)
		if _bondActive and input.UserInputType == _bondInputType then
			if input.UserInputType ~= Enum.UserInputType.Touch or input == _bondInputObject then
				finishBond()
			end
		end
	end)
	ContextActionService:BindAction("WB_QuestBond", onBondAction, false, Enum.KeyCode.ButtonA)
	RunService.RenderStepped:Connect(update)
end

return QuestController
