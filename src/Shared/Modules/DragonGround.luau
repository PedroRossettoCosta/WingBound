--!strict
-- T-084. How a whole dragon stands, breathes, acts and takes the weight of a landing (48-bone skeleton). Owner: Kestrel.
-- FIRST STUB: only the interface is final. Turns are given as in DragonFlight.

local DragonActs = require(script.Parent:WaitForChild("DragonActs"))
local DragonFlight = require(script.Parent:WaitForChild("DragonFlight"))
local DragonGround = {}

export type Ground = {
	time: number, dt: number,
	act: DragonActs.Pose?, -- what DragonActs asks for now (crouch, landing, strikes, sleep ...), nil = idle
	landed: number, -- seconds since the touch-down, math.huge if it did not just land
	gaze: Vector3?, -- the point it looks at, measured from the root and turned with it (-Z ahead); nil = nothing special
}
export type State = { body: DragonFlight.Body }

function DragonGround.new(body: DragonFlight.Body): State
	return { body = body }
end

function DragonGround.pose(state: State, ground: Ground): { [string]: CFrame }
	return { Chest = CFrame.Angles(math.sin(ground.time * 1.8) * 0.02, 0, 0) }
end

return table.freeze(DragonGround)
