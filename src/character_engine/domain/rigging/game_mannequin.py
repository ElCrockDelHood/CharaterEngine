"""Artist-mannequin body for the CE-GAME-v1 rig: the "muñeco" (owner, 2026-12-06; pulido Q0).

Replaces the block body's fixed-radius capsules (:mod:`.game_body`) with a smoother stand-in, still a proxy, not anatomy:

* **limbs** are tapered tubes (several radii along the bone) with a ball at the elbow and the knee, as on an artist's
  wooden mannequin;
* the **trunk** is one continuous loft of elliptical sections from the crotch to the neck base, weighted to pelvis /
  spine_01..03 with a short linear blend at each boundary, so it bends without separating;
* the **head** is an ovoid with a jaw on the jaw bone and a nose bump that shows where the face points;
* the **hands** have a rounded palm, four fingers of three tapering phalanges and an opposable thumb on the 34 finger
  bones, so a hand pose (``hand_poses``) closes them on a grip or lays them flat;
* the **feet** have a heel, an instep, the ball and the toes on ``ball_*``, with a flat sole on the ground at rest.

Sizes are DERIVED from ANSUR II (men 1.75-1.85 m, n = 1814, mean ratio to stature x 1.80 m; ``ANSUR_RATIOS`` below and
:mod:`..assets.envelope`), where a measure exists; shapes and the remaining sizes are ASSUMED. The rig's hand (172 mm wrist
to fingertip) is shorter than ANSUR's hand length (198 mm): the pieces follow the rig's bones (the rig is not changed),
so the fingers are thinner than an ANSUR hand would have.

Every piece is a closed triangle mesh in the rig's rest frame (game T-pose points), each vertex weighted to one game
bone or, on the trunk's blend bands, to two. Blender builds and skins it (Blender-first rule); this module only says
what to build.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, Dict, List, Mapping, Sequence, Tuple

from ..anatomy.reference.source import ProvenanceState

Vec = Tuple[float, float, float]
Points = Mapping[str, Tuple[Vec, Vec]]
Weights = Tuple[Tuple[str, float], ...]

PROVENANCE = ProvenanceState.ESTIMATE
STATURE_M = 1.80
SEGMENTS = 16

# ANSUR II, men 1.75-1.85 m (n = 1814): mean of measure / stature. DERIVED (scripts/ansur_mannequin_ratios.py).
ANSUR_RATIOS: Mapping[str, float] = {
    "handbreadth": 0.0499, "palmlength": 0.0660, "handlength": 0.1098,
    "footlength": 0.1542, "footbreadthhorizontal": 0.0575, "heelbreadth": 0.0408, "balloffootlength": 0.1143,
    "anklecircumference": 0.1296, "lateralmalleolusheight": 0.0415,
    "thighcircumference": 0.3531, "lowerthighcircumference": 0.2310, "calfcircumference": 0.2212,
    "bicepscircumferenceflexed": 0.2016, "forearmcircumferenceflexed": 0.1748, "wristcircumference": 0.0994,
    "chestcircumference": 0.5966, "waistcircumference": 0.5312, "buttockcircumference": 0.5767,
    "hipbreadth": 0.1959, "buttockdepth": 0.1386, "waistbreadth": 0.1846, "waistdepth": 0.1341,
    "chestbreadth": 0.1633, "chestdepth": 0.1431, "crotchheight": 0.4835, "buttockheight": 0.5072,
    "waistheightomphalion": 0.6034, "chestheight": 0.7360, "axillaheight": 0.7583, "suprasternaleheight": 0.8202,
    "neckcircumferencebase": 0.2446, "neckcircumference": 0.2233,
    "headlength": 0.1121, "headbreadth": 0.0862,
}
FLEXED_TO_RELAXED = 0.92            # ASSUMED: biceps / forearm were measured flexed in ANSUR II


def m(key: str) -> float:
    return ANSUR_RATIOS[key] * STATURE_M


def r_of(circ_key: str, k: float = 1.0) -> float:
    return m(circ_key) * k / (2.0 * math.pi)


@dataclass(frozen=True)
class Piece:
    name: str
    verts: Tuple[Vec, ...]
    faces: Tuple[Tuple[int, int, int], ...]
    weights: Tuple[Weights, ...]       # per vertex: ((bone, weight), ...), weights sum to 1


# --------------------------------------------------------------------------------------------------------------------
# geometry helpers

def _sub(a: Vec, b: Vec) -> Vec:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _add(a: Vec, b: Vec) -> Vec:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _mul(a: Vec, s: float) -> Vec:
    return (a[0] * s, a[1] * s, a[2] * s)


def _dot(a: Vec, b: Vec) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: Vec, b: Vec) -> Vec:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(a: Vec) -> Vec:
    n = math.sqrt(_dot(a, a))
    return (a[0] / n, a[1] / n, a[2] / n)


def _frame(axis: Vec, hint: Vec = (0.0, 0.0, 1.0)) -> Tuple[Vec, Vec]:
    """Two unit vectors perpendicular to ``axis``: u (towards ``hint``) and v."""
    if abs(_dot(axis, hint)) > 0.95:
        hint = (0.0, -1.0, 0.0) if abs(axis[1]) < 0.95 else (1.0, 0.0, 0.0)
    u = _unit(_sub(hint, _mul(axis, _dot(hint, axis))))
    return u, _cross(axis, u)


def _superellipse(t: float, a: float, b: float, n: float) -> Tuple[float, float]:
    c, s = math.cos(t), math.sin(t)
    return (a * math.copysign(abs(c) ** (2.0 / n), c), b * math.copysign(abs(s) ** (2.0 / n), s))


Ring = Tuple[Vec, Vec, Vec, float, float, float]      # centre, u, v, half-size along u, along v, exponent


def _loft(rings: Sequence[Ring], first: Vec, last: Vec, segments: int = SEGMENTS):
    """Closed mesh through rings (superellipses in the (u, v) plane at each centre), capped by two apex points."""
    verts: List[Vec] = [first]
    for c, u, v, a, b, n in rings:
        for j in range(segments):
            x, y = _superellipse(2.0 * math.pi * j / segments, a, b, n)
            verts.append(_add(c, _add(_mul(u, x), _mul(v, y))))
    verts.append(last)
    faces: List[Tuple[int, int, int]] = []
    end = len(verts) - 1
    for j in range(segments):
        faces.append((0, 1 + (j + 1) % segments, 1 + j))
    for i in range(len(rings) - 1):
        r0, r1 = 1 + i * segments, 1 + (i + 1) * segments
        for j in range(segments):
            j1 = (j + 1) % segments
            faces.append((r0 + j, r0 + j1, r1 + j1))
            faces.append((r0 + j, r1 + j1, r1 + j))
    base = 1 + (len(rings) - 1) * segments
    for j in range(segments):
        faces.append((base + j, base + (j + 1) % segments, end))
    return verts, faces


def tube(a: Vec, b: Vec, radius: Callable[[float], float], cap_rings: int = 3, body_rings: int = 6,
         hint: Vec = (0.0, 0.0, 1.0), squash: float = 1.0, segments: int = SEGMENTS):
    """Round tube a -> b, radius(t) for t in [0, 1], hemispherical caps (radius(0) and radius(1)) past both ends.
    ``squash`` < 1 flattens it along v (the side perpendicular to ``hint``)."""
    axis = _unit(_sub(b, a))
    u, v = _frame(axis, hint)
    length = math.dist(a, b)
    r0, r1 = radius(0.0), radius(1.0)
    rings: List[Ring] = []
    for i in range(cap_rings, 0, -1):                        # start cap
        ang = math.pi / 2 * i / (cap_rings + 1)
        c = _sub(a, _mul(axis, r0 * math.sin(ang)))
        rings.append((c, u, v, r0 * math.cos(ang), r0 * math.cos(ang) * squash, 2.0))
    for i in range(body_rings + 1):
        t = i / body_rings
        r = radius(t)
        rings.append((_add(a, _mul(axis, length * t)), u, v, r, r * squash, 2.0))
    for i in range(1, cap_rings + 1):                        # end cap
        ang = math.pi / 2 * i / (cap_rings + 1)
        c = _add(b, _mul(axis, r1 * math.sin(ang)))
        rings.append((c, u, v, r1 * math.cos(ang), r1 * math.cos(ang) * squash, 2.0))
    return _loft(rings, _sub(a, _mul(axis, r0)), _add(b, _mul(axis, r1)), segments)


def ellipsoid(c: Vec, ax: float, ay: float, az: float, rings: int = 10, segments: int = SEGMENTS):
    out: List[Ring] = []
    for i in range(1, rings):
        t = -1.0 + 2.0 * i / rings
        k = math.sqrt(max(0.0, 1.0 - t * t))
        out.append(((c[0], c[1], c[2] + t * az), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), ax * k, ay * k, 2.0))
    return _loft(out, (c[0], c[1], c[2] - az), (c[0], c[1], c[2] + az), segments)


def _profile(points: Sequence[Tuple[float, float]]) -> Callable[[float], float]:
    def r(t: float) -> float:
        for (ta, ra), (tb, rb) in zip(points, points[1:]):
            if ta <= t <= tb:
                return ra + (rb - ra) * (t - ta) / (tb - ta)
        return points[0][1] if t < points[0][0] else points[-1][1]
    return r


def _piece(name: str, mesh, bone: str) -> Piece:
    verts, faces = mesh
    return Piece(name, tuple(verts), tuple(faces), tuple(((bone, 1.0),) for _ in verts))


# --------------------------------------------------------------------------------------------------------------------
# trunk

TRUNK_BONES = ("pelvis", "spine_01", "spine_02", "spine_03")
BLEND_M = 0.03                      # ASSUMED: half-width of the weight blend band at each trunk bone boundary


def trunk_sections(points: Points) -> List[Tuple[float, float, float, float]]:
    """(height z, half-width, half-depth, centre y) bottom to top; widths/depths DERIVED, the rest ASSUMED."""
    y_of = lambda z: _spine_y(points, z)  # noqa: E731
    out = [
        (m("crotchheight") - 0.01, 0.07, 0.06, 0.01),
        (m("crotchheight") + 0.03, m("hipbreadth") / 2 * 0.86, m("buttockdepth") / 2 * 0.9, 0.012),
        (m("buttockheight"), m("hipbreadth") / 2, m("buttockdepth") / 2, 0.012),
        ((m("buttockheight") + m("waistheightomphalion")) / 2, m("waistbreadth") / 2 * 1.02, m("waistdepth") / 2, 0.0),
        (m("waistheightomphalion"), m("waistbreadth") / 2, m("waistdepth") / 2, -0.012),
        ((m("waistheightomphalion") + m("chestheight")) / 2, m("chestbreadth") / 2 * 0.96, m("chestdepth") / 2 * 0.95,
         -0.01),
        (m("chestheight"), m("chestbreadth") / 2, m("chestdepth") / 2, -0.012),
        (m("axillaheight"), m("chestbreadth") / 2 * 0.98, m("chestdepth") / 2 * 0.95, -0.005),
        ((m("axillaheight") + m("suprasternaleheight")) / 2, m("chestbreadth") / 2 * 0.88, m("chestdepth") / 2 * 0.8,
         0.0),
        (m("suprasternaleheight") + 0.01, 0.105, 0.065, 0.005),
        (m("suprasternaleheight") + 0.035, r_of("neckcircumferencebase") * 1.05, r_of("neckcircumferencebase"), 0.005),
    ]
    return [(z, a, b, y_of(z) + dy) for z, a, b, dy in out]


def _spine_y(points: Points, z: float) -> float:
    chain = [points[b][0] for b in TRUNK_BONES] + [points["spine_03"][1]]
    if z <= chain[0][2]:
        return chain[0][1]
    for p, q in zip(chain, chain[1:]):
        if p[2] <= z <= q[2]:
            return p[1] + (q[1] - p[1]) * (z - p[2]) / (q[2] - p[2])
    return chain[-1][1]


def trunk_weights(points: Points, z: float) -> Weights:
    bounds = [(b, points[b][0][2], points[b][1][2]) for b in TRUNK_BONES]
    for (b0, _, top), (b1, _, _) in zip(bounds, bounds[1:]):
        if abs(z - top) < BLEND_M:
            w1 = (z - (top - BLEND_M)) / (2 * BLEND_M)
            return ((b0, round(1.0 - w1, 6)), (b1, round(w1, 6)))
    for b, _lo, hi in bounds:
        if z < hi:
            return ((b, 1.0),)
    return (("spine_03", 1.0),)


GIRTHS: Mapping[str, str] = {"buttockheight": "buttockcircumference", "waistheightomphalion": "waistcircumference",
                              "chestheight": "chestcircumference"}
TRUNK_EXPONENT = 2.8                 # ASSUMED: rounded-rectangle trunk sections
# ANSUR's caliper breadth x depth fall short of its tape girths even as rounded rectangles (the tape crosses the lats and
# the buttocks): the girth wins, scaling breadth and depth alike (chest ~ +17 %), so the silhouette keeps its bulk.


def _fit_girth(a: float, b: float, circ: float) -> Tuple[float, float]:
    """Scale (a, b) so the section's perimeter equals the ANSUR circumference (breadth : depth kept)."""
    k = circ / section_perimeter(a, b, TRUNK_EXPONENT)
    return a * k, b * k


