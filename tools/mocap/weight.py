"""Bake Weight locally from a licensed TCSwordCombo.luau. No clip data is distributed.

python tools/mocap/weight.py [path/to/TCSwordCombo.luau]
Each hit has 30 frames of wind, 30 of recovery and 15 of breathing room.
Game time remains in Config. Right-handed, Y up, forward = -Z.
"""
from pathlib import Path
import math
import re
import sys
import numpy as np
from retarget import (ATT, JOINTS, CF, fk, joint_row, two_bone,
                      quat_to_mat, unit, frame_y_z)

DEST = Path(__file__).resolve().parents[2] / "src/Shared/Mocap/TCSwordWeight.luau"
V = np.array
X, Y, Z = np.eye(3)
rad = math.radians
DIST = [1.5, 1.5, 1.5, 1.5, 3, 4]


def turn(axis, degrees):
    a = rad(degrees) / 2
    return quat_to_mat([*(axis * math.sin(a)), math.cos(a)])


def ease(x):
    x = max(0., min(1., x))
    return x*x*(3-2*x)


def mix(a, b, u):
    return a + (b-a)*u


def sample(keys, t):
    for (a, va), (b, vb) in zip(keys, keys[1:]):
        if t <= b:
            return mix(va, vb, ease((t-a)/(b-a)))
    return keys[-1][1]


def world(row):
    rots = {"HumanoidRootPart": np.eye(3)}
    for j, (p, c) in enumerate(JOINTS.values()):
        rots[c] = rots[p] @ quat_to_mat(unit(V(row[4*j:4*j+4])))
    return fk(rots, V(row[-3:]))


def read(path):
    text = path.read_text(encoding="utf-8")
    grip_line = next(line for line in text.splitlines() if "grip = CFrame.new" in line)
    g = np.fromstring(grip_line.split("(")[1].split(")")[0], sep=",")
    rows = [np.fromstring(s, sep=",") for s in re.findall(r"\{ ([^{}]+?) \}", text.split("frames = {")[1])]
    return grip_line, CF(g[3:].reshape(3, 3), g[:3]), rows


def limb(start, target, pole, leg):
    # The hinge axis stays perpendicular to the whole limb plane, even at extension.
    a, b = (0.92, 1.009) if leg else (math.hypot(.501,.774), .807)
    mid, end = two_bone(start, target, pole, a, b)
    axis = unit(np.cross(start-end, -pole if leg else pole))
    def bone(up):
        return np.column_stack((axis, unit(up), unit(np.cross(axis, up))))
    return bone(start-mid), bone(mid-end), end


# Pelvis and chest facing, pitch, drop, forward carry, load on the lead side.
GUARD = V([70, 50, 4, .19, 0, 0])
LOAD = V([[29, 10, 3, .13, -.14, -.12], [67, 71, 9, .30, -.08, -.06],
          [34, 14, 17, .50, -.08, -.14], [64, 39, -7, .12, -.05, -.06],
          [38, 15, 24, .66, -.24, -.16], [36, 17, -9, .13, -.13, -.1]])
HIT = V([[59, 47, 16, .48, .22, .14], [25, 22, 12, .48, .23, .13],
         [59, 52, 6, .32, .15, .10], [53, 40, 31, .66, .22, .14],
         [73, 65, 26, .78, .26, .10], [65, 52, 38, .77, .27, .16]])
BRAKE = V([[79, 98, 17, .51, .22, .14], [9, -24, 18, .52, .22, .1],
           [78, 96, 0, .26, .12, .10], [55, 56, 34, .66, .25, .16],
           [72, 76, 33, .84, .36, .16], [63, 66, 41, .78, .28, .16]])
CANCEL = V([[74, 84, 10, .29, .01, .04], [21, -10, 16, .39, 0, .01],
            [67, 68, 5, .36, 0, 0], [58, 47, 23, .55, .02, .07],
            [65, 57, 10, .30, .05, .05], [63, 57, 23, .52, .13, .08]])

