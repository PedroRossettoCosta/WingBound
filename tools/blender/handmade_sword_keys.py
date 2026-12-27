# Key poses of the Handmade sword set (read by handmade_sword.py). Times are seconds from each contact.
# -0.14 = end of the wind-up, 0 = contact, +0.16 = where a fast click takes over (must already be the next wind-up).
FL = (-0.45, -0.95, 0)
GUARD = dict(hips=(0, 0, 2.02), hipsR=(4, 0, 68), chestR=(6, 0, 48), headR=(0, 0, 8), hand=(0.55, 1.75, 3.0), blade=(-15, 28),
             lhand=(-0.15, 0.15, -1.45), two=0, elbow=(0.7, -0.65, 0.5), footR=(0.50, 1.15, 0), footRR=(0, 25), footL=FL, footLR=(0, 75))
GUARD_OVER = dict(GUARD, blade=(-195, 152))  # same guard, blade angles written "over the top" (after the overhead)
key(0, 0, **GUARD)


def step(c, land, start, lift=0.30):
    """The game moves the body 1.5 studs during the last 0.1 s before contact, and plays these feet as they are. So both
    feet are off the ground while it moves: the front foot swings and lands just before contact (then gives way at body
    speed, so it stands still on the ground), the back foot pushes off, trails and is drawn up after the hit."""
    key(c, -0.21, footR=(0.50, start, 0), footRR=(0, 25))
    key(c, -0.10, footR=(0.52, land - 0.10, lift), footRR=(-14, 22))
    key(c, -0.02, footR=(0.52, land + 0.31, 0), footRR=(0, 20))
    key(c, 0.00, footR=(0.52, land, 0), footRR=(0, 20))
    key(c, -0.11, footL=(-0.45, -0.95, 0), footLR=(4, 72))
    key(c, -0.05, footL=(-0.45, -1.20, 0.08), footLR=(24, 64))
    key(c, 0.02, footL=(-0.45, -1.25, 0.16), footLR=(30, 60))
    key(c, 0.08, footL=(-0.45, -1.02, 0.14), footLR=(14, 64))
    key(c, 0.14, footL=(-0.45, -0.95, 0), footLR=(0, 70))


# 1: down from the right shoulder to the left hip
c = C1
key(c, -0.25, hips=(0.0, 0.0, 2.05), hipsR=(0, 0, 40), chestR=(0, 4, 6), hand=(1.35, 0.55, 4.5), blade=(-85, 62), headR=(0, 0, 2))
key(c, -0.14, hips=(0.02, -0.08, 2.09), hipsR=(0, 0, 24), chestR=(-3, 7, -18), hand=(1.5, -0.10, 4.75), blade=(-128, 48), lhand=(0.05, 0.75, -1.2))
key(c, 0.00, hips=(0, 0.05, 1.93), hipsR=(4, 0, 40), chestR=(5, -2, 14), hand=(0.55, 1.52, 3.70), blade=(6, 10), lhand=(-0.3, 0.2, -1.4))
key(c, 0.06, hips=(-0.02, 0.32, 1.80), hipsR=(8, 0, 60), chestR=(16, -6, 50), hand=(-0.40, 1.40, 3.05), blade=(66, -12), headR=(4, 0, 10))
key(c, 0.16, hips=(-0.03, 0.34, 1.74), hipsR=(8, 0, 66), chestR=(17, -7, 64), hand=(-0.75, 1.05, 2.70), blade=(112, -20), lhand=(-0.5, -0.5, -1.3))
step(c, 1.25, 1.15)

# 2: rising backhand, left hip to above the right shoulder
c = C2
key(c, -0.25, hips=(-0.03, 0.22, 1.72), hipsR=(8, 0, 68), chestR=(16, -8, 69), hand=(-0.85, 0.90, 2.62), blade=(140, -19), headR=(4, 0, 10))
key(c, -0.14, hips=(-0.03, 0.12, 1.68), hipsR=(8, 0, 58), chestR=(16, -8, 70), hand=(-0.86, 0.78, 2.60), blade=(160, -16), lhand=(-0.4, -0.35, -1.4))
key(c, 0.00, hips=(0.02, 0.05, 1.86), hipsR=(3, 0, 20), chestR=(4, 0, 30), hand=(0.55, 1.55, 3.45), blade=(6, 12), lhand=(-0.1, 0.3, -1.4))
key(c, 0.06, hips=(0.03, 0.30, 1.99), hipsR=(1, 0, 22), chestR=(0, 5, 14), hand=(1.05, 1.30, 4.25), blade=(-58, 36), headR=(-4, 0, 2))
key(c, 0.16, hips=(0.03, 0.26, 2.04), hipsR=(-2, 0, 28), chestR=(-5, 7, 0), hand=(1.40, 0.65, 4.95), blade=(-112, 58), lhand=(-0.6, -0.1, -1.25))
step(c, 1.20, 1.25)

