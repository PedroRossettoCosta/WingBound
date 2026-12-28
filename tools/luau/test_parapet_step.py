"""T-075/T-080. python -I tools/luau/test_parapet_step.py

Run the real Luau server, prediction and pose clock through mini.py. Time, input,
camera, character and transports are stand-ins. Delay each direction by half
the indicated RTT. Compare the displayed meter with the live server at the
same instant, not the last received snapshot. Measure 3D travel per 60 Hz frame.
"""
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
sys.dont_write_bytecode = True
from mini import CF, Env, Parser, Return, Run, Table as T, V3, cf_new, look_at, np

SRC = Path(__file__).resolve().parents[2] / "src"


def read(name):
    return (SRC / (name + ".luau")).read_text(encoding="utf8")


def load(src, name):
    try:
        Run(name, env).block(Parser(src, name).block("<eof>"), Env())
    except Return as result:
        return result.args[0][0]


def remove(t, i):
    value = t.pop(i)
    while i+1 in t:
        t[i] = t.pop(i+1)
        i += 1
    return value


def clamp(x, a, b):
    return min(b, max(x, a))


def noop(*args):
    pass


clock = 0
rng = random.Random(32)
events = []
dirs = []
capture = {}
player = T(Parent=True, SetAttribute=lambda o, k, v: o.update({k: v}))
checkpoint, reached = T(), T()
env = dict(
    math=T(huge=math.inf, max=max, min=min, pi=math.pi, abs=abs, exp=math.exp,
           floor=math.floor, clamp=clamp, sign=lambda a: (a > 0)-(a < 0),
           cos=math.cos, sin=math.sin),
    table=T(freeze=lambda t: t, clone=T, clear=T.clear, remove=remove,
            insert=lambda t, v: t.update({len(t)+1: v})),
    Vector3=T(new=V3, zero=V3(0,0,0), yAxis=V3(0,1,0), zAxis=V3(0,0,1)),
    CFrame=T(new=cf_new, identity=CF(), lookAlong=lambda p,d: look_at(p,p+d)),
    os=T(clock=lambda: clock), Workspace=T(GetServerTimeNow=lambda _: clock),
    rng=T(NextInteger=lambda _,a,b: rng.randint(a,b), NextNumber=lambda _,*a: rng.uniform(*a) if a else rng.random()),
    typeof=lambda v: "number" if type(v) in (float,int) else "other", plat=lambda d: d,
)

C = env["C"] = load(read("Shared/ConfigParapet"), "ConfigParapet")
step = read("Shared/Modules/ParapetStep")
Step = env["Step"] = load(step[step.index("local Step ="):], "Step")
cfg = read("Shared/ConfigWorld")
start = cfg.index("local BRIDGE_PLATFORMS")
bridge = load("local ConfigWorld = {}\n" + cfg[start:cfg.index("-- Eldervale Woods:", start)]
              + "return ConfigWorld.Bridge", "ConfigWorld")
# The agreed stand settings, even on a checkout before the artist's update.
bridge.update(CHECKPOINT_MAX_SPEED=6, CHECKPOINT_RADIUS=3.25)
piers = env["piers"] = bridge["PLATFORMS"]
markers = T(BridgeStart=cf_new(bridge["START_MARKER_POS"]), BridgeEnd=cf_new(bridge["END_MARKER_POS"]))
names = T({0: "BridgeStart"})
for i in (1, 2, 3):
    names[i] = "BridgeCheckpoint" + str(i)
    markers[names[i]] = cf_new(piers[i+1]["topCenter"])
path = read("Shared/Modules/ParapetPath")
P = env["Path"] = load(path[path.index("local Path ="):], "Path")


def send(_, who, kind, *args):
    if kind == "State":
        args = (T(args[0]), *args[1:])  # serialize at send time
    events.append((clock, kind, *args))


env.update(BRIDGE=bridge, _bridgeCheckpoint=checkpoint, _checkpointAt=reached,
           _markers=markers, CHECKPOINT_MARKERS=names, input=T(FireClient=send))