# Wrist waypoints in HRP space, then blade heading and elevation. The next
# windup inherits the actual cancel guard, including the trailing hand.
READY = V([.74, .02, -2.36, -9, 12])
WIND = V([[1.63, 1.32, -.36, 105, 48], [-.65, .68, -1.39, -126, 9],
          [1.52, -.52, -.83, 108, -32], [.16, 2.04, -1.12, -6, 111],
          [1.83, -.93, -.31, 37, 2], [1.06, 2.15, -.50, 66, 120]])
CONTACT = V([[2.05, .20, -1.75, -20, 17], [1.79, .45, -1.59, -17, 19],
             [1.76, -.16, -1.74, -22, 24], [2.08, .11, -1.75, -21, 16],
             [1.83, -.73, -2.36, -16, 22], [2.07, .01, -1.78, -18, 13]])
FOLLOW = V([[-.71, -.20, -2.14, -98, -25], [1.98, .39, -.82, 87, -7],
            [-.52, 1.55, -1.34, -94, 48], [.65, -.55, -2.43, -62, -23],
            [1.54, -.53, -3.07, -10, 7], [.18, -.56, -2.47, -45, -21]])
END = V([[-.86, .12, -1.21, -122, -9], [1.69, -.28, -.54, 102, -22],
         [-.47, 1.78, -.95, -71, 73], [.41, -.45, -1.59, -96, -18],
         [.86, -.1, -1.8, -12, 8], [.32, -.48, -2.27, -90, -17]])


def travel(i, t):
    return DIST[i]*min(1, max(0, (t-.6)/.4))


def airborne(i, t):
    # The fourth cut bounds out of the rising cut. The heavy takes off later
    # in real seconds and hangs longer. Touch down just before the hit.
    if i not in (3, 5):
        return 0.
    start, height = (.29, .63) if i == 3 else (.38, 1.38)
    u = (t-start)/(.935-start)
    return max(0., 4*u*(1-u))*height


def feet(i, t):
    # The front shoe lands before the hit. The rear shoe pushes off, then
    # gathers under the pelvis. Resolve both tracks in world space first.
    d, moved = DIST[i], travel(i, t)
    reach = [1., 1., .96, 1.04, 1.58, 1.19][i]
    front = ease((t-.52)/.46)
    back = ease((t-(.68 if d < 2 else .60)) / (.60 if d < 2 else .47))
    recover = ease((t-1.16)/.34)
    lead = mix(.86, d+reach, front) - moved - (reach-.86)*recover
    rear = .64 + moved - d*back
    # Extend the trailing leg before gathering from the long lunge.
    if i == 4:
        rear += .52 * ease((t-.78)/.28) * (1-recover)
    # On the long heavy step the rear heel peels up just before root travel.
    heel = .10*ease((t-.47)/.13)*(1-ease((t-.60)/.18)) if i == 5 else 0
    # Lead knee up, trailing boot tucked under the hip. Offset the tuck
    # independently of the airborne translation of the whole skeleton.
    flight = airborne(i,t)
    tuck = flight/(1.38 if i == 5 else .63)
    return (V([.56, -2.86+flight+.24*tuck+.26*math.sin(math.pi*front)+.07*math.sin(math.pi*recover), -lead]),
            V([-.55-.33*math.sin(math.pi*back), -2.86+flight+.42*tuck+heel+.22*math.sin(math.pi*back)+(.13*(1-recover)*ease((t-.85)/.15) if i==4 else 0), rear]))


def cut(start, hit, follow, t, begin, finish):
    # Hermite through contact at nonzero angular velocity; no stop at the hit.
    if t <= begin:
        return start
    if t >= finish:
        return follow
    velocity = (follow-start)*1.45/(finish-begin)
    if t < 1:
        u = (t-begin)/(1-begin)
        return mix(start, hit, ease(u)) + velocity*(1-begin)*u*u*(u-1)
    u = (t-1)/(finish-1)
    return mix(hit, follow, ease(u)) + velocity*(finish-1)*u*(u-1)**2


