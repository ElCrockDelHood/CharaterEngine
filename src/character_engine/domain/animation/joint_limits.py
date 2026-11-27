"""Elbows and knees bend only to their own side (owner, 2026-11-25: "que no se doblen para cualquier lado").

Elbow and knee are hinges: the forearm folds towards the front of the upper arm, the shin towards the back of the thigh,
so a bent elbow points away from the front of the upper arm and a bent knee points forward. What a hinge can face
depends on how far the upper bone is rotated about its own axis (humerus, femur). The check uses a swing-twist model:

* The *neutral* direction of the joint is carried from the rest pose by the shortest swing that takes the upper bone
  from its rest direction to its current one, in the frame of the chest (elbows) or of the pelvis (knees).
* The joint is allowed to face up to ``ELBOW_TWIST_DEG`` / ``KNEE_TWIST_DEG`` away from that neutral direction: the
  rotation range of the humerus and the femur about their axes. ASSUMED round numbers of the usual clinical ranges
  (shoulder internal + external rotation about 160 degrees in total, hip about 80); no measured value was used.
* A limb straighter than ``STRAIGHT_M`` has no bending direction and is not checked.

World and body points both work: everything is measured relative to the chest or the pelvis of the same body.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Mapping, Tuple

Vec = Tuple[float, float, float]
Points = Mapping[str, Tuple[Vec, Vec]]

ELBOW_TWIST_DEG = 90.0            # ASSUMED: humerus rotation either way from neutral
KNEE_TWIST_DEG = 50.0             # ASSUMED: femur rotation either way from neutral
STRAIGHT_M = 0.025                # a joint closer than this to the line of its limb counts as straight


def _sub(a: Vec, b: Vec) -> Vec:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a: Vec, b: Vec) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: Vec, b: Vec) -> Vec:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(a: Vec) -> Vec:
    n = math.sqrt(_dot(a, a))
    return (0.0, 0.0, 0.0) if n < 1e-12 else (a[0] / n, a[1] / n, a[2] / n)


def _frame(left: Vec, up: Vec) -> Tuple[Vec, Vec, Vec]:
    """Orthonormal (left, back, up) from a left-ish and an up-ish vector (rest frame: left +X, back +Y, up +Z)."""
    z = _unit(up)
    x = _unit(_sub(left, tuple(c * _dot(left, z) for c in z)))
    return x, _cross(z, x), z


def _local(f: Tuple[Vec, Vec, Vec], v: Vec) -> Vec:
    return (_dot(v, f[0]), _dot(v, f[1]), _dot(v, f[2]))


def _swing(a: Vec, b: Vec, v: Vec) -> Vec:
    """``v`` turned by the shortest rotation that takes unit ``a`` to unit ``b`` (Rodrigues)."""
    k = _cross(a, b)
    s, c = math.sqrt(_dot(k, k)), _dot(a, b)
    if s < 1e-9:
        return v if c > 0 else tuple(-x for x in v)
    k = tuple(x / s for x in k)
    kv = _cross(k, v)
    kd = _dot(k, v)
    return tuple(v[i] * c + kv[i] * s + k[i] * kd * (1 - c) for i in range(3))


@dataclass(frozen=True)
class HingeCheck:
    joint: str                    # elbow_l | elbow_r | knee_l | knee_r
    angle_deg: float              # between the joint's bending direction and its neutral direction
    limit_deg: float

    @property
    def over_deg(self) -> float:
        return max(0.0, self.angle_deg - self.limit_deg)


_JOINTS = (("elbow_l", "upperarm_l", "lowerarm_l", "chest", (0.0, 1.0, 0.0), ELBOW_TWIST_DEG),
           ("elbow_r", "upperarm_r", "lowerarm_r", "chest", (0.0, 1.0, 0.0), ELBOW_TWIST_DEG),
           ("knee_l", "thigh_l", "calf_l", "pelvis", (0.0, -1.0, 0.0), KNEE_TWIST_DEG),
           ("knee_r", "thigh_r", "calf_r", "pelvis", (0.0, -1.0, 0.0), KNEE_TWIST_DEG))


def _body_frame(points: Points, which: str) -> Tuple[Vec, Vec, Vec]:
    if which == "chest":
        return _frame(_sub(points["clavicle_l"][1], points["clavicle_r"][1]), _sub(points["spine_03"][1], points["spine_03"][0]))
    return _frame(_sub(points["thigh_l"][0], points["thigh_r"][0]), _sub(points["pelvis"][1], points["pelvis"][0]))


def hinge_checks(points: Points, rest: Points) -> List[HingeCheck]:
    """Every bent elbow and knee of a posed body against its allowed range (``rest``: the same skeleton at rest)."""
    out: List[HingeCheck] = []
    for joint, upper, lower, frame_of, neutral, limit in _JOINTS:
        a, j, e = points[upper][0], points[upper][1], points[lower][1]
        line = _sub(e, a)
        n2 = _dot(line, line)
        if n2 < 1e-12:
            continue
        foot = tuple(a[i] + line[i] * _dot(_sub(j, a), line) / n2 for i in range(3))
        bend = _sub(j, foot)
        if math.sqrt(_dot(bend, bend)) < STRAIGHT_M:
            continue
        f, fr = _body_frame(points, frame_of), _body_frame(rest, frame_of)
        u = _unit(_local(f, _sub(j, a)))
        u0 = _unit(_local(fr, _sub(rest[upper][1], rest[upper][0])))
        expected = _swing(u0, u, neutral)
        b = _unit(_local(f, bend))
        ang = math.degrees(math.acos(max(-1.0, min(1.0, _dot(b, _unit(expected))))))
        out.append(HingeCheck(joint, ang, limit))
    return out


def hinge_excess_deg(points: Points, rest: Points) -> float:
    """Sum of the degrees by which bent joints go past their range (0 when every elbow and knee is natural)."""
    return sum(c.over_deg for c in hinge_checks(points, rest))
