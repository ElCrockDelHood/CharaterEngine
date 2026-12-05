"""Neutral base heads with one shared topology for two styles (Decision 95, PLACEHOLDER geometry, pure Python).

The owner wants a realistic and a stylized face, both with the 52 ARKit shapes, for different productions
(`docs/architecture/FACE_MESH_TWO_STYLES_PROPOSAL.md`). The two styles are interchangeable only if they share the
topology: same vertex count, same triangles, same vertex groups. Then a shape sculpted as per-vertex offsets on one
style transfers to the other, and the rig, the clips and the game never notice which face is loaded.

What this module builds, deterministically:

* one latitude / longitude grid on the head ellipsoid (``RINGS`` x ``SEGMENTS`` + 2 poles), identical for both styles;
* the **neutral** pose of each style, by smooth deformations of that grid (face width, chin, eye sockets, nose);
* the vertex groups (eyes, brows, nose, mouth, jaw, cheeks), chosen on the grid itself, so the indices are the same
  for both styles.

What it does **not** build: the 52 ARKit shapes; inventing them would make RG-6 pass on fake geometry. Since Decision 96
the production heads come from ICT-FaceKit (``face_heads.py``); this grid stays as the Q0 proxy.

Sources: head length and breadth, bizygomatic breadth, menton-sellion length and interpupillary breadth from ANSUR II
(men 1.75-1.85 m, n = 1814; DERIVED); chin, eye height and vertex from Drillis & Contini (PROVEN). Every other depth and
radius is **PLACEHOLDER** (realistic) or an **ASSUMED** style choice (stylized), named in :data:`STYLES`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Mapping, Tuple

Vec = Tuple[float, float, float]
STATURE_M = 1.80
RINGS, SEGMENTS = 24, 36          # latitude rings between the poles, vertices per ring

# ANSUR II, men 1.75-1.85 m, mean ratio to stature (interpupillary breadth is recorded in tenths of a millimetre).
ANSUR = {"headlength": 0.1121, "headbreadth": 0.0862, "bizygomaticbreadth": 0.0799, "mentonsellionlength": 0.0690,
         "interpupillarybreadth": 0.0359}
CHIN, EYE = 0.870, 0.936          # Drillis & Contini (1966), PROVEN


@dataclass(frozen=True)
class Style:
    name: str
    provenance: str
    eye_spacing: float      # x interpupillary breadth
    eye_radius_m: float
    eye_depth_m: float
    nose_protrusion_m: float
    nose_width_m: float
    chin_narrowing: float   # front width at the chin, as a fraction of the cheek width
    head_scale: float       # whole head, about its centre
    note: str


STYLES: Mapping[str, Style] = {
    "realistic": Style("realistic", "ESTIMATE", 1.00, 0.017, 0.007, 0.020, 0.016, 0.62, 1.00,
                       "ANSUR II and Drillis dimensions (DERIVED / PROVEN); eye radius and depth, nose protrusion and "
                       "width, chin narrowing PLACEHOLDER"),
    "stylized": Style("stylized", "ASSUMED", 1.12, 0.026, 0.010, 0.010, 0.012, 0.50, 1.06,
                      "style choice (ASSUMED, the owner's to set): larger and wider-set eyes, smaller nose, narrower "
                      "chin, head 6 % larger; same topology as the realistic head"),
}


def _m(key: str) -> float:
    return ANSUR[key] * STATURE_M


def head_frame(y_centre: float) -> Tuple[Vec, float, float, float]:
    """Centre and semi-axes of the head ellipsoid (x breadth, y length, z chin-vertex)."""
    chin, vertex = CHIN * STATURE_M, STATURE_M
    return (0.0, y_centre, (chin + vertex) / 2), _m("headbreadth") / 2, _m("headlength") / 2, (vertex - chin) / 2


def grid(centre: Vec, ax: float, ay: float, az: float) -> List[Vec]:
    """Undeformed grid: bottom pole, ``RINGS`` rings bottom to top, top pole. -Y is the front."""
    pts: List[Vec] = [(centre[0], centre[1], centre[2] - az)]
    for i in range(1, RINGS + 1):
        lat = -math.pi / 2 + math.pi * i / (RINGS + 1)
        for j in range(SEGMENTS):
            lon = 2 * math.pi * j / SEGMENTS            # lon 0 = +X (left), lon pi/2 = -Y (front)
            pts.append((centre[0] + ax * math.cos(lat) * math.cos(lon),
                        centre[1] - ay * math.cos(lat) * math.sin(lon),
                        centre[2] + az * math.sin(lat)))
    pts.append((centre[0], centre[1], centre[2] + az))
    return pts


def faces() -> List[Tuple[int, int, int]]:
    """Triangles of the grid, outward winding; the same for every style."""
    f: List[Tuple[int, int, int]] = []
    top = 1 + RINGS * SEGMENTS
    for j in range(SEGMENTS):
        f.append((0, 1 + (j + 1) % SEGMENTS, 1 + j))
    for i in range(RINGS - 1):
        r0, r1 = 1 + i * SEGMENTS, 1 + (i + 1) * SEGMENTS
        for j in range(SEGMENTS):
            j1 = (j + 1) % SEGMENTS
            f.append((r0 + j, r0 + j1, r1 + j1))
            f.append((r0 + j, r1 + j1, r1 + j))
    base = 1 + (RINGS - 1) * SEGMENTS
    for j in range(SEGMENTS):
        f.append((base + j, base + (j + 1) % SEGMENTS, top))
    return [(a, c, b) for a, b, c in f]          # the front is -Y, so longitude runs clockwise: flip to outward


def _bump(d: float, r: float) -> float:
    """Smooth falloff: 1 at d = 0, 0 from d = r on."""
    return 0.0 if d >= r else 0.5 * (1 + math.cos(math.pi * d / r))


def _features(centre: Vec, ay: float, style: Style) -> Dict[str, Vec]:
    eye_z = EYE * STATURE_M
    half_ipd = style.eye_spacing * _m("interpupillarybreadth") / 2
    return {"eye_l": (half_ipd, centre[1] - ay * 0.85, eye_z), "eye_r": (-half_ipd, centre[1] - ay * 0.85, eye_z),
            "nose": (0.0, centre[1] - ay, eye_z - 0.035)}


def neutral(style_name: str, y_centre: float) -> List[Vec]:
    """Neutral head of one style: the shared grid, deformed by the style's parameters."""
    style = STYLES[style_name]
    centre, ax, ay, az = head_frame(y_centre)
    pts = grid(centre, ax, ay, az)
    feats = _features(centre, ay, style)
    chin_z, top_z = centre[2] - az, centre[2] + az
    cheek = _m("bizygomaticbreadth") / _m("headbreadth")
    out: List[Vec] = []
    for x, y, z in pts:
        front = max(0.0, (centre[1] - y) / ay)                        # 0 at the back half, 1 at the front
        h = (z - chin_z) / (top_z - chin_z)                           # 0 chin, 1 vertex
        width = 1.0 - front * (1.0 - cheek)                           # face narrower than the skull (bizygomatic)
        if h < 0.45:                                                  # jaw towards the chin
            width *= 1.0 - front * (1.0 - style.chin_narrowing) * (0.45 - h) / 0.45
        x *= width
        for key in ("eye_l", "eye_r"):                                # eye sockets, pushed in (+Y)
            ex, _, ez = feats[key]
            y += style.eye_depth_m * _bump(math.hypot(x - ex, z - ez), style.eye_radius_m * 1.6) * front
        nx, _, nz = feats["nose"]                                     # nose, pulled forward (-Y)
        dn = math.hypot((x - nx) / style.nose_width_m, (z - nz) / 0.03)
        y -= style.nose_protrusion_m * _bump(dn, 1.0) * front
        s = style.head_scale
        out.append((centre[0] + (x - centre[0]) * s, centre[1] + (y - centre[1]) * s, centre[2] + (z - centre[2]) * s))
    return out


