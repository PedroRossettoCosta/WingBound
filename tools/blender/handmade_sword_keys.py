# Key poses of the Handmade sword set (read by handmade_sword.py). Times are seconds from each contact.
# -0.14 = end of the wind-up, 0 = contact, +0.16 = where a fast click takes over (must already be the next wind-up).
FL = (-0.45, -0.95, 0)
GUARD = dict(hips=(0, 0, 2.02), hipsR=(4, 0, 68), chestR=(6, 0, 48), headR=(0, 0, 8), hand=(0.55, 1.75, 3.0), blade=(-15, 28),
             lhand=(-0.15, 0.15, -1.45), two=0, elbow=(0.7, -0.65, 0.5), footR=(0.50, 1.15, 0), footRR=(0, 25), footL=FL, footLR=(0, 75))
GUARD_OVER = dict(GUARD, blade=(-195, 152))  # same guard, blade angles written "over the top" (after the overhead)
key(0, 0, **GUARD)


def step(c, land, lift=0.30, back=-0.95):
    """Front foot: up in the wind-up, down just before contact. Back foot: heel up, then drawn after the body."""
    key(c, -0.22, footR=(0.50, 1.15, 0), footRR=(0, 25))
    key(c, -0.12, footR=(0.52, land * 0.88, lift), footRR=(-14, 22))
    key(c, -0.03, footR=(0.52, land, 0), footRR=(0, 20))
    key(c, 0.30, footR=(0.52, land, 0), footRR=(0, 20))
    key(c, 0.44, footR=(0.50, 1.15, 0), footRR=(0, 25))
    key(c, -0.10, footL=(-0.45, back, 0), footLR=(0, 72))
    key(c, 0.00, footL=(-0.45, back - 0.15, 0.14), footLR=(28, 62))
    key(c, 0.07, footL=(-0.45, back, 0.16), footLR=(16, 64))
    key(c, 0.14, footL=(-0.45, back, 0), footLR=(0, 70))


# 1: down from the right shoulder to the left hip
c = C1
key(c, -0.25, hips=(0.0, -0.10, 2.08), hipsR=(0, 0, 40), chestR=(0, 4, 6), hand=(1.35, 0.55, 4.5), blade=(-85, 62), headR=(0, 0, 2))
key(c, -0.14, hips=(0.02, -0.12, 2.13), hipsR=(0, 0, 24), chestR=(-3, 7, -18), hand=(1.5, -0.10, 4.75), blade=(-128, 48), lhand=(0.05, 0.75, -1.2))
key(c, 0.00, hips=(0, 0.22, 1.90), hipsR=(6, 0, 52), chestR=(12, -3, 30), hand=(0.30, 1.45, 3.75), blade=(3, 10), lhand=(-0.3, 0.2, -1.4))
key(c, 0.06, hips=(-0.02, 0.32, 1.80), hipsR=(8, 0, 60), chestR=(16, -6, 50), hand=(-0.40, 1.40, 3.05), blade=(66, -12), headR=(4, 0, 10))
key(c, 0.16, hips=(-0.03, 0.34, 1.74), hipsR=(8, 0, 66), chestR=(17, -7, 64), hand=(-0.75, 1.05, 2.70), blade=(112, -20), lhand=(-0.5, -0.5, -1.3))
step(c, 1.35)

# 2: rising backhand, left hip to above the right shoulder
c = C2
key(c, -0.25, hips=(-0.03, 0.22, 1.72), hipsR=(8, 0, 68), chestR=(16, -8, 69), hand=(-0.85, 0.90, 2.62), blade=(128, -21), headR=(4, 0, 10))
key(c, -0.14, hips=(-0.03, 0.12, 1.68), hipsR=(8, 0, 58), chestR=(16, -8, 70), hand=(-0.82, 0.88, 2.55), blade=(134, -22), lhand=(-0.4, -0.35, -1.4))
key(c, 0.00, hips=(0.02, 0.28, 1.90), hipsR=(4, 0, 36), chestR=(6, 0, 50), hand=(0.25, 1.50, 3.45), blade=(2, 10), lhand=(-0.1, 0.3, -1.4))
key(c, 0.06, hips=(0.03, 0.30, 2.02), hipsR=(1, 0, 32), chestR=(0, 5, 26), hand=(1.05, 1.30, 4.25), blade=(-58, 36), headR=(-4, 0, 2))
key(c, 0.16, hips=(0.03, 0.22, 2.12), hipsR=(-2, 0, 32), chestR=(-5, 7, 4), hand=(1.40, 0.65, 4.95), blade=(-112, 58), lhand=(-0.6, -0.1, -1.25))
step(c, 1.30)