def pose(i, t, source, grip):
    prev = GUARD if i in (0, 5) else CANCEL[i-1]
    hand0 = READY if i in (0, 5) else END[i-1]
    # Sample the original cutting arm and spine. Preserve the capture's off-axis
    # inflections and elbow carriage while replacing the excessive spin.
    old = [(14,23,37), (37,47,64), (64,76,99), (104,121,147),
           (121,130,147), (102,121,147)][i]
    frame = sample([(0,old[0]), (1,old[1]), (2,old[2])], t)
    a = int(frame)
    # Interpolate positions, keeping quaternion hemisphere changes out of the bake.
    raw = world(source[a])
    adjacent = world(source[a+1])
    u = frame-a
    weight = math.sin(math.pi*min(1, t/1.5))**2
    guard = sample([(0,prev), (.46,LOAD[i]), (1,HIT[i]), (1.19,BRAKE[i]),
                    (1.5,CANCEL[i]), (2,GUARD)], t)
    _, chest, pitch, drop, advance, side = guard
    hip = sample([(0,prev[0]), (.36,LOAD[i,0]), (.89,HIT[i,0]),
                  (1.19,BRAKE[i,0]), (1.5,CANCEL[i,0]), (2,70)], t)
    # Compress before takeoff, open through the apex, absorb on the downswing.
    if i in (3, 5):
        crouch = sample([(0,0.),(.235 if i == 3 else .26,1.),(.47,0.)],t)
        drop += .51*crouch
        pitch += 24*crouch
    roll = mix(raw["UpperTorso"].r[1,0], adjacent["UpperTorso"].r[1,0], u)*12*weight
    roll += (0, 10, -5, -10, -10, 0)[i]*weight
    body = turn(Y,hip)
    torso = turn(X,-pitch) @ turn(Y,chest) @ turn(Z,roll)
    head = turn(Y, .24*chest - 6*weight + weight*5*math.sin(5*t)) @ turn(X,-.17*pitch)
    rots = {"LowerTorso":body, "UpperTorso":torso, "Head":head}
    offset = V([side,-drop,-advance])
    front, rear = feet(i,t)
    offset += Y*airborne(i,t)
    for name, ankle, sign, toe in (("Right",front,1,8), ("Left",rear,-1,56)):
        start = offset - Y + body @ V([.498*sign,0,0])
        pole = V([.23*sign,0,-1]) if sign==1 else V([-.91,0,-.6])
        upper, lower, _ = limb(start,ankle,pole,True)
        rots[name+"UpperLeg"], rots[name+"LowerLeg"] = upper,lower
        rots[name+"Foot"] = turn(Y,toe)
    # R15 shoulders are offset from the upper-arm centre. Use the true
    # shoulder and elbow attachments rather than the bounding box centre.
    waist = offset - Y + body @ V([0,.4,0])
    shoulder = waist + torso @ V([.972,1.447,0])
    follow_at = 1.30 if i == 2 else 1.24
    coil = (.60, .56, .62, .55, .65, .68)[i]
    wrist = cut(WIND[i], CONTACT[i], FOLLOW[i], t, coil, follow_at)
    wrist[3:] = cut(WIND[i], CONTACT[i], FOLLOW[i], t, .68 if i == 2 else .71, 1.30)[3:]
    if t < coil:
        wrist = mix(hand0,WIND[i],ease(t/coil))
    # Withdraw the point as soon as the shoulder arrives. Otherwise a long
    # pause leaves too little time for the elbow to fold back into guard.
    if i == 4 and t >= 1.17:
        wrist = sample([(1.17,FOLLOW[i]),(1.54,END[i]),(2,READY)],t)
    elif i == 4 and 1 < t:
        # The tip arrives first, then the shoulder follows into full extension.
        wrist = mix(CONTACT[i],FOLLOW[i],ease((t-1)/.17))
    elif t > 1.30:
        wrist = sample([(1.30,FOLLOW[i]),(1.50,END[i]),(2.04 if i == 2 else 2,READY)],t)
    local_elbow = V(ATT["RightLowerArm","RightElbow"])
    raw_elbow = mix(raw["RightLowerArm"].point(local_elbow), adjacent["RightLowerArm"].point(local_elbow), u)
    pole = V([1.,-.6,0]) + .25*weight*raw_elbow
    # Parallel transport the elbow pole, avoiding a flip if the wrist sweeps
    # straight through the rest pole on the way down from a high guard.
    wrist[1] += airborne(i,t)
    axis = unit(wrist[:3]-shoulder)
    v = np.cross(-Z, axis)
    pole += np.cross(v,pole) + np.cross(v,np.cross(v,pole))/max(1-axis[2],1e-6)
    # Roll the elbow away from the edge as the hand crosses the chest.
    # Keep the wrist and blade targets fixed, including at contact.
    depth = (-56, 0, 0, -32, 0, -75)[i]
    roll_bias = depth * ease((t-.63)/.32) * (1-ease((t-1.18)/.32))
    if i == 0:
        roll_bias += 38 * ease(t/.4) * (1-ease((t-.48)/.22))
    elif i == 1:
        roll_bias -= 18 * ease((t-1)/.22) * (1-ease((t-1.32)/.18))
    pole = turn(axis,roll_bias) @ pole
    upper, lower, _ = limb(shoulder,wrist[:3],pole,False)
    rots["RightUpperArm"], rots["RightLowerArm"] = upper @ turn(Z,-math.degrees(math.atan2(.501,.774))),lower
    # Keep one continuous grip orientation as the blade lifts past vertical.
    blade = turn(Y,-wrist[3]) @ turn(X,wrist[4]) @ -Z
    edge = turn(Y,-wrist[3]) @ X
    rots["RightHand"] = frame_y_z(-blade,edge) @ grip.r.T
    # Delayed counterbalance. Trail the elbow behind the hip on the thrust.
    lag = sample([(0, 0.),(.63, -.22),(1.16, 1.0 if i==4 else .52),(1.5,0.),(2,0.)],t)
    arm = turn(X,-math.degrees(lag)) @ turn(Z,-23-38*weight) @ turn(Y, .4*chest)
    rots["LeftUpperArm"] = arm
    rots["LeftLowerArm"] = arm @ turn(X,24+weight*14)
    rots["LeftHand"] = rots["LeftLowerArm"]
    return joint_row(fk(rots,offset),offset)


