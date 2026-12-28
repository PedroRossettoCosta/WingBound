--!strict
-- Distance measured north along Z. Both the masonry and the rider use this curve.
local Shared = script.Parent.Parent
local C = require(Shared.ConfigParapet)
local piers = require(Shared.ConfigWorld).Bridge.PLATFORMS
local Step = require(script.Parent.ParapetStep)
local Path = {}

function Path.bounds(i: number): (Vector3, Vector3)
	local a, b = piers[i], piers[i+1]
	return a.topCenter - Vector3.zAxis*a.size.Z/2, b.topCenter + Vector3.zAxis*b.size.Z/2
end

function Path.length(i: number): number
	local a, b = Path.bounds(i)
	return a.Z - b.Z
end

function Path.frame(i: number, d: number): CFrame
	local a, b = Path.bounds(i)
	local length = a.Z - b.Z
	local t = math.clamp(d/length, 0, 1)
	local angle = 2*math.pi*t
	local x = C.Bend[i]*(1-math.cos(angle))/2
	local slope = C.Bend[i]*math.pi*math.sin(angle)/length
	local p = Vector3.new(x, a.Y+(b.Y-a.Y)*t, a.Z-d)
	return CFrame.lookAlong(p, Vector3.new(slope, 0, -1))
end

function Path.gap(i: number): number
	return if i == 1 then math.huge else Path.length(i)*C.GapFraction
end

-- A dash or a running jump may clear the first stone. Catch the player
-- anywhere over the next beam, never over the empty gap or a later stretch.
function Path.onBeam(i: number, position: Vector3): boolean
	local start = Path.bounds(i)
	local d = start.Z-position.Z
	if d < 0 or d > Path.length(i) then return false end
	local gap = Path.gap(i)
	if d > gap and d < gap+C.Gap then return false end
	local off = position-Path.frame(i,d).Position
	return math.abs(off.X) <= C.EntryWidth and off.Y >= 0 and off.Y <= C.EntryHeight
end

-- Fit whole strides to each walkable leg. No correction slide at the lip or pier.
function Path.leg(i: number, afterGap: boolean): (number, number, number)
	local first = if afterGap then Path.gap(i) + C.Gap + C.Margin else 0
	local last = if i == 1 or afterGap then Path.length(i) + C.ExitInset else Path.gap(i) - C.Margin
	local count = if i == 1 then C.Steps[i] elseif afterGap then C.Steps[i]-C.BeforeGap else C.BeforeGap
	return first, last, count
end

function Path.root(s: Step.State, hip: number): CFrame
	return Path.frame(s.span,s.distance)*CFrame.new(0, hip+s.height, 0)
end

return Path