def fitted_trunk_sections(points: Points) -> List[Tuple[float, float, float, float]]:
    """``trunk_sections`` with the three girth levels scaled to the ANSUR circumferences and their neighbours eased
    halfway towards the same scale."""
    secs = trunk_sections(points)
    scale = [1.0] * len(secs)
    for i, (z, a, b, _) in enumerate(secs):
        for h, c in GIRTHS.items():
            if abs(z - m(h)) < 1e-9:
                scale[i] = _fit_girth(a, b, m(c))[0] / a
    fitted = [scale[i] != 1.0 for i in range(len(secs))]
    out = [(z, a * k, b * k, y) for (z, a, b, y), k in zip(secs, scale)]
    for i in range(1, len(secs) - 1):
        if fitted[i]:
            continue
        if fitted[i - 1] and fitted[i + 1]:          # between two girths: the mean, no pinch
            z, _, _, y = out[i]
            out[i] = (z, (out[i - 1][1] + out[i + 1][1]) / 2, (out[i - 1][2] + out[i + 1][2]) / 2, y)
        elif fitted[i - 1] or fitted[i + 1]:
            k = 1.0 + ((scale[i - 1] if fitted[i - 1] else scale[i + 1]) - 1.0) * 0.6
            z, a, b, y = out[i]
            out[i] = (z, a * k, b * k, y)
    return out


