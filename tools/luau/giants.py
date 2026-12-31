"""T-095. A TEST COPY of the game's dragon files in which one dragon is a giant. Nothing here goes into the game.

    d = test_dragon_motion.load("standin_Red.glb@6.68")      # a number after the @ = DragonScale of a giant
The real ConfigDragon and LandingPath are still made for dragons of size 0.85 to 1.24. So here
- ConfigDragon has the giant's size and its longer crouch,
- the path is today's, enlarged: `grow` times as far, `slow` (its root) times as long.
Every replaced text is checked: if the game's file changes, this stops instead of testing something else.
"""
import math
import os
import re
import tempfile

SMALL = 1.08  # the size today's motion was made and judged on (Red)

def swap(text, old, new, count=1):
    assert text.count(old) == count, "the game's file has changed, giants.py must follow: %r" % old[:70]
    return text.replace(old, new)


def files(real, name, size):
    """real: test_dragon_motion.FILES. Returns the same with test copies, how many times larger, how many times slower."""
    grow = size / SMALL
    slow = math.sqrt(grow)
    to = tempfile.mkdtemp(prefix="giants_")
    out = dict(real)

    def copy(module, change):
        text = change(open(real[module], encoding="utf-8", newline="").read().replace("\r\n", "\n"))
        out[module] = os.path.join(to, module + ".luau")
        open(out[module], "w", encoding="utf-8", newline="\n").write(text)

    def config(text):
        text, n = re.subn(r'(id = "%s", size = )[\d.]+' % name, r"\g<1>%g" % size, text)
        assert n == 1
        # a giant that sinks as fast as a small dragon would hang above the ground for ever: the same enlargement
        text = swap(text, "\tClimb = 18,", "\tClimb = %.4f," % (18 * slow))
        text = swap(text, "\tSpeed = 36,", "\tSpeed = %.4f," % (36 * slow))
        text, n = re.subn(r"(\tClimbEase = )([\d.]+)", lambda m: "%s%.5f" % (m[1], float(m[2]) / slow), text)
        assert n == 1
        return swap(text, "Crouch = 0.8, LeapTurn", "Crouch = %.4f, LeapTurn" % (0.8 * slow))
    copy("ConfigDragon", config)
    return out, grow, slow
