"""T-068. Run CombatService input, attack timers, hit resolution and heartbeat in mini.py.
python -I tools/luau/test_held_block.py
Clock, network, geometry and Roblox objects are stand-ins.
"""
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).parent))
sys.dont_write_bytecode = True
from mini import Env, Parser, Run, Table

SRC = Path(__file__).resolve().parents[2] / "src"
server = (SRC / "Server/Services/CombatService.luau").read_text(encoding="utf8")
client = (SRC / "Client/Controllers/InputController.luau").read_text(encoding="utf8")
config = (SRC / "Shared/Config.luau").read_text(encoding="utf8")
net = (SRC / "Shared/Modules/Net.luau").read_text(encoding="utf8")


def part(text, start, stop):
    i = text.index(start)
    return text[i:text.index(stop, i)] + "\n"


code = """
local Config = {}
local Net = {}
local CombatService = {}
local _entities = {}
"""
code += part(config, "local FIST_SET", "Config.Impact")
code += part(config, "Config.Combat =", "export type AttackDef")
code += part(config, "local function attack(", "Config.ClipFeet")
code += part(net, "Net.Actions =", "local REMOTES")
code += re.search(r"local MAX_ACTIONS_PER_SECOND = \d+", server)[0] + "\n"
code += """
local COMBAT, ATTACKS = Config.Combat, Config.Attacks
local MOVE, STAMINA = Config.Movement, Config.Stamina
"""
code += part(server, "local function isAlive", "local function pingAllowance")
code += part(server, "local function recordTrialDefense", "local function pushBack")
code += part(server, "local function beginGuard", "local function findTargets")
code += part(server, "function CombatService.isBusy", "function CombatService.register")
code += "local function spawn(model, player, humanoid, root)\n"
code += part(server, "local maximum = if model", "-- NPCs (except")
code += "return e end\n"
code += part(server, "local function rateLimited", "-- ===== lifecycle")
code += """
api.spawn, api.press, api.tick = spawn, onAction, update
api.hit, api.posture = applyHit, damagePosture
api.config, api.entities = Config, _entities
"""
ast = Parser(code, "combat").block("<eof>")


def remove(t, i=None):
    value = t.pop(i or len(t))
    if i:
        while i + 1 in t:
            t[i] = t.pop(i + 1)
            i += 1
    return value


def obj(**kwargs):
    return Table(GetAttribute=lambda o, k: o.get(k), SetAttribute=lambda o, k, v: o.update({k: v}), **kwargs)


def setup():
    global api, time, timers, events, targets, player, hero, other, cfg
    time, timers, events, targets = 10, [], [], Table()
    api = Table()
    run = Run("combat", dict(
        api=api, now=lambda: time, workspace=Table(GetServerTimeNow=lambda _: time),
        task=Table(delay=lambda dt, fn: timers.append((time + dt, fn))),
        fx=lambda name, *args: events.append((time, name)),
        findTargets=lambda *_: targets, pingAllowance=lambda _: 0,
        math=Table(huge=float("inf"), max=max, min=min, floor=int),
        table=Table(freeze=lambda t: t, insert=lambda t, v: t.update({len(t)+1: v}),
                    clear=Table.clear, remove=remove),
        typeof=lambda v: "string" if isinstance(v, str) else "other",
        Vector3=Table(new=lambda *_: Table(Magnitude=0)),
        QuestConfig=Table(LessonPressIgnoresCooldown=True),
    ))
    run.block(ast, Env())
    cfg = api["config"]
    player = obj()
    hero, other = spawn(player), spawn(obj())


def spawn(p):
    m = obj(Parent=True, HasSword=True)
    if p is not None:
        p["Character"] = m
    hum = Table(Health=100, TakeDamage=lambda h, n: h.update(Health=h["Health"] - n))
    return api["spawn"](m, p, hum, Table(AssemblyLinearVelocity=Table(X=0, Z=0)))


def press(action):
    api["press"](player, action)


def advance(seconds):
    global time
    end = time + seconds
    while timers and min(timers, key=lambda t: t[0])[0] <= end:
        time, fn = timers.pop(min(range(len(timers)), key=lambda i: timers[i][0]))
        fn()
    time = end
    api["tick"](0)


def hit():
    api["hit"](other, hero, cfg["Attacks"]["NpcLight"], False, "NpcLight")


def block_only():
    assert hero["defending"] and hero.get("defendPressAt") is None
    assert hero.get("lessonPressAt") is None


for weapon in ("Player", "Fist"):
    for attack in ("Light", "Heavy"):
        for release in (True, False):
            setup()
            hero["model"]["HasSword"] = weapon == "Player"
            targets[1] = other
            spec = cfg["Attacks"][weapon + attack]
            press(attack)
            press("DefendDown")
            if release:
                press("DefendUp")
            advance(spec["windup"] - .001)
            assert not hero["defending"] and other["humanoid"]["Health"] == 100
            advance(.0011)
            assert other["humanoid"]["Health"] == 100 - spec["damage"]
            assert events[1] == (10 + spec["windup"], "Swing")
            assert hero["model"]["Defending"] == (not release)
            recovery = spec["recovery"] * (cfg["Combat"]["COMBO_CANCEL"] if attack == "Light" else 1)
            assert hero["attackReadyAt"] == 10 + spec["windup"] + recovery
            if not release:
                block_only()
                assert not hero["missedPresses"] and hero["parryCooldownUntil"] == 0
                press("DefendDown")
                hit()
                assert events[-1][1] == "Block" and hero["humanoid"]["Health"] == 98.2

