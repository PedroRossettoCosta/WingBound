--!strict
-- What a dragon does with its body when the server gives it an Act. Numbers only: DragonRig turns them into joints.
-- Model attributes: Act (name), ActAt (server time of the HIT), ActFor (seconds of windup before it),
-- ActHold (seconds of ActFor in which a held strike stands still at its peak; missing or 0 = none).
-- Land = the touch-down after a flight; a take-off crouch comes from DragonActs.crouch.
-- Strikes play around ActAt and end in the idle by themselves; Sleep, Watch and Bow last until Act changes.
-- Unknown or empty Act = idle.

local DragonActs = {}

DragonActs.WINDUP = 1.2 -- if ActFor is missing
DragonActs.HOLD = 0.35 -- the held pose starts this long before the hit
DragonActs.RECOVER = 0.5
DragonActs.TENSION = 2.2 -- how much a held strike trembles just before it leaves

-- Angles in degrees, lengths as a share of the hip height. Everything not named is 0 (chest: 1).
--   pitch (+ front up), yaw (+ left), roll (+ right side up), drop, fwd: the body, turning on its hind feet
--   neck, neckYaw, head, headYaw, jaw: + is up / left / open.  low 0..1: head brought down to height lowAt, "head" is then level-based
--   wings 0..1: how much the wings go to wingUp (above the horizon) and wingBack (swept back)
--   tail (+ down), tailCurl (sideways per segment).  tailLow 0..1: tail tip brought near the ground
--   claw 0..1: right front leg goes to clawUp (0 hangs down, 90 straight ahead) and clawOut (to its side); tuck: the other one
--   still 0..1: how much of the idle sway stops.  shake: trembling.  steps: feet shuffle.  chest: size of the ribcage
--   pawUp, pawOn, pawTip (giants): the right front foot leaves its place, this far up and forward, toes hanging by pawTip degrees
--   open 0..1: how far the wings unfold at most (48-bone skeleton only, DragonGround)
export type Pose = { [string]: number }
export type Key = { at: number | string, pose: Pose }

local NEUTRAL: Pose = {
	pitch = 0, yaw = 0, roll = 0, drop = 0, fwd = 0,
	neck = 0, neckYaw = 0, head = 0, headYaw = 0, jaw = 0, low = 0, lowAt = 0.4,
	wings = 0, wingUp = 15, wingBack = 0, tail = 0, tailCurl = 0, tailLow = 0,
	claw = 0, clawUp = 90, clawOut = 0, tuck = 0, still = 0, shake = 0, steps = 0, chest = 1, open = 1,
	pawUp = 0, pawOn = 0, pawTip = 0,
}