world = read("Server/Services/WorldService")
code = world[world.index("local completed:"):world.index("local function stepRuns")]
code = code.replace("type Run = typeof(newRun(nil :: any, 0, 0, 0))", "type Run = any")
api = load(code + """
return {new=newRun, advance=advance, stride=stride, input=onInput, runs=runs, completed=completed}
""", "WorldService")


def start(i, failures=0):
    global clock
    clock = 0
    events.clear()
    dirs.clear()
    checkpoint[player], reached[player] = i-1, 0
    r = api["new"](T(Anchored=True, Parent=True, CFrame=CF()), i, 3, failures)
    api["runs"][player] = r
    api["completed"][player] = i-1
    api["stride"](r, 1)
    return r


def event(name):
    return T(Connect=lambda _, cb: capture.update({name: cb}))


root = T(Anchored=True, IsA=lambda _, kind: True)
hum = T(MoveDirection=V3(0,0,0))
char = T(SetAttribute=lambda o,k,v: o.update({k:v}), FindFirstChildOfClass=lambda *_: hum,
         FindFirstChild=lambda *_: root)
player.update(Character=char, CharacterRemoving=event("stop"))
env.update(
    slippery=False, player=player, workspace=T(CurrentCamera=T(CFrame=CF()), GetServerTimeNow=lambda _: clock),
    Sound=T(play=noop), message=T(Visible=False), shower=noop, changeWind=noop, drawRain=noop, drawWind=noop,
    gauge=T(show=noop, set=noop), ring=T(hide=noop, show=noop, result=noop), task=T(delay=noop),
    ParapetCamera=T(new=lambda camera: T(update=noop, stop=noop)), Input=T(InputBegan=event("key")),
    Run=T(BindToRenderStep=lambda _,n,pr,cb: capture.update(frame=cb)),
    remote=T(OnClientEvent=event("receive"), FireServer=lambda _,kind,v,seq: dirs.append((clock,v,seq))),
    Enum=T(RenderPriority=T(Camera=T(Value=200))),
)
client = read("Client/Controllers/ParapetController")
bindings = client[client.index("local function publish"):client.index("local R =")]
bindings += client[client.index("local state = Step.new"):client.index("\nend\n\nreturn Controller")]
load(bindings, "ParapetController")


def rules():
    global clock
    for i, count in enumerate((19, 15, 15, 15), 1):
        r = start(i)
        assert P["length"](i) == 30 and r["before"] + r["after"] == count
        assert len(r["gusts"]) == C["Gusts"][i]
        for d in (0, 6, 15, 20, 29):
            point = V3(*P["frame"](i, d).p) + V3(0, 11, 0)
            assert P["onBeam"](i, point) == (i == 1 or d != 20)

    for failures, factor in enumerate((1, 1, .9, .8, .7, .6, .6)):
        r = start(4, failures)
        assert math.isclose(r["state"]["factor"], factor)
        assert math.isclose(r["window"], min(1, .72 + .1 * max(0, failures-1)))

    for pose, gust in (("Set", 0), ("Set", 1), ("Plant", 0)):
        s = Step["new"](4)
        Step["begin"](s, 2, 1.6, .55, gust, False, 0)
        if gust:
            assert s["duration"] == 1
        s.update(balance=.3, pose=pose)
        Step["advance"](s, 0, .1, False)
        assert s["balance"] > .31
        s.update(balance=.999)
        assert Step["advance"](s, 1, .05, False) == "Fall"

    s = Step["new"](3)
    s.update(pose="Hover", wet=True, slide=1, balance=.1)
    Step["advance"](s, 0, .15, True)
    assert s["pose"] == "Hover" and s["distance"] == 0 and s["balance"] > .25

    r = start(1)
    move = api["input"]
    move(player, "Move", 1, 1)
    api["advance"](player, r, .01, .01)
    for value, seq in [(0, 2), (-1, 3), (1, 2), (math.nan, 4), (2, 5), (0, 5.5)]:
        move(player, "Move", value, seq)
    api["advance"](player, r, .01, .02)
    assert r["ack"] == 1 and r["move"] == 1
    api["advance"](player, r, .03, .05)
    assert r["ack"] == 3 and r["move"] == -1

    for clock_end, previous, expected in [(1, 0, 0), (20, 1, 0), (20, 0, 1)]:
        r = start(1)
        checkpoint[player] = previous
        api["stride"](r, 19)
        r["state"].update(pose="Plant", duration=.35, time=.34)
        clock = clock_end
        api["advance"](player, r, .02, clock)
        assert api["completed"][player] == expected and player not in api["runs"]


