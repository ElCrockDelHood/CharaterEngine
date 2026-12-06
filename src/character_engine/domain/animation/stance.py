"""Judo / jujutsu positions, facing, foot pose and entry direction (pure Python, spec "Lucha Judo/Jujutsu" P1).

What the throws thread consumes for each fighter and frame (spec section 4):

* ``position_id``: one of ``POSITIONS`` (``kneeling.seiza``, ``standing.shizentai`` and its ``_migi`` / ``_hidari``
  variants, ``standing.jigotai``, ``standing.hanmi`` = the owner's "media guardia") or ``in_transition``. The ids share the
  ``standing.`` namespace of ``judo_locomotion.POSITION_ID``.
* ``Facing``: where the pelvis stands and looks, in the canonical frame (Z up, -Y forward, metres). ``yaw_deg`` 0 faces -Y;
  positive turns to the fighter's left (counter-clockwise seen from above).
* ``FootPose`` per foot: heel and toe ground points, whether it bears weight and which fraction of the weight it carries,
  either laid out from a position (``feet_for``) or read from a posed body (``feet_from_points``, the grounded clip of
  Decision 85, contact = within ``clip_qa`` contact height).

Plus ``relative_direction``: where one fighter stands relative to the other, as omote (in front) / ura (behind, at the
back) and uchi (inside the base, between the feet) / soto (outside), the side, the bearing and the distance; and
``support_polygon`` / ``free_foot`` for the base of support and the foot that can step.

Sources: shizentai (feet shoulder width apart; migi / hidari one foot forward) and jigotai (wide, knees bent, trunk upright)
from Hamada 2013; seiza from common practice, Kodokan citation pending; hanmi is ASSUMED as the owner's media guardia
(owner 2026-12-05 approved the spec, which proposed it). Every number here is ESTIMATE or ASSUMED.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Mapping, Optional, Tuple

from ..physics.judo import KUZUSHI_DIRECTIONS

XY = Tuple[float, float]
Vec = Tuple[float, float, float]
SIDES = ("l", "r")
IN_TRANSITION = "in_transition"
CONTACT_HEIGHT_M = 0.03          # same as clip_qa.Thresholds.contact_height_m
FOOT_LENGTH_M = 0.26             # ESTIMATE: heel to toe of the 1.80 m template (CE-GAME-v1 foot + ball)


@dataclass(frozen=True)
class Position:
    position_id: str
    name: str
    posture: str                 # "standing" or "kneeling"
    width_factor: float          # ankle spread / shoulder width
    lead: str                    # "" (square), "l" or "r": the foot that stands forward
    lead_m: float                # how far forward the lead foot stands (heel to heel)
    turn_deg: float              # pelvis turned away from the opponent (hanmi): the lead side towards him
    knee_bend_deg: float         # ESTIMATE / PLACEHOLDER
    pelvis_height: float         # pelvis height / standing pelvis height
    weight_lead: float           # fraction of the weight on the lead foot (0.5 when square)
    source: str
    provenance: str


POSITIONS: Mapping[str, Position] = {p.position_id: p for p in (
    Position("kneeling.seiza", "Seiza", "kneeling", 0.35, "", 0.0, 0.0, 150.0, 0.38, 0.5,
             "common practice; Kodokan citation pending", "ESTIMATE"),
    Position("standing.shizentai", "Shizen-hontai", "standing", 1.0, "", 0.0, 0.0, 5.0, 1.0, 0.5,
             "Hamada 2013", "ESTIMATE"),
    Position("standing.shizentai_migi", "Migi-shizentai", "standing", 1.0, "r", FOOT_LENGTH_M, 0.0, 8.0, 0.99, 0.5,
             "Hamada 2013", "ESTIMATE"),
    Position("standing.shizentai_hidari", "Hidari-shizentai", "standing", 1.0, "l", FOOT_LENGTH_M, 0.0, 8.0, 0.99, 0.5,
             "Hamada 2013", "ESTIMATE"),
    Position("standing.jigotai", "Jigo-hontai", "standing", 1.6, "", 0.0, 0.0, 35.0, 0.90, 0.5,
             "Hamada 2013 (defensive, never held for long)", "ESTIMATE"),
    Position("standing.hanmi", "Hanmi (media guardia)", "standing", 1.1, "l", 1.5 * FOOT_LENGTH_M, 45.0, 15.0, 0.97,
             0.4, "owner's media guardia read as jujutsu hanmi", "ASSUMED"),
)}
POSITION_IDS: Tuple[str, ...] = tuple(POSITIONS) + (IN_TRANSITION,)


@dataclass(frozen=True)
class Facing:
    x: float
    y: float
    yaw_deg: float = 0.0

    def forward(self) -> XY:
        a = math.radians(self.yaw_deg)
        return (math.sin(a), -math.cos(a))          # yaw 0 -> (0, -1); +90 -> facing +X (the fighter's left)

    def left(self) -> XY:
        f = self.forward()
        return (-f[1], f[0])                          # yaw 0 -> (+1, 0): the body's left is +X


@dataclass(frozen=True)
class FootPose:
    side: str
    heel: Vec
    toe: Vec
    planted: bool
    weight: float                # fraction of body weight on this foot (planted feet add up to 1)


def _local(f: Facing, fwd: float, left: float) -> XY:
    F, L = f.forward(), f.left()
    return (f.x + fwd * F[0] + left * L[0], f.y + fwd * F[1] + left * L[1])


def feet_for(position_id: str, facing: Facing, shoulder_width_m: float = 0.40) -> Dict[str, FootPose]:
    """Both feet of a position, laid out around the pelvis at ``facing`` (the pelvis over the middle of the base)."""
    p = POSITIONS[position_id]
    body = Facing(facing.x, facing.y, facing.yaw_deg + (p.turn_deg if p.lead == "r" else -p.turn_deg))
    half = p.width_factor * shoulder_width_m / 2
    out = {}
    for side in SIDES:
        left = half if side == "l" else -half
        fwd = (p.lead_m / 2 if side == p.lead else -p.lead_m / 2) if p.lead else 0.0
        weight = (p.weight_lead if side == p.lead else 1.0 - p.weight_lead) if p.lead else 0.5
        if p.posture == "kneeling":           # insteps on the floor behind the knees, toes pointing back
            heel, toe = _local(body, -0.35, left), _local(body, -0.35 - FOOT_LENGTH_M * 0.8, left * 0.6)
            out[side] = FootPose(side, (heel[0], heel[1], 0.06), (toe[0], toe[1], 0.0), True, weight)
            continue
        heel, toe = _local(body, fwd - 0.05, left), _local(body, fwd - 0.05 + FOOT_LENGTH_M, left)
        out[side] = FootPose(side, (heel[0], heel[1], 0.0), (toe[0], toe[1], 0.0), True, weight)
    return out


def facing_for(position_id: str, pelvis: XY, towards: XY) -> Facing:
    """The fighter at ``pelvis`` facing a point; hanmi turns the pelvis by its own angle (the lead side forward)."""
    dx, dy = towards[0] - pelvis[0], towards[1] - pelvis[1]
    return Facing(pelvis[0], pelvis[1], math.degrees(math.atan2(dx, -dy)))


def feet_from_points(heels: Mapping[str, Vec], toes: Mapping[str, Vec], pelvis: XY, ground_z: float = 0.0,
                     contact_m: float = CONTACT_HEIGHT_M) -> Dict[str, FootPose]:
    """Foot pose of a posed body: a foot is planted when its lower end is within ``contact_m`` of the ground; the
    weight splits between planted feet by where the pelvis projects on the segment joining them."""
    planted = {s: min(heels[s][2], toes[s][2]) - ground_z <= contact_m for s in SIDES}
    weight = {s: 0.0 for s in SIDES}
    down = [s for s in SIDES if planted[s]]
    if len(down) == 1:
        weight[down[0]] = 1.0
    elif len(down) == 2:
        mid = {s: ((heels[s][0] + toes[s][0]) / 2, (heels[s][1] + toes[s][1]) / 2) for s in SIDES}
        ax, ay = mid["r"][0] - mid["l"][0], mid["r"][1] - mid["l"][1]
        n = ax * ax + ay * ay
        t = 0.5 if n < 1e-12 else min(1.0, max(0.0, ((pelvis[0] - mid["l"][0]) * ax + (pelvis[1] - mid["l"][1]) * ay) / n))
        weight = {"l": 1.0 - t, "r": t}
    return {s: FootPose(s, tuple(heels[s]), tuple(toes[s]), planted[s], weight[s]) for s in SIDES}


def support_polygon(feet: Mapping[str, FootPose]) -> List[XY]:
    """Convex hull (counter-clockwise) of the heels and toes of the planted feet."""
    pts = sorted({(round(p[0], 9), round(p[1], 9)) for f in feet.values() if f.planted for p in (f.heel, f.toe)})
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def free_foot(feet: Mapping[str, FootPose]) -> Optional[str]:
    """The foot that can step: a lifted one, else the planted one carrying less weight (None when both carry half)."""
    lifted = [s for s in SIDES if not feet[s].planted]
    if lifted:
        return lifted[0]
    l, r = feet["l"].weight, feet["r"].weight
    return None if abs(l - r) < 1e-9 else ("l" if l < r else "r")


@dataclass(frozen=True)
class Relative:
    omote_ura: str               # "omote" (in front of the other) or "ura" (behind him)
    uchi_soto: str               # "uchi" (inside his base, between his feet) or "soto" (outside)
    side: str                    # "l" / "r": on the other's left or right ("" when straight ahead or behind)
    bearing_deg: float           # 0 = straight in front of him, +90 = on his left, 180 = at his back
    distance_m: float


def relative_direction(me: XY, other: Facing, other_feet: Optional[Mapping[str, FootPose]] = None,
                       side_tolerance_deg: float = 5.0) -> Relative:
    """Where the point ``me`` (a fighter's pelvis, or the foot he enters with) is, seen from ``other``.

    Omote / ura: in front of or behind the other's frontal plane. Uchi / soto: inside or outside the strip between the
    other's feet (his ankle spread, measured across his body); without his feet, inside = within 0.20 m of his midline
    (PLACEHOLDER, half a shoulder width)."""
    dx, dy = me[0] - other.x, me[1] - other.y
    F, L = other.forward(), other.left()
    fwd, left = dx * F[0] + dy * F[1], dx * L[0] + dy * L[1]
    bearing = math.degrees(math.atan2(left, fwd))
    if other_feet:
        lats = [((f.heel[0] + f.toe[0]) / 2 - other.x) * L[0] + ((f.heel[1] + f.toe[1]) / 2 - other.y) * L[1]
                for f in other_feet.values()]
        lo, hi = min(lats), max(lats)
    else:
        lo, hi = -0.20, 0.20
    side = "" if abs(bearing) < side_tolerance_deg or abs(bearing) > 180 - side_tolerance_deg else (
        "l" if bearing > 0 else "r")
    return Relative("omote" if fwd >= 0 else "ura", "uchi" if lo <= left <= hi else "soto", side,
                    round(bearing, 6), round(math.hypot(dx, dy), 6))


def kuzushi_vector(other: Facing, direction: str) -> XY:
    """A happo-no-kuzushi direction of ``other``'s own frame (``physics.judo.KUZUSHI_DIRECTIONS``) as a world XY unit."""
    f, left = KUZUSHI_DIRECTIONS[direction]
    F, L = other.forward(), other.left()
    x, y = f * F[0] + left * L[0], f * F[1] + left * L[1]
    n = math.hypot(x, y)
    return (x / n, y / n)


def position_of(feet: Mapping[str, FootPose], facing: Facing, pelvis_height: float, standing_pelvis_height: float,
                shoulder_width_m: float = 0.40, tolerance_m: float = 0.12) -> str:
    """Name the position a posed body is in, or ``in_transition``: each position is laid out at ``facing``
    (``feet_for``) and compared foot by foot (mean heel / toe distance) plus the pelvis height; the nearest within
    ``tolerance_m`` (PLACEHOLDER) wins."""
    if not all(f.planted for f in feet.values()):
        return IN_TRANSITION
    h = pelvis_height / standing_pelvis_height
    best, best_err = IN_TRANSITION, tolerance_m
    for p in POSITIONS.values():
        want = feet_for(p.position_id, facing, shoulder_width_m)
        err = sum(math.dist(feet[s].heel[:2], want[s].heel[:2]) + math.dist(feet[s].toe[:2], want[s].toe[:2])
                  for s in SIDES) / 4 + standing_pelvis_height * abs(h - p.pelvis_height)
        if err < best_err:
            best, best_err = p.position_id, err
    return best


def describe(rel: Relative) -> str:
    """'omote-uchi, his right, 0.80 m' style label for logs and the HUD."""
    side = {"l": "su izquierda", "r": "su derecha", "": "de frente" if rel.omote_ura == "omote" else "de espaldas"}
    return f"{rel.omote_ura}-{rel.uchi_soto}, {side[rel.side]}, {rel.distance_m:.2f} m"


def positions_table() -> List[Dict[str, object]]:
    return [{"position_id": p.position_id, "name": p.name, "posture": p.posture, "width_factor": p.width_factor,
             "lead": p.lead, "lead_m": p.lead_m, "turn_deg": p.turn_deg, "knee_bend_deg": p.knee_bend_deg,
             "pelvis_height": p.pelvis_height, "weight_lead": p.weight_lead, "source": p.source,
             "provenance": p.provenance} for p in POSITIONS.values()]


__all__ = ["POSITIONS", "POSITION_IDS", "IN_TRANSITION", "Position", "Facing", "FootPose", "Relative", "feet_for",
           "facing_for", "feet_from_points", "support_polygon", "free_foot", "relative_direction", "kuzushi_vector",
           "position_of", "describe", "positions_table"]
