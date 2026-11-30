"""Shared math for converting Unreal (left-handed, Z-up, cm) bone data to Roblox (right-handed, Y-up, studs)."""
import math

import numpy as np

# UE mannequin faces +Y with its right side at -X. Roblox characters face -Z with right at +X, Y up.
# Roblox (x, y, z) = (-ueX, ueZ, -ueY). det = -1 (handedness flip), so rotations become C M C^T.
C = np.array([[-1.0, 0, 0], [0, 0, 1.0], [0, -1.0, 0]])


def quat_to_mat(q):
    x, y, z, w = q
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])


def rotator_to_quat(pitch, yaw, roll):
    """FRotator::Quaternion (UnrealMath.cpp)."""
    d = math.pi / 360.0
    sp, cp = math.sin(pitch * d), math.cos(pitch * d)
    sy, cy = math.sin(yaw * d), math.cos(yaw * d)
    sr, cr = math.sin(roll * d), math.cos(roll * d)
    return (cr * sp * sy - sr * cp * cy,
            -cr * sp * cy - sr * cp * sy,
            cr * cp * sy - sr * sp * cy,
            cr * cp * cy + sr * sp * sy)


def ue_pos(p):
    return C @ np.asarray(p, dtype=float)


def ue_rot(m):
    return C @ m @ C.T


def mat_to_quat(m):
    """Rotation matrix -> (x, y, z, w)."""
    t = np.trace(m)
    if t > 0:
        s = math.sqrt(t + 1.0) * 2
        w = 0.25 * s
        x = (m[2, 1] - m[1, 2]) / s
        y = (m[0, 2] - m[2, 0]) / s
        z = (m[1, 0] - m[0, 1]) / s
    elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
        s = math.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2]) * 2
        w = (m[2, 1] - m[1, 2]) / s
        x = 0.25 * s
        y = (m[0, 1] + m[1, 0]) / s
        z = (m[0, 2] + m[2, 0]) / s
    elif m[1, 1] > m[2, 2]:
        s = math.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2]) * 2
        w = (m[0, 2] - m[2, 0]) / s
        x = (m[0, 1] + m[1, 0]) / s
        y = 0.25 * s
        z = (m[1, 2] + m[2, 1]) / s
    else:
        s = math.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1]) * 2
        w = (m[1, 0] - m[0, 1]) / s
        x = (m[0, 2] + m[2, 0]) / s
        y = (m[1, 2] + m[2, 1]) / s
        z = 0.25 * s
    q = np.array([x, y, z, w])
    return q / np.linalg.norm(q)


def unit(v):
    n = np.linalg.norm(v)
    return v / n if n > 1e-9 else v


def frame_y_z(y_axis, z_hint):
    """Rotation whose Y column is y_axis and Z column is as close as possible to z_hint."""
    y = unit(y_axis)
    z = z_hint - y * np.dot(z_hint, y)
    if np.linalg.norm(z) < 1e-6:
        z = np.array([0.0, 0.0, 1.0]) - y * y[2]
    z = unit(z)
    x = np.cross(y, z)
    return np.column_stack([x, y, z])
