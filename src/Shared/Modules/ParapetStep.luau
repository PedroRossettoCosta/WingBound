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
	factor: number, clean: number, hover: number, near: boolean, wobbled: boolean, windLeft: number,
	time: number, duration: number, pace: number,
	origin: number, goal: number, tip: number, slide: number, previewSlip: number, planted: number,
}

function Step.new(span: number): State
	return {
		span = span, step = 1, pose = "Set", phase = 0,
		balance = 0, lean = 0, distance = 0, height = 0,
		gust = 0, pushing = false, wet = false,
		factor = 1, clean = 0, hover = 0, near = false, wobbled = false, windLeft = 0,
		time = 0, duration = C.SetTime, pace = 1,
		origin = 0, goal = 0, tip = 0, slide = 0, previewSlip = -1, planted = 0,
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
	local calm = math.max(C.CleanTipMin, 1-C.CleanTip*s.clean)
	local tip = math.max(C.TipFloor, math.abs(bias)*s.factor*calm)
	if s.hover > C.LongHover then tip *= C.ShakyTip end
	if wet then tip *= C.WetTip end
	s.step, s.origin, s.goal = index, s.distance, goal
	s.pace = math.max(C.CleanTimeMin, 1-C.CleanTime*s.clean)
	s.tip = math.sign(bias)*tip
	s.gust, s.pushing, s.windLeft = gust, false, 0
	s.wet, s.slide = wet, if wet then slide else 0
	s.hover, s.wobbled, s.height = 0, false, 0
	-- A full second to brace on the selected step, even at maximum clean pace.
	enter(s, "Set", if gust ~= 0 then C.Warning else C.SetTime*s.pace)
end

function Step.edge(s: State)
	s.gust, s.pushing, s.windLeft, s.wet = 0, false, 0, false
	enter(s, "Edge", C.Lead)
end

function Step.leap(s: State, landing: number)
	s.origin, s.goal = s.distance, landing
	enter(s, "Leap", C.Leap)
end

function Step.land(s: State)
	s.distance, s.height = s.goal, 0
	s.balance, s.lean, s.near = 0, 0, false
	enter(s, "Land", C.LandTime)
end

local function smooth(t: number): number
	return t*t*(3-2*t)
end

-- The root is a function of the current pose, never a velocity target.
function Step.place(s: State, elapsed: number)
	s.time = elapsed
	s.phase = math.min(1, elapsed/s.duration)
	local u = s.phase
	if s.pose == "Leap" then
		s.distance = s.origin + (s.goal-s.origin)*u
		s.height = 4*C.Height*u*(1-u)
	elseif s.pose == "Plant" then
		s.distance = s.origin + (s.goal-s.origin)*(C.ReachShare+(1-C.ReachShare)*smooth(u))
	elseif s.pose == "Reach" then
		s.distance = s.origin + (s.goal-s.origin)*C.ReachShare*smooth(u)
	end
end

-- Isolate the steering contribution so the client can replay pending input
-- without duplicating a server tip, rain kick or gust.
function Step.steer(s: State, axis: number, dt: number, push: number)
	local response = if s.wet then C.WetResponse else C.Response
	s.lean += (axis-s.lean)*(1-math.exp(-response*dt))
	local rate = C.Lean[s.span]*s.factor*s.balance + s.lean*C.Correction + push
	s.balance = math.clamp(s.balance+dt*rate,-C.Fall,C.Fall)
	if math.abs(s.balance) >= C.Danger then
		if not s.near then s.wobbled = true end
		s.near = true
	elseif math.abs(s.balance) < C.Safe then
		s.near = false
	end
end

local function slideTime(s: State): number
	return if s.pose == "Plant" then s.time else s.previewSlip
end

local function sample(s: State, axis: number, dt: number)
	-- During the jump sequence only the timing ring is active. Landing resets
	-- the pendulum. Between footfalls both lean and balance remain continuous.
	if s.pose == "Edge" or s.pose == "Leap" or s.pose == "Land" then
		Step.place(s,s.time+dt)
		return
	end
	local push = 0
	if s.pose == "Reach" then
		push = s.tip/s.duration
	elseif s.slide ~= 0 and slideTime(s) >= 0 and slideTime(s) < C.SlideTime then
		-- A skid pushes balance only. Moving the root would drag the planted foot.
		push = s.slide*C.SlideKick*s.factor/C.SlideTime
	end
	if s.pushing then
		push -= s.gust*C.GustForce[s.span]*s.factor
		s.windLeft = math.max(0,s.windLeft-dt)
		if s.windLeft == 0 then s.gust, s.pushing = 0, false end
	end
	Step.steer(s,axis,dt,push)
	Step.place(s,s.time+dt)
	if s.pose == "Hover" then s.hover = s.time end
end

function Step.advance(s: State, axis: number, dt: number, preview: boolean): string?
	while dt > 0 do
		local slice = math.min(dt, C.MaxStep)
		if preview and s.pose == "Plant" and s.phase >= 1 then
			-- Continue steering without inventing the next step or its tip.
			Step.steer(s,axis,slice,0)
			dt -= slice
			continue
		end
		if s.pose ~= "Hover" then slice = math.min(slice, math.max(0,s.duration-s.time)) end
		if s.pushing then slice = math.min(slice,s.windLeft) end
		if s.slide ~= 0 and slideTime(s) >= 0 and slideTime(s) < C.SlideTime then
			slice = math.min(slice,C.SlideTime-slideTime(s))
		end
		if slice <= 0 then break end
		sample(s, axis, slice)
		if s.previewSlip >= 0 then s.previewSlip += slice end
		dt -= slice
		if not preview and math.abs(s.balance) >= C.Fall then return "Fall" end
		if s.phase >= 1 or s.pose == "Hover" then
			if s.pose == "Set" then
				s.pushing = s.gust ~= 0
				if s.pushing then s.windLeft = C.GustTime end
				enter(s, "Reach", C.ReachTime*s.pace)
			elseif s.pose == "Reach" or s.pose == "Hover" then
				-- The meter can anticipate the known rain impulse on its private
				-- copy. Keep the pose in Hover until the server confirms contact.
				if preview and s.slide ~= 0 and s.previewSlip < 0 and math.abs(s.balance) <= C.Safe then
					s.previewSlip = 0
				end
				if not preview and math.abs(s.balance) <= C.Safe then
					s.planted = s.balance
					enter(s, "Plant", C.PlantTime*s.pace)
				elseif s.pose == "Reach" then
					enter(s, "Hover", 1)
				end
			elseif not preview then
				if s.pose == "Plant" then
					s.distance = s.goal
					s.clean = if s.hover <= C.CleanHover and not s.wobbled then s.clean+1 else 0
				end
				return "Done"
			end
		end
	end
	return nil
end

-- Replay on server time. The ack's application time maps the local samples
-- still in transit to the ticks on which the server will use them. Samples
-- after 'now' stay queued. Never advance an unconfirmed foot into Plant.
export type Sample = {seq: number, at: number, axis: number}
function Step.predict(source: State, stamp: number, now: number, history: {Sample}, ack: number, delay: number): number
	local s = table.clone(source)
	local cursor = stamp
	local axis = 0
	local target = math.min(now,stamp+C.PredictionLimit)
	for _,cmd in history do
		if cmd.seq < ack then continue end
		local applied = cmd.at+delay
		if applied > target then break end
		if applied > cursor then
			Step.advance(s,axis,applied-cursor,true)
			cursor = applied
		end
		axis = cmd.axis
	end
	Step.advance(s,axis,target-cursor,true)
	return s.balance
end

-- Render slightly behind the server. Ease the pose clock, not the position:
-- no latent world-space offset can slide the body in Set, Hover, Edge or Land.
function Step.present(previous: State?, source: State, sincePacket: number, dt: number): State
	local elapsed = 0
	if previous and previous.span == source.span then
		if previous.step == source.step and previous.pose == source.pose then
			elapsed = previous.time
		elseif (previous.pose == "Reach" or previous.pose == "Plant" or previous.pose == "Leap")
			and previous.time < previous.duration then
			-- Complete the last bit of travel before displaying a stationary pose.
			Step.place(previous, math.min(previous.duration,previous.time+dt*C.CatchUp))
			return previous
		end
	end
	local shown = table.clone(source)
	local errorTime = source.time+sincePacket-elapsed-dt
	local speed = math.clamp(1+errorTime/C.ReconcileTime,0,C.CatchUp)
	Step.place(shown,elapsed+dt*speed)
	return shown
end

return Step