# 3: overhead, straight down, the body folds over the front leg
c = C3
key(c, -0.25, hips=(0.02, 0.0, 2.15), hipsR=(-3, 0, 36), chestR=(-8, 6, -4), hand=(1.15, 0.25, 5.25), blade=(-158, 58), headR=(-4, 0, 2))
key(c, -0.14, hips=(0.02, -0.05, 2.15), hipsR=(-2, 0, 44), chestR=(-10, 4, -6), hand=(0.92, 0.25, 5.45), blade=(-180, 52), lhand=(-0.2, 0.8, -1.0))
key(c, 0.00, hips=(0, 0.35, 1.72), hipsR=(12, 0, 56), chestR=(22, 0, 34), hand=(0.15, 1.55, 3.55), blade=(-180, 174), lhand=(-0.4, 0.0, -1.4))
key(c, 0.06, hips=(-0.02, 0.45, 1.55), hipsR=(16, 0, 60), chestR=(32, 0, 46), hand=(-0.08, 1.65, 2.75), blade=(-176, 192), headR=(12, 0, 6))
key(c, 0.16, hips=(-0.03, 0.45, 1.50), hipsR=(16, 0, 66), chestR=(30, -3, 58), hand=(-0.45, 1.45, 2.65), blade=(-140, 196), lhand=(-0.7, -0.6, -1.2))
step(c, 1.45, 0.36)

# 4: flat backhand at chest height, left to right
c = C4
key(c, -0.25, hips=(-0.03, 0.25, 1.68), hipsR=(10, 0, 68), chestR=(18, -5, 68), hand=(-0.90, 0.95, 3.05), blade=(-62, 189), headR=(6, 0, 8))
key(c, -0.14, hips=(-0.03, 0.15, 1.74), hipsR=(8, 0, 58), chestR=(14, -4, 70), hand=(-0.92, 0.90, 3.15), blade=(-50, 187), lhand=(-0.4, -0.4, -1.4))
key(c, 0.00, hips=(0.02, 0.28, 1.84), hipsR=(6, 0, 36), chestR=(9, 0, 48), hand=(0.22, 1.50, 3.65), blade=(-178, 178), lhand=(-0.2, 0.3, -1.4))
key(c, 0.06, hips=(0.04, 0.26, 1.88), hipsR=(5, 0, 30), chestR=(7, 3, 22), hand=(1.10, 1.25, 3.65), blade=(-232, 177), headR=(0, 0, 2))
key(c, 0.16, hips=(0.05, 0.10, 1.92), hipsR=(3, 0, 32), chestR=(4, 5, -8), hand=(1.62, 0.40, 3.30), blade=(-256, 178), lhand=(-0.1, 0.6, -1.3))
step(c, 1.30)

