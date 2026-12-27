# Key poses of the Handmade sword set (read by handmade_sword.py). Times are seconds from each contact.
# "Wild": the whole body is thrown into every cut. -0.13 = deepest coil, 0 = contact, +0.16 = where a fast click takes
# over (already the next coil). Hit 3 is a full turn to the right, so from there on every yaw is written 360 lower (O).
import math

O = -360
FL = (-0.45, -0.95, 0)
EL = (0.7, -0.65, 0.5)
BODY = dict(hips=(0, 0, 2.02), hipsR=(4, 0, 68), chestR=(6, 0, 48), headR=(0, 0, 8), hand=(0.55, 1.75, 3.0), blade=(-15, 28),
            lhand=(-0.15, 0.15, -1.45), two=0, elbow=EL, reach=0)
FEET = dict(footR=(0.50, 1.15, 0), footRR=(0, 25), footL=FL, footLR=(0, 75))
OVER = dict(BODY, blade=(-195, 152))  # the same guard, blade angles written "over the top" (after an overhead)
TURNED = dict(BODY, hipsR=(4, 0, 68 + O), chestR=(6, 0, 48 + O), headR=(0, 0, 8 + O), blade=(-195 + O, 152))
key(0, 0, **BODY, **FEET)


def step(c, land, start, lift=0.32, o=0, back=-0.95):
    """Both feet are off the ground while the game moves the body (last 0.1 s before contact)."""
    key(c, -0.21, footR=(0.50, start, 0), footRR=(0, 25 + o))
    key(c, -0.10, footR=(0.52, land - 0.10, lift), footRR=(-16, 22 + o))
    key(c, -0.02, footR=(0.52, land + 0.31, 0.09), footRR=(0, 20 + o))
    key(c, 0.00, footR=(0.52, land, 0), footRR=(0, 20 + o))
    key(c, -0.11, footL=(-0.45, back, 0), footLR=(6, 72 + o))
    key(c, -0.05, footL=(-0.48, back - 0.25, 0.10), footLR=(28, 60 + o))
    key(c, 0.02, footL=(-0.55, back - 0.30, 0.20), footLR=(38, 56 + o))
    key(c, 0.08, footL=(-0.52, back - 0.08, 0.16), footLR=(20, 64 + o))
    key(c, 0.14, footL=(-0.45, back, 0), footLR=(0, 70 + o))


# 1: from behind the right shoulder, down through the enemy, all the way round behind the left hip
c = C1
key(c, -0.25, hips=(0.0, -0.08, 1.80), hipsR=(6, 3, 14), chestR=(6, 9, -28), headR=(2, 0, 4), hand=(1.45, 0.05, 4.2), blade=(-140, 40))
key(c, -0.13, hips=(0.0, -0.18, 1.70), hipsR=(6, 4, 4), chestR=(3, 13, -62), headR=(2, 4, -6), hand=(1.20, -0.85, 4.25), blade=(-196, 24), lhand=(-0.2, 1.15, -0.7))
key(c, 0.00, hips=(0, 0.10, 1.90), hipsR=(5, -3, 44), chestR=(7, -5, 16), headR=(4, 0, 0), hand=(0.95, 1.52, 3.75), blade=(14, 12), lhand=(-1.0, 0.5, -0.8))
key(c, 0.06, hips=(-0.03, 0.35, 1.70), hipsR=(10, -5, 68), chestR=(18, -12, 62), hand=(-0.55, 1.75, 2.85), blade=(82, -13))
key(c, 0.16, hips=(-0.08, 0.50, 1.34), hipsR=(16, -8, 88), chestR=(31, -19, 116), headR=(12, -8, 34), hand=(-1.25, 0.55, 2.25), blade=(172, -5), lhand=(-1.05, -0.9, -0.3))
key(c, 0.36, hips=(-0.10, 0.42, 1.27), hipsR=(17, -8, 92), chestR=(33, -20, 124), headR=(8, -8, 30), hand=(-1.25, 0.35, 2.15), blade=(190, -3), lhand=(-0.8, -1.0, -0.6))
step(c, 1.25, 1.15)

