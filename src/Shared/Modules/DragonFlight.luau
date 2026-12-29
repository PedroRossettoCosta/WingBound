--!strict
-- T-084. How a whole dragon moves in the air, wild or ridden (48-bone skeleton, docs/dragon-v3-plan.md). Owner: Rook.
-- FIRST STUB: only the interface is final. DragonRig measures the flight, this module answers with joint turns.
--
-- A turn is given around the dragon's own axes (X right, Y up, -Z forward), on top of the RESTING pose, in the frame
-- of the joint before it. L and R are the dragon's own left and right. Leave out what stays at rest.

local DragonFlight = {}

export type Body = {
	id: string, -- "Red", ...
	size: number, -- DragonScale: about 0.85 to 1.24
	at: { [string]: Vector3 }, -- resting place of every joint, measured from the root on the ground between the feet
}
export type Air = {
	time: number, dt: number,
	since: number, -- seconds since it left the ground
	left: number, -- seconds until the touch-down, math.huge when nobody knows
	velocity: Vector3, -- of the root in the world, smoothed, studs per second
	speed: number, climb: number, -- length of it, and its upward part
	turn: number, -- radians per second, + = to its left
	push: number, -- how fast the speed grows, studs per second per second
	yaw: number, pitch: number, roll: number, -- how the root itself is turned now (+ nose up, + right side up)
}
export type State = { body: Body, beats: number }

function DragonFlight.new(body: Body): State
	return { body = body, beats = 0 } -- beats: wing beats so far, for the sound; add your own fields
end

function DragonFlight.pose(state: State, air: Air): { [string]: CFrame }
	local up = math.sin(air.time * 4.2) * 0.5
	state.beats = air.time * 4.2 / (2 * math.pi)
	return { WingL_Shoulder = CFrame.Angles(0, 0, -up), WingR_Shoulder = CFrame.Angles(0, 0, up) }
end

return table.freeze(DragonFlight)
