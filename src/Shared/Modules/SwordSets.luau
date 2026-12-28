--!strict
-- Character SwordStyle selects a cosmetic set. Server timing never changes:
-- windup and recovery come from Config.Attacks, a set only says which clip time is shown when.
-- To add a set: a clip in Shared/Mocap (tools/mocap/retarget.py) and one entry here.

export type Curve = { { number } } -- { fraction of the phase, clip seconds }; last wind = first rec = contact
export type Timing = { wind: Curve, rec: Curve }
export type SwordSet = {
	label: string,
	clip: string, -- Shared/Mocap module
	carry: string, -- how the sword is held outside the swings (CARRY in AnimController)
	timing: { Timing }, -- one per strike in the clip
	strikes: { number }, -- combo hit -> strike, one per hit of the light combo
	heavyStrike: number?, -- nil = same table as the lights (combo 0)
	finisherStrike: number?, -- nil = the procedural thrust
	chains: { [number]: boolean }, -- strikes that continue from the clip time where the previous one stopped
	clipFeet: boolean?, -- true = the clip's own steps, with quick extra steps when the body moves differently (Config.ClipFeet); nil = planted feet with procedural steps
	attackFade: number,
	chainFade: number,
}

local Config = require(script.Parent.Parent:WaitForChild("Config"))
local CHAIN = Config.Combat.LIGHT_ATTACK_CHAIN

local SwordSets = {}

