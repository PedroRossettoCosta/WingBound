"""T-095. Run the world marker/ring builder and check all six real ground definitions."""
import math
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from test_trial import Game, Bot, Table, load, np

root = Path(__file__).resolve().parents[2]
game = Game(6, 0, Bot())
world = (root/"src/Shared/ConfigWorld.luau").read_text()
spots = load("grounds", game.g, world[world.index("local WOODS_CLEARINGS"):world.index("ConfigWorld.Woods =")]
             + "return WOODS_CLEARINGS")
source = (root/"src/Server/World/WoodsBuilder.luau").read_text()
game.g['math']['tan'] = math.tan
marks, parts = {}, []
api = Table(registerMarker=lambda _, name, here, toward: marks.update({name: here.v}),
            part=lambda _, spec: parts.append(spec))
start = source.index("-- Markers point")
place = load("field", dict(game.g, ctx=Table(), parent=Table(), WorldParts=api, Dragons=game.dragons), """
local function place(clearing, index)
    local c = clearing.center
""" + source[start:source.index("\nend", start)] + "\nend\nreturn place")
expected = [(304,-120,55,17), (444,-223,75,20), (648,-176,90,23),
            (725,46,100,26), (552,224,105,28), (304,120,120,30)]
for i, spot in spots.seq():
    x,z,radius,ring = expected[i-1]
    assert np.allclose(spot["center"].v,[x,.25,z]) and spot["radius"] == radius
    for j, other in spots.seq():
        if j != i:
            assert np.linalg.norm(spot["center"].v-other["center"].v) > radius + other["radius"]
    parts.clear()
    place(spot,i)
    at = marks["DragonSpot"+str(i)]
    assert np.linalg.norm(spot["center"].v-at)+ring+game.C["LeashMargin"] < radius
    assert len(parts)==48
    for part in parts:
        assert not part["canCollide"] and not part["canQuery"]
        assert math.isclose(np.linalg.norm((part["cframe"].p-at)[[0,2]]),ring)
print("All six fields, rings, markers and return margins passed")
