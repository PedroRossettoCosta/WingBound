"""T-097. Run the rendered ride-camera callback with mock bounds and a terrain hit."""
from pathlib import Path
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from test_trial import CF, Game, Bot, Part, V3, tab, Table, load
import mini

game = Game(6, 1, Bot())
camera = tab(CameraType="Custom", Focus=CF(), CFrame=CF())
game.player.set("UserId", 7)
game.player.attr["Mounted"] = True
dragons = Table()
hit = None


def cast(_, origin, radius, delta, params):
    assert radius > 0 and params["FilterDescendantsInstances"][1] == "ridge"
    return None if hit is None else tab(Distance=hit)


def dragon(index, rider):
    model, part = Part("Model"), Part("Part")
    dragons[index] = model
    model.p["PrimaryPart"] = part
    model.attr["Rider"] = rider
    part.set("Parent", model)
    part.set("LocalTransparencyModifier", .15)
    model.m_GetBoundingBox = lambda: (CF(mini.axis(1, .7), center), V3(20, 32, 42))
    return part


own, wild, other = dragon(1, 7), dragon(2, None), dragon(3, 8)
game.g.update(player=game.player, workspace=tab(CurrentCamera=camera, Terrain="ridge", Spherecast=cast),
              Tags=tab(GetTagged=lambda _, tag: dragons),
              Enum=tab(CameraType=tab(Custom="Custom"), RaycastFilterType=tab(Include="Include")))
src = (Path(__file__).resolve().parents[2]/"src/Client/Controllers/FlightController.luau").read_text()
update = load("flight", game.g, src[src.index("local function crossesSight"):src.index("local function flame(")] + "return clearRideView")


def frame(x, z, opacity):
    global center
    center = [x, 0, z]
    camera["CFrame"] = CF(None, [0, 0, 90])
    update(1/60)
    assert own.p["LocalTransparencyModifier"] == .15
    assert wild.p["LocalTransparencyModifier"] == other.p["LocalTransparencyModifier"] == opacity
    return camera["CFrame"].p[2]


assert frame(0, 45, .9) == 90
assert frame(60, 45, .15) == 90
frame(0, -50, .15)
frame(0, 140, .15)
frame(0, 90, .9)
hit = 31
assert frame(0, 78, .15) == 30.5
hit = None
assert 30.5 < frame(0, 78, .15) < 32
for _ in range(70):
    frame(60, 45, .15)
assert frame(0, 40, .9) == 90
game.player.attr["Mounted"] = False
assert frame(0, 40, .15) == 90
print("Ride occlusion, own mount, ridge, recovery and dismount passed")
