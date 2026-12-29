--!strict
-- T-089. The camera of the scene before a trial: where it stands and what it looks at, as pure maths.
-- LandingController keeps the lens out of walls and moves the real camera; the offline films use the same numbers.
-- One shot without a cut: held behind the player's shoulder for the pass, a slow move behind the player while the dragon is
-- high up, held low beside the landing, then a slow move in to the face.
-- The lens is long while the dragon is far and opens as it comes near, so it always fills a good part of the picture.
-- The eye never follows the dragon. It pans a little late, so the dragon shows its speed and its size.
local L = require(script.Parent.Parent:WaitForChild("ConfigDragon")).Landing
local S = L.Shots

local LandingShots = {}

export type Scene = {
	goal: CFrame, -- where the dragon lands, looking at the player
	player: Vector3, -- the player's root when the scene began
	tall: number, size: number, -- seat height and DragonScale
	aim: Vector3?, speed: Vector3, -- what the lens looks at now
	fov: number, zoom: number,
}
export type View = { eye: Vector3, aim: Vector3, fov: number, close: number }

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
	return { goal = goal, player = player, tall = tall, size = size, aim = nil, speed = Vector3.zero, fov = 0, zoom = 0 }
end

-- left = seconds until the touch-down (negative after it); dragon = its root now. aim nil in the scene = look straight at it.
function LandingShots.view(s: Scene, left: number, dragon: CFrame, dt: number): View
	local ground = Vector3.new(s.player.X, s.goal.Position.Y, s.player.Z)
	local toward = (s.goal.Position - ground) * FLAT
	toward = if toward.Magnitude > 1 then toward.Unit else -s.goal.LookVector
	local side = toward:Cross(Vector3.yAxis)
	-- 0 = behind the shoulder for the pass, 1 = low beside the player for the landing
	local move = smooth((S.MoveFrom - left) / S.MoveTime)
	local close = smooth((-left - S.CloseAt) / S.CloseTime)

	local passEye = ground - toward * S.PassBack + side * S.PassSide + Vector3.yAxis * S.PassUp
	local wideEye = ground - toward * S.WideBack - side * S.WideSide + Vector3.yAxis * S.WideUp
	local look = s.goal.LookVector
	local closeEye = s.goal.Position + look * (S.CloseFront * s.size - S.Push * math.max(0, -left - S.CloseAt - S.CloseTime))
		- side * S.CloseSide * s.size + Vector3.yAxis * S.CloseUp * s.size
	-- in a bow round the player, not through them
	local eye = passEye:Lerp(wideEye, move):Lerp(closeEye, close) - side * S.CloseBow * math.sin(math.pi * close)

	local pass = dragon.Position + dragon.UpVector * s.tall * 0.5
	-- never lower than a little above the horizon while it passes
	local flat = ((pass - eye) * FLAT).Magnitude
	pass = Vector3.new(pass.X, math.max(pass.Y, eye.Y + flat * S.PassTilt), pass.Z)
	local body = dragon.Position + Vector3.yAxis * s.tall * 0.7
	local face = s.goal.Position + look * S.FaceFront * s.size + Vector3.yAxis * s.tall * S.FaceHeight
	local want = pass:Lerp(body, move):Lerp(face, close)

	local away = (dragon.Position - eye).Magnitude
	local fov = lens(S.PassFit * s.size, away, S.LongFov, S.PassFov)
	fov += (lens(S.WideFit * s.size, away, S.LongFov, S.WideFov) - fov) * move
	fov += (S.CloseFov - fov) * close
	local lag = S.PassLag + (S.WideLag - S.PassLag) * move
	local aim = s.aim
	if not aim then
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
	return { eye = eye, aim = aim :: Vector3, fov = s.fov, close = close }
end

return table.freeze(LandingShots)
