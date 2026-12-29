"""T-092: block rhythm per dragon. Run: python docs/balance/block_rhythm_sim.py

Reads window, count, hearts and SwipeDelay from ConfigQuest. The beats and patterns below are the proposal in
block-rhythm.md. The two children are ASSUMPTIONS, not measurements. No Roblox, no touch hardware.
Claw hits only: tail sweeps count like claws; feints and fire are left out.
"""
import random
import re
from pathlib import Path

quest = (Path(__file__).resolve().parents[2] / "src" / "Shared" / "ConfigQuest.luau").read_text(encoding="utf-8")
DELAY = float(re.search(r"SwipeDelay = ([\d.]+)", quest).group(1))
PENALTY = float(re.search(r"EarlyPressPenalty = ([\d.]+)", quest).group(1))
HOLD_AT = 0.35  # a held ring stops this long before it turns green
DOUBLE_EXTRA = 0.05  # the second hit of a double gets this much more window
NEW_WINDOW = {"Black": 0.50}  # proposed change; the other dragons keep ConfigQuest's window

# windup seconds. Held = (moving, pause). Double = (first hit, second hit).
BEATS = {
    "Brown": dict(H=2.4, N=1.8, Q=1.35, W=(1.5, 0.4)),
    "Green": dict(H=2.3, N=1.7, Q=1.25, W=(1.4, 0.5), D=(1.5, 1.05)),
    "Navy": dict(H=2.2, N=1.6, Q=1.2, W=(1.35, 0.55), D=(1.4, 1.0)),
    "Red": dict(H=2.1, N=1.55, Q=1.15, W=(1.3, 0.6), D=(1.35, 1.0)),
    "White": dict(H=2.1, N=1.5, Q=1.1, W=(1.25, 0.7), D=(1.3, 0.95)),
    "Black": dict(H=2.0, N=1.4, Q=1.0, W=(1.2, 0.8), D=(1.2, 0.95)),
}
PATTERNS = {
    "Brown": {"Lumber": "H", "Two Paws": "NN", "Slow Snap": "HQ", "Patient Paw": "NW", "Old Drum": "HHN"},
    "Green": {"Rustle": "NQ", "Creeper": "WN", "Twin Leaf": "HD", "Sway": "HN", "Hop": "QNQ"},
    "Navy": {"Tide": "HNN", "Undertow": "WQ", "Breaker": "NQD", "Swell": "HWN", "Gale": "DN"},
    "Red": {"Ember": "QN", "Flare": "HD", "Smoulder": "WQ", "Crackle": "DW", "Blaze": "NQH"},
    "White": {"Hush": "WW", "Chime": "DNQ", "Frost": "HQQ", "Echo": "NWD", "Snowfall": "HW"},
    "Black": {"Nightfall": "HDQ", "Stalk": "WWQ", "Tempest": "DDN", "Abyss": "HQWD", "Lurk": "NWH", "Frenzy": "QQD"},
}


def hits(dragon, pattern):
    """(kind, windup, pause) per hit."""
    out = []
    for beat in pattern:
        v = BEATS[dragon][beat]
        if beat == "W":
            out.append(("W", v[0] + v[1], v[1]))
        elif beat == "D":
            out += [("D1", v[0], 0), ("D2", v[1], 0)]
        else:
            out.append((beat, v, 0))
    return out


def trial(name):
    block = re.search(rf"\n\t\t{name} = \{{title = .*?tasks = \{{(.*?)\n\t\t\}}\}},", quest, re.S).group(1)
    line = [l for l in block.splitlines() if 'kind = "Attacks"' in l][0]
    return (float(re.search(r"window = ([\d.]+)", line).group(1)), int(re.search(r"count = (\d+)", line).group(1)),
            int(re.search(r"hearts = (\d+)", quest.split(f"\n\t\t{name} = ")[1]).group(1)))


def sweep_share(name):
    """Share of hits that may be a tail sweep: heavy, normal, held, and quick if 1.2 s or longer. Never a double."""
    all_hits = [h for p in PATTERNS[name].values() for h in hits(name, p)]
    return sum(k in ("H", "N", "W") or (k == "Q" and t >= 1.2) for k, t, _ in all_hits) / len(all_hits)


def today(who, name, runs=20000):
    """Claw task passed with today's timing: a random chain length in the old range, plain hits."""
    window, count, hearts = trial(name)
    block = quest.split(f"\n\t\t{name} = ")[1]
    lo, hi = map(int, re.search(r'kind = "Attacks".*?chain = \{(\d+), (\d+)\}', block).groups())
    random.seed(3)
    passed = 0
    for _ in range(runs):
        done = lost = 0
        while done < count and lost < hearts:
            ok = all(one_hit(who, "N", 0, window) for _ in range(random.randint(lo, hi)))
            done, lost = done + ok, lost + (not ok)
        passed += done >= count
    return passed / runs


def one_hit(who, kind, pause, window, up=0.08):
    """Times are relative to the hit (negative = before). The server takes a press from -window to +DELAY."""
    if kind == "D2":
        window += DOUBLE_EXTRA
    opens = -window
    if who == "waits for green":  # reacts to the colour change
        react = random.gauss(0.45, 0.12) + (0.05 if kind == "D2" else 0)
        return -window + react + up <= DELAY
    # "times the ring": aims at the middle of the green, less exact when the beat is unusual
    spread = {"H": 0.15, "N": 0.15, "Q": 0.17, "D1": 0.17, "D2": 0.20, "W": 0.20}[kind]
    if pause and random.random() < 0.25:  # jumps during the pause, then may press again
        early = -(window + HOLD_AT + random.random() * pause)
        opens = max(opens, early + PENALTY)
    press = -window / 2 + random.gauss(0, spread) + up
    return opens <= press <= DELAY


def run(who, name, runs=20000):
    window, count, hearts = trial(name)
    window = NEW_WINDOW.get(name, window)
    chains = [hits(name, p) for p in PATTERNS[name].values()]
    random.seed(3)
    per = {}
    for kind in ("H", "N", "Q", "W", "D2"):
        pause = BEATS[name]["W"][1] if kind == "W" else 0
        per[kind] = sum(one_hit(who, kind, pause, window) for _ in range(runs)) / runs
    cleared = chain_ok = tried = 0
    for _ in range(runs):
        done = lost = 0
        last = None
        while done < count and lost < hearts:
            last = random.choice([c for c in range(len(chains)) if c != last])
            ok = all(one_hit(who, k, p, window) for k, _, p in chains[last])
            done, lost, chain_ok, tried = done + ok, lost + (not ok), chain_ok + ok, tried + 1
        cleared += done >= count
    return per, chain_ok / tried, cleared / runs


if __name__ == "__main__":
    for name in BEATS:
        window, count, _ = trial(name)
        sizes = [len(hits(name, p)) for p in PATTERNS[name].values()]
        short = min(t for p in PATTERNS[name].values() for _, t, _ in hits(name, p))
        window = NEW_WINDOW.get(name, window)
        print(f"\n{name}: sweeps may use {100 * sweep_share(name):.0f}% of hits; window {window}, {count} chains, hits per chain {min(sizes)}-{max(sizes)}"
              f" (mean {sum(sizes) / len(sizes):.1f}), shortest windup {short}")
        for who in ("waits for green", "times the ring"):
            per, chain, clear = run(who, name)
            print(f"  {who:16}", " ".join(f"{k} {100 * v:3.0f}%" for k, v in per.items() if k != "D2" or name != "Brown"),
                  f"| chain {100 * chain:3.0f}% | claw task passed {100 * clear:3.0f}% (today {100 * today(who, name):3.0f}%)")