def trunk(points: Points) -> Piece:
    secs = fitted_trunk_sections(points)
    rings: List[Ring] = [((0.0, y, z), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), a, b, TRUNK_EXPONENT) for z, a, b, y in secs]
    first = (0.0, secs[0][3], secs[0][0] - 0.03)
    last = (0.0, secs[-1][3], secs[-1][0] + 0.005)
    verts, faces = _loft(rings, first, last, 24)
    return Piece("trunk", tuple(verts), tuple(faces), tuple(trunk_weights(points, p[2]) for p in verts))


# --------------------------------------------------------------------------------------------------------------------
# limbs, head, hands, feet

def _limb(points: Points, bone: str, prof: Sequence[Tuple[float, float]], t0: float = 0.0, t1: float = 1.0,
          hint: Vec = (0.0, 0.0, 1.0), squash: float = 1.0, segments: int = SEGMENTS, body_rings: int = 6) -> Piece:
    h, t = points[bone]
    a = _add(h, _mul(_sub(t, h), t0))
    b = _add(h, _mul(_sub(t, h), t1))
    return _piece(bone, tube(a, b, _profile(prof), cap_rings=3 if segments >= SEGMENTS else 2, body_rings=body_rings,
                            hint=hint, squash=squash, segments=segments), bone)


