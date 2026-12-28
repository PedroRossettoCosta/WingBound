"""T-080: numbers for the step-by-step parapet. Run: python docs/balance/parapet_steps_sim.py

The rules simulated here are the ones written in parapet-steps.md. The players are ASSUMPTIONS, not measurements.
No Roblox, no camera, no touch hardware.
"""
import math
import random
from multiprocessing import Pool

DT = 1 / 60
INPUT_DELAY = 0.05  # thumb to simulation, on top of reaction

N = dict(
    Set=0.20, Reach=0.45, Plant=0.35,
    Steps=(19, 15, 15, 15),
    TipMin=(0.46, 0.48, 0.49, 0.51), TipMax=(0.58, 0.60, 0.61, 0.63),
    Lean=(0.37, 0.29, 0.23, 0.43),  # instability: balance feeds itself at this rate per second
    TipFloor=0.46,  # no bonus or easing makes a tip smaller than this, so every step needs steering
    SameSideMax=3,
    Safe=0.44, Near=0.70, Fall=1.0,
    Correction=1.0, Response=12.0, WetResponse=8.0,
    Gusts=(0, 1, 2, 2), GustForce=(0.0, 0.28, 0.34, 0.40), Warning=1.0, GustTime=1.0,
    WetTip=1.08, SlideChance=0.15, SlideKick=0.18, SlideTime=0.15,
    CleanHover=0.10, CleanTime=0.02, CleanTimeMin=0.90, CleanTip=0.03, CleanTipMin=0.85,
    LongHover=0.60, ShakyTip=1.12,
    EaseAfter=2, EaseStep=0.10, EaseMin=0.60,
)

# reaction mean and spread (s), dead zone, stick strength per unit of balance, stick noise,
# seconds of read-ahead from how fast she is tipping, seconds between thumb moves
PLAYERS = {
    "adult 0.25": (0.25, 0.04, 0.05, 2.5, 0.06, 0.25, 0.05),
    "new kid 0.35": (0.35, 0.07, 0.10, 2.0, 0.18, 0.08, 0.10),  # the player the goals are fitted to
    "practised kid 0.35": (0.35, 0.07, 0.10, 2.0, 0.18, 0.15, 0.10),
    "kid, no read-ahead": (0.35, 0.07, 0.10, 2.0, 0.18, 0.00, 0.10),
    "slow kid 0.45": (0.45, 0.09, 0.12, 1.8, 0.20, 0.12, 0.12),
}


def ease(failures, n):
    return max(n["EaseMin"], 1 - max(0, failures + 1 - n["EaseAfter"]) * n["EaseStep"])


def stretch(i, who, n, wet=False, failures=0, hold=None, tap=None):
    """One try at stretch i. who=None with hold=x is a stick held at x; with tap=(period, strength) it is flicked
    left and right without looking. Returns (crossed, seconds, hovers, nears)."""
    if who:
        react, spread, dead, gain, noise, ahead, tick = PLAYERS[who]
        gain *= random.uniform(0.75, 1.25)
    factor = ease(failures, n)
    steps = n["Steps"][i]
    gust_steps = {}
    k = n["Gusts"][i]
    for j in range(k):  # one gust per equal share of the stretch, never on the first two steps
        lo, hi = 2 + j * (steps - 2) // k, 2 + (j + 1) * (steps - 2) // k
        gust_steps[random.randrange(lo, hi)] = random.choice((-1, 1))

    b = lean = axis = t = 0.0
    phase = random.random() if tap else 0.0
    seen = [(0.0, 0.0)]
    next_thumb = 0.0
    clean = 0
    shaky = False
    side, run = 0, 0
    hovers, nears, near = [], 0, False

    def tick_world(push, seconds_left=None):
        nonlocal b, lean, axis, t, next_thumb, react_now, near, nears
        if hold is not None:
            axis = hold
        elif tap:
            axis = tap[1] if (t / tap[0] + phase) % 1 < 0.5 else -tap[1]
        elif who is None:
            axis = 0.0
        elif t >= next_thumb:
            next_thumb = t + tick
            old_b, old_v = seen[max(0, len(seen) - 1 - int((react_now + INPUT_DELAY) / DT))]
            est = old_b + ahead * old_v + random.gauss(0, 0.04)
            axis = 0.0
            if abs(est) > dead:
                axis = max(-1.0, min(1.0, -est * gain + random.gauss(0, noise)))
        response = n["WetResponse"] if wet else n["Response"]
        lean += (axis - lean) * (1 - math.exp(-response * DT))
        rate = n["Lean"][i] * factor * b + lean * n["Correction"] + push
        b += DT * rate
        t += DT
        seen.append((b, rate))
        if abs(b) >= n["Near"]:
            if not near:
                nears += 1
                near = True
        elif abs(b) < n["Safe"]:
            near = False
        return abs(b) >= n["Fall"]

    react_now = 0.0
    for s in range(steps):
        if who:
            react_now = max(0.15, random.gauss(react, spread))
        if run >= n["SameSideMax"]:
            new = -side
        else:
            new = random.choice((-1, 1))
        run = run + 1 if new == side else 1
        side = new

        speed = max(n["CleanTimeMin"], 1 - n["CleanTime"] * clean)
        tip = random.uniform(n["TipMin"][i], n["TipMax"][i]) * factor
        tip = max(n["TipFloor"], tip * max(n["CleanTipMin"], 1 - n["CleanTip"] * clean))
        if shaky:
            tip *= n["ShakyTip"]
        if wet:
            tip *= n["WetTip"]
        gust = gust_steps.get(s, 0) * n["GustForce"][i] * factor
        reach = n["Reach"] * speed
        near_before = nears

        # Set. On a gust step she braces here for the whole warning, however fast the clean pace is.
        for _ in range(round((n["Warning"] if gust else n["Set"] * speed) / DT)):
            if tick_world(0.0):
                return False, t, hovers, nears
        start = t
        for _ in range(round(reach / DT)):
            g = gust if t - start < n["GustTime"] else 0.0
            if tick_world(side * tip / reach + g):
                return False, t, hovers, nears
        hover = 0.0
        while abs(b) > n["Safe"]:
            g = gust if t - start < n["GustTime"] else 0.0
            if tick_world(g):
                return False, t, hovers, nears
            hover += DT
            if hover > 8:  # nobody hovers this long; counts as a failed try
                return False, t, hovers, nears
        kick = 0.0
        if wet and random.random() < n["SlideChance"]:
            kick = random.choice((-1, 1)) * n["SlideKick"] * factor / n["SlideTime"]
        plant_start = t
        for _ in range(round(n["Plant"] * speed / DT)):
            g = gust if t - start < n["GustTime"] else 0.0
            if tick_world(g + (kick if t - plant_start < n["SlideTime"] else 0.0)):
                return False, t, hovers, nears
        hovers.append(hover)
        shaky = hover > n["LongHover"]
        clean = clean + 1 if hover <= n["CleanHover"] and nears == near_before else 0
    return True, t, hovers, nears


