--!strict
-- T-089. The camera of the scene before a trial: where it stands and what it looks at, as pure maths.
-- LandingController keeps the lens out of walls and moves the real camera; the offline films use the same numbers.
-- Three held shots, cut only between two moves of the dragon:
--   1 High: at the edge of the clearing, about tree height. The dragon comes, sweeps over the player, climbs and dives,
--           always in front of trees or ground. The place is chosen for each flight, because its path is known beforehand.
--   2 Land: far behind the whole player and to one side, at eye height, so that both show their true size, for the wide wings of the touch-down.
--   3 Roar: close to the ground in front of the dragon, looking up, its head above the tree tops.
-- The eye stands still in a shot. It pans a little late, so the dragon shows its speed and its size.
local L = require(script.Parent.Parent:WaitForChild("ConfigDragon")).Landing
local S = L.Shots

local LandingShots = {}

export type Scene = {
	goal: CFrame, -- where the dragon lands, looking at the player
	ground: Vector3, -- the player's feet when the scene began
	tall: number, size: number, -- seat height and DragonScale
	high: Vector3, low: Vector3, -- the eyes of shot 1 and 2
	shot: number, aim: Vector3, speed: Vector3, -- what the lens looks at now
	fov: number, zoom: number,
}
export type View = { eye: Vector3, aim: Vector3, fov: number, shot: number }

local FLAT = Vector3.new(1, 0, 1)

-- A lens that shows `half` studs above and below a point this far away.
local function lens(half: number, away: number, least: number, most: number): number
	return math.clamp(math.deg(2 * math.atan(half / math.max(away, 1))), least, most)
end

-- The place at the edge of the clearing from which this flight looks best: near, not against the empty sky, no wild pan.
-- It takes a while, so it is worked out in small parts: call LandingShots.search once a frame until it returns true.
export type Search = { goal: CFrame, path: (number) -> CFrame, points: { Vector3 }, left: number, turn: number, best: Vector3, least: number }

function LandingShots.start(goal: CFrame, path: (number) -> CFrame): Search
	return { goal = goal, path = path, points = {}, left = L.Dive, turn = 0, best = goal.Position + Vector3.yAxis * S.HighUp[1], least = math.huge }
end

function LandingShots.search(s: Search): boolean
	if s.left >= S.LandAt then
		for _ = 1, S.SearchPoints do
			if s.left < S.LandAt then break end
			table.insert(s.points, s.path(s.left).Position)
			s.left -= S.HighStep
		end
		return false
	end
	local goal, points, best, least = s.goal, s.points, s.best, s.least
	local last = math.min(s.turn + 15 * (S.SearchTurns - 1), 345)
	for turn = s.turn, last, 15 do
		local out = CFrame.Angles(0, math.rad(turn), 0).LookVector * S.HighOut
		for _, up in S.HighUp do
			local eye = goal.Position + out + Vector3.yAxis * up
			local bad = 0
			local before: Vector3? = nil
			for _, p in points do
				local to = p - eye
				local away = math.max(to.Magnitude, 1)
				bad += math.max(0, S.HighNear - away) ^ 2 * 4 + math.max(0, away - S.HighFar) ^ 2 * 0.3
				bad += math.max(0, math.deg(math.asin(to.Y / away)) - S.HighRise) ^ 2
				if before then
					local pan = math.deg(math.acos(math.clamp(before:Dot(to.Unit), -1, 1))) / S.HighStep
					bad += math.max(0, pan - S.HighPan) ^ 2 * 0.3
				end
				before = to.Unit
			end
			if bad < least then
				best, least = eye, bad
			end
		end
	end
	s.best, s.least, s.turn = best, least, last + 15
	return s.turn > 345
end

-- The place for shot 2: the first of the list that is free. The last one stands inside the clearing, where no pine reaches.
function LandingShots.lowEye(goal: CFrame, ground: Vector3, free: ((Vector3) -> boolean)?): Vector3
	local out = (ground - goal.Position) * FLAT
	out = if out.Magnitude > 1 then out.Unit else goal.LookVector
	local eye = goal.Position
	for _, place in S.LandPlaces do
		for _, hand in { 1, -1 } do
			eye = goal.Position + CFrame.Angles(0, math.rad(place[2] * hand), 0) * out * place[1] + Vector3.yAxis * S.LandUp
			if not free or free(eye) then return eye end
		end
	end
	return eye
