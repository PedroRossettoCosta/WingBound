--!strict
-- Real (AI-generated, mocap-style) animation clips for combat, with the timing points measured from each
-- KeyframeSequence (hand speed): start = motion begins, strike = fastest point (the hit), finish = motion settles.
-- AnimController plays these as AnimationTracks and drives TimePosition from the SERVER clock:
--   windup:   start -> strike over the attack's windup   (strike lands exactly when the server resolves the hit)
--   recovery: strike -> finish over the attack's recovery
-- Asset list + how they were made: docs/animations.md

export type Clip = {
	id: string,
	start: number,
	strike: number,
	finish: number,
	priority: Enum.AnimationPriority?,
	looped: boolean?,
	hold: number?, -- for held poses (block): time position to freeze on
}

local A = Enum.AnimationPriority

local AnimClips: { [string]: Clip } = {
	Light1 = { id = "rbxassetid://131712132702794", start = 0.10, strike = 0.60, finish = 1.30 },
	Light2 = { id = "rbxassetid://77256432964574", start = 0.40, strike = 0.97, finish = 1.80 },
	Light3 = { id = "rbxassetid://120604969593441", start = 0.37, strike = 1.07, finish = 1.60 },
	Light4 = { id = "rbxassetid://99374638342931", start = 0.60, strike = 1.03, finish = 1.93 },
	Light5 = { id = "rbxassetid://96388577475392", start = 0.75, strike = 1.27, finish = 2.40 },
	Heavy = { id = "rbxassetid://137251109210641", start = 0.03, strike = 0.90, finish = 2.20 },
	Sweep = { id = "rbxassetid://100227644572918", start = 0.47, strike = 0.90, finish = 1.70 },
	-- Upright relaxed idle (the first idle, rbxassetid://81510158789649, crouched far too low).
	Idle = { id = "rbxassetid://76167857610056", start = 0, strike = 0, finish = 5.97, priority = A.Action, looped = true },
	Block = { id = "rbxassetid://92712596256083", start = 0.73, strike = 1.23, finish = 2.23, priority = A.Action3, hold = 1.7 },
	Parry = { id = "rbxassetid://91016659451236", start = 0.03, strike = 0.27, finish = 0.7 },
	Hit = { id = "rbxassetid://111195016766794", start = 0.80, strike = 0.93, finish = 1.6 },
	Dash = { id = "rbxassetid://120514665486725", start = 0.03, strike = 0.13, finish = 0.6 },
}

-- Which clip each server attack uses (light follows the combo step; NPC lights cycle 1-4).
function AnimClips.forAttack(attackName: string, combo: number?): string
	if attackName == "PlayerLight" then
		return "Light" .. math.clamp(combo or 1, 1, 5)
	elseif attackName == "PlayerHeavy" or attackName == "NpcHeavy" then
		return "Heavy"
	elseif attackName == "NpcSweep" then
		return "Sweep"
	end
	return "Light" .. (((combo or 1) - 1) % 4 + 1)
end

return AnimClips :: any
