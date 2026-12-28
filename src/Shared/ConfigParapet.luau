--!strict
return table.freeze({
	Bend = {0.75, -1, 1.5, -1.25},
	StepLength = 1.6, SetTime = 0.2, ReachTime = 0.48, PlantTime = 0.42, ReachShare = 0.22,
	CleanLimit = 4, CleanSpeed = 0.02, CleanCalm = 0.012,
	LongHover = 0.55, Shaky = 1.12, NearFall = 0.82, FallGrace = 0.45,
	EaseAfter = 2, EaseStep = 0.1, EaseMin = 0.6, EaseWindow = 0.1, EaseWindowMax = 1.0,
	-- Total unopposed Reach displacement. Sign and magnitude vary per step.
	Tip = {0.92, 0.98, 1.04, 1.10}, TipMin = 0.92, TipMax = 1.08, SameSideLimit = 2,
	Danger = 0.65, Safe = 0.45, AudioCooldown = 0.6,
	Drift = 0.48, Correction = 3.2, Response = 12,
	WetTip = 1.08, WetResponse = 8, SlideChance = 0.3, SlideDistance = 0.12,
	EntryWidth = 1.2, EntryDepth = 1.6, EntryHeight = 6, ExitInset = 1.5,
	FallSide = 7, FallDown = 8, FallOffset = 1.8, FallClearance = 1.25,
	MaxStep = 1/60, MaxFrame = 0.1, InputInterval = 1/30, InputTimeout = 0.5, ReplicateInterval = 1/20,
	Warning = 1, GustForce = {0, 0.32, 0.4, 0.48},
	GustCounts = {{0,0}, {2,2}, {2,3}, {3,3}},
	ReconcileTime = 0.09, PredictionLimit = 0.25,
	RainChance = 0.65, RainSteps = 5,
	GapFraction = 0.59, Gap = 6, MissInset = 2, Approach = 2, Lead = 1.7, Window = 0.72,
	Lock = 0.32, Leap = 1.25, LandTime = 0.55, Height = 3, Margin = 0.8, Grace = 0.12,
	Width = 1.2, Thickness = 1.4, StoneLength = 2.5, Overlap = 0.08,
	ArchSpacing = 40, LightLimit = 8, WetTime = 1, DryTime = 1,
	Rain = {
		-- At most 10 overlapping batches of drops and 2 bursts of spray.
		DropHz = 20, DropBatch = 3, DropLife = 0.48, DropSpeed = 55, WindAccel = 65,
		SplashHz = 8, SplashBatch = 3, SplashLife = 0.18,
		EdgeStreaks = 24, Slant = 0.36, Darken = 0.46, Shine = 0.24, Brightness = -0.045,
	},
	Streaks = 12, WarningLines = 4, Fade = 0.2, MessageTime = 2.5,
})
