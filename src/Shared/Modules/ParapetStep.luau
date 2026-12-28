--!strict
-- Shared, serializable step state. Camera:update(dt, rootCFrame, state)
-- reads this data. AnimController reads the four character attributes.
local C = require(script.Parent.Parent.ConfigParapet)
local Step = {}

export type Pose = "Set" | "Reach" | "Hover" | "Plant" | "Edge" | "Leap" | "Land"
export type State = {
	span: number,
	step: number, -- right foot on odd steps, left on even
	pose: Pose,
	phase: number, -- [0,1], Hover saturates after one second
	balance: number, -- negative left, positive right
	lean: number,
	distance: number, -- along ParapetPath, in studs
	height: number, -- leap lift above the deck
	gust: number, -- source side, 0 in calm
	pushing: boolean,
	wet: boolean,
	factor: number, clean: number, hover: number, risk: number,
	time: number, duration: number, pace: number,
	origin: number, goal: number, tip: number, slide: number, planted: number,
}

function Step.new(span: number): State
	return {
		span = span, step = 1, pose = "Set", phase = 0,
		balance = 0, lean = 0, distance = 0, height = 0,
		gust = 0, pushing = false, wet = false,
		factor = 1, clean = 0, hover = 0, risk = 0,
		time = 0, duration = C.SetTime, pace = 1,
		origin = 0, goal = 0, tip = 0, slide = 0, planted = 0,
	}
end

-- These functions only update the supplied snapshot. The server supplies all
-- randomness and authorizes pose changes. Prediction cannot commit a footfall.
function Step.ease(failures: number): (number, number)
	local n = math.max(0, failures + 1 - C.EaseAfter)
	return math.max(C.EaseMin, 1 - n*C.EaseStep), math.min(C.EaseWindowMax, C.Window + n*C.EaseWindow)
end

local function enter(s: State, pose: Pose, duration: number)
	s.pose, s.duration, s.time, s.phase = pose, duration, 0, 0
end

function Step.begin(s: State, index: number, goal: number, bias: number, gust: number, wet: boolean, slide: number)
	local shaky = if s.hover >= C.LongHover then C.Shaky else 1
	s.step, s.origin, s.goal = index, s.distance, goal
	s.pace = 1 + s.clean*C.CleanSpeed
	s.tip = bias*C.Tip[s.span]*s.factor*shaky*(1-s.clean*C.CleanCalm)*(if wet then C.WetTip else 1)
	s.gust, s.pushing, s.wet, s.slide = gust, false, wet, slide
	s.hover, s.risk, s.height = 0, 0, 0
	-- The selected step braces for a full second, even at maximum clean pace.
	enter(s, "Set", if gust ~= 0 then C.Warning else C.SetTime/s.pace)
end

function Step.edge(s: State)
	s.gust, s.pushing, s.wet, s.lean, s.balance = 0, false, false, 0, 0
	enter(s, "Edge", C.Lead)
end

function Step.leap(s: State, landing: number)
	s.origin, s.goal = s.distance, landing
	enter(s, "Leap", C.Leap)
end

function Step.land(s: State)
	s.distance, s.height = s.goal, 0
	enter(s, "Land", C.LandTime)
end

local function smooth(t: number): number
	return t*t*(3-2*t)
end

function Step.offset(s: State): number
	return if s.pose == "Plant" then s.slide*math.sin(math.pi*s.phase) else 0
end

-- The only horizontal travel is the small Reach, the transfer in Plant and
-- the jump. In particular Hover and Set never interpolate toward another root.
local function sample(s: State, axis: number, dt: number)
	s.time += dt
	s.phase = math.min(1, s.time/s.duration)
	local u = s.phase
	if s.pose == "Leap" then
		s.distance = s.origin + (s.goal-s.origin)*u
		s.height = 4*C.Height*u*(1-u)
	elseif s.pose == "Plant" then
		local transfer = smooth(u)
		s.distance = s.origin + (s.goal-s.origin)*(C.ReachShare+(1-C.ReachShare)*transfer)
		s.balance = s.planted*(1-transfer)
	elseif s.pose == "Set" or s.pose == "Reach" or s.pose == "Hover" then
		local response = if s.wet then C.WetResponse else C.Response
		s.lean += (axis-s.lean)*(1-math.exp(-response*dt))
		if s.pose == "Set" then return end
		local force = s.lean*C.Correction
		if s.pose == "Reach" then
			s.distance = s.origin + (s.goal-s.origin)*C.ReachShare*smooth(u)
			force += s.tip/s.duration
			if s.pushing then force -= s.gust*C.GustForce[s.span]*s.factor end
		else
			s.hover = s.time
			force += s.balance*C.Drift
		end
		s.balance = math.clamp(s.balance+dt*force, -1, 1)
		s.risk = if math.abs(s.balance) >= C.NearFall then s.risk+dt else 0
	end
end

function Step.advance(s: State, axis: number, dt: number, preview: boolean): string?
	while dt > 0 do
		local slice = math.min(dt, C.MaxStep)
		if s.pose ~= "Hover" then slice = math.min(slice, math.max(0,s.duration-s.time)) end
		if slice <= 0 then break end
		sample(s, axis, slice)
		dt -= slice
		if not preview and s.risk >= C.FallGrace then return "Fall" end
		if not preview and (s.phase >= 1 or s.pose == "Hover") then
			if s.pose == "Set" then
				s.pushing = s.gust ~= 0
				enter(s, "Reach", C.ReachTime/s.pace)
			elseif s.pose == "Reach" or s.pose == "Hover" then
				s.gust, s.pushing = 0, false
				if math.abs(s.balance) <= C.Safe then
					s.planted, s.risk = s.balance, 0
					s.clean = if s.pose == "Reach" then math.min(C.CleanLimit,s.clean+1) else 0
					enter(s, "Plant", C.PlantTime/s.pace)
				elseif s.pose == "Reach" then
					enter(s, "Hover", 1)
				end
			else
				if s.pose == "Plant" then s.distance = s.goal end
				return "Done"
			end
		end
	end
	return nil
end

return Step
