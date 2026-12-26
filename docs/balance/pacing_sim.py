"""Rough duel simulation for T-032. Run: python docs/balance/pacing_sim.py

Numbers are read from src/Shared/Config*.luau. The combat rules are a simplified copy of
CombatService/NPCService (parry, block, pressure chain, posture, counter hit, escape).
NPC health is not in code (place file): taken from docs/qa/2026-12-26.md.
Player skill values are ASSUMPTIONS, not measurements. No movement, range or latency.
"""
import random
import re
from pathlib import Path

SHARED = Path(__file__).resolve().parents[2] / "src" / "Shared"
CFG = (SHARED / "Config.luau").read_text(encoding="utf-8")


def num(name):
    return float(re.search(rf"\b{name} = ([\d.]+)", CFG).group(1))


def table(name):
    body = re.search(rf"{name} = table\.freeze\(\{{(.*?)\}}\)", CFG).group(1)
    return {k: float(v) for k, v in re.findall(r"(\w+) = ([\d.]+)", body)}


ATK = {}
for name, body in re.findall(r"(\w+) = attack\(\{(.*?)\}\)", CFG):
    ATK[name] = {k: float(v) for k, v in re.findall(r"(\w+) = ([\d.]+)", body)}
    ATK[name]["unparryable"] = "unparryable = true" in body

PARRY_CHANCE = table("PARRY_CHANCE")
HP = {"Raider": 100, "Captain": 250}
POSTURE = {"Raider": num("MAX_POSTURE"), "Captain": num("CAPTAIN_POSTURE")}
PATTERN = {
    "Raider": None,  # random 6 light : 4 heavy
    "Captain": ["NpcLight", "NpcLight", "NpcLight", "NpcHeavy", "NpcSweep"],
}

# parry / block = chance to do it against one enemy swing (rest = takes the hit)
SKILL = {
    "new kid": dict(parry=0.15, block=0.35, dodge_sweep=0.3, escape=0.2, delay=0.35),
    "good": dict(parry=0.70, block=0.15, dodge_sweep=0.9, escape=0.8, delay=0.05),
}


class Foe:
    def __init__(self, kind, start):
        self.kind, self.hp, self.posture = kind, HP[kind], POSTURE[kind]
        self.ready, self.lock, self.hit_at, self.name = start, 0.0, None, None
        self.last, self.index, self.broken = -9.0, 0, 0.0

    def next_attack(self):
        if PATTERN[self.kind]:
            self.index += 1
            return PATTERN[self.kind][(self.index - 1) % 5]
        return "NpcLight" if random.random() < 0.6 else "NpcHeavy"


