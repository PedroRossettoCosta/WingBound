"""T-048 / T-049 numbers check. Run: python docs/balance/demo3_sim.py

Reads ConfigParapet, ConfigQuest and the pier list. The pendulum is ParapetPath.integrate.
The players (reaction time, how they steer and press) are ASSUMPTIONS. No Roblox, no camera, no touch hardware.
Gusts are placed evenly, not with the server's forecast() spacing.
"""
import math
import random
import re
from pathlib import Path

SHARED = Path(__file__).resolve().parents[2] / "src" / "Shared"
par = (SHARED / "ConfigParapet.luau").read_text(encoding="utf-8")
quest = (SHARED / "ConfigQuest.luau").read_text(encoding="utf-8")
world = (SHARED / "ConfigWorld.luau").read_text(encoding="utf-8")


def val(name):
    m = re.search(rf"\b{name} = (\{{.*?\}}\}}|\{{.*?\}}|[-\d./]+)", par)
    s = m.group(1).replace("{", "[").replace("}", "]")
    return eval(s)  # our own config file: numbers and lists only


C = {n: val(n) for n in ("Tip", "Drift", "Correction", "Response", "WetTip", "WetResponse", "GustForce", "Speed",
                         "Warning", "GustMin", "GustMax", "GustCounts", "GapFraction", "Gap", "Approach", "Lead",
                         "Window", "Grace", "Leap")}
piers = [(float(z), float(d)) for z, d in re.findall(
    r'plat\(\{ name = "\w+", topCenter = Vector3\.new\([-\d.]+, [-\d.]+, ([-\d.]+)\), size = Vector3\.new\([-\d.]+, [-\d.]+, ([-\d.]+)\)', world)]
LENGTH = [(a[0] - a[1] / 2) - (b[0] + b[1] / 2) for a, b in zip(piers, piers[1:])]
assert len(LENGTH) == 4, LENGTH

# reaction s, stick dead zone, stick strength per unit balance (None = keys, full or nothing),
# seconds they read ahead from how fast the needle moves, leans early on a warning
PLAYERS = {
    "adult keys 0.25": (0.25, 0.10, None, 0.35, True),
    "adult touch 0.25": (0.25, 0.05, 2.0, 0.30, True),
    "kid touch 0.45": (0.45, 0.10, 1.2, 0.30, False),
    "kid keys 0.45": (0.45, 0.20, None, 0.30, False),
    "kid no read-ahead": (0.45, 0.10, 1.2, 0.0, False),
    "slow kid 0.60": (0.60, 0.15, 1.2, 0.30, False),
}
# candidate values, compared with what is in ConfigParapet now
PROPOSED = {"WetTip": 1.08, "WetResponse": 8}
DT = 1 / 60


def span(i, who, wet, ease=1.0):
    """One parapet part. Returns None if crossed, else seconds until the fall."""
    react, dead, gain, ahead, early = PLAYERS[who]
    drift = random.choice((-1, 1))
    total = LENGTH[i] / C["Speed"]
    n = random.randint(*C["GustCounts"][i])
    gusts = []
    for j in range(n):
        start = (j + random.uniform(0.1, 0.5)) * max(total / n, 4.0)
        gusts.append((start, random.uniform(C["GustMin"], C["GustMax"]), random.choice((-1, 1))))
    end = total  # a gust past the far pier does not happen
    bal = lean = t = speed = 0.0
    past = []
    lag = int(react / DT)
    while t < end:
        side = pushing = 0
        warned = 0
        for s, d, src in gusts:
            if s <= t < s + C["Warning"]:
                warned = src
            elif s + C["Warning"] <= t < s + C["Warning"] + d:
                side = src
        past.append((bal, speed, warned))
        seen, moving, warn = past[max(0, len(past) - 1 - lag)]
        seen += ahead * moving + random.gauss(0, 0.03)
        axis = 0.0
        if abs(seen) > dead:
            axis = -math.copysign(1, seen) if gain is None else max(-1, min(1, -seen * gain))
        if early and warn and axis == 0:
            axis = 0.2 * warn  # lean against the coming push
        response = C["WetResponse"] if wet else C["Response"]
        lean += (axis - lean) * (1 - math.exp(-response * DT))
        tip = C["Tip"][i] * ease * (C["WetTip"] if wet else 1)
        speed = tip * bal + drift * C["Drift"] + lean * C["Correction"] - side * C["GustForce"][i] * ease
        bal += DT * speed
        t += DT
        if abs(bal) >= 1:
            return t
    return None


