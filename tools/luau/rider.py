"""A seated blocky R15 rider as boxes, posed by the angles of SADDLE_POSE in AnimController. Used by the dragon films and tests.
boxes() -> [(name, size, rotation 3x3, middle, colour)], measured from the HumanoidRootPart (x right, y up, -z forward)."""
import math
import os
import re

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(HERE, "..", "..", "src", "Client", "Controllers", "AnimController.luau")
BLUE, DARK, SKIN = (0.08, 0.2, 0.55), (0.06, 0.06, 0.08), (0.8, 0.55, 0.4)
# part: size, parent, joint, place of the joint in the parent, place of the joint in the part, colour (standard R15 rig)
PARTS = [("LowerTorso", (2, 0.4, 1), None, "Root", (0, -1, 0), (0, -0.2, 0), DARK), ("UpperTorso", (2, 1.6, 1), "LowerTorso", "Waist", (0, 0.2, 0), (0, -0.8, 0), BLUE),
         ("Head", (1.2, 1.2, 1.2), "UpperTorso", "Neck", (0, 0.8, 0), (0, -0.6, 0), SKIN)]
for side, x in (("Right", 1), ("Left", -1)):
    PARTS += [(side + "UpperLeg", (1, 1.22, 1), "LowerTorso", side + "Hip", (0.5 * x, -0.2, 0), (0, 0.42, 0), DARK),
              (side + "LowerLeg", (1, 1.19, 1), side + "UpperLeg", side + "Knee", (0, -0.4, 0), (0, 0.38, 0), DARK),
              (side + "Foot", (1, 0.3, 1), side + "LowerLeg", side + "Ankle", (0, -0.55, 0), (0, 0.1, 0), DARK),
              (side + "UpperArm", (1, 1.17, 1), "UpperTorso", side + "Shoulder", (1 * x, 0.56, 0), (-0.5 * x, 0.39, 0), BLUE),
              (side + "LowerArm", (1, 1.05, 1), side + "UpperArm", side + "Elbow", (0, -0.33, 0), (0, 0.26, 0), BLUE),
              (side + "Hand", (1, 0.3, 1), side + "LowerArm", side + "Wrist", (0, -0.5, 0), (0, 0.13, 0), SKIN)]


def turn(degrees):
    x, y, z = (math.radians(a) for a in degrees)
    rx = np.array([[1, 0, 0], [0, math.cos(x), -math.sin(x)], [0, math.sin(x), math.cos(x)]])
    ry = np.array([[math.cos(y), 0, math.sin(y)], [0, 1, 0], [-math.sin(y), 0, math.cos(y)]])
    rz = np.array([[math.cos(z), -math.sin(z), 0], [math.sin(z), math.cos(z), 0], [0, 0, 1]])
    return rx @ ry @ rz  # as CFrame.Angles


def pose():
    text = open(SOURCE, encoding="utf8").read()
    block = text[text.index("local SADDLE_POSE"):]
    block = block[:block.index("\n}")]
    found = re.findall(r"(\w+) = Vector3\.new\(([^)]*)\)", block)
    return {k: tuple(float(a) for a in v.split(",")) for k, v in found}


def boxes(angles=None):
    angles, at, out = angles or pose(), {None: (np.eye(3), np.zeros(3))}, []
    for name, size, up, joint, there, here, colour in PARTS:
        r, p = at[up]
        r2 = r @ turn(angles.get(joint, (0, 0, 0)))
        p2 = p + r @ np.array(there, float) - r2 @ np.array(here, float)
        at[name] = r2, p2
        out.append((name, size, r2, p2, colour))
    return out
