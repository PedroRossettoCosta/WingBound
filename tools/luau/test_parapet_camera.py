"""T-077. Runs ParapetCamera in mini.py with a made-up walk and measures what is on screen.
python -I tools/luau/test_parapet_camera.py [-v]
The normal Roblox camera, the clock and the step sequence are stand-ins. Not a look check.
"""
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))
sys.dont_write_bytecode = True
import numpy as np
import mini
from mini import CF, Table, V3

SRC = Path(__file__).resolve().parents[2] / "src/Shared"
SCREENS = {"phone": 844 / 390, "small phone": 667 / 375, "tablet": 4 / 3}
LENGTH, HIPS = 30.0, 3.0


class Script:
    def get(self, k):
        return self if k == "Parent" else (lambda n: n) if k == "WaitForChild" else k


def load():
    files = {p.stem: str(p) for p in [*SRC.glob("*.luau"), *SRC.glob("Modules/Parapet*.luau")]}
    require, service = mini.world(files)
    G = next(c.cell_contents for c in require.__closure__ if isinstance(c.cell_contents, dict) and "CFrame" in c.cell_contents)
    G["script"] = Script()
    G["Enum"] = Table(RenderPriority=Table(Camera=Table(Value=200)), CameraType=Table(Custom="Custom"))
    G["CFrame"]["lookAlong"] = lambda p, d: mini.look_at(p, p + d)
    G["Vector3"]["zAxis"] = V3(0, 0, 1)
    G["table"]["clear"] = lambda t: t.clear()
    G["string"]["format"] = lambda f, *a: f
    # Four stretches of 30 from docs/art/parapet-look.md, so the test does not wait for the new world.
    stands = [(32, 262, 20), (33, 218, 8), (35, 180, 8), (34, 142, 8), (32, 99, 18)]
    real = G["require"]

    def patched(n):
        if n == "ConfigWorld":
            return Table(Bridge=Table(PLATFORMS=Table(enumerate((Table(topCenter=V3(0, y, z), size=V3(9, 6, d)) for y, z, d in stands), 1))))
        if n == "Config":
            return Table(Impact=Table(ReducedMotion=False))
        return real(n)
    G["require"] = patched
    config = real("ConfigParapet")
    config["Bend"] = Table(enumerate((1.5, -1.5, 1.5, -1.5), 1))
    return real, service


require, service = load()
C, Path_, Module = require("ConfigParapetCamera"), require("ParapetPath"), require("ParapetCamera")
bound = {}
service.p["BindToRenderStep"] = lambda name, order, fn: bound.__setitem__(name, (order, fn))
service.p["UnbindFromRenderStep"] = lambda name: bound.pop(name, None)


class Cam(mini.Inst):
    pass


def walk(fps, span):
    """Yields (dt, root CFrame, state). Slow and shaky on purpose, near-falls included."""
    t, d, step, gap = 0.0, 0.0, 1, LENGTH * .59 if span > 1 else 99

    def play(pose, time, a, b, tip, lift=0):
        nonlocal t
        n = max(1, round(time * fps))
        for i in range(1, n + 1):
            k = i / n
            t += 1 / fps
            along = a + (b - a) * (k * k * (3 - 2 * k))
            height = lift * 4 * k * (1 - k)
            cf = Path_["frame"](span, along)
            yield 1 / fps, cf + V3(0, HIPS + height, 0), Table(span=span, step=step, pose=pose, phase=min(1, k * max(1, time)) if pose == "Hover" else k,
                                                               balance=max(-1, min(1, tip(k))), lean=0, distance=along, height=height, gust=0, pushing=False, wet=False), t
    while d < LENGTH - .8:
        s = 1 if step % 2 else -1
        size = (.35, .6, .95)[step % 3]
        yield from play("Set", .2, d, d, lambda k: 0)
        yield from play("Reach", .4, d, d + .2, lambda k: s * size * k)
        if step % 3:
            yield from play("Hover", (0, .3, 2)[step % 3], d + .2, d + .2, lambda k: s * size * (1 - k))
        yield from play("Plant", .4, d + .2, d + .8, lambda k: 0)
        d, step = d + .8, step + 1
        if d >= gap - .8 and d < gap:
            yield from play("Edge", 1.8, d, d, lambda k: 0)
            yield from play("Leap", 1.1, d, gap + 6.6, lambda k: 0, 3)
            yield from play("Land", .8, gap + 6.6, gap + 6.6, lambda k: .4 * (1 - k))
            d = gap + 6.6


def project(cam, fov, aspect, p):
    v = cam.r.T @ (p - cam.p)
    if v[2] > -.1:
        return 9, 9
    h = math.tan(math.radians(fov) / 2)
    return v[0] / -v[2] / (h * aspect), v[1] / -v[2] / h  # -1..1 on screen, y up


def hidden(eye, p, root):
    """Is p behind the body, seen from eye? Torso and head as one box-ish cylinder, legs as a thinner one."""
    for i in range(1, 60):
        q = root.T_(eye + (p - eye) * i / 60)
        if (-1 <= q[1] <= 2.2 and math.hypot(q[0], q[2] * 1.6) < .9) or (-2.8 < q[1] < -1 and abs(q[0]) < .5 and abs(q[2]) < .4):
            return True
    return False