# 2: out of a deep crouch, ripping upward from behind the left hip to behind the right shoulder, up on the toes
c = C2
key(c, -0.25, hips=(-0.07, 0.30, 1.38), hipsR=(15, -7, 78), chestR=(27, -15, 110), headR=(7, -6, 26), hand=(-1.22, 0.38, 2.15), blade=(194, -3))
key(c, -0.13, hips=(-0.02, 0.15, 1.34), hipsR=(13, -5, 66), chestR=(24, -13, 108), headR=(6, -4, 20), hand=(-1.12, 0.55, 2.42), blade=(186, -4), lhand=(-0.6, -0.9, -0.8))
key(c, 0.00, hips=(0.02, 0.08, 1.88), hipsR=(2, 0, 18), chestR=(2, 2, 26), headR=(-2, 0, 0), hand=(0.98, 1.52, 3.45), blade=(14, 17), lhand=(-0.8, 0.0, -1.0))
key(c, 0.06, hips=(0.05, 0.24, 1.98), hipsR=(-3, 4, -8), chestR=(-8, 10, -8), hand=(1.35, 1.05, 4.55), blade=(-72, 42))
key(c, 0.16, hips=(0.05, 0.22, 2.00), hipsR=(-2, 4, -42), chestR=(-6, 12, -78), headR=(-4, 6, -16), hand=(1.30, -0.65, 4.70), blade=(-166, 40), lhand=(-1.2, 0.2, -0.5))
key(c, 0.36, hips=(0.05, 0.14, 1.88), hipsR=(1, 4, -58), chestR=(-1, 11, -94), headR=(-2, 6, -24), hand=(0.95, -1.0, 4.50), blade=(-178, 30), lhand=(-1.1, 0.4, -0.5))
step(c, 1.05, 1.25)

# 3: the swing carries him round: full jumping turn to the right, head whips round first, long flat backhand
c = C3
key(c, -0.25, hips=(0.03, 0.10, 1.80), hipsR=(4, 4, -78), chestR=(4, 9, -102), headR=(0, 4, -36), hand=(0.75, -1.25, 4.20), blade=(-184, 20))
key(c, -0.14, hips=(0.0, 0.05, 1.85), hipsR=(5, 0, -150), chestR=(6, 5, -142), headR=(2, 0, -78), hand=(-0.05, -1.65, 3.95), blade=(-192, 6), lhand=(-1.0, 0.7, -0.4))
key(c, -0.07, hips=(0.0, 0.05, 2.35), hipsR=(5, 0, -265), chestR=(6, 0, -240), headR=(0, 0, -300), hand=(-1.55, 0.05, 3.80), blade=(-258, 4))
key(c, 0.00, hips=(0, 0.08, 1.88), hipsR=(6, 0, -345), chestR=(6, 0, -328), headR=(2, 0, O), hand=(0.98, 1.52, 3.60), blade=(-346, 12), lhand=(-1.1, 0.1, -0.6))
key(c, 0.06, hips=(0.04, 0.20, 1.68), hipsR=(9, 3, O), chestR=(12, 6, -352), hand=(1.35, 1.35, 3.30), blade=(-430, 3))
key(c, 0.11, hand=(2.05, 0.35, 3.05), blade=(-476, 5))
key(c, 0.16, hips=(0.12, 0.10, 1.36), hipsR=(13, 8, O - 36), chestR=(24, 17, O - 82), headR=(8, 4, O - 12), hand=(1.65, -0.70, 2.85), blade=(-526, 6), lhand=(-1.15, 0.7, -0.3))
key(c, 0.36, hips=(0.12, 0.02, 1.28), hipsR=(14, 8, O - 40), chestR=(26, 17, O - 92), headR=(5, 4, O - 14), hand=(1.45, -0.90, 2.90), blade=(-536, 8), lhand=(-0.9, 0.95, -0.4))


def spin_foot(x, f, turn, r):
    a = math.radians(turn)
    return (x * r * math.cos(a) - f * r * math.sin(a), x * r * math.sin(a) + f * r * math.cos(a))


key(c, -0.22, footR=(0.52, 1.20, 0), footRR=(0, 20), footL=FL, footLR=(0, 72))
for dt, turn, r, lift in ((-0.175, -45, 0.80, 0.08), (-0.14, -100, 0.55, 0.25), (-0.105, -165, 0.45, 0.42), (-0.07, -235, 0.45, 0.50), (-0.045, -290, 0.6, 0.35)):
    key(c, dt, footR=(*spin_foot(0.5, 1.2, turn, r), lift), footRR=(-10, 20 + turn), footL=(*spin_foot(-0.45, -0.95, turn, r), lift), footLR=(20, 72 + turn))
key(c, -0.02, footR=(0.52, 1.48, 0), footRR=(0, 20 + O))
key(c, 0.00, footR=(0.52, 1.20, 0), footRR=(0, 20 + O), footL=(-0.55, -1.05, 0.22), footLR=(30, 60 + O))
key(c, 0.07, footL=(-0.45, -0.95, 0), footLR=(0, 70 + O))

