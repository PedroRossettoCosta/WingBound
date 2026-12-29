"""python -I tools/luau/test_trial_boundary.py [--before]

Use --before to replay the instant loss against the Demo 4 trial script.
The regular test uses the checkout, including its current tuning.
"""
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import test_trial as sim
from test_trial import Bot, Co, Game, V3, co_yield, np

before = "--before" in sys.argv
original = sim.load


def instrument(path, glob, src=None):
    if path.endswith("/TrialService.luau"):
        if before:
            src = subprocess.check_output(["git", "show", "770b45c:" + path], cwd=sim.ROOT).decode()
        else:
            src = (Path(sim.ROOT) / path).read_text(encoding="utf8")
        # Expose the attempt and the real fire judge only inside mini.py.
        src = src.replace("return Trial\n", "Trial.active = active\nTrial.burn = burn\nreturn Trial\n")
    if before and path.endswith("ConfigQuest.luau"):
        src = subprocess.check_output(["git", "show", "770b45c:" + path], cwd=sim.ROOT).decode()
    return original(path, glob, src)


sim.load = instrument


class Straight(Bot):
    waves = warnings = 0
    returning = False
    waiting = None

    def event(self, g, kind, data):
        super().event(g, kind, data)
        if kind != "Fire" or g.attr("TrialPractice") or g.attr("TrialGoal") != 10:
            return
        self.waves += 1
        self.returning = False
        self.last = data
        if not before:
            assert np.linalg.norm(g.pos - g.center) <= 21.501
            for _, point in data["points"].seq():
                assert np.linalg.norm((point.v - g.center)[[0, 2]]) <= 21.501

    def move(self, g):
        if g.attr("TrialGoal") == 10 and not g.attr("TrialPractice"):
            if g.attr("TrialCue") == "Run":
                if g.attr("TrialReturnAt"):
                    if not self.returning:
                        self.warnings += 1
                    self.returning = True
                if self.returning:
                    if np.linalg.norm(g.pos - g.center) > 30:
                        self.walk(g, g.center)
                else:
                    g.pos[2] -= 16 / 60
                return
            if self.waves and self.waves < 10 and self.returning:
                if self.waiting is None:
                    self.waiting = g.t
                if g.t - self.waiting < 2:
                    return  # linger at 30 studs, no free wave
                assert g.attr("QuestText") == "Come closer to the dragon!"
                self.returning = False
                self.waiting = None
        super().move(g)


def black():
    bot = Straight()
    game = Game(6, 0, bot)
    result, hearts, _ = game.play()
    if before:
        assert result == "Fail" and hearts == 3 and bot.last["at"] > game.t + 5000
        assert all(np.linalg.norm((game.pos - p.v)[[0, 2]]) > game.C["FireRadius"]
                   for _, p in bot.last["points"].seq())
    else:
        assert (result, hearts, bot.waves) == ("Passed", 3, 10) and bot.warnings
    print("Black", result, hearts, "hearts", bot.waves, "waves", bot.warnings, "warnings")


def pick(index):
    g = Game(index, 0, Bot())
    g.center = np.array([40.0 * index, 0, 0])
    g.pos = g.center + [0, 0, -8]
    g.player.attr["TrialChoosing"] = True
    g.Trial["input"](g.player, "Pick", index, V3(0, 0, 0))
    g.Trial["step"](g.player, g.char, V3(g.pos))
    return g, g.Trial["active"][g.player]


def step(g, x, elapsed):
    g.t += elapsed
    return g.Trial["step"](g.player, g.char, V3(g.center + [x, 3, 0]))


def limits(index):
    g, a = pick(index)
    dragon = a["dragon"]
    target = dragon.attr["LandCF"]
    g.Trial["clear"](g.player)
    assert target is dragon.attr["LandCF"] and dragon.attr.get("LandFor") is None
    for phase in ("Bond", "Run"):
        g, a = pick(index)
        a.update(phase=phase, run=Co(lambda: co_yield()))
        assert step(g, 34, 0) is None and g.attr("TrialReturnAt")
        assert step(g, a["leash"] - .01, 3.9) is None and not g.attr("TrialReturnAt") and a["hearts"] == 3
        step(g, 35, 1)
        for h in (2, 1, 0):
            assert step(g, 40, 3.95) is None and a["hearts"] == h + 1
            assert step(g, 40, .1) == ("Fail" if h == 0 else None) and a["hearts"] == h
        g.Trial["clear"](g.player)
        assert not g.attr("TrialReturnAt")

    g, a = pick(index)
    a.update(phase="Run", practice=True, run=Co(lambda: co_yield()))
    step(g, 34, 0)
    step(g, 34, 5)
    assert a["hearts"] == 3 and g.Trial["started"](g.player)
    step(g, 34, g.C["PracticeReturnSeconds"])
    assert a["hearts"] == 3 and not g.Trial["started"](g.player)

    g, a = pick(index)
    a.update(phase="Run", practice=True, realStarted=True, hearts=1, run=Co(lambda: co_yield()))
    step(g, 34, 0)
    assert step(g, 34, g.C["PracticeReturnSeconds"] - .1) is None
    assert step(g, 0, .01) is None and a["hearts"] == 1
    step(g, 34, 0)
    assert step(g, 34, g.C["PracticeReturnSeconds"] + .1) == "Fail"
    g.Trial["clear"](g.player)

    g, a = pick(index)
    a["phase"] = "Bond"
    g.Trial["input"](g.player, "BeginBond", None, V3(g.pos))
    step(g, 34, 1)
    assert not a.get("holding") and step(g, 0, 2) is None
    g.Trial["input"](g.player, "BeginBond", None, V3(g.pos))
    assert step(g, 0, 2.1) == "Bonded"
    g.Trial["clear"](g.player)


def fire():
    for ping in (0, .1, .2, .3, .4):
        for x in (6.49, 6.51):
            g, a = pick(6)
            a.update(position=V3(g.center), phase="Bond")
            hit = g.Trial["burn"](g.player, a, 1, 1)
            for k in range(1, 19):
                # Escape at fill, then step back in. Replication arrives half an RTT later.
                step(g, x if 1 <= k*.08 - ping/2 < 1.12 else 0, .08)
            assert hit() == (x < 6.5) and not hit()
            g.Trial["clear"](g.player)


if __name__ == "__main__":
    black()
    if not before:
        for i in range(1, 7):
            limits(i)
        fire()
        print("All six boundaries, practice, Bond, mid-dive departure and fire timing passed.")
