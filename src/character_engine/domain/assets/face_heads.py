"""Production face heads in two styles from ICT-FaceKit Light (Decision 96, pure Python, no I/O).

The owner asked for a realistic and a stylized face, built from reliable open sources, with expressions driven by face
capture in Blender (2026-12-05). This module turns the ICT Face Model Light (USC Institute for Creative Technologies,
MIT licence; light-stage scans registered to one topology, 26 719 vertices, 53 expression shapes named after ARKit) into
two heads that keep **one topology and one vertex order**:

* **realistic** — the ICT generic neutral, rotated into the canonical frame and scaled so menton → vertex equals the
  Drillis & Contini head height (0.13 H, PROVEN). Expression shapes are the ICT scans (DERIVED). Placement front-back
  is PLACEHOLDER (centred between FRONTAL and OCCIPITAL, as the Q0 vault).
* **stylized** — the realistic head and every expression passed through one smooth warp. The **directions** of the warp
  are the baby-schema parameters manipulated by Glocker et al. (2009, Ethology 115: 257-263): wider face, larger
  forehead-to-face-length ratio, larger eyes relative to face width, shorter and narrower nose, narrower mouth. The
  **magnitudes** are ASSUMED (:data:`STYLIZED`); the paper's own values were not read.

ARKit names: ICT ``_L`` / ``_R`` are the subject's left / right (``_L`` moves +X vertices, the canonical left), the same
convention MediaPipe documents for its 52 outputs. ``browInnerUp`` and ``cheekPuff`` are single shapes in ARKit and split
in ICT: their ARKit shape is the sum of both halves. ``tongueOut`` exists in neither ICT nor MediaPipe's output; since
Decision 97 it is **modelled by hand** (:func:`tongue_out`, PLACEHOLDER, owner's OK), never presented as scan data.
``cheekRaiser_*`` and ``PupilDilate_*`` are ICT extras outside ARKit.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

from ..rigging.face import ARKIT_52

Vec = Tuple[float, float, float]
STATURE_M = 1.80
CHIN = 0.870                     # Drillis & Contini (1966): menton at 0.870 H, vertex at H (PROVEN)
ANSUR_HEAD = {"headlength": 0.1121, "headbreadth": 0.0862}   # men 1.75-1.85 m, ratio to stature (DERIVED)

SOURCE = {
    "name": "ICT-FaceKit, ICT Face Model Light",
    "url": "https://github.com/USC-ICT/ICT-FaceKit",
    "commit": "da5f95a607f5e6b37755b38d3385d7f2853732e5",
    "licence": "MIT",
    "copyright": "Copyright (c) 2020 USC Institute for Creative Technologies",
    "units": "cm", "up": "+Y", "forward": "+Z",
}

# Index ranges of the ICT topology (README "topology" table, checked on the downloaded neutral).
ICT_VERTICES = 26719
ICT_PARTS: Mapping[str, Tuple[int, int]] = {         # [first, last] vertex index, inclusive
    "face": (0, 9408), "head_and_neck": (0, 14061), "gums_and_tongue": (14062, 17038), "teeth": (17039, 21450),
    "sclera_left": (21451, 22220), "iris_left": (22221, 23020), "sclera_right": (23021, 23790),
    "iris_right": (23791, 24590), "lacrimal_fluid": (24591, 24998), "eye_blend": (24999, 25046),
    "eye_occlusion": (25047, 25350), "eyelashes": (25351, 26718),
}
SKIN = ICT_PARTS["head_and_neck"]

# ICT landmark list = Multi-PIE 68 points (vertex_indices.json "idx_to_landmark_verts"); positions in that list.
LANDMARK_SLOTS: Mapping[str, int] = {
    "face_menton": 8, "face_nasion": 27, "face_pronasale": 30, "face_subnasale": 33,
    "face_exocanthion_r": 36, "face_endocanthion_r": 39, "face_endocanthion_l": 42, "face_exocanthion_l": 45,
    "face_cheilion_r": 48, "face_cheilion_l": 54,
}

ICT_EXTRAS: Tuple[str, ...] = ("cheekRaiser_L", "cheekRaiser_R", "PupilDilate_L", "PupilDilate_R")
MISSING: Tuple[str, ...] = ()
#: Shapes with no scan, modelled by hand here (owner, 2026-12-05: "tongueOut ... ok", modelled by hand). PLACEHOLDER.
HAND_MODELLED: Tuple[str, ...] = ("tongueOut",)
# tongueOut (Decision 97, remodelled at the owner's request "hace lo de tongue"), in ICT cm (+Y up, +Z forward).
# * The tongue is found on the ICT mesh, not guessed: the dorsum is grown over the gums-and-tongue part from its most
#   forward midline vertex, across vertices whose normal points up (n_y > DORSUM_NY) and that lie above DORSUM_YMIN.
#   ICT models the tongue as one surface (the dorsum, 168 vertices); FOLD_RINGS rings around it (the floor fold under
#   the tip) follow with a fall-off so the surface stretches instead of tearing.
# * It is sculpted on the jawOpen scan, as tongue shapes are in production, because tongueOut is used with the mouth
#   open: in that pose the dorsum is re-laid along a quadratic curve that starts at the root, carries the dorsum
#   CLEARANCE_CM above the lower incisor edge (room for the tongue body under the dorsum surface, which is all ICT
#   models) and ends REACH_CM in front of the edge, DROOP_CM lower (over the lower lip).
#   The delta is that target minus the jawOpen scan, so jawOpen + tongueOut reproduces the sculpt.
# * Width: the tongue is a muscular hydrostat, its volume is constant (Kier & Smith 1985, Zool J Linn Soc 83:307), so
#   as it lengthens by a factor L1/L0 it narrows by sqrt(L0/L1). That is the only physical rule used.
# Every magnitude (clearance, reach, droop) is PLACEHOLDER: no published normative protrusion length was found.
TONGUE = {"dorsum_ny": 0.3, "dorsum_ymin": -4.3, "fold_rings": 5, "fold_weights": [0.833, 0.667, 0.5, 0.333, 0.167],
          "clearance_cm": 0.9, "reach_cm": 2.2, "droop_cm": 0.6}


def _adjacency(tris: Sequence[Tuple[int, int, int]]) -> Dict[int, set]:
    adj: Dict[int, set] = {}
    for a, b, c in tris:
        for p, q in ((a, b), (b, c), (c, a)):
            adj.setdefault(p, set()).add(q)
            adj.setdefault(q, set()).add(p)
    return adj


def tongue_dorsum(ict_neutral: Sequence[Vec], tris: Sequence[Tuple[int, int, int]]) -> List[int]:
    """Vertex indices of the ICT tongue dorsum (see the TONGUE comment)."""
    lo, hi = ICT_PARTS["gums_and_tongue"]
    part_tris = [t for t in tris if all(lo <= i <= hi for i in t)]
    acc: Dict[int, List[float]] = {}
    for a, b, c in part_tris:
        p, q, r = ict_neutral[a], ict_neutral[b], ict_neutral[c]
        u = (q[0] - p[0], q[1] - p[1], q[2] - p[2])
        w = (r[0] - p[0], r[1] - p[1], r[2] - p[2])
        n = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
        for k in (a, b, c):
            s = acc.setdefault(k, [0.0, 0.0, 0.0])
            s[0] += n[0]
            s[1] += n[1]
            s[2] += n[2]
    normals = {k: tuple(c / (math.sqrt(sum(x * x for x in v)) or 1.0) for c in v) for k, v in acc.items()}
    adj = _adjacency(part_tris)
    seed = max((i for i in range(lo, hi + 1) if i in normals and abs(ict_neutral[i][0]) < 0.2 and normals[i][1] > TONGUE["dorsum_ny"]
                and ict_neutral[i][1] > TONGUE["dorsum_ymin"] and ict_neutral[i][2] < 9.8),
               key=lambda i: ict_neutral[i][2])
    sel, stack = {seed}, [seed]
    while stack:
        for n in adj.get(stack.pop(), ()):
            if n not in sel and n in normals and normals[n][1] > TONGUE["dorsum_ny"] and ict_neutral[n][1] > TONGUE["dorsum_ymin"]:
                sel.add(n)
                stack.append(n)
    return sorted(sel)


def lower_incisor_edge(ict_neutral: Sequence[Vec], ict_jaw_open: Sequence[Vec]) -> Tuple[float, float]:
    """(y, z) of the lower incisor edge in the jawOpen scan: the highest moving tooth vertex near the midline."""
    lo, hi = ICT_PARTS["teeth"]
    low = [i for i in range(lo, hi + 1) if math.dist(ict_neutral[i], ict_jaw_open[i]) > 0.1
           and abs(ict_neutral[i][0]) < 0.6 and ict_neutral[i][2] > 9.5]
    e = max(low, key=lambda i: ict_jaw_open[i][1])
    return ict_jaw_open[e][1], ict_jaw_open[e][2]


def tongue_out(ict_neutral: Sequence[Vec], ict_jaw_open: Sequence[Vec],
               tris: Sequence[Tuple[int, int, int]]) -> List[Vec]:
    """Hand-modelled tongueOut target (absolute ICT positions, neutral + delta); only the tongue and its fold move."""
    t = TONGUE
    dorsum = tongue_dorsum(ict_neutral, tris)
    J = ict_jaw_open
    # midline axis of the dorsum in the jawOpen pose (y-z plane): root = back end, tip = front end
    root = min(dorsum, key=lambda i: J[i][2])
    tip = max(dorsum, key=lambda i: J[i][2])
    r = (J[root][1], J[root][2])
    q = (J[tip][1], J[tip][2])
    ax = (q[0] - r[0], q[1] - r[1])
    l0 = math.hypot(*ax)
    u = (ax[0] / l0, ax[1] / l0)                        # along the tongue
    nrm = (u[1], -u[0]) if u[1] > 0 else (-u[1], u[0])  # up-ish normal in (y, z)
    if nrm[0] < 0:
        nrm = (-nrm[0], -nrm[1])
    ey, ez = lower_incisor_edge(ict_neutral, J)
    p0 = r
    p2 = (ey - t["droop_cm"], ez + t["reach_cm"])
    p1 = [0.0, ez - 0.5]                                # control point over the lower incisors; its height is solved
    def bez(s):
        a, b, c = (1 - s) ** 2, 2 * s * (1 - s), s * s
        return (a * p0[0] + b * p1[0] + c * p2[0], a * p0[1] + b * p1[1] + c * p2[1])

    def bez_d(s):
        return (2 * (1 - s) * (p1[0] - p0[0]) + 2 * s * (p2[0] - p1[0]),
                2 * (1 - s) * (p1[1] - p0[1]) + 2 * s * (p2[1] - p1[1]))

    def place(py) -> Dict[int, Vec]:
        p1[0] = py
        l1 = sum(math.dist(bez(k / 64), bez((k + 1) / 64)) for k in range(64))
        narrow = math.sqrt(l0 / l1) if l1 > l0 else 1.0
        targets: Dict[int, Vec] = {}
        for i in dorsum:
            x, y, z = J[i]
            s = max(0.0, min(1.0, ((y - r[0]) * u[0] + (z - r[1]) * u[1]) / l0))
            h = (y - r[0]) * nrm[0] + (z - r[1]) * nrm[1]       # height above the axis, kept
            c, d = bez(s), bez_d(s)
            dl = math.hypot(*d)
            nn = (d[1] / dl, -d[0] / dl)
            if nn[0] < 0:
                nn = (-nn[0], -nn[1])
            w = s * s * (3 - 2 * s)                             # root stays, the front narrows fully
            targets[i] = (x * (1 - w * (1 - narrow)), c[0] + h * nn[0], c[1] + h * nn[1])
        return targets

    def over_edge(targets) -> float:                            # lowest dorsum point crossing the incisor edge
        near = [p[1] - ey for p in targets.values() if abs(p[2] - ez) < 0.25 and abs(p[0]) < 1.0]
        return min(near) if near else -1.0

    a_, b_ = ey - 5.0, ey + 8.0                                 # solve the control height: dorsum CLEARANCE above
    for _ in range(40):
        m = 0.5 * (a_ + b_)
        a_, b_ = (m, b_) if over_edge(place(m)) < t["clearance_cm"] else (a_, m)
    targets = place(0.5 * (a_ + b_))
    out = list(ict_neutral)
    delta: Dict[int, Vec] = {i: (p[0] - J[i][0], p[1] - J[i][1], p[2] - J[i][2]) for i, p in targets.items()}
    # fold rings: follow the nearest dorsum vertex with a fall-off
    lo, hi = ICT_PARTS["gums_and_tongue"]
    adj = _adjacency([tr for tr in tris if all(lo <= k <= hi for k in tr)])
    frontier, seen = list(dorsum), set(dorsum)
    for ring in range(t["fold_rings"]):
        nxt = []
        for i in frontier:
            for n in adj.get(i, ()):
                if n in seen:
                    continue
                src = min((k for k in adj[n] if k in delta), key=lambda k: math.dist(J[k], J[n]), default=None)
                if src is None:
                    continue
                wgt = t["fold_weights"][ring]
                delta[n] = tuple(wgt * c for c in delta[src])
                seen.add(n)
                nxt.append(n)
        frontier = nxt
    for i, d in delta.items():
        out[i] = (ict_neutral[i][0] + d[0], ict_neutral[i][1] + d[1], ict_neutral[i][2] + d[2])
    return out


def tongue_clearance(ict_neutral: Sequence[Vec], ict_jaw_open: Sequence[Vec], ict_tongue: Sequence[Vec],
                     tris: Sequence[Tuple[int, int, int]]) -> Dict[str, float]:
    """jawOpen + tongueOut checked against the lower incisors and lip, in cm: how far the tongue passes above the
    incisor edge where it crosses it (> 0 = no collision), how far the tip ends in front of the edge, the narrowing,
    and how many tongue triangles flip."""
    dorsum = tongue_dorsum(ict_neutral, tris)
    pose = [tuple(j[k] + t_[k] - n[k] for k in range(3)) for n, j, t_ in zip(ict_neutral, ict_jaw_open, ict_tongue)]
    ey, ez = lower_incisor_edge(ict_neutral, ict_jaw_open)
    near = [pose[i][1] - ey for i in dorsum if abs(pose[i][2] - ez) < 0.25 and abs(pose[i][0]) < 1.0]
    tip = max(dorsum, key=lambda i: pose[i][2])
    xs0 = [abs(ict_jaw_open[i][0]) for i in dorsum]
    xs1 = [abs(pose[i][0]) for i in dorsum]
    lo, hi = ICT_PARTS["gums_and_tongue"]
    flips = flipped_triangles(ict_jaw_open, pose, [t for t in tris if all(lo <= k <= hi for k in t)], lo, hi)
    return {"dorsum_vertices": len(dorsum), "min_height_over_incisor_edge_cm": round(min(near), 3) if near else None,
            "tip_ahead_of_incisor_edge_cm": round(pose[tip][2] - ez, 3),
            "half_width_before_after_cm": [round(max(xs0), 3), round(max(xs1), 3)],
            "flipped_triangles": flips}


def _ict_names(arkit: str) -> Tuple[str, ...]:
    if arkit in ("browInnerUp", "cheekPuff"):
        return (f"{arkit}_L", f"{arkit}_R")
    if arkit in ("jawLeft", "jawRight", "mouthLeft", "mouthRight"):     # directions, not sides: same name in ICT
        return (arkit,)
    if arkit.endswith("Left"):
        return (arkit[:-4] + "_L",)
    if arkit.endswith("Right"):
        return (arkit[:-5] + "_R",)
    return (arkit,)


#: ARKit shape -> the ICT expression meshes whose offsets are summed (``tongueOut`` comes from :func:`tongue_out`).
ARKIT_FROM_ICT: Mapping[str, Tuple[str, ...]] = {a: _ict_names(a) for a in ARKIT_52 if a not in MISSING}
ICT_EXPRESSIONS: Tuple[str, ...] = tuple(sorted({n for names in ARKIT_FROM_ICT.values() for n in names}
                                                - set(HAND_MODELLED)))


@dataclass(frozen=True)
class Stylize:
    """Baby-schema warp (directions: Glocker et al. 2009; magnitudes ASSUMED, the owner's to tune)."""
    face_width: float = 1.05         # x scale of the whole head (larger face width)
    forehead: float = 1.10           # vertical stretch above the nasion (larger forehead / face length)
    eye_scale: float = 1.25          # uniform scale about each eyeball (larger eye width / face width)
    nose_scale: float = 0.80         # uniform scale about the nose (shorter, narrower nose)
    mouth_width: float = 0.88        # x scale about the mouth (narrower mouth / face width)


STYLIZED = Stylize()
STYLIZED_PROVENANCE = {
    "directions": "Glocker ML, Langleben DD, Ruparel K, Loughead JW, Gur RC, Sachser N (2009) Baby schema in infant "
                  "faces induces cuteness perception and motivation for caretaking in adults. Ethology 115(3):257-263 "
                  "(parameters as described by secondary sources; full text not read)",
    "magnitudes": "ASSUMED (style choice, the owner's to tune)",
}


def ict_to_canonical(p: Vec, k: float, offset: Vec) -> Vec:
    """ICT (cm, +Y up, +Z forward, +X subject's left) -> canonical (m, +Z up, -Y forward, +X left). ``k`` m per cm."""
    x, y, z = p
    return (x * k + offset[0], -z * k + offset[1], y * k + offset[2])


def landmarks(verts: Sequence[Vec], landmark_list: Sequence[int]) -> Dict[str, Vec]:
    return {name: verts[landmark_list[slot]] for name, slot in LANDMARK_SLOTS.items()}


def realistic_frame(ict_neutral: Sequence[Vec], landmark_list: Sequence[int], y_head: float) -> Tuple[float, Vec]:
    """Scale (m per ICT cm) and offset that put the ICT neutral on the canonical template.

    Menton -> top of the skin = (1 - 0.870) H (PROVEN); menton at 0.870 H; x centred; front-back centre of the skin at
    ``y_head`` (PLACEHOLDER, the Q0 vault's rule)."""
    lo, hi = SKIN
    menton = ict_neutral[landmark_list[LANDMARK_SLOTS["face_menton"]]]
    top = max(ict_neutral[i][1] for i in range(lo, hi + 1))
    k = (1.0 - CHIN) * STATURE_M / (top - menton[1])
    zs = [ict_neutral[i][2] for i in range(lo, hi + 1)]
    y_mid_ict = (min(zs) + max(zs)) / 2
    return k, (0.0, y_head + y_mid_ict * k, CHIN * STATURE_M - menton[1] * k)


def head_measures(verts: Sequence[Vec], z_cut: float) -> Dict[str, float]:
    """Head length and breadth on the canonical skin above ``z_cut`` (use the realistic nasion + 2 cm for both styles,
    above the ears), for the ANSUR comparison (ESTIMATE: ANSUR measures with calipers, not on a surface cut)."""
    lo, hi = SKIN
    above = [verts[i] for i in range(lo, hi + 1) if verts[i][2] >= z_cut]
    length = max(p[1] for p in above) - min(p[1] for p in above)
    breadth = max(p[0] for p in above) - min(p[0] for p in above)
    return {"head_length_m": length, "head_breadth_m": breadth,
            "ansur_head_length_m": ANSUR_HEAD["headlength"] * STATURE_M,
            "ansur_head_breadth_m": ANSUR_HEAD["headbreadth"] * STATURE_M}


def _bump(d: float, inner: float, outer: float) -> float:
    """1 within ``inner``, smooth cosine falloff to 0 at ``outer``."""
    if d <= inner:
        return 1.0
    if d >= outer:
        return 0.0
    return 0.5 * (1 + math.cos(math.pi * (d - inner) / (outer - inner)))


def _ramp(t: float, a: float) -> float:
    """C1 ramp: 0 for t <= 0, t^2 / 2a up to a, then t - a/2."""
    if t <= 0:
        return 0.0
    return t * t / (2 * a) if t < a else t - a / 2


@dataclass(frozen=True)
class WarpFrame:
    """Feature centres and radii, measured once on the realistic neutral (canonical metres)."""
    nasion_z: float
    eye_centres: Tuple[Vec, Vec]           # left, right eyeball centroids
    eye_radius: float
    nose_centre: Vec
    nose_radius: float
    mouth_centre: Vec
    mouth_radius: float


def warp_frame(neutral: Sequence[Vec], lm: Mapping[str, Vec]) -> WarpFrame:
    def centroid(part: str) -> Vec:
        lo, hi = ICT_PARTS[part]
        n = hi - lo + 1
        return tuple(sum(neutral[i][a] for i in range(lo, hi + 1)) / n for a in range(3))  # type: ignore[return-value]

    eye_l, eye_r = centroid("sclera_left"), centroid("sclera_right")
    eye_radius = math.dist(lm["face_exocanthion_l"], lm["face_endocanthion_l"]) / 2
    nasion, sub = lm["face_nasion"], lm["face_subnasale"]
    nose_centre = (0.0, (eye_l[1] + nasion[1]) / 2, (nasion[2] + sub[2]) / 2)
    mouth = tuple((a + b) / 2 for a, b in zip(lm["face_cheilion_l"], lm["face_cheilion_r"]))
    return WarpFrame(nasion[2], (eye_l, eye_r), eye_radius, nose_centre, math.dist(nasion, sub) * 0.9,
                     mouth, math.dist(lm["face_cheilion_l"], lm["face_cheilion_r"]) / 2)  # type: ignore[arg-type]


def stylize_point(p: Vec, f: WarpFrame, s: Stylize = STYLIZED) -> Vec:
    x, y, z = p
    x *= s.face_width
    z += (s.forehead - 1.0) * _ramp(z - f.nasion_z, 0.02)
    cx, cy, cz = f.nose_centre
    w = _bump(math.dist((x, y, z), f.nose_centre), f.nose_radius * 0.4, f.nose_radius * 1.2)
    x, y, z = x + w * (s.nose_scale - 1) * (x - cx), y + w * (s.nose_scale - 1) * (y - cy), z + w * (s.nose_scale - 1) * (z - cz)
    mx, _, mz = f.mouth_centre
    w = _bump(math.hypot(x - mx, (z - mz) * 1.5), f.mouth_radius * 0.8, f.mouth_radius * 1.8)
    x += w * (s.mouth_width - 1) * (x - mx)
    for c in f.eye_centres:
        cxs = (c[0] * s.face_width, c[1], c[2] + (s.forehead - 1.0) * _ramp(c[2] - f.nasion_z, 0.02))
        w = _bump(math.dist((x, y, z), cxs), f.eye_radius * 1.3, f.eye_radius * 2.6)
        k = w * (s.eye_scale - 1)
        x, y, z = x + k * (x - cxs[0]), y + k * (y - cxs[1]), z + k * (z - cxs[2])
    return (x, y, z)


def arkit_shapes(neutral: Sequence[Vec], ict_shapes: Mapping[str, Sequence[Vec]]) -> Dict[str, List[Vec]]:
    """ARKit-named target meshes (absolute positions) from ICT expression meshes; split shapes are summed as offsets."""
    out: Dict[str, List[Vec]] = {}
    for arkit, names in ARKIT_FROM_ICT.items():
        if len(names) == 1:
            out[arkit] = list(ict_shapes[names[0]])
            continue
        acc = [list(p) for p in neutral]
        for n in names:
            for i, (q, p) in enumerate(zip(ict_shapes[n], neutral)):
                for a in range(3):
                    acc[i][a] += q[a] - p[a]
        out[arkit] = [tuple(v) for v in acc]  # type: ignore[misc]
    return out


def triangles(faces: Iterable[Sequence[int]]) -> List[Tuple[int, int, int]]:
    tris: List[Tuple[int, int, int]] = []
    for f in faces:
        for j in range(1, len(f) - 1):
            tris.append((f[0], f[j], f[j + 1]))
    return tris


# --- vertex groups of the shared topology (same nine names as the Q0 grid, Decision 95) --------------------------------

def regions(neutral: Sequence[Vec], lm: Mapping[str, Vec], f: WarpFrame) -> Dict[str, List[int]]:
    """Exclusive vertex groups on the face skin (ICT ``face`` range), chosen on the realistic neutral by distance to the
    landmarks; the indices hold for both styles because they share the topology."""
    lo, hi = ICT_PARTS["face"]
    out: Dict[str, List[int]] = {k: [] for k in ("eye_l", "eye_r", "brow_l", "brow_r", "nose", "mouth", "jaw",
                                                 "cheek_l", "cheek_r")}
    menton = lm["face_menton"]
    for i in range(lo, hi + 1):
        x, y, z = neutral[i]
        if y > f.eye_centres[0][1] + 0.02:            # behind the face front: not a facial group
            continue
        side = "l" if x >= 0 else "r"
        eye = f.eye_centres[0] if side == "l" else f.eye_centres[1]
        if math.hypot(x - eye[0], z - eye[2]) < f.eye_radius * 1.6:
            out[f"eye_{side}"].append(i)
        elif 0 < z - eye[2] < f.eye_radius * 3.2 and abs(x - eye[0]) < f.eye_radius * 2.0:
            out[f"brow_{side}"].append(i)
        elif abs(x) < f.nose_radius * 0.8 and lm["face_subnasale"][2] - 0.005 < z < lm["face_nasion"][2]:
            out["nose"].append(i)
        elif math.hypot((x - f.mouth_centre[0]) / 1.3, z - f.mouth_centre[2]) < f.mouth_radius * 1.25:
            out["mouth"].append(i)
        elif z < menton[2] + 0.035 and abs(x) < 0.06:
            out["jaw"].append(i)
        elif f.mouth_centre[2] < z < eye[2] - f.eye_radius * 1.6 and 0.025 < abs(x) < 0.065:
            out[f"cheek_{side}"].append(i)
    return out


def runs(indices: Sequence[int]) -> List[List[int]]:
    """Compact sorted indices as inclusive [first, last] runs."""
    out: List[List[int]] = []
    for i in sorted(indices):
        if out and i == out[-1][1] + 1:
            out[-1][1] = i
        else:
            out.append([i, i])
    return out


# --- RG-6 on a mesh (Decision 89; thresholds not set, values are reported) ---------------------------------------------

def mirror_map(verts: Sequence[Vec], lo: int, hi: int, tol: float = 0.0015) -> Dict[int, int]:
    """Vertex -> its mirror (x -> -x) within ``tol`` metres, on the index range [lo, hi]."""
    cell = tol * 2
    grid: Dict[Tuple[int, int, int], List[int]] = {}
    for i in range(lo, hi + 1):
        x, y, z = verts[i]
        grid.setdefault((math.floor(x / cell), math.floor(y / cell), math.floor(z / cell)), []).append(i)
    out: Dict[int, int] = {}
    for i in range(lo, hi + 1):
        x, y, z = verts[i]
        q = (-x, y, z)
        key = (math.floor(q[0] / cell), math.floor(q[1] / cell), math.floor(q[2] / cell))
        best, bd = None, tol
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for j in grid.get((key[0] + dx, key[1] + dy, key[2] + dz), ()):
                        d = math.dist(q, verts[j])
                        if d < bd:
                            best, bd = j, d
        if best is not None:
            out[i] = best
    return out


def _pct(values: List[float], q: float) -> float:
    if not values:
        return 0.0
    v = sorted(values)
    return v[min(len(v) - 1, int(math.ceil(q * len(v))) - 1)]


def rg6_mesh(neutral: Sequence[Vec], shapes: Mapping[str, Sequence[Vec]], mirror: Mapping[int, int],
             wanted: Sequence[str]) -> Dict[str, object]:
    """RG-6 measured on a head mesh: names present, live shapes, left/right mirror error on the skin."""
    present = [n for n in wanted if n in shapes]
    live = {}
    for n in present:
        live[n] = round(max(math.dist(p, q) for p, q in zip(shapes[n], neutral)) * 1000, 3)
    sym = {}
    for n in present:
        if not n.endswith("Left") or n[:-4] + "Right" not in shapes:
            continue
        a, b = shapes[n], shapes[n[:-4] + "Right"]
        errs, mags = [], []
        for i, j in mirror.items():
            da = tuple(a[i][k] - neutral[i][k] for k in range(3))
            db = tuple(b[j][k] - neutral[j][k] for k in range(3))
            mags.append(math.hypot(*da))
            errs.append(math.dist(da, (-db[0], db[1], db[2])))
        sym[n[:-4]] = {"p95_mm": round(_pct(errs, 0.95) * 1000, 3), "max_mm": round(max(errs) * 1000, 3),
                       "max_offset_mm": round(max(mags) * 1000, 3)}
    return {"wanted": len(wanted), "present": len(present), "present_names": present,
            "missing": [n for n in wanted if n not in shapes],
            "max_offset_mm": live, "mirror_error": sym}


def flipped_triangles(a: Sequence[Vec], b: Sequence[Vec], tris: Sequence[Tuple[int, int, int]],
                      lo: int, hi: int) -> int:
    """Triangles of [lo, hi] whose normal turns more than 90 degrees between meshes ``a`` and ``b``."""
    def normal(v, t):
        p, q, r = v[t[0]], v[t[1]], v[t[2]]
        u = (q[0] - p[0], q[1] - p[1], q[2] - p[2])
        w = (r[0] - p[0], r[1] - p[1], r[2] - p[2])
        return (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
    n = 0
    for t in tris:
        if lo <= t[0] <= hi and lo <= t[1] <= hi and lo <= t[2] <= hi:
            na, nb = normal(a, t), normal(b, t)
            if sum(x * y for x, y in zip(na, nb)) < 0:
                n += 1
    return n


def transform(points: Sequence[Vec], k: float, offset: Vec, frame: Optional[WarpFrame] = None,
              style: Stylize = STYLIZED) -> List[Vec]:
    out = [ict_to_canonical(p, k, offset) for p in points]
    return [stylize_point(p, frame, style) for p in out] if frame is not None else out


# --- game LOD: decimated topology, shapes transferred by barycentric binding (Decision 97) ----------------------------

def _closest_on_triangle(p: Vec, a: Vec, b: Vec, c: Vec) -> Tuple[float, float, float]:
    """Barycentric (u, v, w) of the closest point to ``p`` on triangle abc (Ericson, Real-Time Collision Detection)."""
    def sub(x, y):
        return (x[0] - y[0], x[1] - y[1], x[2] - y[2])

    def dot(x, y):
        return x[0] * y[0] + x[1] * y[1] + x[2] * y[2]
    ab, ac, ap = sub(b, a), sub(c, a), sub(p, a)
    d1, d2 = dot(ab, ap), dot(ac, ap)
    if d1 <= 0 and d2 <= 0:
        return (1.0, 0.0, 0.0)
    bp = sub(p, b)
    d3, d4 = dot(ab, bp), dot(ac, bp)
    if d3 >= 0 and d4 <= d3:
        return (0.0, 1.0, 0.0)
    vc = d1 * d4 - d3 * d2
    if vc <= 0 and d1 >= 0 and d3 <= 0:
        v = d1 / (d1 - d3)
        return (1 - v, v, 0.0)
    cp = sub(p, c)
    d5, d6 = dot(ab, cp), dot(ac, cp)
    if d6 >= 0 and d5 <= d6:
        return (0.0, 0.0, 1.0)
    vb = d5 * d2 - d1 * d6
    if vb <= 0 and d2 >= 0 and d6 <= 0:
        w = d2 / (d2 - d6)
        return (1 - w, 0.0, w)
    va = d3 * d6 - d5 * d4
    if va <= 0 and (d4 - d3) >= 0 and (d5 - d6) >= 0:
        w = (d4 - d3) / ((d4 - d3) + (d5 - d6))
        return (0.0, 1 - w, w)
    denom = 1.0 / (va + vb + vc)
    v, w = vb * denom, vc * denom
    return (1 - v - w, v, w)


def _tri_normal(v: Sequence[Vec], t: Tuple[int, int, int]) -> Vec:
    a, b, c = v[t[0]], v[t[1]], v[t[2]]
    u = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
    w = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
    n = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
    length = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2) or 1.0
    return (n[0] / length, n[1] / length, n[2] / length)


Binding = Tuple[int, float, float, float, float]      # triangle, u, v, w, offset along the triangle normal


def bind(points: Sequence[Vec], verts: Sequence[Vec], tris: Sequence[Tuple[int, int, int]],
         cell: float = 0.006) -> List[Binding]:
    """Each point -> its closest triangle of the full mesh, as barycentric weights and a normal offset."""
    grid: Dict[Tuple[int, int, int], List[int]] = {}
    for k, t in enumerate(tris):
        xs = [verts[i] for i in t]
        lo = [math.floor(min(p[a] for p in xs) / cell) for a in range(3)]
        hi = [math.floor(max(p[a] for p in xs) / cell) for a in range(3)]
        for gx in range(lo[0], hi[0] + 1):
            for gy in range(lo[1], hi[1] + 1):
                for gz in range(lo[2], hi[2] + 1):
                    grid.setdefault((gx, gy, gz), []).append(k)
    out: List[Binding] = []
    for p in points:
        key = tuple(math.floor(c / cell) for c in p)
        best = None
        for reach in (1, 2, 4, 8):
            cand = set()
            for dx in range(-reach, reach + 1):
                for dy in range(-reach, reach + 1):
                    for dz in range(-reach, reach + 1):
                        cand.update(grid.get((key[0] + dx, key[1] + dy, key[2] + dz), ()))
            for k in cand:
                a, b, c = (verts[i] for i in tris[k])
                u, v, w = _closest_on_triangle(p, a, b, c)
                q = tuple(u * a[j] + v * b[j] + w * c[j] for j in range(3))
                d = math.dist(p, q)
                if best is None or d < best[0]:
                    best = (d, k, u, v, w, q)
            if best is not None and best[0] <= reach * cell:
                break
        _, k, u, v, w, q = best
        n = _tri_normal(verts, tris[k])
        off = sum((p[j] - q[j]) * n[j] for j in range(3))
        out.append((k, u, v, w, off))
    return out


def apply_binding(binding: Sequence[Binding], verts: Sequence[Vec], tris: Sequence[Tuple[int, int, int]]) -> List[Vec]:
    out = []
    for k, u, v, w, off in binding:
        a, b, c = (verts[i] for i in tris[k])
        n = _tri_normal(verts, tris[k])
        out.append(tuple(u * a[j] + v * b[j] + w * c[j] + off * n[j] for j in range(3)))
    return out  # type: ignore[return-value]


def lod_regions(binding: Sequence[Binding], tris: Sequence[Tuple[int, int, int]],
                full_regions: Mapping[str, Sequence[int]]) -> Dict[str, List[int]]:
    """LOD vertex groups: a LOD vertex takes the group of the full vertex with the largest barycentric weight."""
    member = {i: name for name, idx in full_regions.items() for i in idx}
    out: Dict[str, List[int]] = {name: [] for name in full_regions}
    for j, (k, u, v, w, _) in enumerate(binding):
        i = tris[k][max(range(3), key=lambda m: (u, v, w)[m])]
        if i in member:
            out[member[i]].append(j)
    return out
