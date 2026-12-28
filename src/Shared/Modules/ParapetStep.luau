--!strict
-- Shared, serializable step state. Camera:update(dt, rootCFrame, state)
-- reads this data. AnimController reads the four character attributes.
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
}

function Step.new(span: number): State
	return {
		span = span, step = 1, pose = "Set", phase = 0,
		balance = 0, lean = 0, distance = 0, height = 0,
		gust = 0, pushing = false, wet = false,
	}
end

return Step