# 4: deep dip, then up and over: leaping chop, lands folded over the front leg
c = C4
key(c, -0.25, hips=(0.08, -0.02, 1.46), hipsR=(10, 6, O - 26), chestR=(14, 12, O - 72), headR=(2, 2, O - 8), hand=(1.45, -0.85, 3.65), blade=(O - 178, 16))
key(c, -0.19, hand=(1.40, -0.60, 4.55), blade=(O - 180, 24))  # up round the outside of the shoulder
key(c, -0.12, hips=(0.0, 0.0, 2.65), hipsR=(-6, 0, O + 14), chestR=(-16, 4, O - 18), headR=(0, 0, O), hand=(0.88, -0.10, 6.10), blade=(O - 180, 38), lhand=(-0.6, 1.1, -0.2))
key(c, 0.00, hips=(0, 0.05, 1.92), hipsR=(6, 0, O + 36), chestR=(12, 0, O + 10), headR=(6, 0, O), hand=(0.80, 1.55, 3.75), blade=(O - 170, 164), lhand=(-1.0, 0.1, -0.7))
key(c, 0.06, hips=(0, 0.32, 1.45), hipsR=(15, 0, O + 42), chestR=(33, 0, O + 20), headR=(14, 0, O), hand=(0.42, 2.55, 2.30), blade=(O - 177, 191))
key(c, 0.16, hips=(0.03, 0.25, 1.24), hipsR=(18, 2, O + 26), chestR=(38, 3, O - 4), headR=(12, 0, O), hand=(0.95, 2.05, 1.85), blade=(O - 215, 187), lhand=(-1.1, -0.4, -0.4))
key(c, 0.36, hips=(0.06, 0.12, 1.24), hipsR=(18, 3, O + 14), chestR=(34, 6, O - 24), headR=(8, 0, O), hand=(1.35, 1.25, 1.80), blade=(O - 250, 187), lhand=(-1.0, 0.3, -0.6))
key(c, -0.22, footR=(0.52, 1.20, 0), footRR=(0, 20 + O), footL=FL, footLR=(0, 70 + O))
key(c, -0.12, footR=(0.52, 1.00, 0.95), footRR=(-10, 20 + O), footL=(-0.48, -0.85, 1.05), footLR=(50, 66 + O))
key(c, -0.02, footR=(0.52, 1.51, 0.02), footRR=(4, 20 + O))
key(c, 0.00, footR=(0.52, 1.25, 0), footRR=(0, 20 + O), footL=(-0.50, -1.15, 0.28), footLR=(40, 62 + O))
key(c, 0.07, footL=(-0.45, -1.00, 0), footLR=(0, 70 + O))

