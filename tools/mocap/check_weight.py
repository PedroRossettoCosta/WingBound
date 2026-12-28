"""Measure the exported Weight clip using the same R15 rig and boxes as retarget.py."""
import numpy as np
from retarget import ATT, BODY_BOXES, seg_box_hits
from weight import DEST, V, world, read, travel, feet


# Conservative arm extents cover both sides of the R15 hinge.
BOXES = dict(BODY_BOXES)
for side in ("Left", "Right"):
    for bone in ("UpperArm", "LowerArm"):
        BOXES[side+bone] = (.45, .55, .45)


def interpolate(a, b, u):
    # Match shortest-arc quaternion interpolation between consecutive poses.
    qa, qb = [row[:60].reshape(15,4) for row in (a,b)]
    qb = qb*np.where((qa*qb).sum(1,keepdims=True)<0,-1,1)
    theta = np.arccos((qa*qb).sum(1,keepdims=True).clip(0,1))
    q = (1-u)*np.sinc((1-u)*theta/np.pi)*qa + u*np.sinc(u*theta/np.pi)*qb
    return np.r_[q.ravel(),(1-u)*a[60:]+u*b[60:]]


def check():
    _, grip, data = read(DEST)
    assert len(data) == 450
    collisions, slides, joins = [], [], []
    chest, head, lowest = 0, 0, 0
    q = np.array(data)[:,:60].reshape(6,75,15,4)
    q /= np.linalg.norm(q,axis=3,keepdims=True)
    dots = (q[:,1:]*q[:,:-1]).sum(axis=3)
    jump = np.degrees(2*np.arccos(np.abs(dots).clip(0,1))).max()
    print("Largest frame change in degrees",round(jump,2))
    assert jump < 45
    for i in range(6):
        start = 75*i
        if 0 < i < 5:
            a, b = [data[k][:-3].reshape(15,4) for k in (start-30, start)]
            dots = (a*b).sum(1)/(np.linalg.norm(a,axis=1)*np.linalg.norm(b,axis=1))
            joins.append(np.degrees(2*np.arccos(abs(dots).clip(0,1))).max())
        worst = 0
        anchors = {}
        for j in range(75):
            t = j/30
            w = world(data[start+j])
            sword = w["RightHand"] * grip
            tip = sword.point(V([0,-4.4,0]))
            for part in ("UpperTorso", "Head"):
                forward = w[part].r[:,2]
                yaw = abs(np.degrees(np.arctan2(forward[0],forward[2])))
                if part == "Head":
                    head = max(head,yaw)
                else:
                    chest = max(chest,yaw)
            lowest = min(lowest,tip[1])
            for u in (0, .25, .5, .75):
                if j == 74 and u:
                    continue
                sub = world(interpolate(data[start+j],data[start+j+1],u)) if u else w
                blade = sub["RightHand"] * grip
                base = blade.point(V([0,-.3,0]))
                end = blade.point(V([0,-4.4,0]))
                for p, h in BOXES.items():
                    if seg_box_hits(base,end,sub[p],V(h)):
                        collisions.append((i+1,j+u,p))
            for side, goal in zip(("Right","Left"),feet(i,t)):
                foot = w[side+"Foot"].point(V(ATT[side+"Foot",side+"Ankle"]))
                if i in (3, 5) and j == 20:
                    assert foot[1] > -2.86 + (.6 if i == 3 else 1.3)
                foot[2] -= travel(i,t)
                if goal[1] > -2.85999:
                    anchors.pop(side,None)
                else:
                    ref = anchors.setdefault(side, foot)
                    slides.append(np.linalg.norm((ref-foot)[[0,2]]))
                worst = max(worst,abs(goal[1]-foot[1]))
            if j == 30:
                assert 5 <= -tip[2] <= 7 and abs(tip[0]) < 1
                assert abs(feet(i,t)[0][1]+2.86) < .001
                contact = np.round([-tip[2],tip[0],tip[1]],3)
        assert worst < .001
        print(i+1, "forward/right/up", contact, "max ankle height error",round(worst,4))
    print("Max chest and head yaw",round(chest,2),round(head,2),"lowest tip",round(lowest,3))
    assert head <= 30 and lowest > -3.19
    assert not collisions, collisions
    assert max(slides) < .001 and max(joins) < .01
    print("Body clips",len(collisions), collisions[:15], "max planted drift",round(max(slides),5),
          "max seam degrees",round(max(joins),4))


if __name__ == "__main__":
    check()