CF.T_ = lambda self, p: self.r.T @ (p - self.p)


def angle(a, b):
    return math.degrees(math.acos(max(-1, min(1, float(a @ b)))))


def run(span, fps, again=False, calm=False):
    bound.clear()
    camera = Cam("Camera")
    player = mini.Inst("Player")
    player.p.update(CameraMinZoomDistance=.5, CameraMaxZoomDistance=128)
    service.p["LocalPlayer"], service.p["ReducedMotionEnabled"] = player, calm
    camera.p.update(FieldOfView=70, CameraType="Custom")
    first = Path_["frame"](span, 0).get("Position").v + [0, HIPS, 0]
    normal = lambda root: CF(mini.look_at(V3(root + [4, 3, 11]), V3(root)).r, root + [4, 3, 11])
    camera.p["CFrame"] = normal(first)
    api = Module["new"](camera)
    if again:  # a second try after a fall: no opening
        for dt, pose, state, t in list(walk(fps, span))[:5]:
            api["update"](api, dt, pose, state)
        api["stop"](api)
        while bound:
            frame(camera, first, 1 / fps)
        assert player.p["CameraMinZoomDistance"] == .5 and camera.p["FieldOfView"] == 70
        camera.p["CFrame"] = normal(first)
    worst = dict(yaw=0, roll=0, turn=0, spin=0, low=9, middle=0, fast=0)
    seen, total, last, places = {}, {}, None, {}
    for dt, pose, state, t in walk(fps, span):
        api["update"](api, dt, pose, state)
        cam, fov = camera.p["CFrame"], camera.p["FieldOfView"]
        root, yawed = pose.p, pose
        look, right = -cam.r[:, 2], cam.r[:, 0]
        roll = math.degrees(math.asin(right[1]))
        if t > C["Enter"]:
            flat = look * [1, 0, 1]
            worst["yaw"] = max(worst["yaw"], angle(flat / np.linalg.norm(flat), pose.r[:, 2] * -1))
            assert pose.r[:, 0] @ right > .8, "left on the stick must stay left on screen"
            assert (cam.p - root) @ (-pose.r[:, 2]) < 0, "camera in front of her"
            worst["roll"] = max(worst["roll"], abs(roll))
            if last:
                worst["turn"] = max(worst["turn"], angle(look, last[0]) / dt)
                worst["spin"] = max(worst["spin"], abs(roll - last[1]) / dt)
                worst["fast"] = max(worst["fast"], np.linalg.norm(cam.p - last[2]) / dt)
            along = Path_["bounds"](span)[0].v[2] - cam.p[2]
            off = abs(cam.p[0] - Path_["frame"](span, along).p[0])
            worst["middle"] = max(worst["middle"], off)
            if along < .4 or along > LENGTH - .4:
                assert off < 2.0, ("too close to the pillars of a stand", t, off)
            worst["low"] = min(worst["low"], cam.p[1] - (root[1] - HIPS - state["height"]))
        last = (look, roll, cam.p)
        if t > C['Enter']:
            where = places.setdefault(state['pose'] if t > 3 else 'Opening', [])
            where.append([v for q in ([0, 2.2, 0], [0, -3, 0]) for v in project(cam, fov, SCREENS['phone'], pose.r @ np.array(q, float) + root)] + [project(cam, fov, SCREENS['phone'], pose.r @ np.array([2.6, .9, 0]) + root)[0]])
        if t <= C["Enter"]:
            continue
        opening = not again and not calm and t < C["Openings"][span]["Hold"] + C["Openings"][span]["Ease"]
        phase = "Opening" if opening else state["pose"]
        points = {"feet": [[0, -3, 0]], "next stone": [[-.45, -3, -1.6], [0, -3, -1.6], [.45, -3, -1.6]], "head": [[0, 2.2, 0]],
                  "arms": [[-2.6, .9, 0], [2.6, .9, 0]], "drop": [[-3, -14, -12], [3, -14, -12]]}
        if state["pose"] in ("Edge", "Leap"):
            lip = (LENGTH * .59 + 6.4 - state["distance"])
            points["next stone"] = [[x, -3 - state["height"], -lip] for x in (-.5, 0, .5)]
        for aspect_name, aspect in SCREENS.items():
            for name, group in points.items():
                on = []
                for q in group:
                    w = yawed.r @ np.array(q, float) + root
                    x, y = project(cam, fov, aspect, w)
                    ok = abs(x) < .97 and -.94 < y < (.80 if name == "head" else .97)
                    if ok and name == "next stone":
                        ok = not hidden(cam.p, w, pose)
                    on.append(ok)
                key = (phase, name, aspect_name)
                total[key] = total.get(key, 0) + 1
                seen[key] = seen.get(key, 0) + (any(on) if name in ("next stone", "drop") else all(on))
    if "-v" in sys.argv:  # -1..1 across the screen, y up
        for k, v in places.items():
            lo, hi = np.min(v, 0), np.max(v, 0)
            print("  %-8s" % k, *("%s %.2f..%.2f" % (n, a, b) for n, a, b in zip(("head x", "head y", "feet x", "feet y", "right hand x"), lo, hi)))
    api["stop"](api)
    # hand-back
    end, prev, body_turn = root, camera.p["CFrame"], []
    for _ in range(int(fps * 1.2)):
        normal_look = frame(camera, end, 1 / fps)
        body_turn.append(normal_look)
        now = camera.p["CFrame"]
        if fps >= 30:
            assert angle(-now.r[:, 2], -prev.r[:, 2]) * fps < 120 and np.linalg.norm(now.p - prev.p) * fps < 40, "hand-back jumps"
        prev = now
    assert not bound and camera.p["FieldOfView"] == 70 and player.p["CameraMinZoomDistance"] == .5
    assert max(angle(b, pose.r[:, 2] * -1) for b in body_turn) < 1, "the shoulder lock would turn the body sideways"
    assert abs(prev.r[1, 0]) < 1e-6, "roll left over"
    return worst, {k: seen[k] / total[k] for k in total}