end

-- high = the finished search for shot 1; free(eye) = nothing stands there or in its view
function LandingShots.new(goal: CFrame, player: Vector3, tall: number, size: number, high: Search,
	free: ((Vector3) -> boolean)?): Scene
	local ground = Vector3.new(player.X, goal.Position.Y, player.Z)
	return {
		goal = goal, ground = ground, low = LandingShots.lowEye(goal, ground, free), tall = tall, size = size, high = high.best,
		shot = 0, aim = Vector3.zero, speed = Vector3.zero, fov = 0, zoom = 0,
	}
end

-- left = seconds until the touch-down (negative after it); dragon = its root now
function LandingShots.view(s: Scene, left: number, dragon: CFrame, dt: number): View
	local side = s.goal.LookVector:Cross(Vector3.yAxis) * -1
	local shot = if left > S.LandAt then 1 elseif left > -S.RoarAt then 2 else 3
	local eye, want, fov, lag
	if shot == 1 then
		eye = s.high
		-- a little below the dragon, so that the trees stay in the picture
		want = dragon.Position + Vector3.yAxis * (s.tall * 0.5 - S.HighDrop * s.size)
		fov, lag = lens(S.HighFit * s.size, (want - eye).Magnitude, S.HighLens[1], S.HighLens[2]), S.HighLag
		-- high above the woods: the lens opens a little and looks lower, until the tree tops stand at the lower edge
		local flat = math.max(((want - eye) * FLAT).Magnitude, 1)
		local rise = math.deg(math.atan((want.Y - eye.Y) / flat))
		local trees = math.deg(math.atan((s.goal.Position.Y + S.TreeTops - eye.Y) / S.TreesAway))
		fov = math.clamp((rise - trees) * 2 * S.TreeShare, fov, fov * S.TreeOpen)
		rise = math.min(rise, trees + fov / 2)
		want = Vector3.new(want.X, eye.Y + math.tan(math.rad(rise)) * flat, want.Z)
	elseif shot == 2 then
		-- stands quite still: the player's feet at the lower edge, both of them side by side
		eye = s.low
		local you, it = (s.ground - eye) * FLAT, (s.goal.Position - eye) * FLAT
		fov = math.deg(2 * math.atan(S.PlayerTall / S.PlayerShare / 2 / you.Magnitude))
		local rise = math.rad(fov / 2 - S.LandFeet) - math.atan((eye.Y - s.ground.Y) / you.Magnitude)
		want = eye + it.Unit:Lerp(you.Unit, S.LandAim).Unit * it.Magnitude + Vector3.yAxis * it.Magnitude * math.tan(rise)
		lag = S.LandLag
	else
		local look = s.goal.LookVector
		local push = S.Push * (-left - S.RoarAt)
		eye = s.goal.Position + look * (S.RoarFront * s.size - push) - side * S.RoarSide * s.size + Vector3.yAxis * S.RoarUp
		want = s.goal.Position + look * S.FaceFront * s.size + Vector3.yAxis * s.tall * S.FaceHeight - side * S.FaceSide * s.size
		fov, lag = S.RoarFov, S.LandLag
	end
	if shot ~= s.shot then
		s.shot, s.aim, s.speed, s.fov, s.zoom = shot, want, Vector3.zero, fov, 0
	else
		-- critically damped: a pan that starts and stops softly, the same at any frame rate
		local rate = 2 / lag
		local off = s.aim - want
		local push = (s.speed + off * rate) * dt
		local fade = math.exp(-rate * dt)
		s.aim, s.speed = want + (off + push) * fade, (s.speed - push * rate) * fade
		rate = 2 / S.ZoomLag
		fade = math.exp(-rate * dt)
		local open = s.fov - fov
		local pull = (s.zoom + open * rate) * dt
		s.fov, s.zoom = fov + (open + pull) * fade, (s.zoom - pull * rate) * fade
	end
	return { eye = eye, aim = s.aim, fov = s.fov, shot = shot }
end

return table.freeze(LandingShots)