-- "coil" = held pose begins, "go" = the strike leaves, 0 = hit. Numbers are seconds after the hit.
local STRIKES: { [string]: { strike: number, keys: { Key } } } = {
	Swipe = {
		strike = 0.11,
		keys = {
			{ at = "coil", pose = { pitch = 36, roll = 9, fwd = -0.1, neck = -18, head = -14, claw = 1, clawUp = 145, clawOut = 42, tuck = 50, wings = 1, wingUp = 48, wingBack = -8, tailLow = 0.8, still = 0.9 } },
			{ at = "go", pose = { pitch = 41, roll = 13, fwd = -0.15, neck = -20, head = -16, claw = 1, clawUp = 158, clawOut = 50, tuck = 60, wings = 1, wingUp = 58, wingBack = -4, tailLow = 0.8, still = 1, shake = 0.4 } },
			{ at = 0, pose = { pitch = -13, roll = -8, fwd = 0.4, low = 0.7, lowAt = 0.8, head = -6, claw = 1, clawUp = 47, wings = 1, wingUp = -12, wingBack = 22, tail = -18, still = 1 } },
			{ at = 0.14, pose = { pitch = -15, roll = -9, fwd = 0.42, low = 0.7, lowAt = 0.7, head = -10, claw = 1, clawUp = 46, wings = 1, wingUp = -16, wingBack = 26, tail = -8, still = 1 } },
		},
	},
	Land = { -- ActAt = the feet touch: the legs give way under the weight, then it stands up
		strike = 0.1,
		keys = {
			{ at = 0, pose = { drop = 0.15, neck = 6, wings = 0.6, wingUp = 48, still = 0.8 } },
			{ at = 0.16, pose = { pitch = -7, drop = 0.75, low = 0.35, lowAt = 1.3, wings = 1, wingUp = 56, wingBack = -6, tailLow = 0.5, still = 1 } },
			{ at = 0.55, pose = { pitch = 2, drop = 0.1, neck = 4, wings = 1, wingUp = 36, wingBack = 34, still = 0.8 } },
		},
	},
	Sweep = { -- shows its side, tail cocked away, then spins the tail through the front from its left to its right (as the trial's tail bar) and on round
		strike = 0.17,
		keys = {
			{ at = "coil", pose = { yaw = -88, drop = 0.12, neckYaw = 42, headYaw = 40, neck = 8, tailLow = 0.9, tailCurl = 20, wings = 1, wingUp = 30, wingBack = 10, still = 0.8, steps = 1 } },
			{ at = "go", pose = { yaw = -80, drop = 0.17, neckYaw = 44, headYaw = 42, neck = 6, tailLow = 0.9, tailCurl = 26, wings = 1, wingUp = 34, wingBack = 5, still = 1, shake = 0.3 } },
			{ at = 0, pose = { yaw = -180, drop = 0.2, roll = 8, neckYaw = 10, low = 0.4, lowAt = 1, tailLow = 1, tailCurl = 0, wings = 1, wingUp = 8, wingBack = 30, still = 1 } },
			{ at = 0.13, pose = { yaw = -238, drop = 0.16, roll = 6, neckYaw = -30, headYaw = -25, tailLow = 0.9, tailCurl = -16, wings = 1, wingUp = 12, wingBack = 30, still = 1, steps = 1 } },
			{ at = 0.5, pose = { yaw = -360 } },
		},
	},
	Breath = {
		strike = 0.14,
		keys = {
			{ at = "coil", pose = { pitch = 14, fwd = -0.15, neck = 40, head = -22, chest = 1.25, wings = 1, wingUp = 42, wingBack = 8, tailLow = 0.6, still = 0.8 } },
			{ at = "go", pose = { pitch = 17, fwd = -0.2, neck = 47, head = -24, chest = 1.32, wings = 1, wingUp = 50, wingBack = 4, tailLow = 0.6, still = 1, shake = 0.6 } },
			{ at = 0, pose = { pitch = -13, fwd = 0.3, drop = 0.1, low = 1, lowAt = 0.62, head = -4, jaw = 38, wings = 1, wingUp = 20, wingBack = 38, still = 1, shake = 1 } },
			{ at = 0.4, pose = { pitch = -13, fwd = 0.3, drop = 0.1, low = 1, lowAt = 0.62, neckYaw = 11, head = -4, jaw = 38, wings = 1, wingUp = 22, wingBack = 38, still = 1, shake = 1 } },
			{ at = 0.85, pose = { pitch = -13, fwd = 0.3, drop = 0.1, low = 1, lowAt = 0.62, neckYaw = -11, head = -4, jaw = 38, wings = 1, wingUp = 22, wingBack = 38, still = 1, shake = 1 } },
			{ at = 1.2, pose = { pitch = -11, fwd = 0.25, drop = 0.1, low = 1, lowAt = 0.66, head = -4, jaw = 32, wings = 1, wingUp = 18, wingBack = 36, still = 1, shake = 0.5 } },
		},
	},
	Roar = {
		strike = 0.16,
		keys = {
			{ at = "coil", pose = { pitch = -9, drop = 0.15, low = 0.6, lowAt = 0.8, head = -12, chest = 1.12, wings = 1, open = 0.6, wingUp = -8, wingBack = 48, tailLow = 0.5, still = 0.8 } },
			{ at = "go", pose = { pitch = -12, drop = 0.2, low = 0.7, lowAt = 0.7, head = -16, chest = 1.18, wings = 1, open = 0.6, wingUp = -12, wingBack = 56, tailLow = 0.5, still = 1 } },
			{ at = 0, pose = { pitch = 17, neck = 34, head = 16, jaw = 42, wings = 1, open = 0.6, wingUp = 38, wingBack = -14, tail = -10, still = 1, shake = 1 } },
			{ at = 1.1, pose = { pitch = 15, neck = 36, head = 18, jaw = 38, wings = 1, open = 0.6, wingUp = 32, wingBack = -10, tail = -6, still = 1, shake = 0.8 } },
		},
	},
}

-- A giant (ConfigDragon.GiantFrom) keeps three feet on the ground and its neck low: it lifts one paw beside the player's ring,
-- leans on the other legs and brings the paw down ahead. Slower than a small dragon, but the hit is still the fastest part.
DragonActs.GIANT_HOLD = 0.7
DragonActs.GIANT_RECOVER = 0.9
local GIANT_STRIKES: { [string]: { strike: number, keys: { Key } } } = {
	Swipe = {
		strike = 0.3,
		keys = {
			{ at = "coil", pose = { pitch = 7, roll = 4, drop = 0.14, fwd = -0.1, neck = -10, head = -4, pawUp = 0.62, pawOn = 0.46, pawTip = 28, wings = 1, open = 0.45, wingUp = 52, tailLow = 0.4, still = 0.9 } },
			{ at = "go", pose = { pitch = 10, roll = 6, drop = 0.16, fwd = -0.14, neck = -13, head = -6, pawUp = 0.78, pawOn = 0.54, pawTip = 34, wings = 1, open = 0.5, wingUp = 58, tailLow = 0.4, still = 1, shake = 0.3 } },
			{ at = 0, pose = { pitch = -8, roll = -3, drop = 0.36, fwd = 0.34, neck = -8, head = -4, pawUp = 0, pawOn = 0.8, wings = 1, open = 0.4, wingUp = 50, tailLow = 0.2, still = 1 } },
			{ at = 0.3, pose = { pitch = -9, roll = -3, drop = 0.44, fwd = 0.36, neck = -10, head = -6, pawUp = 0, pawOn = 0.8, wings = 1, open = 0.4, wingUp = 46, tailLow = 0.2, still = 1 } },
			{ at = 0.75, pose = { pitch = -1, drop = 0.18, fwd = 0.08, neck = -4, pawUp = 0.16, pawOn = 0.32, pawTip = 16, wings = 1, open = 0.3, wingUp = 48, still = 0.8 } },
		},
	},
}

local LASTING: { [string]: { fade: number, pose: Pose } } = {
	Sleep = { fade = 1, pose = { drop = 1, low = 1, lowAt = 0.24, neckYaw = 16, headYaw = 14, wings = 1, wingUp = -8, wingBack = 76, tailLow = 1, tailCurl = 24, still = 0.85 } },
	Watch = { fade = 0.5, pose = { pitch = 5, neck = 20, head = -8, wings = 1, wingUp = 6, wingBack = 42, still = 0.6 } },
	Bow = { fade = 0.8, pose = { pitch = -21, drop = 0.1, low = 1, lowAt = 0.3, head = -14, wings = 1, wingUp = -14, wingBack = 58, tail = 14, still = 0.8 } },
}

local function mix(a: Pose, b: Pose, k: number): Pose
	local out: Pose = {}
	for name, rest in NEUTRAL do
		local x = a[name] or rest
		local y = b[name] or rest
		out[name] = x + (y - x) * k
	end
	return out
end

local function smooth(k: number): number
	return k * k * (3 - 2 * k)
end

local function strikePose(name: string, t: number, windup: number, held: number, giant: boolean): Pose?
	local own = if giant then GIANT_STRIKES[name] else nil
	local act = own or STRIKES[name]
	local keys = act.keys
	local last = keys[#keys].at :: number
	local finish = if (keys[#keys].pose.still or 0) > 0 then last + (if own then DragonActs.GIANT_RECOVER else DragonActs.RECOVER) else last
	if t <= -windup or t >= finish then
		return nil
	end
	-- a very short windup keeps the order: windup, hold, strike
	held = math.clamp(held, 0, windup * 0.8)
	local hold = math.min(if own then DragonActs.GIANT_HOLD else DragonActs.HOLD, (windup - held) * 0.45)
	local strike = math.min(act.strike, hold * 0.5)
	hold += held -- the peak comes sooner and lasts longer; the strike itself stays as fast
	local function when(at: number | string): number
		return if at == "coil" then -hold elseif at == "go" then -strike else at :: number
	end
	local from, fromAt = NEUTRAL, -windup
	for _, key in keys do
		local at = when(key.at)
		if t < at then
			local k = (t - fromAt) / (at - fromAt)
			if key.at == 0 then
				k = k * k -- the strike speeds up into the hit
			elseif key.at ~= "go" then
				k = smooth(k)
			end
			local pose = mix(from, key.pose, k)
			if held > 0 and key.at == "go" then pose.shake += DragonActs.TENSION * k * k end
			return pose
		end
		from, fromAt = key.pose, at
	end
	return mix(from, NEUTRAL, smooth((t - fromAt) / (finish - fromAt)))
end

local function lastingPose(name: string, time: number): Pose
	local pose = mix(NEUTRAL, LASTING[name].pose, 1) -- a full pose of its own
	if name == "Watch" then -- looks to one side, stays there a moment, then to the other
		local look = math.clamp(math.sin(time * 1.1) * 1.7, -1, 1)
		look = math.sin(look * math.pi / 2)
		pose.neckYaw = look * 30
		pose.headYaw = look * 24
		pose.neck += math.sin(time * 0.7) * 5
	elseif name == "Sleep" then
		pose.chest = 1.04 + math.sin(time * 1.3) * 0.05
	end
	return pose
end

-- Before the leap: it sinks onto its legs with the wings going up, then the hind legs push. k = 0..1
local CROUCH: Pose = { pitch = 4, drop = 0.72, fwd = -0.12, neck = -22, head = 12, wings = 1, wingUp = 72, wingBack = 4, tailLow = 0.4, still = 1 }
local PUSH: Pose = { pitch = 24, drop = 0.1, fwd = 0.2, neck = -30, head = 8, wings = 1, wingUp = 80, tailLow = 1, still = 1 }

function DragonActs.crouch(state: State, time: number, k: number): Pose
	local pose = if k < 0.72 then mix(NEUTRAL, CROUCH, smooth(k / 0.72)) else mix(CROUCH, PUSH, ((k - 0.72) / 0.28) ^ 2)
	state.key, state.shown, state.from, state.since = "Crouch", pose, nil, time
	pose = table.clone(pose)
	pose.leap = k -- DragonGround plays the whole take-off by its own clock
	return pose
end

export type State = { key: string, shown: Pose?, from: Pose?, since: number, fade: number }

function DragonActs.newState(): State
	return { key = "", shown = nil, from = nil, since = -math.huge, fade = 0 }
end

-- The pose to show now, or nil for the plain idle. `state` remembers what was shown, so a change of Act never pops.
function DragonActs.sample(state: State, act: string, at: number?, windup: number?, time: number, held: number?, giant: boolean?): Pose?
	local strike = STRIKES[act] ~= nil and at ~= nil
	local length = math.max(windup or DragonActs.WINDUP, 0.1)
	local key = if strike then act .. tostring(at) elseif LASTING[act] then act else ""
	if key ~= state.key then
		local shown = state.shown
		if shown then
			shown = table.clone(shown)
			shown.yaw = (shown.yaw + 180) % 360 - 180 -- never unwinds a full spin
		end
		-- the first sight of a dragon that already sleeps shows it asleep, not lying down
		state.from = if state.since == -math.huge then nil else shown or NEUTRAL
		state.fade = if strike then math.min(0.25, length * 0.3) elseif LASTING[act] then LASTING[act].fade else 0.5
		state.since = time
		state.key = key
	elseif state.since == -math.huge then
		state.since = time
	end
	local pose: Pose? = nil
	if strike then
		pose = strikePose(act, time - at :: number, length, held or 0, giant == true)
	elseif key ~= "" then
		pose = lastingPose(act, time)
	end
	local from = state.from
	if from then
		local k = (time - state.since) / state.fade
		if k < 0 or k >= 1 then
			state.from = nil
		else
			pose = mix(from, pose or NEUTRAL, smooth(k))
		end
	end
	state.shown = pose
	if pose and strike and act == "Roar" then
		pose = table.clone(pose)
		pose.roarAt = time - at :: number -- seconds after the hit: DragonGround plays the roar by its own clock
	end
	return pose
end

return table.freeze(DragonActs)