# 3: overhead, straight down, the body folds over the front leg
c = C3
key(c, -0.25, hips=(0.02, 0.10, 2.07), hipsR=(-3, 0, 36), chestR=(-8, 6, -4), hand=(1.15, 0.25, 5.25), blade=(-166, 48), headR=(-4, 0, 2))
key(c, -0.14, hips=(0.02, 0.0, 2.10), hipsR=(-2, 0, 44), chestR=(-10, 4, -6), hand=(0.92, 0.25, 5.45), blade=(-180, 40), lhand=(-0.2, 0.8, -1.0))
key(c, 0.00, hips=(0, 0.08, 1.80), hipsR=(7, 0, 42), chestR=(9, 0, 14), hand=(0.42, 1.58, 3.65), blade=(-178, 172), lhand=(-0.4, 0.0, -1.4))
key(c, 0.06, hips=(-0.02, 0.45, 1.55), hipsR=(16, 0, 60), chestR=(26, 0, 34), hand=(0.05, 2.35, 2.55), blade=(-176, 192), headR=(12, 0, 6))
key(c, 0.16, hips=(-0.03, 0.45, 1.50), hipsR=(16, 0, 66), chestR=(27, -3, 54), hand=(-0.50, 1.90, 2.40), blade=(-140, 194), lhand=(-0.7, -0.6, -1.2))
step(c, 1.40, 1.20, 0.36)
key(c, -0.50, elbow=(0.7, -0.65, 0.5))
key(c, -0.22, elbow=(0.8,-0.5,0.3))  # chopping
key(c, 0.16, elbow=(0.8,-0.5,0.3))
key(c, 0.40, elbow=(0.7, -0.65, 0.5))

# 4: flat backhand at chest height, left to right
c = C4
key(c, -0.25, hips=(-0.03, 0.25, 1.68), hipsR=(10, 0, 68), chestR=(18, -5, 68), hand=(-0.90, 0.95, 3.05), blade=(-62, 189), headR=(6, 0, 8))
key(c, -0.14, hips=(-0.03, 0.15, 1.74), hipsR=(8, 0, 58), chestR=(14, -4, 70), hand=(-0.92, 0.80, 3.20), blade=(-32, 185), lhand=(-0.4, -0.4, -1.4))
key(c, 0.00, hips=(0.02, 0.05, 1.82), hipsR=(4, 0, 20), chestR=(5, 0, 30), hand=(0.72, 1.52, 3.60), blade=(-171, 176), lhand=(-0.2, 0.3, -1.4))
key(c, 0.06, hips=(0.04, 0.26, 1.88), hipsR=(5, 0, 20), chestR=(6, 3, 12), hand=(1.10, 1.25, 3.65), blade=(-232, 177), headR=(0, 0, 2))
key(c, 0.16, hips=(0.05, 0.10, 1.92), hipsR=(3, 0, 32), chestR=(4, 5, -8), hand=(1.62, 0.40, 3.30), blade=(-256, 178), lhand=(-0.1, 0.6, -1.3))
step(c, 1.20, 1.40)

key(c, -0.14, elbow=(0.0,-1.0,0.2))  # backhand: the elbow leads, pointing down
key(c, 0.06, elbow=(0.0,-1.0,0.2))
key(c, 0.18, elbow=(0.7, -0.65, 0.5))

# 5: thrust from the right hip, long lunge, then back into the guard
c = C5
key(c, -0.25, hips=(0.05, -0.15, 1.95), hipsR=(0, 0, 44), chestR=(0, 5, -24), hand=(1.45, -0.20, 2.95), blade=(-196, 177), headR=(0, 0, 2))
key(c, -0.13, hips=(0.05, -0.25, 1.92), hipsR=(0, 0, 56), chestR=(-2, 5, -30), hand=(1.40, -0.40, 2.90), blade=(-182, 177), lhand=(0.1, 0.9, -1.1))
key(c, 0.00, hips=(0, 0.02, 1.60), hipsR=(5, 0, 70), chestR=(5, 0, 34), hand=(1.05, 1.60, 3.55), blade=(-172, 178), headR=(4, 0, 12), lhand=(-0.7, -0.7, -1.1))
key(c, 0.05, hips=(0, 0.38, 1.46), hipsR=(8, 0, 80), chestR=(11, 0, 68), hand=(1.02, 2.75, 3.55), blade=(-172, 178), lhand=(-0.8, -0.9, -0.95))
key(c, 0.13, hips=(0, 0.42, 1.45), hipsR=(8, 0, 80), chestR=(12, 0, 69), hand=(1.00, 2.85, 3.52), blade=(-172, 177), lhand=(-0.8, -0.9, -0.95))
key(c, 0.28, hips=(0, 0.25, 1.72), hipsR=(8, 0, 74), chestR=(11, 0, 57), hand=(0.40, 2.15, 3.15), blade=(-188, 166), headR=(2, 0, 10))
key(c, 0.44, **{k: v for k, v in GUARD_OVER.items() if not k.startswith("foot")})
key(c, 0.70, **{k: v for k, v in GUARD_OVER.items() if not k.startswith("foot")})
key(c, -0.20, footR=(0.50, 1.20, 0), footRR=(0, 25))
key(c, -0.10, footR=(0.52, 1.45, 0.34), footRR=(-18, 20))
key(c, -0.02, footR=(0.52, 2.0, 0.05), footRR=(-3, 14))
key(c, 0.00, footR=(0.52, 1.80, 0), footRR=(0, 14))
key(c, 0.16, footR=(0.52, 1.80, 0), footRR=(0, 14))
key(c, 0.27, footR=(0.50, 1.45, 0.18), footRR=(-6, 20))
key(c, 0.38, footR=(0.50, 1.15, 0), footRR=(0, 25))
key(c, -0.11, footL=(-0.45, -0.95, 0), footLR=(4, 74))
key(c, -0.04, footL=(-0.45, -1.10, 0.10), footLR=(24, 68))
key(c, 0.02, footL=(-0.45, -1.30, 0.08), footLR=(18, 68))
key(c, 0.07, footL=(-0.45, -1.25, 0), footLR=(0, 72))
key(c, 0.18, footL=(-0.45, -1.25, 0), footLR=(0, 72))
key(c, 0.30, footL=(-0.45, -1.05, 0.10), footLR=(10, 74))
key(c, 0.42, footL=FL, footLR=(0, 75))
key(c, 0.60, footL=FL, footLR=(0, 75))