def chance(i, who, n, wet=False, failures=0, runs=1500, hold=None, seed=11):
    random.seed(seed + i)
    return sum(stretch(i, who, n, wet, failures, hold)[0] for _ in range(runs)) / runs


def tries(i, who, n, rain_chance, players=600, cap=25):
    """Tries until across, with easing. Returns (mean, median, share within 2, share within 5)."""
    random.seed(29 + i)
    out = []
    for _ in range(players):
        for attempt in range(1, cap + 1):
            if stretch(i, who, n, random.random() < rain_chance, attempt - 1)[0]:
                break
        out.append(attempt)
    out.sort()
    return (sum(out) / len(out), out[len(out) // 2],
            sum(x <= 2 for x in out) / len(out), sum(x <= 5 for x in out) / len(out))


RAIN = (0.0, 0.65, 1.0, 0.65)  # as ConfigParapet: none on 1, RainChance on 2 and 4, always on 3


TAP_PERIODS = (0.067, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.0, 1.3, 1.6, 2.0, 2.6)
HOLDS = (-1, -0.75, -0.5, -0.25, -0.1, 0, 0.1, 0.25, 0.5, 0.75, 1)


def job_player(a):
    """One player on one stretch: one-try chances, tries with easing, timing of crossed tries."""
    who, i, n = a
    dry, wet = chance(i, who, n, runs=1000), chance(i, who, n, True, runs=1000)
    random.seed(3)
    mixed = sum(stretch(i, who, n, random.random() < RAIN[i])[0] for _ in range(1500)) / 1500
    t = tries(i, who, n, RAIN[i], players=500)
    random.seed(5)
    got = []
    for _ in range(3000):
        ok, secs, hovers, _n = stretch(i, who, n, random.random() < RAIN[i])
        if ok:
            got.append((secs, hovers))
        if len(got) >= 200:
            break
    secs = sum(x for x, _ in got) / len(got) if got else float("nan")
    return dry, wet, mixed, t, secs, [h for _, hs in got for h in hs]


def job_blind(a):
    """A stick that is not watching: held still or flicked. Best chance over no easing and full easing."""
    hold, tap, i, n = a
    best = 0.0
    for failures in (0, 20):
        random.seed(11 + i)
        runs = 1000
        best = max(best, sum(stretch(i, None, n, False, failures, hold, tap)[0] for _ in range(runs)) / runs)
    return best


def report(n=N):
    with Pool() as pool:
        res = dict(zip([(w, i) for w in PLAYERS for i in range(4)],
                       pool.map(job_player, [(w, i, n) for w in PLAYERS for i in range(4)], chunksize=1)))
        holds = pool.map(job_blind, [(h, None, i, n) for h in HOLDS for i in range(4)])
        taps = pool.map(job_blind, [(None, (p, s), i, n) for p in TAP_PERIODS for s in (0.5, 1.0) for i in range(4)])
    print("one try, rain as in the game, no easing / tries with easing (mean), stretch 1-4")
    for who in PLAYERS:
        print(f"  {who:20}", " ".join(f"{100 * res[who, i][2]:3.0f}%" for i in range(4)), "  tries",
              " ".join(f"{res[who, i][3][0]:4.1f}" for i in range(4)))
    print("\none try (dry / rain)")
    for who in PLAYERS:
        print(f"  {who:20}", "  ".join(f"{100 * res[who, i][0]:3.0f}/{100 * res[who, i][1]:3.0f}%" for i in range(4)))
    print("\ncrossed tries: step s, share of steps with a hover, whole crossing s")
    jumps = 3 * (1.7 + 1.25)  # ring lead + leap, unchanged from ConfigParapet
    for who in PLAYERS:
        total = jumps + sum(res[who, i][4] for i in range(4))
        hov = [h for i in range(4) for h in res[who, i][5]]
        long = [h for h in hov if h > n["CleanHover"]]
        print(f"  {who:20} step {(total - jumps) / sum(n['Steps']):.2f}  hover {100 * len(long) / len(hov):2.0f}%"
              f"  crossing {total:.0f}")
    print("\nstick held still, best chance on any stretch:", f"{100 * max(holds):.1f}%")
    print("stick flicked left-right without looking: period s, strength, chance on stretch 1-4")
    it = iter(taps)
    for p in TAP_PERIODS:
        for strength in (0.5, 1.0):
            r = [next(it) for _ in range(4)]
            print(f"  {p:5.3f} {strength}", " ".join(f"{100 * x:5.1f}%" for x in r))


if __name__ == "__main__":
    report()
