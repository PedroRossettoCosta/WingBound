--!strict
-- Sword styles to compare in Studio. Each set is one complete light combo plus heavy.
-- workspace attribute "SwordSet" picks one (P in Studio, TestController). Server timing never changes:
-- windup and recovery come from Config.Attacks, a set only says which clip time is shown when.
-- To add a set: a clip in Shared/Mocap (tools/mocap/retarget.py) and one entry here.

export type Curve = { { number } } -- { fraction of the phase, clip seconds }; last wind = first rec = contact
export type Timing = { wind: Curve, rec: Curve }
export type SwordSet = {
	label: string,
	clip: string, -- Shared/Mocap module
	timing: { Timing }, -- one per strike in the clip
	strikes: { number }, -- combo hit -> strike
	heavyStrike: number?, -- nil = same table as the lights (combo 0)
	finisherStrike: number?, -- nil = the procedural thrust
	chains: { [number]: boolean }, -- strikes that continue from the clip time where the previous one stopped
	attackFade: number,
	chainFade: number,
}

local SwordSets = {}

SwordSets.order = { "Current" }
SwordSets.sets = {
	Current = {
		label = "Current",
		clip = "TCSwordCombo",
		timing = {
			{ wind = { {0, 0.47}, {0.70, 0.64}, {1, 0.77} }, rec = { {0, 0.77}, {0.15, 0.80}, {0.5, 1.07}, {1, 1.25} } },
			{ wind = { {0, 1.25}, {0.60, 1.40}, {1, 1.58} }, rec = { {0, 1.58}, {0.15, 1.61}, {0.5, 1.97}, {1, 2.15} } },
			{ wind = { {0, 2.15}, {0.60, 2.33}, {1, 2.52} }, rec = { {0, 2.52}, {0.15, 2.55}, {0.5, 2.90}, {1, 3.30} } },
			{ wind = { {0, 3.45}, {0.60, 3.82}, {1, 4.03} }, rec = { {0, 4.03}, {0.15, 4.06}, {0.5, 4.35}, {1, 4.90} } },
		},
		strikes = { 1, 2, 3, 4, 2 },
		chains = { [2] = true, [3] = true },
		attackFade = 0.12,
		chainFade = 0.05,
	},
} :: { [string]: SwordSet }

function SwordSets.current(): SwordSet
	local name = workspace:GetAttribute("SwordSet")
	return (type(name) == "string" and SwordSets.sets[name]) or SwordSets.sets.Current
end

-- NPC light counters keep counting up and heavies send combo 0, so wrap them onto the table.
function SwordSets.strikeFor(set: SwordSet, attackName: string?, combo: number?): number
	if set.heavyStrike and attackName and string.find(attackName, "Heavy") then
		return set.heavyStrike
	end
	if set.finisherStrike and attackName == "PlayerLight" and combo == #set.strikes then
		return set.finisherStrike
	end
	return set.strikes[((combo or 1) - 1) % #set.strikes + 1]
end

return SwordSets
