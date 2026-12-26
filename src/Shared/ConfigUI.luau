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
	CAPTION_SIZE = 11,
}
