--!strict
-- Camera on the parapet (T-077). Distances in studs from the hips, which are about 3 above the stone. Times in seconds.
export type Shot = {
	Back: number, -- how far behind
	Up: number, -- above the hips
	Side: number, -- out over the shoulder (see Shoulder). Never past the clear space, see Clear
	Ahead: number, -- the point it looks at: this far along the path...
	Lift: number, -- ...and this far above (+) or below (-) the hips
	Fov: number,
}
export type Opening = Shot & {
	Hold: number, -- how long the angle stays
	Ease: number, -- how long it takes to slide into play
}

local function shot(back: number, up: number, side: number, ahead: number, lift: number, fov: number): Shot
	return table.freeze({ Back = back, Up = up, Side = side, Ahead = ahead, Lift = lift, Fov = fov })
end
local function opening(back: number, up: number, side: number, ahead: number, lift: number, fov: number, hold: number, ease: number): Opening
	return table.freeze({ Back = back, Up = up, Side = side, Ahead = ahead, Lift = lift, Fov = fov, Hold = hold, Ease = ease })
end

return table.freeze({
	Walk = shot(6.6, 2.0, 2.7, 3, -0.9, 62),
	Hover = shot(5.5, 1.7, 2.5, 2.6, -0.9, 60),
	Edge = shot(7.2, 1.0, 2.9, 5, -0.7, 68),
	Leap = shot(8.0, 0.4, 2.9, 5, -0.5, 74),
	Land = shot(6.8, 1.3, 2.7, 3, -1.0, 64),

	-- Which shoulder on each stretch: -1 left, 1 right. Right where there is a jump, so she stands clear of the ring.
	Shoulder = table.freeze({ -1, 1, 1, 1 }),

	-- One per stretch: high over the drop, low at the feet, long lens, far and wide.
	-- Shown the first time a stretch starts, not again after a fall.
	Openings = table.freeze({
		opening(8.5, 5.5, 1.7, 4, -2, 66, 0.9, 1.8),
		opening(5.6, -0.6, 1.8, 3, -0.4, 64, 0.9, 1.8),
		opening(9.5, 2.6, 1.8, 3, -0.6, 42, 0.9, 1.8),
		opening(10, 0.8, 1.8, 6, 0.4, 72, 0.9, 1.8),
	}),
	Enter = 0.9, -- from the normal camera
	Leave = 0.7, -- back to the normal camera
	LeavePitch = 0.22, -- radians down when the normal camera takes over

	-- Roughly how long the camera takes to reach a new shot.
	Smooth = table.freeze({ Set = 0.8, Reach = 0.8, Hover = 0.8, Plant = 0.8, Edge = 0.9, Leap = 0.5, Land = 0.9 }),
	Follow = 0.3, -- how softly it trails the body
	Turn = 1.0, -- ...and the bend of the path
	Roll = 0.05, RollTime = 0.6, -- radians at full tilt
	Breath = table.freeze({ Up = 0.09, Side = 0.07, UpEvery = 4.6, SideEvery = 7.3 }),

	-- Checkpoint stands keep 5 studs clear in the middle and scenery cannot be raycast,
	-- so the camera stays this close to the path there and may widen over the open beam.
	Clear = table.freeze({ Stand = 1.9, Open = 4, From = 0.6, Over = 3 }),
	MinZoom = 5, -- the character is see-through in first person
	Jump = 12, -- a move this big in one frame is a teleport: cut, do not glide
})
