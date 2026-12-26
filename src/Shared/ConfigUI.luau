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