def _ball(name: str, c: Vec, r: float, bone: str) -> Piece:
    return _piece(name, ellipsoid(c, r, r, r, rings=8), bone)


def arm(points: Points, s: str) -> List[Piece]:
    up = r_of("bicepscircumferenceflexed", FLEXED_TO_RELAXED)
    fo = r_of("forearmcircumferenceflexed", FLEXED_TO_RELAXED)
    wr = r_of("wristcircumference")
    elbow = 0.040
    return [
        _limb(points, f"clavicle_{s}", [(0.0, 0.030), (1.0, 0.036)], 0.25, 0.9),
        _ball(f"deltoid_{s}", _add(points[f"upperarm_{s}"][0], (0.0, 0.004, -0.004)), 0.058, f"upperarm_{s}"),
        _limb(points, f"upperarm_{s}", [(0.0, up * 0.95), (0.35, up), (0.8, elbow * 1.08), (1.0, elbow)], 0.08, 0.92),
        _ball(f"elbow_{s}", points[f"lowerarm_{s}"][0], elbow, f"lowerarm_{s}"),
        _limb(points, f"lowerarm_{s}", [(0.0, elbow * 0.95), (0.25, fo), (0.85, wr * 1.1), (1.0, wr)], 0.06, 0.95,
              squash=0.82),
    ]


FINGERS = ("index", "middle", "ring", "pinky")
FINGER_R: Mapping[int, Tuple[float, float]] = {1: (0.0080, 0.0074), 2: (0.0074, 0.0068), 3: (0.0068, 0.0060)}  # ASSUMED