SwordSets.order = { "Wild", "Handmade", "Weight", "Current" } -- the first usable set is the default
SwordSets.sets = {
	Current = {
		label = "Classic",
		clip = "TCSwordCombo",
		carry = "Side",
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
	-- Kestrel: cuts from recordings (T.C. Sword, Mixamo one-handed, Unreal punch); steps, hip height and turn limits by hand, near
	-- recorded speed. Built by tools/mocap/build_sword_mocap.py; clip seconds = game seconds from coil to end of cut.
	Mocap = {
		label = "Mocap",
		clip = "TCSwordMocap",
		carry = "Side",
		timing = {
			{ wind = { {0, 0.030}, {0.45, 0.400}, {1, 0.533} }, rec = { {0, 0.533}, {0.5, 0.700}, {1, 0.800} } },
			{ wind = { {0, 0.967}, {0.45, 1.117}, {1, 1.250} }, rec = { {0, 1.250}, {0.5, 1.417}, {1, 1.517} } },
			{ wind = { {0, 1.683}, {0.45, 1.833}, {1, 1.967} }, rec = { {0, 1.967}, {0.5, 2.133}, {1, 2.233} } },
			{ wind = { {0, 2.400}, {0.45, 2.550}, {1, 2.683} }, rec = { {0, 2.683}, {0.5, 2.850}, {1, 2.950} } },
			{ wind = { {0, 3.117}, {0.45, 3.267}, {1, 3.400} }, rec = { {0, 3.400}, {0.5, 3.567}, {1, 3.867} } },
			{ wind = { {0, 4.167}, {1, 4.800} }, rec = { {0, 4.800}, {0.4, 5.033}, {1, 5.450} } }, -- heavy: leaping overhead
		},
		strikes = { 1, 2, 3, 4, 5 },
		heavyStrike = 6,
		finisherStrike = 5,
		chains = { [2] = true, [3] = true, [4] = true, [5] = true },
		attackFade = 0.08,
		chainFade = 0.03,
		clipFeet = true,
	},
	-- Weight uses independent segments. Each starts at the preceding 50% cancel
	-- pose, leaving the second half of recovery free to return to guard.
	Weight = {
		label = "Heavy Guard",
		clip = "TCSwordWeight",
		carry = "Front",
		clipFeet = true,
		timing = {
			{ wind = { {0, 0}, {1, 0.5} }, rec = { {0, 0.5}, {0.5, 0.75}, {1, 1} } },
			{ wind = { {0, 1.25}, {1, 1.75} }, rec = { {0, 1.75}, {0.5, 2}, {1, 2.25} } },
			{ wind = { {0, 2.5}, {1, 3} }, rec = { {0, 3}, {0.5, 3.25}, {1, 3.5} } },
			{ wind = { {0, 3.75}, {1, 4.25} }, rec = { {0, 4.25}, {0.5, 4.5}, {1, 4.75} } },
			{ wind = { {0, 5}, {1, 5.5} }, rec = { {0, 5.5}, {0.5, 5.75}, {1, 6} } },
			{ wind = { {0, 6.25}, {1, 6.75} }, rec = { {0, 6.75}, {0.5, 7}, {1, 7.25} } },
		},
		strikes = { 1, 2, 3, 4, 5 },
		finisherStrike = 5,
		heavyStrike = 6,
		chains = {}, -- never interpolate across the unused return-to-guard frames
		attackFade = 0.065,
		chainFade = 0.05,
	},
	-- Keyed by hand (tools/blender/handmade_sword.py), our own work. 1 shoulder drop, 2 rip up, 3 full turn, 4 falling chop,
	-- 5 charge, 6 leaping two-handed overhead (heavy).
	Handmade = {
		label = "Duelist",
		clip = "SwordHandmade",
		carry = "Trail",
		timing = {
			{ wind = { {0, 0.15}, {0.42, 0.26}, {1, 0.40} }, rec = { {0, 0.40}, {0.5, 0.56}, {1, 0.76} } },
			{ wind = { {0, 0.90}, {0.42, 1.01}, {1, 1.15} }, rec = { {0, 1.15}, {0.5, 1.31}, {1, 1.51} } },
			{ wind = { {0, 1.65}, {0.42, 1.76}, {1, 1.90} }, rec = { {0, 1.90}, {0.5, 2.06}, {1, 2.26} } },
			{ wind = { {0, 2.40}, {0.55, 2.53}, {1, 2.65} }, rec = { {0, 2.65}, {0.5, 2.81}, {1, 3.01} } },
			{ wind = { {0, 3.15}, {0.48, 3.27}, {1, 3.40} }, rec = { {0, 3.40}, {0.35, 3.51}, {1, 3.70} } },
			{ wind = { {0, 4.47}, {0.76, 4.95}, {1, 5.10} }, rec = { {0, 5.10}, {1, 5.68} } },
		},
		strikes = { 1, 2, 3, 4, 5 },
		heavyStrike = 6,
		finisherStrike = 5,
		chains = { [2] = true, [3] = true, [4] = true, [5] = true },
		clipFeet = true, -- the steps are keyed for the 1.5 / 3 / 4 stud lunges
		attackFade = 0.12,
		chainFade = 0.05,
	},
	-- Kestrel: not fencing. Shoulder drop, rip up, full turn in the air, falling chop, low charge; heavy = leap. Hits 1 to 3 are one
	-- unbroken recording pushed further. Built by tools/mocap/build_sword_wild.py. Long coil, violent release, short hang.
	Wild = {
		label = "Tempest",
		clip = "TCSwordWild",
		carry = "Shoulder",
		timing = {
			{ wind = { {0, 0.050}, {0.60, 0.190}, {1, 0.300} }, rec = { {0, 0.300}, {0.5, 0.460}, {1, 0.560} } },
			{ wind = { {0, 0.720}, {0.45, 0.860}, {1, 0.983} }, rec = { {0, 0.983}, {0.5, 1.140}, {1, 1.240} } },
			{ wind = { {0, 1.420}, {0.07, 1.500}, {1, 2.000} }, rec = { {0, 2.000}, {0.5, 2.160}, {1, 2.260} } },
			{ wind = { {0, 2.560}, {0.07, 2.565}, {0.42, 2.680}, {0.72, 2.790}, {1, 2.917} }, rec = { {0, 2.917}, {0.5, 3.080}, {1, 3.180} } },
			{ wind = { {0, 3.400}, {0.32, 3.500}, {0.62, 3.590}, {1, 3.733} }, rec = { {0, 3.733}, {0.5, 3.950}, {1, 4.250} } },
			{ wind = { {0, 4.750}, {1, 5.383} }, rec = { {0, 5.383}, {0.27, 5.540}, {1, 5.960} } }, -- heavy: Dragon drop
		},
		strikes = { 1, 2, 3, 4, 5 },
		heavyStrike = 6,
		finisherStrike = 5,
		chains = { [2] = true, [3] = true, [4] = true, [5] = true },
		attackFade = 0.10,
		chainFade = 0.03,
		clipFeet = true,
	},
} :: { [string]: SwordSet }

-- What is wrong with a set, or nil. A bad set would raise an error on every animation frame.
local function problem(set: SwordSet): string?
	if #set.strikes ~= CHAIN then
		return `strikes needs {CHAIN} entries, it has {#set.strikes}`
	end
	local used = table.clone(set.strikes)
	if set.heavyStrike then table.insert(used, set.heavyStrike) end
	if set.finisherStrike then table.insert(used, set.finisherStrike) end
	for _, strike in used do
		if not set.timing[strike] then
			return `strike {strike} has no timing entry`
		end
	end
	for i, timing in set.timing do
		for name, curve in { wind = timing.wind, rec = timing.rec } do
			if #curve < 2 or curve[1][1] ~= 0 or curve[#curve][1] ~= 1 then
				return `timing {i} {name} must run from fraction 0 to 1`
			end
			for k, key in curve do
				if #key ~= 2 or (k > 1 and key[1] <= curve[k - 1][1]) then
					return `timing {i} {name} key {k} must be \{ fraction, seconds } with rising fractions`
				end
			end
		end
		if timing.wind[#timing.wind][2] ~= timing.rec[1][2] then
			return `timing {i}: the last wind key and the first rec key must be the same clip second (contact)`
		end
	end
	return nil
end

-- Checked once at load: a bad or unknown set is reported and left out.
local usable: { string } = {}
for _, name in SwordSets.order do
	local set = SwordSets.sets[name]
	local why = if set then problem(set) else "not in SwordSets.sets"
	if why then
		warn(`[SwordSets] {name} left out: {why}`)
		if name ~= "Current" then SwordSets.sets[name] = nil end
	else
		table.insert(usable, name)
	end
end
SwordSets.order = usable

function SwordSets.current(character: Model?): SwordSet
	local name = character and character:GetAttribute("SwordStyle")
	return (type(name) == "string" and table.find(SwordSets.order, name) and SwordSets.sets[name]) or SwordSets.sets[SwordSets.order[1]] or SwordSets.sets.Current
end

-- NPC light counters keep counting up and heavies send combo 0, so wrap them onto the table.
function SwordSets.strikeFor(set: SwordSet, attackName: string?, combo: number?): number
	if set.heavyStrike and attackName and string.find(attackName, "Heavy") then
		return set.heavyStrike
	end
	if set.finisherStrike and attackName == "PlayerLight" and combo == CHAIN then
		return set.finisherStrike
	end
	return set.strikes[((combo or 1) - 1) % #set.strikes + 1]
end

return SwordSets
