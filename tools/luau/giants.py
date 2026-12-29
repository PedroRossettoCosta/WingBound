"""T-095. A TEST COPY of the game's dragon files in which one dragon is a giant. Nothing here goes into the game.

    d = test_dragon_motion.load("standin_Red.glb@6.68")      # a number after the @ = DragonScale of a giant
The real ConfigDragon, LandingPath and DragonFlight are still made for dragons of size 0.85 to 1.24. So here
- ConfigDragon has the giant's size and its longer crouch,
- the flight and the path are today's, enlarged: `grow` times as far, `slow` (its root) times as long.
Every replaced text is checked: if the game's file changes, this stops instead of testing something else.
"""
import math
import os
import re
import tempfile

SMALL = 1.08  # the size today's motion was made and judged on (Red)

FLIGHT = """
-- test copy: today's flight, enlarged
local small = DragonFlight.new
local fly = DragonFlight.pose
local Grown = table.clone(DragonFlight)
function Grown.new(body)
	local grow = body.grow or (if body.size > ConfigDragon.GiantFrom then body.size / SMALL else 1)
	if grow == 1 then return small(body) end
	if not body.grow then
		local at = {}
		for name, place in body.at do at[name] = place / grow end
		body = { id = body.id, size = SMALL, at = at, grow = grow }
	end
	return small(body)
end
function Grown.pose(state, air)
	local grow = state.body.grow
	if not grow then return fly(state, air) end
	local slow = math.sqrt(grow)
	local fresh = state.soft.brake == nil
	local turns = fly(state, {
		time = air.time / slow, dt = air.dt / slow, since = air.since / slow, left = air.left / slow,
		velocity = air.velocity / slow, speed = air.speed / slow, climb = air.climb / slow, turn = air.turn * slow, push = air.push,
		yaw = air.yaw, pitch = air.pitch, roll = air.roll, gaze = if air.gaze then air.gaze / grow else nil,
	})
	-- the ground pose has struck the wings down with the push: the flight goes on from there
	if fresh and air.since < 0.3 then state.phase = TAU * FLY.DownShare * 0.7 end
	-- the Lead Animator's rule, seconds a beat: 2.5 at 3.69, 3.4 at 6.68, 3.8 at 8.3; the first beats are quicker
	state.hz = slow / (1.274 * (grow * SMALL) ^ 0.516) * (1 + 0.4 * math.exp(-air.since / slow / 1.2))
	local out = {}
	for name, turn in turns do out[name] = turn.Rotation + turn.Position * grow end
	return out
end
return table.freeze(Grown)
"""


def swap(text, old, new, count=1):
    assert text.count(old) == count, "the game's file has changed, giants.py must follow: %r" % old[:70]
    return text.replace(old, new)


def files(real, name, size):
    """real: test_dragon_motion.FILES. Returns the same with test copies, how many times larger, how many times slower."""
    grow = size / SMALL
    slow = math.sqrt(grow)
    to = tempfile.mkdtemp(prefix="giants_")
    out = dict(real)

    def copy(module, change):
        text = change(open(real[module], encoding="utf-8", newline="").read().replace("\r\n", "\n"))
        out[module] = os.path.join(to, module + ".luau")
        open(out[module], "w", encoding="utf-8", newline="\n").write(text)

    def config(text):
        text, n = re.subn(r'(id = "%s", size = )[\d.]+' % name, r"\g<1>%g" % size, text)
        assert n == 1
        # a giant that sinks as fast as a small dragon would hang above the ground for ever: the same enlargement
        text = swap(text, "\tClimb = 18,", "\tClimb = %.4f," % (18 * slow))
        text, n = re.subn(r"(\tClimbEase = )([\d.]+)", lambda m: "%s%.5f" % (m[1], float(m[2]) / slow), text)
        assert n == 1
        return swap(text, "Crouch = 0.8, LeapTurn", "Crouch = %.4f, LeapTurn" % (0.8 * slow))
    copy("ConfigDragon", config)
    def flight(t):  # the height above the ground, seen from the enlarged flight
        t = swap(t, "local function riddenHeight(left: number): number\n", "local realHeight\nlocal function riddenHeight(left: number): number\n\tif true then return realHeight(left * %.6f) / %.6f end\n" % (slow, grow))
        at = t.index("local function riddenHeight")
        real = t[at:t.index("\nend\n", at) + 5].replace("local function riddenHeight(left: number): number\n\tif true then return realHeight(left * %.6f) / %.6f end\n" % (slow, grow), "realHeight = function(left: number): number\n")
        at = t.index("\nend\n", at) + 5
        return t[:at] + real + t[at:]
    copy("DragonFlight", lambda t: swap(flight(t), "return table.freeze(DragonFlight)", FLIGHT.replace("SMALL", str(SMALL))))
    return out, grow, slow
