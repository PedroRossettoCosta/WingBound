"""Offline T-095 integration against the artist's companion GLB and production modules."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_dragon_motion as m
import numpy as np

path = Path(sys.argv[1]) if len(sys.argv)>1 else Path(m.MODELS)/"WB_DragonV4_Black.glb"
d = m.load(str(path))
field = d.config["Fields"][d.id]
assert len(d.names) == 49 and d.whole
slow = (field["motion"]/1.08)**0.5
a = d.model.attr
a.update(DragonScale=field["motion"], FlightTimeScale=slow, BackHeight=field["back"],
         RiderHeight=field["saddle"], RiderForward=field["forward"], GiantV4=True)
home = m.mini.CF() + m.mini.V3(330, 0, -120)
d.pose(m.CLOCK-1, False, m.mini.CF())  # mini stores rest WorldCFrame at origin
dive = d.config["Landing"]["Dive"]*slow
touch = 24+dive
a.update(SkyHome=home, SkyAt=m.CLOCK)
peak = 0
for i in range(int(touch*10)+2):
    t = min(touch, i/10)
    left = None if t < 24 else touch-t
    if left is not None:
        a.update(LandAt=m.CLOCK+touch, LandCF=home, Act="Land", ActAt=m.CLOCK+touch, ActFor=0.2)
    cf, ready = d.path["giant"](home,t,slow,left)
    d.pose(m.CLOCK+t, t<touch, cf)
    peak = max(peak, cf.p[1])
    if t<2.2: assert np.allclose(cf.p, home.p)
assert ready and np.allclose(cf.p,home.p) and peak>100
print("Wild touchdown at", cf.p, "peak", round(peak), flush=True)
for act in ("Watch","Roar","Swipe","Sweep","Breath","Bow"):
    t += 4
    a.update(Act=act,ActAt=m.CLOCK+t,ActFor=2.1,ActHold=0.6 if act=="Swipe" else 0)
    for i in range(-21,16):
        d.pose(m.CLOCK+t+i/10, False, home)
        assert np.isfinite([joint.p for joint in d.places().values()]).all()
    print(act,flush=True)

# A mount is a fresh clone. Feed the rendered drive and server descent curve
# to the actual rig, then compare seat against the deformed mesh.
mount = m.load(str(path))
mount.model.attr.update({k:a[k] for k in ("DragonScale","FlightTimeScale","RiderHeight","RiderForward","BackHeight","GiantV4")})
mount.pose(m.CLOCK-1,False,m.mini.CF())
mount.config["SeatForward"] = field["forward"]  # sample the skin at the giant saddle
saddle = mount.saddle()
cfg = dict(mount.config)
cfg.update(Speed=field["speed"],Climb=cfg["Climb"]*slow,ClimbEase=cfg["ClimbEase"]/slow)
ride = m.Ride(cfg,0)
ride.velocity *= 0
ride.altitude = cfg["Clearance"]
up,side = [],[]
fps = 30
for i in range(18*fps):
    t = i/fps
    if i == 8*fps: ride.mode = "Land"
    steer = [0,1,-1] if t<1.4 else [0,0,-1] if t<5 else [0,-1,-1] if t<5.5 else [0,0,0]
    ride.step(steer,1/fps)
    drive = m.mini.Table(velocity=m.mini.V3(ride.velocity+[0,ride.climb,0]),turn=0,left=ride.left())
    mount.pose(m.CLOCK+t,ride.mode!="Ground",ride.cframe(),drive)
    if i%10==0:
        height, off = mount.sits(mount.skin(), saddle)
        up.append(height)
        side.append(off)
assert ride.mode=="Ground" and ride.pos[1]<0.01
print("Mounted through touchdown, seat min/max/side",min(up),max(up),max(side))
# Top of the leather pad is just below the hips. Its bottom must intersect the back.
gap = mount.config["PadDrop"] - m.HIPS_LOW
assert 0 <= gap <= 0.3
assert min(up) >= gap and max(up) < gap + field["pad"] and max(side)<0.3