# 5: thrust from the right hip, long lunge, then back into the guard
c = C5
key(c, -0.25, hips=(0.05, -0.15, 1.95), hipsR=(0, 0, 44), chestR=(0, 5, -24), hand=(1.45, -0.20, 2.95), blade=(-196, 177), headR=(0, 0, 2))
key(c, -0.13, hips=(0.05, -0.25, 1.92), hipsR=(0, 0, 56), chestR=(-2, 5, -30), hand=(1.40, -0.40, 2.90), blade=(-182, 177), lhand=(0.1, 0.9, -1.1))
key(c, 0.00, hips=(0, 0.55, 1.52), hipsR=(10, 0, 78), chestR=(16, 0, 60), hand=(0.55, 2.10, 3.50), blade=(-175, 179), headR=(4, 0, 12), lhand=(-0.7, -0.7, -1.1))
key(c, 0.05, hips=(0, 0.68, 1.45), hipsR=(12, 0, 80), chestR=(18, 0, 68), hand=(0.55, 2.55, 3.50), blade=(-175, 179), lhand=(-0.8, -0.9, -0.95))
key(c, 0.13, hips=(0, 0.70, 1.44), hipsR=(12, 0, 80), chestR=(18, 0, 69), hand=(0.55, 2.60, 3.47), blade=(-175, 178), lhand=(-0.8, -0.9, -0.95))
key(c, 0.28, hips=(0, 0.38, 1.72), hipsR=(8, 0, 74), chestR=(11, 0, 57), hand=(0.40, 2.15, 3.15), blade=(-188, 166), headR=(2, 0, 10))
key(c, 0.44, **{k: v for k, v in GUARD_OVER.items() if not k.startswith("foot")})
key(c, 0.70, **{k: v for k, v in GUARD_OVER.items() if not k.startswith("foot")})
key(c, -0.20, footR=(0.50, 1.15, 0), footRR=(0, 25))
key(c, -0.11, footR=(0.52, 1.60, 0.34), footRR=(-18, 20))
key(c, -0.02, footR=(0.52, 1.95, 0), footRR=(0, 14))
key(c, 0.16, footR=(0.52, 1.95, 0), footRR=(0, 14))
key(c, 0.27, footR=(0.50, 1.50, 0.18), footRR=(-6, 20))
key(c, 0.38, footR=(0.50, 1.15, 0), footRR=(0, 25))
key(c, -0.11, footL=(-0.45, -0.95, 0), footLR=(0, 74))
key(c, -0.03, footL=(-0.45, -1.05, 0.14), footLR=(24, 70))
key(c, 0.05, footL=(-0.45, -1.00, 0), footLR=(0, 72))
key(c, 0.60, footL=FL, footLR=(0, 75))

# Heavy: two hands, high over the head, big step, everything drops
c = CH
key(c, -0.63, **GUARD_OVER)
key(c, -0.46, hips=(0, -0.05, 1.88), hipsR=(4, 0, 58), chestR=(4, 0, 34), hand=(0.60, 1.45, 3.7), blade=(-184, 118), two=0.5)
key(c, -0.26, hips=(0, -0.22, 2.12), hipsR=(-4, 0, 40), chestR=(-12, 0, 8), hand=(0.42, 0.62, 5.45), blade=(-180, 48), two=1, headR=(-6, 0, 4))
key(c, -0.15, hips=(0, -0.22, 2.16), hipsR=(-4, 0, 42), chestR=(-15, 0, 4), hand=(0.42, 0.50, 5.55), blade=(-180, 38), two=1)
key(c, 0.00, hips=(0, 0.45, 1.62), hipsR=(14, 0, 48), chestR=(28, 0, 24), hand=(0.10, 1.70, 3.35), blade=(-180, 175), two=1)
key(c, 0.07, hips=(0, 0.60, 1.38), hipsR=(20, 0, 52), chestR=(42, 0, 30), hand=(0.02, 1.75, 2.45), blade=(-180, 193), two=1, headR=(16, 0, 4))
key(c, 0.22, hips=(0, 0.60, 1.34), hipsR=(20, 0, 53), chestR=(42, 0, 32), hand=(0.0, 1.70, 2.38), blade=(-180, 194), two=1, headR=(14, 0, 4))
key(c, 0.40, hips=(0, 0.35, 1.70), hipsR=(11, 0, 60), chestR=(22, 0, 40), hand=(0.30, 1.85, 2.75), blade=(-186, 172), two=0.3)
key(c, 0.58, **{k: v for k, v in GUARD_OVER.items() if not k.startswith("foot")})
key(c, 0.85, **{k: v for k, v in GUARD_OVER.items() if not k.startswith("foot")})
key(c, -0.30, footR=(0.50, 1.15, 0), footRR=(0, 25))
key(c, -0.15, footR=(0.52, 1.35, 0.50), footRR=(-20, 20))
key(c, -0.02, footR=(0.52, 1.70, 0), footRR=(0, 15))
key(c, 0.34, footR=(0.52, 1.70, 0), footRR=(0, 15))
key(c, 0.44, footR=(0.50, 1.40, 0.18), footRR=(-6, 20))
key(c, 0.55, footR=(0.50, 1.15, 0), footRR=(0, 25))
key(c, -0.24, footL=(-0.45, -0.95, 0), footLR=(0, 74))
key(c, -0.12, footL=(-0.45, -1.05, 0.16), footLR=(26, 66))
key(c, 0.01, footL=(-0.45, -0.95, 0.14), footLR=(18, 66))
key(c, 0.06, footL=(-0.45, -0.95, 0), footLR=(0, 70))
key(c, 0.70, footL=FL, footLR=(0, 75))
