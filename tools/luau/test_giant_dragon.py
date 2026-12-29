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
