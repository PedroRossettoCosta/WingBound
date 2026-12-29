--!strict
-- T-089. The camera of the scene before a trial: where it stands and what it looks at, as pure maths.
-- LandingController keeps the lens out of walls and moves the real camera; the offline films use the same numbers.
-- Three held shots, cut only between two moves of the dragon:
--   1 High: at the edge of the clearing, about tree height. The dragon comes, sweeps over the player, climbs and dives,
--           always in front of trees or ground. The place is chosen for each flight, because its path is known beforehand.
--   2 Land: low behind the whole player and to one side, so that the player does not hide the dragon, for the wide wings of the touch-down.
--   3 Roar: close to the ground in front of the dragon, looking up, its head above the tree tops.
-- The eye stands still in a shot. It pans a little late, so the dragon shows its speed and its size.
local L = require(script.Parent.Parent:WaitForChild("ConfigDragon")).Landing
local S = L.Shots

local LandingShots = {}

export type Scene = {
	goal: CFrame, -- where the dragon lands, looking at the player
	ground: Vector3, -- the player's feet when the scene began
	tall: number, size: number, -- seat height and DragonScale
	high: Vector3, -- the eye of shot 1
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
local function highEye(goal: CFrame, path: (number) -> CFrame): Vector3
	local points: { Vector3 } = {}
	for left = L.Dive, S.LandAt, -S.HighStep do
		table.insert(points, path(left).Position)
	end
	local best, least = goal.Position + Vector3.yAxis * S.HighUp[1], math.huge
	for turn = 0, 345, 15 do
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
	return best
end

-- path(left) = the dragon's root that many seconds before the touch-down
function LandingShots.new(goal: CFrame, player: Vector3, tall: number, size: number, path: (number) -> CFrame): Scene
	return {
		goal = goal, ground = Vector3.new(player.X, goal.Position.Y, player.Z), tall = tall, size = size, high = highEye(goal, path),
		shot = 0, aim = Vector3.zero, speed = Vector3.zero, fov = 0, zoom = 0,
	}
end

-- left = seconds until the touch-down (negative after it); dragon = its root now
function LandingShots.view(s: Scene, left: number, dragon: CFrame, dt: number): View
	local toward = (s.goal.Position - s.ground) * FLAT
	toward = if toward.Magnitude > 1 then toward.Unit else -s.goal.LookVector
	local side = toward:Cross(Vector3.yAxis)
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
		eye = s.ground - toward * S.LandBack + side * S.LandSide + Vector3.yAxis * S.LandUp
		-- the player's feet stay at the lower edge; the lens rises only as far as the dragon needs
		local flat = ((dragon.Position - eye) * FLAT).Magnitude
		local rise = math.clamp((dragon.Position.Y + s.tall * 0.8 - eye.Y) / math.max(flat, 1), S.LandRise[1], S.LandRise[2])
		local turn = math.rad(S.LandAim) -- between the player and the dragon
		local ahead = toward * math.cos(turn) - side * math.sin(turn)
		want, fov, lag = eye + (ahead + Vector3.yAxis * rise) * flat, S.LandFov, S.LandLag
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