def parapet(runs=400):
    print("part lengths (studs):", [round(x) for x in LENGTH], " walk s:", [round(x / C["Speed"], 1) for x in LENGTH])
    live = dict(C)
    for label, values in (("NOW", {}), ("PROPOSED", PROPOSED)):
        C.update(live)
        C.update(values)
        print(f"\n{label}: chance to FALL on one try (dry / wet) per part 1-4")
        for who in PLAYERS:
            cells = []
            for i in range(4):
                r = []
                for wet in (False, True):
                    random.seed(7 + i)
                    r.append(100 * sum(span(i, who, wet) is not None for _ in range(runs)) / runs)
                cells.append(f"{r[0]:3.0f}/{r[1]:3.0f}%")
            print(f"{who:18}", "  ".join(cells))
    C.update(live)
    print("\nno input, seconds to fall (no gust):")
    for i in range(4):
        for wet in (False, True):
            out = []
            for values in (C, {**C, **PROPOSED}):
                tip = values["Tip"][i] * (values["WetTip"] if wet else 1)
                out.append(math.log(1 + tip / C["Drift"]) / tip)
            print(f"  part {i + 1} {'wet' if wet else 'dry'}: now {out[0]:.1f}  proposed {out[1]:.1f}")
    print("\njump ring: a press counts from", C["Window"], "s before to", C["Grace"], "s after")


def trials(react=(0.45, 0.12), up=0.08, runs=20000, windows=None, delay=None):
    """Attacks only: press when the ring turns green. P(hit handled) = P(reaction + uplink <= window + SwipeDelay)."""
    delay = delay or float(re.search(r"SwipeDelay = ([\d.]+)", quest).group(1))

    def cdf(x):
        return 0.5 * (1 + math.erf((x - react[0]) / (react[1] * math.sqrt(2))))

    print(f"\nkid reaction {react[0]} +/- {react[1]} s, network {up} s")
    print("dragon  window  per hit  per chain  lose 3 hearts in the claw task")
    for name, block in re.findall(r"(\w+) = \{title = .*?tasks = \{(.*?)\n\t\t\}\},", quest, re.S):
        line = [l for l in block.splitlines() if 'kind = "Attacks"' in l][0]
        window = windows[name] if windows else float(re.search(r"window = ([\d.]+)", line).group(1))
        count = int(re.search(r"count = (\d+)", line).group(1))
        lo, hi = map(int, re.search(r"chain = \{(\d+), (\d+)\}", line).groups())
        p = cdf(window + delay - up)
        chain = sum(p ** n for n in range(lo, hi + 1)) / (hi - lo + 1)
        random.seed(3)
        lost = 0
        for _ in range(runs):
            done = hearts = 0
            while done < count and hearts < 3:
                if random.random() < chain:
                    done += 1
                else:
                    hearts += 1
            lost += hearts >= 3
        print(f"{name:6}  {window:5.2f}  {100 * p:6.0f}%  {100 * chain:8.0f}%  {100 * lost / runs:6.0f}%")


def anticipating(windows=None, delay=None, aim=-0.2, spread=0.15, up=0.08):
    """The other way to play: aim at the closing ring instead of reacting to green."""
    delay = delay or float(re.search(r"SwipeDelay = ([\d.]+)", quest).group(1))
    live = dict(zip(("Brown", "Green", "Navy", "Red", "White", "Black"), (0.55, 0.50, 0.48, 0.45, 0.42, 0.38)))

    def cdf(x):
        return 0.5 * (1 + math.erf((x - aim) / (spread * math.sqrt(2))))

    print(f"\nkid who times the ring (aims {-aim} s early, +/- {spread} s), per hit:")
    print("  " + "  ".join(f"{n} {100 * (cdf(delay - up) - cdf(-w)):.0f}%" for n, w in (windows or live).items()))


if __name__ == "__main__":
    parapet()
    new = {"Brown": 0.65, "Green": 0.60, "Navy": 0.58, "Red": 0.55, "White": 0.50, "Black": 0.45}
    for label, windows, delay in (("NOW", None, None), ("PROPOSED (SwipeDelay 0.2)", new, 0.2)):
        print(f"\n##### trial {label}")
        for react, up in (((0.45, 0.12), 0.08), ((0.55, 0.12), 0.08), ((0.45, 0.12), 0.15), ((0.30, 0.08), 0.08)):
            trials(react=react, up=up, windows=windows, delay=delay)
        anticipating(windows, delay)