# 5: rips the blade back low behind him, then charges in behind it, shoulder first, and skids to a stop
c = C5
key(c, -0.25, hips=(0.06, 0.0, 1.32), hipsR=(17, 4, O + 4), chestR=(28, 8, O - 38), headR=(4, 0, O), hand=(1.50, 0.60, 1.95), blade=(O - 275, 184))
key(c, -0.13, hips=(0.08, -0.15, 1.36), hipsR=(15, 6, O + 14), chestR=(22, 10, O - 64), headR=(2, 0, O), hand=(1.35, -0.65, 2.35), blade=(O - 300, 180), lhand=(-0.3, 1.2, -0.6))
key(c, -0.05, hips=(0.03, 0.0, 1.42), hipsR=(16, 2, O + 44), chestR=(22, 4, O - 10), hand=(1.15, 0.55, 2.85), blade=(O - 200, 178))
key(c, 0.00, hips=(0, -0.02, 1.45), hipsR=(17, 0, O + 62), chestR=(24, -3, O + 34), headR=(8, 0, O + 4), hand=(1.10, 2.10, 2.95), blade=(O - 170, 174), lhand=(-0.8, 0.0, -1.1))
key(c, 0.05, hips=(0, 0.52, 1.36), hipsR=(20, 0, O + 74), chestR=(29, -5, O + 70), hand=(0.90, 3.35, 3.05), blade=(O - 173, 178))
key(c, 0.13, hips=(0, 0.60, 1.38), hipsR=(19, 0, O + 76), chestR=(28, -5, O + 74), headR=(8, 0, O + 8), hand=(0.88, 3.45, 3.02), blade=(O - 174, 177), lhand=(-0.55, -0.45, -1.3))
key(c, 0.30, hips=(0.02, 0.42, 1.50), hipsR=(15, 3, O + 72), chestR=(24, 8, O + 60), headR=(12, 6, O + 8), hand=(0.98, 2.35, 2.15), blade=(O - 203, 190), lhand=(-0.6, -0.35, -1.25))
key(c, 0.39, hips=(0.0, 0.18, 1.70), hipsR=(9, -3, O + 68), chestR=(14, -11, O + 34), headR=(2, -9, O + 14), hand=(1.02, 1.75, 2.30), blade=(O - 224, 187), lhand=(-0.7, -0.2, -1.15))
key(c, 0.475, hips=(0.02, 0.05, 1.86), hipsR=(6, 3, O + 66), chestR=(12, 7, O + 44), headR=(6, 6, O - 4), hand=(0.90, 1.70, 2.40), blade=(O - 218, 176), lhand=(-0.6, -0.1, -1.2))
key(c, 0.62, **TURNED)
key(c, 0.80, **TURNED)
key(c, 0.80 + 1 / 60, **OVER)
key(c, -0.22, footR=(0.52, 1.25, 0), footRR=(0, 20 + O))
key(c, -0.10, footR=(0.52, 1.35, 0.30), footRR=(-18, 20 + O))
key(c, -0.02, footR=(0.52, 1.90, 0.09), footRR=(-3, 14 + O))
key(c, 0.00, footR=(0.52, 1.60, 0), footRR=(0, 14 + O))
key(c, 0.10, footR=(0.52, 1.90, 0), footRR=(0, 14 + O))  # skid
key(c, 0.33, footR=(0.52, 1.90, 0), footRR=(0, 14 + O))
key(c, 0.38, footR=(0.50, 1.45, 0.18), footRR=(-6, 20 + O))
key(c, 0.44, footR=(0.50, 1.15, 0), footRR=(0, 25 + O))
key(c, -0.12, footL=(-0.45, -1.00, 0), footLR=(6, 70 + O))
key(c, -0.04, footL=(-0.48, -1.20, 0.14), footLR=(36, 60 + O))
key(c, 0.03, footL=(-0.50, -1.25, 0.08), footLR=(26, 62 + O))
key(c, 0.10, footL=(-0.48, -1.10, 0), footLR=(8, 66 + O))
key(c, 0.20, footL=(-0.48, -1.10, 0), footLR=(4, 68 + O))
key(c, 0.25, footL=(-0.46, -1.02, 0.12), footLR=(8, 72 + O))
key(c, 0.31, footL=FL, footLR=(0, 75 + O))
key(c, 0.80, footR=(0.50, 1.15, 0), footRR=(0, 25 + O), footL=FL, footLR=(0, 75 + O))
key(c, 0.80 + 1 / 60, **FEET)

