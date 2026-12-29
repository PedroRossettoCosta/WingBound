--!strict
-- Look of the HUD: art made with ForgeGUI (sources in art/ui) and shared colors.

return {
	Images = {
		ButtonBase = "rbxassetid://112739401784444",
		Block = "rbxassetid://140081228686091",
		Attack = "rbxassetid://129700870999950",
		Heavy = "rbxassetid://75160620062803",
		Dash = "rbxassetid://126807421236454",
		Run = "rbxassetid://93727670770881",
		Sword = "rbxassetid://111484422567076",
		Mount = "rbxassetid://101208866624901",
		Fly = "rbxassetid://100776517029885",
		Arrow = "rbxassetid://107400918894537",
		Fire = "rbxassetid://111851892289024",
	} :: { [string]: string },
	Colors = {
		Slate = Color3.fromRGB(38, 50, 70),
		Gold = Color3.fromRGB(232, 170, 60),
		Outline = Color3.fromRGB(8, 16, 44),
		Shade = Color3.fromRGB(175, 175, 175),
	},
	PRESSED = Color3.fromRGB(165, 165, 165),
	PLATE_TRANSPARENCY = 0.15,
	-- HUD sizes in pixels. Phone = touch screen, Desktop = everything else.
	HUD = {
		Phone = {
			BarWidth = 150, BarHeights = { 12, 10, 8 }, BarGap = 3,
			BarsX = 12, BarsY = 60,
			TaskX = 8, TaskY = 114, TaskWidth = 170,
			CompassWidth = 170, CompassHeight = 22,
			MapSize = 64, MapMargin = 8,
		},
		Desktop = {
			BarWidth = 240, BarHeights = { 14, 12, 10 }, BarGap = 4,
			BarsX = 0, BarsY = 0, -- desktop bars sit at the bottom centre
			TaskX = 12, TaskY = 70, TaskWidth = 220,
			CompassWidth = 260, CompassHeight = 24,
			MapSize = 120, MapMargin = 12,
		},
		TEXT = 12, -- smallest text on screen, kept readable for kids
		TASK_TEXT = 13,
	},
	-- Story cards (trial, naming, year restarts, to be continued). Pixels on a phone; bigger screens scale up.
	Card = {
		Width = 420,
		Padding = 14,
		Gap = 10,
		ButtonHeight = 50,
		TitleSize = 24,
		BodySize = 16,
		ButtonText = 16,
		Transparency = 0.04,
		-- full size up to this screen height, then grows with it up to MaxScale
		ScaleFromHeight = 600,
		MaxScale = 1.25,
		-- used to shrink cards on screens shorter than the tallest card
		FitHeight = 320,
		AppearFrom = 0.8,
		AppearTime = 0.25,
		PressedScale = 0.95,
		Face = Color3.fromRGB(62, 82, 112),
		Primary = Color3.fromRGB(232, 170, 60),
	},
	-- Balance meter over the head on the parapet (pixels at scale 1 = a 375 px phone).
	-- Small and faint when steady; it grows and brightens as the fall gets closer.
	Gauge = {
		Width = 220, Height = 76, -- the bottom of the box sits just above the head
		Radius = 74, Span = 55, -- degrees each side of straight up
		Segments = 17, Thickness = 8, ArcTop = 14, -- y of the arc's highest point inside the box
		Bead = 16,
		-- the safe middle and the near-fall come from ConfigParapet (Safe, Danger)
		CalmScale = 0.85, DangerScale = 1.2,
		-- bigger screens: scale grows with height / GrowFrom, up to MaxGrow
		GrowFrom = 600, MaxGrow = 1.6,
		CalmOpacity = 0.45, -- the arc while steady
		PlateHeight = 58, PlateOpacity = 0.55, -- dark backing while there is wind
		WindAttention = 0.6, -- at least this clear while wind is warned or blowing
		QuietBelow = 0.25, -- |balance| under this stays fully quiet
		Rise = 14, Settle = 3, -- how fast it gets louder and quieter (per second)
		Follow = 12, -- how tightly it follows the head (per second); lower is calmer on camera
		AboveRoot = 3, -- studs above the root: clear of the head
		TopLimit = 8, -- never closer than this to the top of the screen
		Shake = 2,
		FootHigh = 44, FootLow = 60, Ground = 70, -- y inside the box: foot waiting, foot landing, the stone
		CleanHover = 0.35, -- a step that waited less than this (seconds) lands "clean"
		CleanTime = 0.6, -- how long the soft ring lasts
		ChevronSpeed = 1.6, -- wind arrows, trips per second
		Green = Color3.fromRGB(80, 220, 110),
		Amber = Color3.fromRGB(255, 205, 60),
		Danger = Color3.fromRGB(255, 70, 60),
		Rail = Color3.fromRGB(225, 232, 245),
		Water = Color3.fromRGB(90, 180, 255),
		Wind = Color3.fromRGB(190, 230, 255),
	},
	-- "You cannot block this, dash!": a red rune above the attacker's head. Red means this and nothing else.
	Danger = {
		Color = Color3.fromRGB(235, 25, 65),
		Plate = Color3.fromRGB(28, 8, 14),
		Edge = Color3.new(1, 1, 1), -- white edge, so the shape reads without seeing red
		Share = 0.17, MinSize = 62, MaxSize = 150, -- size = screen height x Share, in pixels
		Gap = 1, -- studs between the top of the head and the rune
		SlamFrom = 2.2, SlamTime = 0.12, -- it drops in from large
		FlashTime = 0.3, FlashTo = 2.4, -- one red burst behind it, this many times its size
		Pulse = 0.06, PulseSpeed = 14,
		MinTime = 0.45, FadeTime = 0.15,
	},
	-- Closing ring for quick-time presses (pixels).
	Ring = {
		PositionY = 0.67, -- share of the screen height
		-- pixels left (touch) or right (mouse, gamepad) of the middle, so it never covers the player
		Side = 150, JumpSide = 220, -- Jump also clears the balance meter and outstretched arms
		ResultWidth = 240,
		Target = 88, Start = 176, Thickness = 7,
		LateGrace = 0.6, ResultTime = 0.7,
		-- a held ring stops this long before it turns green (docs/balance/block-rhythm.md)
		HoldAt = 0.35,
		WaitText = "WAIT", WaitBeat = 9, WaitSwell = 0.7, -- the waiting ring turns white and throbs
		ReleaseTime = 0.22, ReleaseTo = 1.45, -- the signal as it lets go: a ring that jumps outwards
		KeyText = 22, ResultText = 30,
		-- touch: the ring surrounds the real button and the word sits above it, clear of the thumb
		TouchMargin = 14, TouchMinTarget = 72, TouchStart = 2, -- closing ring starts at this times the target
		TouchText = 28, TouchWordWidth = 140, TouchGap = 18, TouchMaxScale = 1.7, -- grows with the Jump button on tablets
		Block = Color3.fromRGB(90, 170, 255),
		Dash = Color3.fromRGB(235, 25, 65), -- red: cannot block (same as Danger.Color)
		Jump = Color3.fromRGB(255, 220, 80),
		Go = Color3.fromRGB(70, 235, 100),
		Bad = Color3.fromRGB(255, 70, 60),
	},
	-- Trial cues (ring, card, hearts row, big words) grow with screen height: 1 on a 375 px phone.
	Cue = { BaseHeight = 375, MaxScale = 2.4, WordsY = 180, WordsHeight = 44 },
	-- Trial screen: hearts and progress row, and the short card that shows what to do.
	Trial = {
		RowY = 72, RowHeight = 30, HeartSize = 26, PipSize = 14,
		CardY = 106, CardWidth = 280, CardHeight = 50, CardText = 20,
		Heart = Color3.fromRGB(255, 80, 90),
		Empty = Color3.fromRGB(95, 105, 125),
	},
	-- The disc fills 77% of its image and sits a little high; these make it match the button's real edge.
	BASE_SCALE = 1.29,
	BASE_SHIFT_Y = 0.016,
	ICON_SCALE = 0.82,
	ICON_CENTER_Y = 0.46,
	CAPTION_SIZE = 10,
	-- Touch buttons: how far each middle sits left of and above the middle of Jump, and its size, in pixels
	-- on a phone. Everything grows with Jump on tablets. Keep sizes at 44 or more (thumb size).
	JUMP_SIZE = 70,
	JUMP_RIGHT = 60,
	JUMP_BOTTOM = 55,
	MAX_BUTTON_SCALE = 1.35,
	Touch = {
		Block = { left = 81, up = -5, size = 66 },
		Attack = { left = 47, up = 67, size = 58 },
		Heavy = { left = -14, up = 76, size = 46 },
		Dash = { left = 116, up = 57, size = 46 },
		Run = { left = 145, up = -15, size = 44 },
		Sword = { left = 48, up = 127, size = 44 },
		-- dragon, on foot
		Call = { left = 112, up = 115, size = 46 },
		Breath = { left = 175, up = 40, size = 46 },
		-- dragon, mounted (combat buttons are hidden)
		Up = { left = 0, up = 80, size = 58 },
		Down = { left = 81, up = -5, size = 58 },
		Fire = { left = 65, up = 65, size = 62 },
		Fly = { left = 130, up = 43, size = 48 },
		Off = { left = 145, up = -15, size = 44 },
	} :: { [string]: { left: number, up: number, size: number } },
}
