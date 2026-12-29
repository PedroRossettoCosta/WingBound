--!strict
-- T-089. The camera of the scene before a trial: where it stands and what it looks at, as pure maths.
-- LandingController keeps the lens out of walls and moves the real camera; the offline films use the same numbers.
-- Two held shots: 1 from behind the player's shoulder for the pass, 2 low beside the landing, with a slow move in to the face.
-- The lens is long while the dragon is far and opens as it comes near, so it always fills a good part of the picture.
-- The eye never travels with the dragon. It pans a little late, so the dragon shows its speed and its size.
local L = require(script.Parent.Parent:WaitForChild("ConfigDragon")).Landing
local S = L.Shots

local LandingShots = {}

export type Scene = {
	goal: CFrame, -- where the dragon lands, looking at the player
	player: Vector3, -- the player's root when the scene began
	tall: number, size: number, -- seat height and DragonScale
	shot: number, aim: Vector3?, speed: Vector3, -- what the lens looks at now
	fov: number, zoom: number,
}
export type View = { eye: Vector3, aim: Vector3, fov: number, cut: boolean, close: number }

local FLAT = Vector3.new(1, 0, 1)

local function smooth(k: number): number
	k = math.clamp(k, 0, 1)
	return k * k * (3 - 2 * k)
end

-- A lens that shows `half` studs above and below a point this far away.
local function lens(half: number, away: number, least: number, most: number): number
	return math.clamp(math.deg(2 * math.atan(half / math.max(away, 1))), least, most)
end

function LandingShots.new(goal: CFrame, player: Vector3, tall: number, size: number): Scene
	return { goal = goal, player = player, tall = tall, size = size, shot = 0, aim = nil, speed = Vector3.zero, fov = 0, zoom = 0 }
end

-- left = seconds until the touch-down (negative after it); dragon = its root now. aim nil in the scene = look straight at it.
function LandingShots.view(s: Scene, left: number, dragon: CFrame, dt: number): View
	local ground = Vector3.new(s.player.X, s.goal.Position.Y, s.player.Z)
	local toward = (s.goal.Position - ground) * FLAT
	toward = if toward.Magnitude > 1 then toward.Unit else -s.goal.LookVector
	local side = toward:Cross(Vector3.yAxis)
	local shot = if left > L.TopAt then 1 else 2
	local cut = shot ~= s.shot and s.shot ~= 0
	s.shot = shot
	local eye, want, fov, close, lag
	if shot == 1 then
		eye = ground - toward * S.PassBack + side * S.PassSide + Vector3.yAxis * S.PassUp
		want = dragon.Position + dragon.UpVector * s.tall * 0.5
		-- never lower than a little above the horizon: the player's head stays in the picture
		local flat = ((want - eye) * FLAT).Magnitude
		want = Vector3.new(want.X, math.max(want.Y, eye.Y + flat * S.PassTilt), want.Z)
		fov, close, lag = lens(S.PassFit * s.size, (dragon.Position - eye).Magnitude, S.LongFov, S.PassFov), 0, S.PassLag
	else
		-- low beside the player: the dragon comes down behind the player's shoulder line, the whole span in the picture
		local wideEye = ground - toward * S.WideBack - side * S.WideSide + Vector3.yAxis * S.WideUp
		close = smooth((-left - S.CloseAt) / S.CloseTime)
		local look = s.goal.LookVector
		local closeEye = s.goal.Position + look * (S.CloseFront * s.size - S.Push * math.max(0, -left - S.CloseAt - S.CloseTime))
			- side * S.CloseSide * s.size + Vector3.yAxis * S.CloseUp * s.size
		-- in a bow round the player, not through them
		eye = wideEye:Lerp(closeEye, close) - side * S.CloseBow * math.sin(math.pi * close)
		local body = dragon.Position + Vector3.yAxis * s.tall * 0.7
		local face = s.goal.Position + look * S.FaceFront * s.size + Vector3.yAxis * s.tall * S.FaceHeight
		want = body:Lerp(face, close)
		local wide = lens(S.WideFit * s.size, (body - eye).Magnitude, S.LongFov, S.WideFov)
		fov, lag = wide + (S.CloseFov - wide) * close, S.WideLag
	end
	local aim = s.aim
	if not aim or cut then
		aim, s.speed = want, Vector3.zero
		s.fov, s.zoom = fov, 0
	else
		-- critically damped: a pan that starts and stops softly, the same at any frame rate
		local rate = 2 / lag
		local off = aim - want
		local push = (s.speed + off * rate) * dt
		local fade = math.exp(-rate * dt)
		aim, s.speed = want + (off + push) * fade, (s.speed - push * rate) * fade
		rate = 2 / S.ZoomLag
		fade = math.exp(-rate * dt)
		local open = s.fov - fov
		local pull = (s.zoom + open * rate) * dt
		s.fov, s.zoom = fov + (open + pull) * fade, (s.zoom - pull * rate) * fade
	end
	s.aim = aim
	return { eye = eye, aim = aim :: Vector3, fov = s.fov, cut = cut, close = close }
end

return table.freeze(LandingShots)