def hand(points: Points, s: str) -> List[Piece]:
    h, t = points[f"hand_{s}"]
    axis = _unit(_sub(t, h))
    lat = (0.0, 1.0, 0.0)                     # across the palm at rest (T-pose, palm down)
    up = (0.0, 0.0, 1.0)
    y_idx, y_pky = points[f"index_01_{s}"][0][1], points[f"pinky_01_{s}"][0][1]
    yc = (y_idx + y_pky) / 2
    half = max(abs(y_idx - y_pky) / 2 + 0.010, m("handbreadth") / 2 * 0.85)
    length = math.dist(h, t) + 0.006
    rings: List[Ring] = []
    for f, w, th in ((0.0, 0.62, 0.95), (0.2, 0.85, 1.0), (0.6, 1.0, 0.95), (1.0, 0.98, 0.8)):
        c = _add(h, _mul(axis, length * f))
        rings.append(((c[0], yc, c[2] - 0.001), lat, up, half * w, 0.0145 * th, 3.0))
    first = _sub((h[0], yc, h[2]), _mul(axis, 0.012))
    last = _add((h[0], yc, h[2]), _mul(axis, length + 0.006))
    palm = Piece(f"palm_{s}", *_with_weights(_loft(rings, first, last), f"hand_{s}"))
    out = [palm]
    for fng in FINGERS:
        for i in (1, 2, 3):
            b = f"{fng}_0{i}_{s}"
            r0, r1 = FINGER_R[i]
            k = 0.92 if fng == "pinky" else 1.0
            out.append(_limb(points, b, [(0.0, r0 * k), (1.0, r1 * k)], 0.0, 0.88 if i == 3 else 0.82, squash=0.88,
                              segments=10, body_rings=2))
    thenar = _add(points[f"thumb_01_{s}"][0], _mul(axis, 0.012))
    out.append(_piece(f"thenar_{s}", ellipsoid((thenar[0], thenar[1] + 0.004, thenar[2] - 0.002), 0.020, 0.016, 0.013,
                                               rings=8), f"thumb_01_{s}"))
    for i, (r0, r1) in ((1, (0.0105, 0.0095)), (2, (0.0095, 0.0085)), (3, (0.0085, 0.0072))):
        b = f"thumb_0{i}_{s}"
        out.append(_limb(points, b, [(0.0, r0), (1.0, r1)], 0.1 if i == 1 else 0.0, 0.85, squash=0.9,
                          segments=10, body_rings=2))
    return out


def _with_weights(mesh, bone: str):
    verts, faces = mesh
    return tuple(verts), tuple(faces), tuple(((bone, 1.0),) for _ in verts)


def leg(points: Points, s: str) -> List[Piece]:
    knee = 0.055
    ankle = r_of("anklecircumference")
    return [
        _limb(points, f"thigh_{s}", [(0.0, r_of("thighcircumference") * 0.9), (0.15, r_of("thighcircumference") * 0.92),
                                     (0.8, r_of("lowerthighcircumference")), (1.0, knee * 1.05)], 0.06, 0.95),
        _ball(f"knee_{s}", _add(points[f"calf_{s}"][0], (0.0, -0.008, 0.0)), knee, f"calf_{s}"),
        _limb(points, f"calf_{s}", [(0.0, knee * 0.95), (0.3, r_of("calfcircumference")), (0.85, ankle * 1.05),
                                    (1.0, ankle)], 0.05, 0.9, hint=(0.0, -1.0, 0.0)),
    ] + foot(points, s)


