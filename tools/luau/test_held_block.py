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
code += part(server, "local function publishGuardReady", "local function findTargets")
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
    def feedback(name, *args):
        events.append((time, name))
        if "relay" in api:
            api["relay"](name, *args)

    run = Run("combat", dict(
        api=api, now=lambda: time, workspace=Table(GetServerTimeNow=lambda _: time),
        task=Table(delay=lambda dt, fn: timers.append((time + dt, fn))),
        fx=feedback,
        findTargets=lambda *_: targets, pingAllowance=lambda _: 0,
        math=Table(huge=float("inf"), max=max, min=min, floor=int),
        table=Table(freeze=lambda t: t, insert=lambda t, v: t.update({len(t)+1: v}),
                    clear=Table.clear, remove=remove),
        typeof=lambda v: "string" if isinstance(v, str) else "number" if isinstance(v, (float, int)) else "other",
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
    if window == .15:
        assert abs(hero["model"]["GuardReadyAt"] - 11.5) < 1e-6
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
assert hero["model"]["GuardReadyAt"] == time + .25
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


listeners = (part(client, "local combat =", "local function getCharacterParts")
             + part(client, "local function onDefend(", "local function onLight(")
             + "local _sprintToggled = false\n"
             + part(client, 'Net.get("CombatFX").OnClientEvent:', "\nend\n\nreturn InputController")
             + "InputController.press = onDefend\nInputController.send = send")
binding = Parser(listeners, "client").block("<eof>")
states = Table(Begin=1, End=2, Cancel=3)
wire = Table()
Run("net", dict(Net=wire, table=Table(freeze=lambda t: t))).block(
    Parser(part(net, "Net.Actions =", "local REMOTES"), "net").block("<eof>"), Env())


def character():
    signals = {}
    return obj(HasSword=True, GetAttributeChangedSignal=lambda _, k: signals.setdefault(k, Signal())), signals


def connect(delay):
    """Delay the real Down/Up handler and replicated attributes by half a round trip each."""
    global model, signals, local, controller, fx, drop, observed
    setup()
    model, signals = character()
    original, watchers = model, signals
    local = obj(Character=model, CharacterAdded=Signal(), CharacterRemoving=Signal(),
                GetNetworkPing=lambda _: delay,
                GetAttributeChangedSignal=lambda o, k: o.setdefault(k+"Changed", Signal()))
    controller = Table(isDefending=False)
    observed, drop, fx = [], False, Signal()

    def transmit(_, action, *args):
        def receive():
            api["press"](player, action, *args)
            api["tick"](0)
        if not drop:
            timers.append((time + delay / 2, receive))

    def replicate(m, key, value):
        m[key] = value

        def arrive():
            original[key] = value
            if key in watchers:
                watchers[key].fire()
                observed.append(controller["isDefending"])
        timers.append((time + delay / 2, arrive))

    hero["model"]["SetAttribute"] = replicate
    inputs = dict(InputController=controller, _player=local, Config=cfg,
                  Workspace=Table(GetServerTimeNow=lambda _: time),
                  Enum=Table(UserInputState=states, ContextActionResult=Table(Sink=0)),
                  A=wire["Actions"], Net=Table(FX=wire["FX"], get=lambda _: Table(OnClientEvent=fx)),
                  table=Table(clear=Table.clear, insert=lambda t, v: t.update({len(t)+1: v})),
                  task=Table(delay=lambda dt, fn: timers.append((time + dt, fn))),
                  math=Table(max=max, min=min), _remote=Table(FireServer=transmit))
    Run("client", inputs).block(binding, Env())


def button(state, visible):
    controller["press"]("WB_Defend", states[state])
    assert controller["isDefending"] == visible, (state, time, visible)


def check(dt, visible):
    advance(dt)
    assert controller["isDefending"] == visible, (time, visible, observed)


for delay in (0, .100, .250):
    connect(delay)
    button("Begin", True)
    check(delay + .001, True)
    check(.7, True)
    assert all(observed), "confirmation flicker"
    button("End", False)
    check(delay + .001, False)

    connect(delay)
    controller["send"]("Light")
    button("Begin", False)
    check(delay / 2 + .001, False)
    fx.fire("Windup", model, None, Table(attack="PlayerLight", t=10 + delay / 2))
    check(.248, False)
    advance(.002)
    block_only()
    check(delay / 2 + .001, True)
    button("End", False)

    connect(delay)
    button("Begin", True)
    button("Cancel", False)
    check(delay + .01, False)
    assert not any(observed), "quick tap reappeared"

    connect(delay)
    for i in range(6):
        button("Begin", i == 0)
        advance(.025)
        button("End", False)
        check(.025, False)
    check(delay + .01, False)
    assert hero["parryWindow"] == 0 and hero.get("defendPressAt") is None

    connect(delay)
    button("Begin", True)
    fx.fire("Hit", model, None, Table())
    assert not controller["isDefending"]
    check(delay + .001, True)

    connect(delay)
    button("Begin", True)
    local["CharacterRemoving"].fire(model)
    assert not any(s.listeners for s in signals.values())
    local["Character"], _ = character()
    local["CharacterAdded"].fire(local["Character"])
    check(delay + .8, False)
    button("Begin", True)

    connect(delay)
    drop = True
    button("Begin", True)
    check(.399 + delay, True)
    check(.002, False)

    connect(delay)
    player["Mounted"] = True
    button("Begin", True)
    check(delay + .001, False)

    # A new tap during cooldown must not inherit the first tap's delayed confirmation.
    connect(delay)
    button("Begin", True)
    button("End", False)
    button("Begin", False)
    if delay:
        check(delay - .001, False)
    check(.002, True)
    assert hero.get("defendPressAt") is None
    button("End", False)

    for attr in ("Broken", "Stunned", "SheathBusy"):
        connect(delay)
        model[attr] = True
        button("Begin", False)
        button("End", False)

    connect(delay)
    fx.fire("Stagger", model, None, .5)
    button("Begin", False)
    button("End", False)

    # Force the opposite attribute order. Guard must not dip between updates.
    connect(delay)
    drop = True
    button("Begin", True)
    model["GuardReply"] = 1
    signals["GuardReply"].fire()
    assert controller["isDefending"]
    model["Defending"] = True
    signals["Defending"].fire()
    check(.8, True)

    # Refused heavy presses cannot suppress a subsequent instant guard.
    for gate in ("AttackLocked", "Stunned", "Broken", "Defending", "Stamina"):
        connect(delay)
        drop = True
        model["Stamina"] = 100
        for _ in range(4):
            model[gate] = 0 if gate == "Stamina" else True
            controller["send"]("Heavy")
            advance(.025)
        model[gate] = 100 if gate == "Stamina" else False
        button("Begin", True)

    connect(delay)
    drop = True
    model["Stamina"] = 100
    controller["send"]("Heavy")
    advance(.151 + delay)
    button("Begin", True)

    # Confirmed heavy: another attack in windup must not move its end.
    connect(delay)
    model["Stamina"] = 100
    controller["send"]("Heavy")
    advance(delay)
    fx.fire("Windup", model, None, Table(attack="PlayerHeavy", t=10 + delay/2))
    advance(.62 - delay/2)
    controller["send"]("Light")
    advance(.011)
    assert hero["phase"] == "Recovery"
    button("Begin", True)
    check(delay+.001, True)
    assert hero["defending"] and hero.get("defendPressAt") is not None

    # Hidden button: no End event. Neither an active nor a queued hold may survive.
    for mode in ("Mounted", "Balancing"):
        for pending in (False, True):
            connect(delay)
            if pending:
                controller["send"]("Light")
            button("Begin", not pending)
            advance(delay+.001 if not pending else delay/2+.001)
            assert hero["guardHeld"]
            player[mode] = local[mode] = True
            local[mode+"Changed"].fire()
            check(0, False)
            assert not hero["guardHeld"] and not hero["defending"]
            assert not hero["model"]["Defending"] and hero.get("defendPressAt") is None
            assert hero.get("lessonPressAt") is None
            player[mode] = local[mode] = False
            local[mode+"Changed"].fire()
            check(1.1, False)
            assert not hero["defending"]
            button("Begin", True)
            check(delay+.001, True)
            assert hero["defending"]

    print(f"{delay*1000:.0f} ms: normal, windup, tap, spam, hit, respawn, timeout, refusal, attack spam, recovery, mount and balance passed")

# Drive both controllers from the same simulated clock. Deliver real swing starts
# and observe the guard at input, on every FX/attribute arrival and after contact.
def attack_block(delay, second, gap):
    connect(delay)

    def relay(kind, actor, target=None, data=None):
        if kind == "Windup" and actor is hero["model"]:
            def arrive():
                fx.fire(kind, model, None, data)
                observed.append(controller["isDefending"])
            timers.append((time + delay/2, arrive))

    api["relay"] = relay
    controller["send"]("Light")
    advance(second)
    controller["send"]("Light")
    advance(gap)
    controller["press"]("WB_Defend", states["Begin"])
    observed.append(controller["isDefending"])
    advance(.75)
    check(delay/2 + .001, True)
    assert hero["defending"]
    return any(up and not following for up, following in zip(observed, observed[1:]))


for latency in (100, 250):
    # 18 timings around the light combo and full recovery boundaries, including 560 + 40 ms.
    flashes = [(second, gap) for second in range(260, 601, 20)
               for gap in (0, 20, 40, 60, 80, 100, 120, 160, 200)
               if attack_block(latency/1000, second/1000, gap/1000)]
    assert not flashes, (latency, flashes)
    # Fast double taps can both leave the client before the first Windup returns.
    early = [(second, gap) for second in range(20, 260, 20) for gap in range(160, 760, 40)
             if attack_block(latency/1000, second/1000, gap/1000)]
    assert not early, (latency, early)
    delay = latency/1000
    connect(delay)
    controller["send"]("Light")
    advance(delay)
    fx.fire("Windup", model, None, Table(attack="PlayerLight", t=10 + delay/2))
    advance(.60 - delay)
    assert hero["phase"] == "Recovery"
    button("Begin", True)
    check(delay + .001, True)

    # No Windup for the queued press: the visual holdoff must expire.
    connect(delay)
    fx.fire("Windup", model, None, Table(attack="PlayerLight", t=time))
    advance(.4)
    drop = True
    controller["send"]("Light")
    advance(.17 + delay + .151)
    button("Begin", True)
    print(f"{latency} ms: 0/162 attack-attack-block and 0/180 early double-tap flickers, instant plain recovery and queue expiry passed")