def regions(y_centre: float) -> Dict[str, List[int]]:
    """Vertex groups chosen on the undeformed grid (realistic features), so they are the same for both styles."""
    centre, ax, ay, az = head_frame(y_centre)
    pts = grid(centre, ax, ay, az)
    feats = _features(centre, ay, STYLES["realistic"])
    chin_z = centre[2] - az
    eye_z = feats["eye_l"][2]
    mouth_z = chin_z + 0.35 * _m("mentonsellionlength")
    out: Dict[str, List[int]] = {k: [] for k in ("eye_l", "eye_r", "brow_l", "brow_r", "nose", "mouth", "jaw",
                                                 "cheek_l", "cheek_r")}
    for i, (x, y, z) in enumerate(pts):
        if (centre[1] - y) / ay < 0.35:                               # only the front of the head
            continue
        before = sum(len(v) for v in out.values())
        for side, sign in (("l", 1), ("r", -1)):
            ex = feats[f"eye_{side}"][0]
            if math.hypot(x - ex, z - eye_z) < 0.022:
                out[f"eye_{side}"].append(i)
            elif 0.012 < z - eye_z < 0.035 and abs(x - ex) < 0.03:
                out[f"brow_{side}"].append(i)
            elif -0.05 < z - eye_z < -0.015 and 0.03 < x * sign < 0.065:
                out[f"cheek_{side}"].append(i)
        if sum(len(v) for v in out.values()) > before:              # each vertex in one group only
            continue
        if abs(x) < 0.02 and -0.06 < z - eye_z < -0.005:
            out["nose"].append(i)
        elif abs(x) < 0.03 and abs(z - mouth_z) < 0.015:
            out["mouth"].append(i)
        elif z - chin_z < 0.03:
            out["jaw"].append(i)
    return out


def pieces(joints: Mapping[str, Tuple[Vec, Vec]]) -> List[Dict[str, object]]:
    """The two neutral heads as proxy pieces (same faces, same vertex count)."""
    y_centre = (joints["FRONTAL"][0][1] + joints["OCCIPITAL"][0][1]) / 2
    f = faces()
    out = []
    for name, style in STYLES.items():
        v = neutral(name, y_centre)
        out.append({"asset_id": f"proxy_face_base_{name}", "name": f"Neutral base head, {name} style", "style": name,
                    "verts": v, "faces": f, "origin": v[0], "insertion": v[-1],
                    "equator": v[1 + (RINGS // 2) * SEGMENTS + SEGMENTS // 4], "provenance": style.provenance,
                    "note": f"neutral base head, {name} style, shared topology ({len(v)} vertices) with the other style; "
                            f"{style.note}; NO blend shapes: the 52 ARKit shapes are to be sculpted (Decision 95)"})
    return out