def bake(path):
    grip_line, grip, source = read(path)
    if len(source) < 149 or any(len(row) != 63 for row in source):
        raise ValueError('Expected the complete R15 TCSwordCombo clip')
    rows = []
    for i in range(6):
        frames = [pose(i,j/30,source,grip) for j in range(75)]
        # Soften rapid hinge changes as the arm straightens. Preserve contact and
        # both sides of each cancel exactly. Legs stay on the authored tracks.
        original = np.array(frames)
        for j in range(1,60):
            if j in (30,45):
                continue
            q = original[j,12:24].reshape(3,4)
            filtered = .50*q
            for k in (j-1,j+1):
                other = original[k,12:24].reshape(3,4)
                filtered += .25*other*np.where((q*other).sum(1,keepdims=True)<0,-1,1)
            frames[j][12:24] = np.round(filtered/np.linalg.norm(filtered,axis=1,keepdims=True),5).flatten().tolist()
        rows.extend(frames)
    header = ['--!strict','-- Generated locally by tools/mocap/weight.py. Licensed. Do not redistribute.',
              'return {','    source = "Weight", fps = 60, length = 7.483333,',
              '    joints = { '+', '.join('"'+j+'"' for j in JOINTS)+' },',grip_line,
              '    strikes = { 0.5, 1.75, 3, 4.25, 5.5, 6.75 },','    frames = {']
    DEST.write_text('\n'.join(header+['        { '+', '.join(map(str,row))+' },' for row in rows]+['    },','}','']),encoding='ascii')
    return rows,grip


if __name__ == "__main__":
    bake(Path(sys.argv[1]) if len(sys.argv)>1 else DEST.with_name("TCSwordCombo.luau"))