# Heavy: crouch with the blade dragged behind, both hands, leaps high with an arched back and comes down with everything
c = CH
key(c, -0.63, **OVER)
key(c, -0.44, hips=(0.03, -0.12, 1.32), hipsR=(15, 3, 44), chestR=(24, 6, -14), headR=(0, 0, 0), hand=(1.15, 0.45, 2.10), blade=(-280, 180), lhand=(-0.4, 0.9, -1.0), two=0)
key(c, -0.34, hips=(0.02, -0.05, 1.75), hipsR=(4, 0, 32), chestR=(4, 4, -12), hand=(1.25, 0.95, 3.9), blade=(-232, 128), two=0.4)
key(c, -0.24, hips=(0, 0.0, 3.35), hipsR=(-8, 0, 28), chestR=(-18, 0, -4), headR=(4, 0, 0), hand=(0.45, 0.45, 6.70), blade=(-182, 42), two=1)
key(c, -0.13, hips=(0, 0.0, 3.80), hipsR=(-12, 0, 28), chestR=(-24, 0, -6), headR=(12, 0, 0), hand=(0.42, 0.25, 7.05), blade=(-180, 22), two=1)
key(c, 0.00, hips=(0, 0.10, 1.92), hipsR=(8, 0, 32), chestR=(13, 0, 2), headR=(8, 0, 0), hand=(0.85, 1.55, 3.75), blade=(-168, 164))
key(c, 0.09, hips=(0, 0.42, 1.14), hipsR=(22, 0, 36), chestR=(41, 4, -12), headR=(18, 0, 0), hand=(1.10, 2.45, 1.80), blade=(-206, 190))
key(c, 0.11, hips=(0.03, 0.42, 1.09), chestR=(42, 6, -14))
key(c, 0.15, hips=(-0.03, 0.43, 1.12), chestR=(40, 1, -19))
key(c, 0.19, hips=(0.02, 0.42, 1.09), chestR=(41, 5, -15))
key(c, 0.28, hips=(0, 0.42, 1.10), hipsR=(22, 0, 37), chestR=(39, 5, -20), headR=(12, 0, 0), hand=(1.30, 2.25, 1.75), blade=(-216, 190))
key(c, 0.44, hips=(0, 0.28, 1.45), hipsR=(15, 3, 48), chestR=(26, 10, 4), headR=(4, 6, 0), hand=(1.35, 1.75, 2.30), blade=(-226, 184), two=0, lhand=(-0.9, -0.2, -0.8))
key(c, 0.58, hips=(0, 0.16, 1.68), hipsR=(10, -3, 60), chestR=(18, -10, 30), headR=(6, -8, 10), hand=(1.05, 1.80, 2.25), blade=(-226, 187), lhand=(-0.95, -0.35, -0.8))
key(c, 0.755, hips=(0.02, 0.05, 1.86), hipsR=(6, 3, 66), chestR=(12, 6, 44), headR=(5, 6, -2), hand=(0.90, 1.70, 2.40), blade=(-218, 176), lhand=(-0.6, -0.1, -1.2))
key(c, 0.90, **OVER)
key(c, -0.38, footR=(0.50, 1.15, 0), footRR=(0, 25), footL=FL, footLR=(0, 75))
key(c, -0.30, footR=(0.50, 1.00, 0.35), footRR=(20, 24), footL=(-0.46, -0.85, 0.30), footLR=(34, 70))
key(c, -0.22, footR=(0.50, 0.75, 1.70), footRR=(20, 22), footL=(-0.46, -0.90, 1.80), footLR=(60, 66))
key(c, -0.12, footR=(0.52, 1.05, 1.95), footRR=(-10, 20), footL=(-0.48, -0.95, 2.05), footLR=(60, 66))
key(c, -0.06, footR=(0.52, 1.25, 1.15), footRR=(-10, 16))
key(c, -0.02, footR=(0.52, 1.45, 0.30), footRR=(-6, 16))
key(c, 0.00, footR=(0.52, 1.35, 0), footRR=(0, 16), footL=(-0.50, -1.10, 0.40), footLR=(40, 62))
key(c, 0.06, footL=(-0.48, -0.95, 0), footLR=(6, 68))
key(c, 0.44, footR=(0.52, 1.35, 0), footRR=(0, 16), footL=(-0.48, -0.95, 0), footLR=(2, 70))
key(c, 0.51, footR=(0.51, 1.25, 0.14), footRR=(-6, 20))
key(c, 0.58, **FEET)
key(c, 0.90, **FEET)

key(C3, 0.01, elbow=EL)
key(C3, 0.08, elbow=(0.3,-1,0))  # arm flung out behind: elbow keeps the arm out of the blade
key(C3, 0.42, elbow=(0.3,-1,0))
key(C4, -0.12, elbow=(0.9,-0.5,0))
key(C4, 0.02, elbow=(0.9,-0.5,0))
key(C4, 0.10, elbow=EL)
key(CH, -0.50, elbow=EL)
key(CH, -0.40, elbow=(0.3,-1,0))
key(CH, -0.24, elbow=(0.9,-0.5,0))
key(CH, 0.02, elbow=(0.9,-0.5,0))
key(CH, 0.12, elbow=EL)
# the left hand lets go in the cut and is thrown back for balance
key(c, -0.04, two=1, lhand=(-0.5, 0.9, -0.7))
key(c, 0.07, two=0, lhand=(-0.95, 0.35, -0.85))
key(c, 0.28, lhand=(-1.05, -0.35, -0.75))

# Sword arm long through every cut: least distance from shoulder to hand (a straight arm is about 1.8)
for c in (C1, C2, C3, C4):
    key(c, -0.12, reach=0.6)
    key(c, -0.04, reach=1.62)
    key(c, 0.17, reach=1.64)
    key(c, 0.36, reach=1.2)
key(C5, -0.10, reach=0.6)
key(C5, -0.01, reach=1.52)
key(C5, 0.05, reach=1.68)
key(C5, 0.24, reach=1.62)
key(C5, 0.40, reach=0.6)
key(CH, -0.12, reach=0.6)
key(CH, -0.02, reach=1.6)
key(CH, 0.28, reach=1.6)
key(CH, 0.46, reach=0.6)
key(C4, -0.26, reach=1.3)
key(C4, -0.12, reach=1.25)
