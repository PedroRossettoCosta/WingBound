--!strict
local Shared = game:GetService("ReplicatedStorage"):WaitForChild("Shared")
local Http = game:GetService("HttpService")
local C = require(Shared.ConfigQuest)
local Dragons = require(Shared.ConfigDragon).Dragons
local Dragon = require(script.Parent.DragonService)
local World = require(script.Parent.WorldService)
local Combat = require(script.Parent.CombatService)

local Trial = {}
type Attempt = {
	index: number, center: Vector3, remaining: number, phase: string,
	deadline: number, holding: number?, glow: Highlight?,
}
local active: {[Player]: Attempt} = {}
local choices: {string} = {}
for index, dragon in Dragons do
	choices[index] = string.format("%s / %d swipes", dragon.id, C.Swipes[dragon.difficulty])
end
local labels = Http:JSONEncode(choices)

function Trial.clear(p: Player)
	local a = active[p]
	if a and a.glow then a.glow:Destroy() end
	active[p] = nil
	p:SetAttribute("TrialWarning", false)
	p:SetAttribute("SwipeAt", nil)
	p:SetAttribute("TrialChoosing", false)
	p:SetAttribute("BondReady", false)
end

function Trial.started(p: Player): boolean
	local a = active[p]
	return a ~= nil and a.phase ~= "Approach" and a.phase ~= "Warning"
end

function Trial.input(p: Player, action: string, value: unknown, position: Vector3)
	local a = active[p]
	if not a then
		if action ~= "Pick" or p:GetAttribute("TrialChoosing") ~= true then return end
		if typeof(value) ~= "number" or value % 1 ~= 0 or value < 1 or value > #Dragons then return end
		local start = World.getMarker("WoodsEntrance")
		local spot = World.getMarker("DragonSpot" .. value)
		if not start or not spot or (position - start.Position).Magnitude > C.ChooseRadius then return end
		active[p] = {
			index = value, center = spot.Position, remaining = C.Swipes[Dragons[value].difficulty],
			phase = "Approach", deadline = 0, holding = nil, glow = nil,
		}
		p:SetAttribute("TrialChoosing", false)
		p:SetAttribute("QuestTarget", spot.Position)
		p:SetAttribute("QuestText", "Reach the " .. Dragons[value].id .. " dragon. Stay in the clearing.")
	elseif a.phase == "Warning" then
		if action == "Decline" then
			Trial.clear(p)
		elseif action == "Ready" and (position - a.center).Magnitude <= C.TrialRadius then
			p:SetAttribute("TrialWarning", false)
			a.phase = "Ready"
		end
	elseif action == "CancelBond" then
		a.holding = nil
	elseif action == "BeginBond" and a.phase == "Bond" and (position - a.center).Magnitude <= C.TrialRadius then
		a.holding = a.holding or os.clock()
	end
end

function Trial.step(p: Player, character: Model, position: Vector3): string?
	local a = active[p]
	if not a then
		local gate = World.getMarker("WoodsEntrance")
		if not gate then return nil end
		p:SetAttribute("QuestTarget", gate.Position)
		p:SetAttribute("QuestText", "Go to the woods. Failing the trial restarts your entire first year.")
		p:SetAttribute("TrialChoices", labels)
		p:SetAttribute("TrialChoosing", (position - gate.Position).Magnitude <= C.ChooseRadius)
		return nil
	end
	local now = os.clock()
	local distance = (position - a.center).Magnitude
	if a.phase == "Approach" then
		if distance > C.TrialRadius then return nil end
		a.phase = "Warning"
		p:SetAttribute("TrialWarning", true)
	elseif a.phase == "Warning" then
		if distance > C.TrialRadius then
			a.phase = "Approach"
			p:SetAttribute("TrialWarning", false)
		end
	elseif a.phase == "Ready" then
		local glow = Instance.new("Highlight")
		glow.Enabled = false
		glow.FillColor = Color3.fromRGB(255, 90, 45)
		glow.Parent = character
		a.glow = glow
		a.phase = "Rest"
		a.deadline = now + C.Rest
		p:SetAttribute("QuestText", "Wait for the signal, then press Block or Dash once!")
	elseif distance > C.Leash then
		return "Fail"
	elseif a.phase == "Rest" and now >= a.deadline then
		a.phase = "Windup"
		a.deadline = now + C.Windup + C.SwipeDelay
		Combat.armTrialSwipe(character, a.deadline, C.DefenseWindow)
		p:SetAttribute("QuestText", string.format("Swipes left  %d", a.remaining))
		p:SetAttribute("SwipeAt", workspace:GetServerTimeNow() + a.deadline - now - C.SwipeDelay)
	elseif a.phase == "Windup" then
		local left = a.deadline - C.SwipeDelay - now
		if a.glow then a.glow.Enabled = left <= C.DefenseCue end
		if now < a.deadline then return nil end
		p:SetAttribute("SwipeAt", nil)
		if not Combat.avoidTrialSwipe(character, a.deadline) then return "Fail" end
		if a.glow then a.glow.Enabled = false end
		a.remaining -= 1
		if a.remaining > 0 then
			a.phase = "Rest"
			a.deadline = now + C.Rest
			p:SetAttribute("QuestText", "Good! Let go and wait for the signal.")
		else
			a.phase = "Bond"
		end
	elseif a.phase == "Bond" then
		local close = distance <= C.TrialRadius
		p:SetAttribute("BondReady", close)
		p:SetAttribute("QuestText", if close then "Hold to bond with your dragon" else "Move closer to your dragon")
		if not close then a.holding = nil end
		if a.holding and now - a.holding >= C.BondSeconds then
			Dragon.giveDragon(p, Dragons[a.index].id)
			return "Bonded"
		end
	end
	return nil
end

function Trial:Start()
	World.whenReady()
	for index, dragon in Dragons do
		local spot = World.getMarker("DragonSpot" .. index)
		if spot then Dragon.spawnWild(dragon.id, spot) end
	end
end

return Trial