key(c, -0.45, elbow=(0.7, -0.65, 0.5))
key(c, -0.25, elbow=(0.9, -0.6, 0.3))  # thrust: elbow out and under
key(c, 0.15, elbow=(0.9, -0.6, 0.3))
key(c, 0.40, elbow=(0.7, -0.65, 0.5))

# Heavy: two hands, high over the head, big step, everything drops
c = CH
key(c, -0.63, **GUARD_OVER)
key(c, -0.46, hips=(0, -0.05, 1.88), hipsR=(4, 0, 58), chestR=(4, 0, 34), hand=(0.60, 1.45, 3.7), blade=(-184, 118), two=0.5)
key(c, -0.26, hips=(0, -0.18, 2.08), hipsR=(-4, 0, 40), chestR=(-10, 0, 0), hand=(0.42, 0.62, 5.45), blade=(-180, 48), two=1, headR=(-6, 0, 4))
key(c, -0.15, hips=(0, -0.18, 2.12), hipsR=(-4, 0, 42), chestR=(-13, 0, -4), hand=(0.42, 0.50, 5.55), blade=(-180, 38), two=1)
key(c, 0.00, hips=(0, 0.12, 1.72), hipsR=(8, 0, 34), chestR=(13, 0, 2), hand=(0.42, 1.58, 3.50), blade=(-177, 175), two=1)
key(c, 0.07, hips=(0, 0.60, 1.38), hipsR=(18, 0, 38), chestR=(34, 0, 6), hand=(0.40, 2.48, 2.15), blade=(-177, 193), two=1, headR=(16, 0, 4))
key(c, 0.22, hips=(0, 0.60, 1.34), hipsR=(18, 0, 39), chestR=(34, 0, 8), hand=(0.40, 2.43, 2.10), blade=(-177, 194), two=1, headR=(14, 0, 4))
key(c, 0.40, hips=(0, 0.35, 1.70), hipsR=(11, 0, 60), chestR=(20, 0, 32), hand=(0.36, 1.90, 2.75), blade=(-186, 172), two=0)
key(c, 0.58, **{k: v for k, v in GUARD_OVER.items() if not k.startswith("foot")})
key(c, 0.85, **{k: v for k, v in GUARD_OVER.items() if not k.startswith("foot")})
key(c, -0.32, footR=(0.50, 1.15, 0), footRR=(0, 25))
key(c, -0.17, footR=(0.52, 1.20, 0.50), footRR=(-20, 20))
key(c, -0.02, footR=(0.52, 1.92, 0), footRR=(0, 15))
key(c, 0.00, footR=(0.52, 1.60, 0), footRR=(0, 15))
key(c, 0.30, footR=(0.52, 1.60, 0), footRR=(0, 15))
key(c, 0.42, footR=(0.50, 1.35, 0.18), footRR=(-6, 20))
key(c, 0.54, footR=(0.50, 1.15, 0), footRR=(0, 25))
key(c, -0.26, footL=(-0.45, -0.95, 0), footLR=(4, 74))
key(c, -0.16, footL=(-0.45, -1.15, 0.16), footLR=(28, 64))
key(c, 0.00, footL=(-0.45, -1.05, 0.20), footLR=(20, 64))
key(c, 0.06, footL=(-0.45, -0.95, 0), footLR=(0, 70))
key(c, 0.70, footL=FL, footLR=(0, 75))
key(c, -0.60, elbow=(0.7, -0.65, 0.5))
key(c, -0.35, elbow=(1.0, -0.05, 0.15))
key(c, 0.22, elbow=(1.0, -0.15, 0.15))
key(c, 0.45, elbow=(0.7, -0.65, 0.5))