def foot(points: Points, s: str) -> List[Piece]:
    """Heel to ball on foot_*, ball to toe tip on ball_*; sole flat on z = 0 at rest. Sections ASSUMED except
    lengths (rig) and breadths (ANSUR)."""
    ankle, ball = points[f"foot_{s}"][0], points[f"ball_{s}"][0]
    tip = points[f"ball_{s}"][1]
    fwd = _unit((ball[0] - ankle[0], ball[1] - ankle[1], 0.0))
    lat = _unit(_cross((0.0, 0.0, 1.0), fwd))
    heel_back = max(0.03, m("footlength") - math.dist((ankle[0], ankle[1]), (tip[0], tip[1])))
    ground = 0.0
    hb, fb = m("heelbreadth") / 2, m("footbreadthhorizontal") / 2
    a0 = (ankle[0], ankle[1], ground)
    span = math.dist((ankle[0], ankle[1]), (ball[0], ball[1]))

    def ring(d: float, half_w: float, height: float, n: float = 2.6, shift: float = 0.0) -> Ring:
        c = _add(_add(a0, _mul(fwd, d)), _mul(lat, shift))
        return ((c[0], c[1], ground + height / 2), lat, (0.0, 0.0, 1.0), half_w, height / 2, n)

    sgn = 1.0 if s == "l" else -1.0                           # the foot widens to the outside at the ball
    rings = [ring(-heel_back + 0.012, hb * 0.75, 0.05), ring(-heel_back * 0.5, hb, 0.075), ring(0.0, hb * 1.05, 0.10),
             ring(span * 0.45, fb * 0.9, 0.075, shift=0.004 * sgn), ring(span * 0.85, fb, 0.05, shift=0.006 * sgn),
             ring(span, fb * 0.98, 0.042, shift=0.006 * sgn)]
    first = _add(a0, (0.0, 0.0, 0.025))
    first = _add(first, _mul(fwd, -heel_back))
    last = _add(_add(a0, _mul(fwd, span + 0.004)), (0.0, 0.0, 0.021))
    sole = Piece(f"foot_{s}", *_with_weights(_loft(rings, first, last), f"foot_{s}"))
    toe_len = math.dist((ball[0], ball[1]), (tip[0], tip[1]))
    b0 = (ball[0], ball[1], ground)
    trings = [((_add(b0, _mul(lat, 0.006 * sgn))[0], _add(b0, _mul(lat, 0.006 * sgn))[1], ground + 0.021), lat,
               (0.0, 0.0, 1.0), fb * 0.97, 0.021, 2.6)]
    for f, w, hgt, sh in ((0.4, 0.92, 0.036, 0.004), (0.75, 0.78, 0.028, 0.0), (0.95, 0.55, 0.02, -0.006)):
        c = _add(_add(b0, _mul(fwd, toe_len * f)), _mul(lat, sh * sgn))
        trings.append(((c[0], c[1], ground + hgt / 2), lat, (0.0, 0.0, 1.0), fb * w, hgt / 2, 2.6))
    tfirst = (ball[0], ball[1], ground + 0.021)
    tl = _add(b0, _mul(fwd, toe_len + 0.004))
    toes = Piece(f"toes_{s}", *_with_weights(_loft(trings, tfirst, (tl[0], tl[1], ground + 0.009)), f"ball_{s}"))
    return [sole, toes]


def head(points: Points) -> List[Piece]:
    top = STATURE_M
    hl, hbr = m("headlength"), m("headbreadth")
    chin_z = 0.87 * STATURE_M
    cz = top - 0.115
    out = [
        _piece("neck", tube((0.0, 0.004, m("suprasternaleheight") + 0.01), (0.0, 0.006, chin_z + 0.035),
                            _profile([(0.0, r_of("neckcircumferencebase") * 0.95), (1.0, r_of("neckcircumference") * 0.92)]),
                            hint=(0.0, -1.0, 0.0), squash=0.92), "neck_01"),
        _piece("cranium", ellipsoid((0.0, 0.004, cz), hbr / 2, hl / 2, 0.118, rings=12), "head"),
        _piece("jaw", ellipsoid((0.0, -0.042, chin_z + 0.036), 0.048, 0.050, 0.040, rings=8), "jaw"),
        _piece("nose", ellipsoid((0.0, -0.094, 1.662), 0.010, 0.012, 0.019, rings=6), "head"),
    ]
    return out


def mannequin(points: Points) -> List[Piece]:
    """Every piece of the mannequin for game rest ``points`` (T-pose)."""
    out = [trunk(points), *head(points)]
    for s in ("l", "r"):
        out += arm(points, s) + hand(points, s) + leg(points, s)
    return out


def triangle_count(pieces: Sequence[Piece]) -> int:
    return sum(len(p.faces) for p in pieces)


def is_closed(p: Piece) -> bool:
    edges: Dict[Tuple[int, int], int] = {}
    for f in p.faces:
        for a, b in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])):
            k = (min(a, b), max(a, b))
            edges[k] = edges.get(k, 0) + 1
    return all(c == 2 for c in edges.values())


def section_perimeter(a: float, b: float, n: float, samples: int = 256) -> float:
    pts = [_superellipse(2 * math.pi * i / samples, a, b, n) for i in range(samples)]
    return sum(math.dist(p, q) for p, q in zip(pts, pts[1:] + pts[:1]))