def frame(camera, body, dt, zoom=12.5):
    """One render frame: our steps around a normal camera that keeps the direction camera.CFrame has. Returns its direction."""
    jobs = sorted(bound.values(), key=lambda j: j[0])
    for order, fn in jobs:
        if order < 200:
            fn(dt)
    look = -camera.p["CFrame"].r[:, 2]
    focus = body + [0, 1.5, 0]
    camera.p["CFrame"] = mini.look_at(V3(focus - look * zoom), V3(focus))
    flat = look * [1, 0, 1]
    for order, fn in jobs:
        if order > 200:
            fn(dt)
    return flat / np.linalg.norm(flat)


def fall():
    """Fall, then respawn 20 studs away while the glide back is running: it must cut, not swoop."""
    bound.clear()
    camera, player = Cam("Camera"), mini.Inst("Player")
    player.p.update(CameraMinZoomDistance=.5, CameraMaxZoomDistance=128)
    service.p["LocalPlayer"], service.p["ReducedMotionEnabled"] = player, False
    steps = list(walk(60, 2))[:200]
    camera.p.update(FieldOfView=70, CameraType="Custom", CFrame=steps[0][1] * CF(None, [0, 2, 12]))
    api = Module["new"](camera)
    api["stop"](api)
    assert not bound, "stop before any update"
    for dt, pose, state, _ in steps:
        api["update"](api, dt, pose, state)
    api["stop"](api)
    api["stop"](api)
    body = pose.p.copy()
    for i in range(10):
        body = body - [0, 40 / 60, 0]
        frame(camera, body, 1 / 60)
    assert bound
    body = body + [0, 18, 9]
    frame(camera, body, 1 / 60)
    assert not bound and np.linalg.norm(camera.p["CFrame"].p - body) < 13.5 and camera.p["FieldOfView"] == 70
    # straight back onto the beam while gliding
    api["update"](api, 1 / 60, pose, state)
    api["stop"](api)
    frame(camera, pose.p, 1 / 60)
    api["update"](api, 1 / 60, pose, state)
    assert not bound
    api["stop"](api)
    camera.p["CameraType"] = "Scriptable"  # a scene took over
    frame(camera, pose.p, 1 / 60)
    assert not bound and camera.p["FieldOfView"] == 70 and player.p["CameraMinZoomDistance"] == .5


bad = []
fall()
jobs = [(s, 60, False, False) for s in (1, 2, 3, 4)] + [(2, 15, False, False), (3, 30, True, False), (4, 30, False, True)]
if len(sys.argv) > 1 and sys.argv[1].isdigit():
    jobs = [jobs[int(sys.argv[1])]]
for job in jobs:
    worst, share = run(*job)
    print("stretch %d, %d fps%s%s:" % (job[0], job[1], ", second try" if job[2] else "", ", reduced motion" if job[3] else ""),
          " ".join("%s %.1f" % kv for kv in worst.items()))
    if job[1] >= 30:
        for key, limit in (("yaw", 32), ("roll", 3.2), ("turn", 35), ("spin", 9), ("fast", 13)):
            if worst[key] > limit:
                bad.append((job, key, round(worst[key], 1), limit))
    if job[3] and worst["roll"] > .01:
        bad.append((job, "roll with reduced motion"))
    if worst["low"] < 2:
        bad.append((job, "camera low", worst["low"]))
    for (pose, name, screen), part in share.items():
        need = .95 if name in ("feet", "next stone", "head") else .9 if name == "drop" else .85
        if pose in ("Leap",) and name != "next stone" or pose == "Opening" and name in ("arms", "drop"):
            need = .6 if pose == "Leap" else 0
        if part < need:
            bad.append((job, pose, name, screen, "%.0f%%" % (part * 100)))
for b in bad:
    print("FAIL", *b)
print("failed" if bad else "Parapet camera passed")
sys.exit(1 if bad else 0)