def net_test(span, ms, previous):
    global clock
    rng.seed(32)
    dt=1/60
    transit=ms/2000
    dirs.clear()
    r=start(span)
    assert (r["before"], r["after"]) == (10, 5)
    if previous:
        api["input"](player, "Move", 0, previous)
    last = previous
    s=r["state"]
    maxErr=0; maxMove=0; maxWalk=0
    prior=None
    poses=set()
    for k in range(60*40):
        clock=(k+1)*dt
        while dirs and dirs[0][0]+transit<=clock+1e-8:
            _,v,seq=dirs.pop(0)
            assert seq > last
            last = seq
            api['input'](player,'Move',v,seq)
        needs_jump = s["pose"] == "Edge" or (span == 4 and s["pose"] == "Leap")
        if needs_jump and clock > r["deadline"]-.3 and not r["pressed"]:
            api["input"](player, "Jump", None)
        api['advance'](player,r,dt,clock)
        if player not in api['runs']:
            assert api['completed'][player]==span,(ms,'fell',s)
            break
        while events and events[0][0]+transit<=clock+1e-8:
            _,event,*args=events.pop(0)
            capture['receive'](event,*args)
        hum['MoveDirection']=V3(clamp(-2.5*(char.get('Balance') or 0),-1,1),0,0)
        capture['frame'](dt)
        pose=char.get('ParapetPose')
        if pose is None:continue
        poses.add(pose)
        pos=root['CFrame'].p
        if prior is not None:
            delta=float(np.linalg.norm(pos-prior))
            if pose==lastPose and pose in ('Hover','Set','Edge','Land'):assert delta<1e-8,(pose,delta)
            maxMove=max(maxMove,delta)
            if pose!='Leap' and lastPose!='Leap':maxWalk=max(maxWalk,delta)
        if pose not in ('Edge','Leap','Land') and s['pose'] not in ('Edge','Leap','Land'):
            maxErr=max(maxErr,abs(char['Balance']-s['balance']))
        prior=pos
        lastPose=pose
    assert api["completed"][player] == span
    assert {"Set","Reach","Plant","Edge","Leap","Land"} <= poses
    # Bound a leap frame by the steepest arc tangent and pose clock rate.
    # Include the lateral bend of the path in the horizontal speed.
    slope = abs(C["Bend"][span]) * math.pi / P["length"](span)
    horizontal = (C["Gap"] + 2*C["Margin"]) * math.hypot(1, slope)
    leap_limit = math.hypot(horizontal, 4*C["Height"]) * dt*C["CatchUp"]/C["Leap"]
    assert maxErr < .06 and maxWalk < .13 and maxMove <= leap_limit, (ms,maxErr,maxWalk,maxMove)
    capture['stop'](char)
    print(span,ms,round(clock,2),len(poses),round(maxErr,5),round(maxWalk,5),round(maxMove,5),flush=True)
    return last


if __name__ == "__main__":
    rules()
    print("span RTT(ms) duration(s) poses meter_error walk_max travel_max")
    previous = 0
    for span in (2, 3, 4):
        for delay in ((0, 200, 100, 300) if span == 2 else (0, 200)):
            previous = net_test(span, delay, previous)
