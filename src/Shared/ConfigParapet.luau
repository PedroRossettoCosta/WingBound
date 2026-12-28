--!strict
return table.freeze({
	Bend = {12, -16, 18, -14},
	EaseAfter = 2, EaseStep = 0.1, EaseMin = 0.6, EaseWindow = 0.1, EaseWindowMax = 1.0,
	Tip = {0.64, 0.68, 0.72, 0.76},
	Danger = 0.65, Safe = 0.45, Slip = 0.5, AudioCooldown = 0.6,
	Drift = 0.055, Correction = 1.65, Response = 12,
	WetTip = 1.08, WetResponse = 8,
	Speed = 15, SpeedRange = 4, EntryWidth = 3, EntryDepth = 6, EntryHeight = 7,
	ExitInset = 4, FallSide = 15, FallDown = 8, FallOffset = 3,
	MaxStep = 0.1, InputInterval = 1/30, InputTimeout = 0.5, ReplicateInterval = 1/20,
	Warning = 1, GustMin = 1, GustMax = 1.6, GustForce = {0, 0.32, 0.4, 0.48},
	GustSpacing = 2, RingClearance = 2.5, WeatherSlack = 1.6,
	GustCounts = {{0,0}, {2,2}, {2,3}, {3,3}},
	ReconcileTime = 0.09, PredictionLimit = 0.25,
	RainChance = 0.65, RainStart = 1, RainTail = 1.5, RainDuration = 6,
	GapFraction = 0.59, Gap = 8, MissInset = 2.5, Approach = 9, Lead = 1.7, Window = 0.72,
	Lock = 0.32, Leap = 1.25, Height = 4, Margin = 1.5, Grace = 0.12,
	CameraBack = 11, CameraUp = 5, LookAhead = 7, Roll = 0.085,
	Width = 2.4, Thickness = 1.6, StoneLength = 10, Overlap = 0.3,
	ArchSpacing = 40, LightLimit = 8, WetTime = 1, DryTime = 1,
	Rain = {
		-- At most 10 overlapping batches of drops and 2 bursts of spray.
		DropHz = 20, DropBatch = 3, DropLife = 0.48, DropSpeed = 55, WindAccel = 65,
		SplashHz = 8, SplashBatch = 3, SplashLife = 0.18,
		EdgeStreaks = 24, Slant = 0.36, Darken = 0.46, Shine = 0.24, Brightness = -0.045,
	},
	Streaks = 12, WarningLines = 4, Fade = 0.2, MessageTime = 2.5,
})
