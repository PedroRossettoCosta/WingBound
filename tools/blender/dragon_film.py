"""T-084. Films the real DragonRig: a moving picture (GIF, real time) per clip, from the side and from behind at three quarters.

    python tools/blender/dragon_film.py <out dir> [--model standin.glb] [--clips glide,beat,climb,bank,dive,land,hover,scene,takeoff]
        [--who wild,ridden] [--bare] [--sheet] [--fps 30|60] [--jobs 4]
Starts Blender in the background itself (set BLENDER if it is not in the usual place).
--model  a .glb whose name holds the dragon's id (Red ...). Without it the 48-bone stand-in is made from the 3D Artist's V2 Red.
--bare   hides the wings: the body alone must read as flying.
scene    the whole scene before a trial through its own camera (LandingShots): player as a box figure, a ring of trees. Wild only.
takeoff  a wild dragon leaves its clearing, from a held camera low behind the player. Wild only.
--sheet  also stills: 8 pictures over the whole clip (_strip), and one whole wing beat in 8 pictures if there is one (_beat).
--fps    frames a second at which the game code runs; the GIF always shows 30.
--model x.glb@6.68   the same shape as a giant of that size: clips takeoff, land and paw from a held camera at the side, wild only.
The posts and lines on the ground stand 10 studs apart. The picture moves with the dragon's root, so what you see move is the pose.
Wild flies LandingPath, ridden the server's flight rules with a level root and a seated rider on DragonRig.seat.
"""
import argparse
import math
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "luau"))
import numpy as np  # noqa: E402

BLENDER = os.environ.get("BLENDER", r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe")
W, H = 448, 300
VIEWS = ("side", "behind")


def arguments(argv):
    p = argparse.ArgumentParser()
    p.add_argument("out")
    p.add_argument("--model")
    p.add_argument("--clips", default="glide,beat,climb,bank,dive,land")
    p.add_argument("--who", default="wild,ridden")
    p.add_argument("--bare", action="store_true")
    p.add_argument("--sheet", action="store_true")
    p.add_argument("--fps", type=int, default=60, choices=(30, 60))
    p.add_argument("--jobs", type=int, default=4)
    return p.parse_args(argv)


def start():
    """Plain Python: one Blender per clip, a few at a time."""
    a = arguments(sys.argv[1:])
    os.makedirs(a.out, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        if not a.model:
            import test_dragon_motion as motion
            a.model = os.path.join(tmp, "standin_Red.glb")
            subprocess.run([sys.executable, os.path.join(HERE, "dragon_standin.py"), os.path.join(motion.MODELS, "WB_DragonV2_Medium_Red.glb"), a.model], check=True, stdout=subprocess.DEVNULL)

        def one(job):
            clip, who = job
            command = [BLENDER, "-b", "--factory-startup", "-P", os.path.abspath(__file__), "--", os.path.abspath(a.out), "--model", os.path.abspath(a.model),
                       "--clips", clip, "--who", who, "--fps", str(a.fps)] + ["--bare"] * a.bare + ["--sheet"] * a.sheet
            r = subprocess.run(command, capture_output=True, text=True, errors="replace")
            lines = [x for x in (r.stdout + r.stderr).splitlines() if x.startswith("FILM")]
            return "\n".join(lines) if any(x.startswith("FILM done") for x in lines) else "FAILED %s %s\n%s" % (clip, who, (r.stdout + r.stderr)[-1800:])
        bad = False
        with ThreadPoolExecutor(a.jobs) as pool:
            for text in pool.map(one, [(c, w) for w in a.who.split(",") for c in a.clips.split(",") if c not in ("scene", "takeoff") or w == "wild"]):
                print(text, flush=True)
                bad = bad or "FAILED" in text
    sys.exit(1 if bad else 0)


# ---- from here on inside Blender
B = np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]])  # Roblox -> Blender axes
FIGURE = (  # a standing box figure's trunk and head, measured from its root: size, place, colour
    ((2, 2, 1), (0, 0, 0), (0.08, 0.2, 0.55)), ((1.2, 1.2, 1.2), (0, 1.6, 0), (0.8, 0.55, 0.4)),
)

PLAYER = FIGURE + (((0.9, 2, 0.9), (-0.5, -2, 0), (0.06, 0.06, 0.08)), ((0.9, 2, 0.9), (0.5, -2, 0), (0.06, 0.06, 0.08)),
                      ((0.8, 2, 0.8), (-1.45, 0, 0), (0.08, 0.2, 0.55)), ((0.8, 2, 0.8), (1.45, 0, 0), (0.08, 0.2, 0.55)))


