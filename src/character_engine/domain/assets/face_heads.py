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
in ICT: their ARKit shape is the sum of both halves. ``tongueOut`` exists in neither ICT nor MediaPipe's output, so it
is **missing** (no shape is invented); ``cheekRaiser_*`` and ``PupilDilate_*`` are ICT extras outside ARKit.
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
MISSING: Tuple[str, ...] = ("tongueOut",)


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


#: ARKit shape -> the ICT expression meshes whose offsets are summed. ``tongueOut`` is absent (see :data:`MISSING`).
ARKIT_FROM_ICT: Mapping[str, Tuple[str, ...]] = {a: _ict_names(a) for a in ARKIT_52 if a not in MISSING}
ICT_EXPRESSIONS: Tuple[str, ...] = tuple(sorted({n for names in ARKIT_FROM_ICT.values() for n in names}))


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
