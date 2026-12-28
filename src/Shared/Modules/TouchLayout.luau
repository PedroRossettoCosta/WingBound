--!strict
-- Places the touch buttons in a tight cluster around Roblox's own Jump button.
-- Spots are measured from the middle of Jump (ConfigUI.Touch), so they follow it on every screen size.

local Players = game:GetService("Players")

local ConfigUI = require(script.Parent.Parent:WaitForChild("ConfigUI"))

local TouchLayout = {}

local function findJump(): GuiObject?
	local gui = Players.LocalPlayer:FindFirstChild("PlayerGui")
	local touch = gui and gui:FindFirstChild("TouchGui")
	local jump = touch and touch:FindFirstChild("JumpButton", true)
	return if jump and jump:IsA("GuiObject") and jump.AbsoluteSize.X > 0 then jump else nil
end

-- Where one of our buttons (or Roblox's Jump) sits: its middle in the parent's own pixels, its
-- width, and how much Jump has grown compared with a phone.
function TouchLayout.spot(parent: GuiBase2d, spot: string): (Vector2, number, number)
	local jump = findJump()
	local middle = parent.AbsoluteSize - Vector2.new(ConfigUI.JUMP_RIGHT, ConfigUI.JUMP_BOTTOM)
	local jumpSize = ConfigUI.JUMP_SIZE
	if jump then
		middle = jump.AbsolutePosition + jump.AbsoluteSize / 2 - parent.AbsolutePosition
		jumpSize = jump.AbsoluteSize.X
	end
	local scale = jumpSize / ConfigUI.JUMP_SIZE
	local spec = ConfigUI.Touch[spot]
	if not spec then
		return middle, jumpSize, scale
	end
	local grow = math.min(scale, ConfigUI.MAX_BUTTON_SCALE)
	local offset = Vector2.new(spec.left, spec.up)
	offset = offset * grow + offset.Unit * (scale - grow) * ConfigUI.JUMP_SIZE / 2
	return middle - offset, math.round(spec.size * grow), scale
end

-- Position (top left corner) and size for a button, given its parent.
function TouchLayout.get(button: GuiObject, spot: string): (UDim2, UDim2)
	local spec = ConfigUI.Touch[spot]
	local parent = button.Parent
	local right, bottom, jumpSize = ConfigUI.JUMP_RIGHT, ConfigUI.JUMP_BOTTOM, ConfigUI.JUMP_SIZE
	local jump = findJump()
	if jump and parent and (parent:IsA("GuiObject") or parent:IsA("LayerCollector")) then
		local corner = (parent :: any).AbsolutePosition + (parent :: any).AbsoluteSize
		local middle = jump.AbsolutePosition + jump.AbsoluteSize / 2
		right, bottom, jumpSize = corner.X - middle.X, corner.Y - middle.Y, jump.AbsoluteSize.X
	end
	local scale = jumpSize / ConfigUI.JUMP_SIZE
	local grow = math.min(scale, ConfigUI.MAX_BUTTON_SCALE)
	local size = math.round(spec.size * grow)
	-- A tablet's Jump grows more than our buttons: push the cluster out by that difference only.
	local offset = Vector2.new(spec.left, spec.up)
	offset = offset * grow + offset.Unit * (scale - grow) * ConfigUI.JUMP_SIZE / 2
	local x = right + offset.X + size / 2
	local y = bottom + offset.Y + size / 2
	return UDim2.new(1, -math.round(x), 1, -math.round(y)), UDim2.fromOffset(size, size)
end

return TouchLayout