def film(a):
    import bpy
    import test_dragon_motion as motion
    import test_parapet as gif
    from rider import boxes as rider_boxes
    from mathutils import Matrix, Vector

    clip, who = a.clips, a.who
    huge = "@" in os.path.basename(a.model) and a.model.split("@")[-1][:1].isdigit()  # model.glb@6.68: a giant (tools/luau/giants.py)
    whole = clip in ("scene", "takeoff") or huge and clip in ("land", "paw") and who == "wild"
    if whole:
        global W, H, VIEWS
        W, H, VIEWS = 640, 342, ("scene",)  # a phone in landscape
    d = motion.load(a.model)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene

    def material(rgb):
        m = bpy.data.materials.new("m")
        m.diffuse_color = (*rgb, 1)
        return m

    def solid(points, faces, colors, which=None, smooth=False):
        me = bpy.data.meshes.new("m")
        me.from_pydata(np.asarray(points).tolist(), [], np.asarray(faces).tolist())
        for c in colors:
            me.materials.append(material(c))
        if which is not None:
            me.polygons.foreach_set("material_index", np.asarray(which, np.int32))
        if smooth:
            me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
        o = bpy.data.objects.new("o", me)
        sc.collection.objects.link(o)
        return o

    # the dragon: points that sit on texture seams are one point here, so the light runs over them
    keep = np.ones(len(d.tris), bool) if not a.bare else (d.wing[d.tris].max(1) < 0.5)
    _, first, same = np.unique(np.round(d.points, 4), axis=0, return_index=True, return_inverse=True)
    tris, part = same.ravel()[d.tris][keep], d.part[keep]
    flat = (tris[:, 0] != tris[:, 1]) & (tris[:, 1] != tris[:, 2]) & (tris[:, 0] != tris[:, 2])
    dragon = solid(d.points[first] @ B.T, tris[flat], ((0.5, 0.07, 0.045), (0.75, 0.2, 0.08), (0.95, 0.6, 0.05)), part[flat], True)

    cube = np.array([[x, y, z] for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (-0.5, 0.5)])
    sides = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    # in the saddle: the body and pose the game shows (SADDLE_POSE in AnimController)
    figure = [(s, np.eye(3), p, c) for s, p, c in PLAYER] if whole else [b[1:] for b in rider_boxes()]
    rider = solid(np.concatenate([((cube * s) @ r.T + p) @ B.T for s, r, p, _ in figure]), [[i + 8 * k for i in f] for k in range(len(figure)) for f in sides],
                  [f[3] for f in figure], [k for k in range(len(figure)) for _ in sides])
    rider.hide_render = who == "wild" and not whole

    shots, beats, last = [], [], None
    every = a.fps // 30
    for i, (t, cf, air, climb) in enumerate(motion.frames(d, clip, who, a.fps)):
        n = d.rig["beats"](d.model)
        if n is not None and last is not None and n > last:
            beats.append(i)
        last = n
        if i % every == 0:
            seat = cf * d.seat()
            shots.append((i, t, cf, d.skin()[first] @ cf.r.T + cf.p, seat, climb, d.view if whole else None))
    # one whole beat, the one nearest to the middle of the clip
    pairs = list(zip(beats, beats[1:]))
    beat = min(pairs, key=lambda b: abs(b[0] + b[1] - 2 * i * 0.5), default=None)

    # the ground: real for landings, otherwise under the lowest place of the clip, so that it shows the speed
    roots = np.array([s[2].p for s in shots])
    floor = 0.0 if clip in ("land", "scene", "takeoff", "paw") else roots[:, 1].min() - 14
    lo, hi = np.floor(roots.min(0) / 10) * 10 - 120, np.ceil(roots.max(0) / 10) * 10 + 120
    if huge:
        lo, hi = lo - 380, hi + 380
    ground = lambda x, z, y=0.0: [x, -z, floor + y]  # noqa: E731
    solid([ground(lo[0], lo[2]), ground(hi[0], lo[2]), ground(hi[0], hi[2]), ground(lo[0], hi[2])], [(0, 1, 2, 3)], ((0.4, 0.56, 0.32),))
    points, faces = [], []
    for axis in (0, 2):
        for at in np.arange(lo[axis], hi[axis] + 1, 10):
            other = 2 - axis
            ends = [(at - 0.12, lo[other]), (at + 0.12, lo[other]), (at + 0.12, hi[other]), (at - 0.12, hi[other])]
            faces.append([len(points) + k for k in range(4)])
            points += [ground(p, q, 0.05) if axis == 0 else ground(q, p, 0.05) for p, q in ends]
    solid(points, faces, ((0.24, 0.36, 0.2),))
    posts, faces = [], []
    if whole:
        stem = np.array([[math.cos(w), math.sin(w)] for w in np.arange(6) * math.pi / 3])
        for ring, count in () if huge else ((42, 16), (52, 22), (64, 28)):  # the woods begin about 34 studs from the middle (ConfigDragon.Landing)
            for k in range(count):
                w, tall = (k + ring % 3 / 3) / count * 2 * math.pi, 34 + 7 * math.sin(k * 5.3 + ring)
                if math.hypot(math.cos(w) * ring - d.low[0], -math.sin(w) * ring - d.low[2]) < 10:
                    continue  # the game picks a place without a pine around the lens
                for low, high, wide, tip in ((0, tall * 0.35, 1.1, 1.0), (tall * 0.2, tall * 0.65, 7.5, 2.5), (tall * 0.5, tall, 5.5, 0.1)):
                    base, at = len(posts), np.array([math.cos(w) * ring, math.sin(w) * ring])
                    posts += [[*(at + p * r), h] for r, h in ((wide, low), (tip, high)) for p in stem]
                    faces += [[base + n, base + (n + 1) % 6, base + 6 + (n + 1) % 6, base + 6 + n] for n in range(6)]
        if posts:
            solid(posts, faces, ((0.13, 0.27, 0.15),))
        posts, faces = [], []
    for x in [] if whole else np.arange(lo[0], hi[0] + 1, 20):
        for z in np.arange(lo[2], hi[2] + 1, 20):
            if np.hypot(roots[:, 0] - x, roots[:, 2] - z).min() < (13 if clip == "land" else 0):
                continue
            base = len(posts)
            posts += [(np.array(ground(x, z, 1.5)) + c * [0.6, 0.6, 3]).tolist() for c in cube]
            faces += [[base + k for k in f] for f in sides]
    solid(posts, faces, ((0.85, 0.85, 0.8),))

    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.sensor_fit = "VERTICAL"
    cam.data.angle, cam.data.clip_end = math.radians(42), 600 if not huge else 2500
    r = sc.render
    r.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light, sh.color_type, sh.show_shadows, sh.shadow_intensity, sh.show_cavity = "STUDIO", "MATERIAL", True, 0.3, True
    sc.view_settings.view_transform = "Standard"
    sc.world = bpy.data.worlds.new("w")
    sh.background_type = "VIEWPORT"
    sh.background_color = (0.45, 0.6, 0.75)
    r.resolution_x, r.resolution_y, r.resolution_percentage = W, H, 100
    r.image_settings.file_format, r.image_settings.color_mode = "BMP", "RGB"
    for k in dir(r):
        if k.startswith("use_stamp_"):
            setattr(r, k, k == "use_stamp_note")
    r.use_stamp, r.stamp_font_size = True, 14
    r.stamp_background = (0, 0, 0, 0.45)

    tmp = tempfile.mkdtemp()
    shot = os.path.join(tmp, "p.bmp")

    def picture():
        r.filepath = shot
        bpy.ops.render.render(write_still=True)
        raw = open(shot, "rb").read()
        at, wide, bits = int.from_bytes(raw[10:14], "little"), (W * 3 + 3) // 4 * 4, int.from_bytes(raw[28:30], "little")
        assert bits == 24, bits
        return np.frombuffer(raw, np.uint8, wide * H, at).reshape(H, wide)[::-1, :W * 3].reshape(H, W, 3)[..., ::-1]

    def look(eye, aim):
        cam.location = eye
        cam.rotation_euler = (aim - eye).to_track_quat("-Z", "Y").to_euler()

    size = d.size / 1.08
    yaw, pictures = None, []
    for i, t, cf, skin, seat, climb, lens in shots:
        now = motion.heading_of(cf)
        yaw = now if yaw is None else yaw + motion.wrap(now - yaw) * 0.12  # the camera turns with it, a little late
        dragon.data.vertices.foreach_set("co", (skin @ B.T).astype(np.float32).ravel())
        dragon.data.update()
        if whole:
            seat = motion.mini.look_at(d.player, motion.mini.V3(0, d.player.v[1], 0))
        m = np.eye(4)
        m[:3, :3], m[:3, 3] = B @ seat.r @ B.T, B @ seat.p
        rider.matrix_world = Matrix(m.tolist())
        ahead, right = np.array([-math.sin(yaw), 0, -math.cos(yaw)]), np.array([math.cos(yaw), 0, -math.sin(yaw)])
        aim = cf.p + np.array([0, 4.8, 0]) * size
        speed = np.linalg.norm(cf.p - before) / (t - was) if pictures else None
        before, was = cf.p, t
        pair = []
        for view in VIEWS:
            if whole:
                cam.data.angle = math.radians(lens["fov"])
                look(Vector((B @ lens["eye"].v).tolist()), Vector((B @ lens["aim"].v).tolist()))
                r.stamp_note_text = "left %+.2f s" % (d.touch - t) if clip == "scene" else "touch %+.2f s" % (t - d.touch) if clip == "land" else "hit %+.2f s" % (t - d.touch) if clip == "paw" else "take-off %+.2f s" % (t - d.touch)
                pair.append(picture())
                continue
            eye = aim + (right * -30 + [0, 1.5, 0] + ahead * -1 if view == "side" else ahead * -21 + right * 14 + [0, 8.5, 0]) * size
            eye[1] = max(eye[1], floor + 1)
            look(Vector((B @ eye).tolist()), Vector((B @ (aim + (ahead * -1 if view == "side" else 0) * size)).tolist()))
            r.stamp_note_text = "%s %s %.2f s" % (who, clip, t) if view == "side" else "%s studs/s, climb %+.0f%s" % ("-" if speed is None else "%.0f" % speed, climb, "" if d.touch is None else ", touch %+.2f s" % (t - d.touch))
            pair.append(picture())
        pictures.append(np.concatenate(pair, 1))

    name = "%s_%s%s%s" % (d.id + ("_%g" % d.size if huge else ""), clip, "_" + who, "_bare" if a.bare else "")
    parts = [np.array(pictures[i:i + 12]) for i in range(0, len(pictures), 12)]
    pal, near = gif.colors(np.concatenate([q[::4] for q in parts]))
    path = os.path.join(a.out, name + ".gif")
    write_gif(path, pictures, pal, near, gif.squeeze)
    print("FILM", path, "%d pictures" % len(pictures))
    if a.sheet:
        def still(at, kind, note):  # 8 pictures, side and behind: 2 rows of 4 for each
            cells = [pictures[k] for k in at]
            rows = [np.concatenate([c[:, W * v:W * (v + 1)] for c in cells[k:k + 4]], 1) for v in range(len(VIEWS)) for k in range(0, len(cells), 4)]
            to = os.path.join(a.out, name + kind)
            gif.save(to, np.concatenate(rows) / 255)
            print("FILM", to, note)
        still([round(k * (len(pictures) - 1) / (15 if whole else 7)) for k in range(16 if whole else 8)], "_strip.png", "the whole clip")
        if beat and not whole:
            still([min(range(len(shots)), key=lambda s: abs(shots[s][0] - beat[0] - (beat[1] - beat[0]) * k / 8)) for k in range(8)], "_beat.png", "one beat, %.2f s" % ((beat[1] - beat[0]) / a.fps))
        else:
            print("FILM no whole wing beat in %s %s" % (clip, who))
    print("FILM done")


def write_gif(path, pictures, pal, near, squeeze):
    """Real time, 30 pictures a second."""
    import struct
    with open(path, "wb") as f:
        h, w = pictures[0].shape[:2]
        f.write(b"GIF89a" + struct.pack("<HHBBB", w, h, 0xF7, 0, 0) + pal.tobytes() + b"\x21\xff\x0bNETSCAPE2.0\x03\x01\0\0\0")
        for i, p in enumerate(squeeze((np.array(pictures), near))):  # 3, 3 and 4 hundredths: 30 a second
            f.write(b"\x21\xf9\x04\x04" + struct.pack("<H", 60 if i == len(pictures) - 1 else 4 if i % 3 == 2 else 3) + b"\0\0," + struct.pack("<HHHHB", 0, 0, w, h, 0) + p)
        f.write(b";")


if "bpy" in sys.modules or "--" in sys.argv:
    film(arguments(sys.argv[sys.argv.index("--") + 1:]))
elif __name__ == "__main__":
    start()