def fight(kinds, skill, weapon="PlayerLight", gap=None, parry_chance=None):
    """Returns (seconds, deaths) to clear one group. A death costs 5 s respawn + 4 s walk back."""
    gap = num("MIN_ATTACK_GAP") if gap is None else gap
    parry_chance = parry_chance or PARRY_CHANCE
    mine = ATK[weapon]
    cycle = mine["windup"] + mine["recovery"] * num("COMBO_CANCEL")
    foes = [Foe(k, 0.3 + 0.6 * i) for i, k in enumerate(kinds)]
    t, hp, posture, deaths, lock, escape_at, broken = 0.0, 100.0, 100.0, 0, 0.0, 0.0, 0.0
    swing, free, combo, parried_by_npc = None, 0.0, 0, False
    step = 0.02
    while foes and t < 900:
        t += step
        hp = min(100.0, hp + step)  # Roblox default regen, 1 HP per second
        target = foes[0]
        for f in foes:
            if f.hit_at is None and t >= f.ready and t >= f.lock and t >= f.last + gap:
                f.name = f.next_attack()
                f.last, f.hit_at = t, t + ATK[f.name]["windup"]
                # decide now whether the player answers this swing
                r = random.random()
                if ATK[f.name]["unparryable"]:
                    f.answer = "dodge" if r < skill["dodge_sweep"] else "none"
                else:
                    f.answer = "parry" if r < skill["parry"] else "block" if r < skill["parry"] + skill["block"] else "none"
        # hold the next swing if it would not finish before a swing the player means to answer
        guard = any(f.hit_at is not None and f.answer != "none" and f.hit_at < t + mine["windup"] for f in foes)
        if swing is None and t >= lock and t >= free and not guard:
            swing = t + mine["windup"]
            parried_by_npc = target.hit_at is None and random.random() < parry_chance[target.kind]
            if target.lock > t:
                target.lock = max(target.lock, swing + 0.1)
        if swing is not None and t >= swing:
            swing = None
            combo = combo % 5 + 1
            free = t + cycle - mine["windup"] + skill["delay"]
            if parried_by_npc:
                lock, target.lock = t + num("PARRY_STUN"), 0.0
                posture -= num("PARRY_POSTURE_DAMAGE")
            else:
                counter = target.hit_at is not None
                target.hp -= mine["damage"] * (2 if t < target.broken else 1)
                if t >= target.broken:
                    target.posture -= mine["posture"] * (1.5 if combo == 5 else 1)
                target.hit_at = None
                target.lock = t + mine["recovery"] + num("PRESSURE_GRACE")
                if counter:
                    target.lock = max(target.lock, t + num("WINDUP_STAGGER"))
                if target.posture <= 0:
                    target.broken = target.lock = t + num("POSTURE_BREAK_WINDOW")
                    target.posture = POSTURE[target.kind]
                if target.hp <= 0:
                    foes.remove(target)
                    continue
        for f in foes:
            if f.hit_at is None or t < f.hit_at:
                continue
            a = ATK[f.name]
            f.hit_at, f.ready = None, t + a["recovery"]
            answer = f.answer
            if swing is not None and answer in ("parry", "block"):
                answer = "none"  # caught mid-attack, cannot raise guard
            if answer == "dodge":
                continue
            if answer == "parry":
                f.posture -= num("PARRY_POSTURE_DAMAGE")
                f.lock, lock = t + num("PARRY_STUN"), 0.0
                if f.posture <= 0:
                    f.broken = f.lock = t + num("POSTURE_BREAK_WINDOW")
                    f.posture = POSTURE[f.kind]
                continue
            dmg = a["damage"] * (2 if t < broken else 1)
            if answer == "block":
                dmg *= num("BLOCK_DAMAGE_MULTIPLIER")
                posture -= a["posture"] * num("BLOCK_POSTURE_MULTIPLIER")
            else:
                posture -= a["posture"]
                if swing is not None:
                    swing, free = None, t + num("WINDUP_STAGGER")
            hp -= dmg
            lock = max(lock, t + a["recovery"] + num("PRESSURE_GRACE"))
            if posture <= 0:
                broken = lock = t + num("POSTURE_BREAK_WINDOW")
                posture = 100.0
            elif t >= escape_at and random.random() < skill["escape"]:
                lock, escape_at = 0.0, t + num("ESCAPE_COOLDOWN")
                for other in foes:
                    other.hit_at, other.ready = None, max(other.ready, t + 0.34)
        if hp <= 0:
            deaths += 1
            t += 9
            hp, posture, lock, swing, free = 100.0, 100.0, t, None, t
            mine = ATK["FistLight"]  # sword is lost on respawn
            cycle = mine["windup"] + mine["recovery"] * num("COMBO_CANCEL")
            for f in foes:
                f.hit_at, f.ready, f.lock = None, t + 0.5, 0.0
    return t, deaths


def report(label, runs=600, **kw):
    print(f"\n== {label}")
    for who, skill in SKILL.items():
        for name, kinds in [("2 raiders", ["Raider"] * 2), ("3 raiders", ["Raider"] * 3), ("Captain", ["Captain"])]:
            for weapon in ("PlayerLight", "FistLight"):
                random.seed(1)
                res = [fight(kinds, skill, weapon, **kw) for _ in range(runs)]
                secs = sorted(r[0] for r in res)
                print(f"{who:8} {name:10} {weapon:11} median {secs[runs // 2]:6.1f} s  p90 {secs[runs * 9 // 10]:6.1f} s"
                      f"  deaths/fight {sum(r[1] for r in res) / runs:5.2f}")


if __name__ == "__main__":
    report("current")
    report("proposed NPC parry chance (Raider 0.15, Captain 0.25)",
           parry_chance={**PARRY_CHANCE, "Raider": 0.15, "Captain": 0.25})
    report("option: MIN_ATTACK_GAP 1.2", gap=1.2)
    print("\n== trial: chance to fail one attempt = 1 - p^swipes")
    for p in (0.6, 0.7, 0.85, 0.9, 0.95):
        print(f"per swipe {p:.2f}: " + "  ".join(f"{n} swipes {100 * (1 - p ** n):3.0f}%" for n in (2, 3, 4)))
