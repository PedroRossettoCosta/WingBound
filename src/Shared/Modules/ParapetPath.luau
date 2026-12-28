--!strict
-- Distance measured north along Z. Both the masonry and the rider use this curve.
local Shared = script.Parent.Parent
local C = require(Shared.ConfigParapet)
local piers = require(Shared.ConfigWorld).Bridge.PLATFORMS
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

-- Pure step shared by authoritative simulation and local steering prediction.
function Path.integrate(i: number, balance: number, lean: number, drift: number,
	axis: number, wet: boolean, wind: number, dt: number, factor: number): (number, number)
	local response = if wet then C.WetResponse else C.Response
	lean += (axis-lean)*(1-math.exp(-response*dt))
	local tip = C.Tip[i]*factor*(if wet then C.WetTip else 1)
	local push = -wind*C.GustForce[i]*factor -- signed by source side, not push direction
	balance += dt*(tip*balance+drift*C.Drift+lean*C.Correction+push)
	return balance, lean
end

return Path
