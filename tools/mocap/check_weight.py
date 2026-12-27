"""Measure the exported Weight clip using the same R15 rig and boxes as retarget.py."""
from weight import ATT, DEST, JOINTS, V, np, world, read, travel, BODY_BOXES, seg_box_hits, feet


def check():
    _, grip, data = read(DEST)
    assert len(data) == 450
    collisions, slides, joins = [], [], []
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
            if any(seg_box_hits(sword.point(V([0,-.3,0])), tip, w[p], V(h)) for p,h in BODY_BOXES.items()):
                collisions.append(start+j)
            for side, goal in zip(("Right","Left"),feet(i,t)):
                foot = w[side+"Foot"].point(V(ATT[side+"Foot",side+"Ankle"]))
                foot[2] -= travel(i,t)
                if goal[1] > -2.85999:
                    anchors.pop(side,None)
                else:
                    ref = anchors.setdefault(side, foot)
                    slides.append(np.linalg.norm((ref-foot)[[0,2]]))
                worst = max(worst,abs(goal[1]-foot[1]))
            if j == 30:
                contact = np.round([-tip[2],tip[0],tip[1]],3)
        print(i+1, "forward/right/up", contact, "max ankle height error",round(worst,4))
    print("Body clips",len(collisions), collisions[:15], "max planted drift",round(max(slides),5),
          "max seam degrees",round(max(joins),4))


if __name__ == "__main__":
    check()
