"""Run the live windup branch against nearby captains with different owners."""
import sys
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from test_trial import Game, Bot, tab, load, Part, CF

g = Game(6, 0, Bot())
source = (Path(__file__).resolve().parents[2] / "src/Client/Controllers/FXController.luau").read_text()
code = source[source.index("local function onFx("):source.index("if a and (kind == Net.FX.PostureBreak")]
events = []
g.player.set("UserId", 17)
g.player.set("Character", g.char)
g.g.update(_player=g.player, Net=tab(FX=tab(Windup="Windup")), Workspace=tab(GetServerTimeNow=lambda _: 1),
           soundCue=tab(Fire=lambda _, kind, *args: events.append(kind)),
           Config=tab(Attacks=tab(test=tab(windup=1, unparryable=True)), NPC=tab(AGGRO_RANGE=tab(Captain=100))),
           Impact=tab(UnparryableFill=1), COLORS=tab(Unparryable=1), flash=lambda *a: events.append("flash"),
           DangerSign=tab(show=lambda *a: events.append("sign")))
fx = load("windup", g.g, code + "end\nreturn onFx")
captain = Part("Model")
captain.set("CFrame", CF())
g.char.set("CFrame", CF())
for owner in (99, 17, None):
    events.clear()
    captain.attr["QuestOwner"] = owner
    fx("Windup", captain, None, tab(t=1, attack="test"))
    assert events == ([] if owner == 99 else ["Windup", "sign", "Danger", "flash"]), events
print("Foreign, own and unowned windups passed")