# Press during stagger, or interrupt an already pending block with a counter hit.
for before in (True, False):
    setup()
    press("Light")
    if before:
        press("DefendDown")
    hit()
    assert not hero["defending"] and hero["humanoid"]["Health"] == 94
    if not before:
        press("DefendDown")
    advance(.499)
    assert not hero["defending"]
    advance(.0011)
    block_only()
    assert not any(name == "Swing" for _, name in events)

for release in (True, False):
    setup()
    press("DefendDown")
    api["posture"](hero, 1000)
    advance(1.49)
    assert not hero["model"]["Defending"]
    if release:
        press("DefendUp")
    advance(.011)
    if release:
        assert not hero["defending"]
    else:
        block_only()

# A normal hit locks only attacks. A dash doesn't delay a legal block.
for event in ("hit", "dash", "recovery"):
    setup()
    if event == "hit":
        hit()
    elif event == "dash":
        press("Dash")
        assert hero["dashReadyAt"] == time + cfg["Movement"]["DASH_COOLDOWN"]
    else:
        press("Light")
        advance(.25)
    press("DefendDown")
    assert hero["defending"] and hero["defendPressAt"] == time and hero["parryWindow"] == .30

# T-043: repeated misses, cooldown, reset and single successful parry.
setup()
for delay, window in ((0, .30), (.71, .15), (.71, 0), (1.01, .30)):
    advance(delay)
    press("DefendDown")
    assert hero["parryWindow"] == window
    assert (hero.get("defendPressAt") is not None) == (window > 0)
    press("DefendUp")
press("DefendDown")
assert hero.get("defendPressAt") is None
press("DefendUp")
advance(1.01)
press("DefendDown")
advance(.299)
hit()
assert events[-1][1] == "Parry"
hit()
assert events[-1][1] == "Block"

# Saturated input rejects new holds but cannot swallow the release of an existing one.
setup()
press("Light")
for _ in range(30):
    press("DefendDown")
press("DefendUp")
press("DefendDown")
advance(.25)
assert not hero["guardHeld"] and not hero["model"]["Defending"]
for attr in ("Mounted", "Balancing", "SheathBusy"):
    setup()
    obj_with_gate = hero["model"] if attr == "SheathBusy" else player
    obj_with_gate[attr] = True
    press("DefendDown")
    obj_with_gate[attr] = False
    advance(.5)
    assert not hero["guardHeld"] and not hero["model"]["Defending"]

setup()
press("Light")
press("DefendDown")
old = hero
hero = spawn(player)
advance(.25)
assert not hero["defending"] and not old["defending"]
press("DefendDown")
assert hero["defendPressAt"] == time
print("Held block: swings, damage, timing, interruption, release, posture, dash, T-043, caps and respawn passed")

# Guard at the hit boundary, before the next heartbeat. No parry from a held
# button even if the hit is processed immediately when the lock ends.
setup()
press("Light")
press("DefendDown")
time, resolve = timers.pop()
resolve()
block_only()
hit()
assert events[-1][1] == "Block"

setup()
targets[1] = other
press("Light")
press("DefendDown")
api["press"](other["player"], "DefendDown")
advance(.25)
assert events[-1][1] == "Parry"
block_only()

setup()
npc = spawn(None)
npc["defending"] = True
advance(.1)
assert npc["defending"] and not npc["guardHeld"]
npc["defending"] = False
advance(.1)
assert not npc["defending"]

# Run the actual input listener and character binding with mock Roblox signals.
class Signal:
    def __init__(self):
        self.listeners = []

    def Connect(self, callback):
        self.listeners.append(callback)
        return Table(Disconnect=lambda _: self.listeners.remove(callback))

    def fire(self, *args):
        for listener in self.listeners[:]:
            listener(*args)


def character():
    signal = Signal()
    return obj(GetAttributeChangedSignal=lambda _, name: signal), signal


model, changed = character()
local = obj(Character=model, CharacterAdded=Signal(), CharacterRemoving=Signal())
controller = Table(isDefending=False)
sent = []
states = Table(Begin=1, End=2, Cancel=3)
inputs = dict(InputController=controller, _player=local,
              Enum=Table(UserInputState=states, ContextActionResult=Table(Sink=0)),
              A=Table(DefendDown="DefendDown", DefendUp="DefendUp"),
              _remote=Table(FireServer=lambda _, action: sent.append(action)))
listeners = (part(client, "local function send(", "local function getCharacterParts")
             + part(client, "local function onDefend(", "local function onLight(")
             + "local _sprintToggled = false\n"
             + part(client, "local guardConnection:", "\nend\n\nreturn InputController")
             + "InputController.press = onDefend")
Run("client", inputs).block(Parser(listeners, "client").block("<eof>"), Env())
controller["press"]("WB_Defend", states["Begin"])
assert sent == ["DefendDown"] and not controller["isDefending"]
model["Defending"] = True
changed.fire()
assert controller["isDefending"]
controller["press"]("WB_Defend", states["Cancel"])
assert sent[-1] == "DefendUp"
model["Defending"] = False
changed.fire()
assert not controller["isDefending"]
model["Defending"] = True
changed.fire()
local["CharacterRemoving"].fire(model)
assert not controller["isDefending"] and not changed.listeners
local["Character"], new_signal = character()
local["CharacterAdded"].fire(local["Character"])
changed.fire()
assert not controller["isDefending"]
local["Character"]["Defending"] = True
new_signal.fire()
assert controller["isDefending"]
print("Hit boundary, parried swing, NPC guard, client confirmation, cancel and character replacement passed")
