--!strict
-- Smooth playback of a ride the server simulates. The server sends (its own flight time, position, yaw) a few dozen
-- times per second; every client replays that path slightly late, so between two messages there is always a next
-- point to move toward. Uses no Roblox services: feed it with push() and read one CFrame per rendered frame.

local ConfigDragon = require(script.Parent.Parent:WaitForChild("ConfigDragon"))
local C = ConfigDragon.Playback

type Sample = { t: number, pos: Vector3, yaw: number }
export type Track = {
	samples: { Sample },
	since: number, -- seconds since the newest sample arrived
	play: number?, -- flight time shown right now
}

local RideTrack = {}

function RideTrack.new(): Track
	return { samples = {}, since = 0, play = nil }
end

function RideTrack.push(track: Track, t: number, pos: Vector3, yaw: number)
	local samples = track.samples
	local last = samples[#samples]
	if last and t <= last.t then
		return -- unreliable messages can arrive late or twice
	end
	table.insert(samples, { t = t, pos = pos, yaw = yaw })
	track.since = 0
	if #samples > C.Samples then
		table.remove(samples, 1)
	end
end

local function between(a: Sample, b: Sample, t: number): CFrame
	local u = (t - a.t) / (b.t - a.t) -- above 1 = a short guess past the newest sample
	local turn = math.atan2(math.sin(b.yaw - a.yaw), math.cos(b.yaw - a.yaw))
	return CFrame.new(a.pos + (b.pos - a.pos) * u) * CFrame.Angles(0, a.yaw + turn * u, 0)
end

-- Moves playback on by dt and returns where the ride is shown. nil until the first message.
function RideTrack.sample(track: Track, dt: number): CFrame?
	local samples = track.samples
	local last = samples[#samples]
	if not last then
		return nil
	end
	track.since += dt
	local goal = last.t + math.min(track.since, C.Delay) - C.Delay
	local play = track.play
	if not play or math.abs(goal - play) > C.Snap then
		play = goal
	else
		-- run a touch faster or slower instead of jumping when messages come early or late
		play += dt * (1 + math.clamp((goal - play) * C.Catch, -C.MaxCatch, C.MaxCatch))
	end
	local now = math.min(play :: number, last.t + C.Guess)
	track.play = now
	for i = #samples - 1, 1, -1 do
		if now >= samples[i].t then
			return between(samples[i], samples[i + 1], now)
		end
	end
	return CFrame.new(samples[1].pos) * CFrame.Angles(0, samples[1].yaw, 0)
end

return table.freeze(RideTrack)
