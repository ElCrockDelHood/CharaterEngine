"""Q0 skin-envelope proxies sized from ANSUR II (Decision 94, pure Python, deterministic).

The body surface, the head and the ears have no mesh in the repository (BodyParts3D has no skin). Until a sourced mesh
exists, a coarse envelope is built on the canonical skeleton:

* **dimensions are DERIVED** from ANSUR II (men 1.75-1.85 m, n = 1814, mean ratio to stature, x 1.80 m), recomputed
  by ``scripts/ansur_envelope_ratios.py`` from the CSV kept outside the repository;
* **placement is PLACEHOLDER** where no source fixes it (the antero-posterior centre of each torso section, the height
  of the calf and arm sections along their bone, the ear's antero-posterior position), and says so in each manifest;
* elliptical sections (torso) or round sections (neck, limbs) - a shape **assumption** for Q0, not a measured contour.

Pieces: torso, neck, head (``layer: skin``), and per side thigh, shank, upper arm, forearm and ear. Each one is
rigid-bound to one canonical bone (the skinned binding is not in force, Decision 90). Nothing here changes the canonical
data or the rig; the pieces only read the canonical points.
"""

from __future__ import annotations

import math
from typing import Callable, Dict, List, Mapping, Sequence, Tuple

Vec = Tuple[float, float, float]
Joints = Mapping[str, Tuple[Vec, Vec]]
STATURE_M = 1.80
SEGMENTS = 24

# ANSUR II, men 1.75-1.85 m (n = 1814): mean of measure / stature. DERIVED (scripts/ansur_envelope_ratios.py).
ANSUR_RATIOS: Mapping[str, float] = {
    "crotchheight": 0.4835, "buttockheight": 0.5072, "hipbreadth": 0.1959, "buttockdepth": 0.1386,
    "waistheightomphalion": 0.6034, "waistbreadth": 0.1846, "waistdepth": 0.1341,
    "chestheight": 0.7360, "chestbreadth": 0.1633, "chestdepth": 0.1431, "axillaheight": 0.7583,
    "suprasternaleheight": 0.8202, "neckcircumferencebase": 0.2446, "neckcircumference": 0.2233,
    "headlength": 0.1121, "headbreadth": 0.0862, "tragiontopofhead": 0.0736,
    "earlength": 0.0360, "earbreadth": 0.0202, "earprotrusion": 0.0129,
    "thighcircumference": 0.3531, "lowerthighcircumference": 0.2310, "calfcircumference": 0.2212,
    "anklecircumference": 0.1296, "lateralmalleolusheight": 0.0415,
    "bicepscircumferenceflexed": 0.2016, "forearmcircumferenceflexed": 0.1748, "wristcircumference": 0.0994,
}
CHIN_RATIO = 0.87                  # Drillis & Contini (1966), PROVEN; the canonical chin (MANDIBLE tail, Decision 78)
TORSO_CENTRE_FRONT_OF_SPINE_M = 0.04   # PLACEHOLDER: torso section centre in front of the vertebral body
NECK_CENTRE_FRONT_OF_SPINE_M = 0.015   # PLACEHOLDER


def m(key: str) -> float:
    """An ANSUR measure in metres at the canonical stature."""
    return ANSUR_RATIOS[key] * STATURE_M


def radius(circumference_key: str) -> float:
    return m(circumference_key) / (2.0 * math.pi)


def ellipse_perimeter(a: float, b: float) -> float:
    """Ramanujan's approximation (semi-axes a, b)."""
    h = ((a - b) / (a + b)) ** 2
    return math.pi * (a + b) * (1 + 3 * h / (10 + math.sqrt(4 - 3 * h)))


# ------------------------------------------------------------------------------------------------ meshes

def loft(sections: Sequence[Tuple[Vec, float, float]], segments: int = SEGMENTS):
    """Closed surface through horizontal ellipses (centre, half-width x, half-depth y), bottom to top."""
    verts: List[Vec] = [sections[0][0]]
    for c, ax, ay in sections:
        for j in range(segments):
            ang = 2.0 * math.pi * j / segments
            verts.append((c[0] + ax * math.cos(ang), c[1] + ay * math.sin(ang), c[2]))
    verts.append(sections[-1][0])
    faces: List[Tuple[int, int, int]] = []
    last = len(verts) - 1
    for j in range(segments):
        faces.append((0, 1 + (j + 1) % segments, 1 + j))
    for i in range(len(sections) - 1):
        r0, r1 = 1 + i * segments, 1 + (i + 1) * segments
        for j in range(segments):
            j1 = (j + 1) % segments
            faces.append((r0 + j, r0 + j1, r1 + j1))
            faces.append((r0 + j, r1 + j1, r1 + j))
    base = 1 + (len(sections) - 1) * segments
    for j in range(segments):
        faces.append((base + j, base + (j + 1) % segments, last))
    return verts, faces


def ellipsoid(centre: Vec, ax: float, ay: float, az: float, rings: int = 12):
    """Ellipsoid as a loft of horizontal ellipses (semi-axes ax, ay, az)."""
    sections = []
    for i in range(1, rings):
        u = -1.0 + 2.0 * i / rings
        k = math.sqrt(max(0.0, 1.0 - u * u))
        sections.append(((centre[0], centre[1], centre[2] + u * az), ax * k, ay * k))
    bottom = ((centre[0], centre[1], centre[2] - az), 0.0, 0.0)
    top = ((centre[0], centre[1], centre[2] + az), 0.0, 0.0)
    verts, faces = loft(sections)
    verts[0], verts[-1] = bottom[0], top[0]
    return verts, faces


def limb(joints: Joints, bone: str, profile: Sequence[Tuple[float, float]], tube: Callable):
    """Round tube along a canonical bone; ``profile`` = (t along the bone, radius) pairs, linearly interpolated."""
    head, tail = joints[bone]
    t0, t1 = profile[0][0], profile[-1][0]
    a = tuple(head[i] + (tail[i] - head[i]) * t0 for i in range(3))
    b = tuple(head[i] + (tail[i] - head[i]) * t1 for i in range(3))

    def r(s: float) -> float:
        t = t0 + s * (t1 - t0)
        for (ta, ra), (tb, rb) in zip(profile, profile[1:]):
            if ta <= t <= tb:
                return ra + (rb - ra) * (t - ta) / (tb - ta)
        return profile[-1][1]
    verts, faces = tube(a, b, r)
    return verts, faces, a, b


def spine_y(joints: Joints, z: float) -> float:
    """Antero-posterior position of the vertebral bodies at height z (interpolated on the canonical spine)."""
    pts = sorted((joints[n][0][2], joints[n][0][1]) for n in joints
                 if n.startswith(("CERVICAL_", "THORACIC_", "LUMBAR_")) or n == "SACRUM")
    if z <= pts[0][0]:
        return pts[0][1]
    for (za, ya), (zb, yb) in zip(pts, pts[1:]):
        if za <= z <= zb:
            return ya + (yb - ya) * (z - za) / (zb - za)
    return pts[-1][1]


def sternum_y(joints: Joints, z: float):
    """Antero-posterior position of the canonical sternum at height z, or None outside its span."""
    (_, yh, zh), (_, yt, zt) = joints["STERNUM"]
    lo, hi = min(zh, zt), max(zh, zt)
    if not lo <= z <= hi:
        return None
    return yt + (yh - yt) * (z - zt) / (zh - zt)


def torso_centre_y(joints: Joints, z: float) -> float:
    """Section centre: midway between the canonical sternum and the vertebral bodies where the sternum exists
    (PLACEHOLDER rule on canonical points), else a fixed distance in front of the vertebral bodies (PLACEHOLDER)."""
    front = sternum_y(joints, z)
    if front is None:
        return spine_y(joints, z) - TORSO_CENTRE_FRONT_OF_SPINE_M
    return (front + spine_y(joints, z)) / 2


def torso_sections(joints: Joints) -> List[Tuple[Vec, float, float]]:
    rows = [("crotchheight", "hipbreadth", "buttockdepth"), ("buttockheight", "hipbreadth", "buttockdepth"),
            ("waistheightomphalion", "waistbreadth", "waistdepth"), ("chestheight", "chestbreadth", "chestdepth"),
            ("axillaheight", "chestbreadth", "chestdepth")]     # axilla: chest dimensions (PLACEHOLDER, no ANSUR breadth)
    out = []
    for hz, br, dp in rows:
        z = m(hz)
        out.append(((0.0, torso_centre_y(joints, z), z), m(br) / 2, m(dp) / 2))
    z = m("suprasternaleheight")
    r = radius("neckcircumferencebase")
    out.append(((0.0, spine_y(joints, z) - NECK_CENTRE_FRONT_OF_SPINE_M, z), r, r))
    return out


def pieces(joints: Joints, tube: Callable) -> List[Dict[str, object]]:
    """Every envelope piece: name, canonical bone, side, mesh, anchor points, provenance and note."""
    out: List[Dict[str, object]] = []

    def add(aid, name, bone, side, mesh, a, b, eq, note):
        out.append({"asset_id": aid, "name": name, "bone": bone, "side": side, "verts": mesh[0], "faces": mesh[1],
                    "origin": a, "insertion": b, "equator": eq, "provenance": "ESTIMATE", "note": note})

    sec = torso_sections(joints)
    add("proxy_skin_torso", "Skin envelope, torso", "SACRUM", "midline", loft(sec), sec[0][0], sec[-1][0],
        (sec[3][0][0] + sec[3][1], sec[3][0][1], sec[3][0][2]),
        "ANSUR II breadths and depths at crotch, buttock, waist and chest heights, chest dimensions again at axilla "
        "height (PLACEHOLDER), neck-base circumference at suprasternale (DERIVED); elliptical sections (shape "
        "assumption); section centre midway between sternum and vertebral bodies, or "
        f"{TORSO_CENTRE_FRONT_OF_SPINE_M} m in front of the vertebral bodies below the sternum (PLACEHOLDER); "
        "no shoulders at Q0")

    z0, z1 = m("suprasternaleheight"), CHIN_RATIO * STATURE_M
    rb, rt = radius("neckcircumferencebase"), radius("neckcircumference")
    neck = [((0.0, spine_y(joints, z) - NECK_CENTRE_FRONT_OF_SPINE_M, z), r, r)
            for z, r in ((z0, rb), ((z0 + z1) / 2, (rb + rt) / 2), (z1, rt))]
    add("proxy_skin_neck", "Skin envelope, neck", "CERVICAL_4", "midline", loft(neck), neck[0][0], neck[-1][0],
        (neck[1][0][0] + neck[1][1], neck[1][0][1], neck[1][0][2]),
        "ANSUR II neck-base and neck circumferences (DERIVED) from suprasternale to the chin (0.87 H, PROVEN); round "
        f"sections; centre {NECK_CENTRE_FRONT_OF_SPINE_M} m in front of the cervical bodies (PLACEHOLDER)")

    chin, vertex = CHIN_RATIO * STATURE_M, STATURE_M
    y_head = (joints["FRONTAL"][0][1] + joints["OCCIPITAL"][0][1]) / 2
    hc = (0.0, y_head, (chin + vertex) / 2)
    hx, hy, hz = m("headbreadth") / 2, m("headlength") / 2, (vertex - chin) / 2
    add("proxy_skin_head", "Skin envelope, head (cranial vault)", "CRANIUM", "midline", ellipsoid(hc, hx, hy, hz),
        (0.0, y_head, chin), (0.0, y_head, vertex), (hx, y_head, hc[2]),
        "ANSUR II head length and breadth (DERIVED); height from the chin (0.87 H) to the vertex (1.80 m), PROVEN; "
        "ellipsoid (shape assumption); centred between FRONTAL and OCCIPITAL (A30, ESTIMATE); the face (nose, chin) "
        "is not covered at Q0: it waits for a face mesh (proposal in docs/architecture/MODELING_INVENTORY.md)")

    for side, sign in (("L", 1.0), ("R", -1.0)):
        s = side.lower()
        femur_head, femur_tail = joints[f"FEMUR_{side}"]
        t_crotch = (femur_head[2] - m("crotchheight")) / (femur_head[2] - femur_tail[2])
        thigh = limb(joints, f"FEMUR_{side}", [(max(0.0, t_crotch), radius("thighcircumference")),
                                               (0.9, radius("lowerthighcircumference")),
                                               (1.0, radius("lowerthighcircumference"))], tube)
        add(f"proxy_skin_thigh_{s}", "Skin envelope, thigh", "FEMUR", side, thigh[:2], thigh[2], thigh[3],
            _side_point(thigh[2], thigh[3], radius("thighcircumference"), sign),
            "ANSUR II thigh circumference at crotch height and lower-thigh circumference (DERIVED); round sections on "
            "the femur axis; lower-thigh section at t = 0.9 (PLACEHOLDER)")
        tib_head, tib_tail = joints[f"TIBIA_{side}"]
        t_ankle = (tib_head[2] - m("lateralmalleolusheight")) / (tib_head[2] - tib_tail[2])
        shank = limb(joints, f"TIBIA_{side}", [(0.0, radius("lowerthighcircumference")),
                                               (0.3, radius("calfcircumference")),
                                               (min(1.0, t_ankle), radius("anklecircumference"))], tube)
        add(f"proxy_skin_shank_{s}", "Skin envelope, lower leg", "TIBIA", side, shank[:2], shank[2], shank[3],
            _side_point(shank[2], shank[3], radius("calfcircumference"), sign),
            "ANSUR II calf and ankle circumferences (DERIVED), ankle at lateral-malleolus height; calf section at "
            "t = 0.3 of the tibia (PLACEHOLDER); round sections")
        arm = limb(joints, f"HUMERUS_{side}", [(0.0, radius("bicepscircumferenceflexed")),
                                               (0.5, radius("bicepscircumferenceflexed")),
                                               (1.0, radius("forearmcircumferenceflexed"))], tube)
        add(f"proxy_skin_upperarm_{s}", "Skin envelope, upper arm", "HUMERUS", side, arm[:2], arm[2], arm[3],
            _side_point(arm[2], arm[3], radius("bicepscircumferenceflexed"), sign),
            "ANSUR II biceps circumference, measured flexed: larger than a relaxed arm (DERIVED, overestimate); "
            "round sections")
        fore = limb(joints, f"RADIUS_{side}", [(0.0, radius("forearmcircumferenceflexed")),
                                               (0.25, radius("forearmcircumferenceflexed")),
                                               (1.0, radius("wristcircumference"))], tube)
        add(f"proxy_skin_forearm_{s}", "Skin envelope, forearm", "RADIUS", side, fore[:2], fore[2], fore[3],
            _side_point(fore[2], fore[3], radius("forearmcircumferenceflexed"), sign),
            "ANSUR II forearm (flexed) and wrist circumferences (DERIVED); forearm section at t = 0.25 (PLACEHOLDER)")
        ec = (sign * (hx + m("earprotrusion") / 2), y_head, STATURE_M - m("tragiontopofhead"))
        ex, ey, ez = m("earprotrusion") / 2, m("earbreadth") / 2, m("earlength") / 2
        add(f"proxy_skin_ear_{s}", "External ear (auricle)", "TEMPORAL", side, ellipsoid(ec, ex, ey, ez, rings=8),
            (ec[0], ec[1], ec[2] - ez), (ec[0], ec[1], ec[2] + ez), (ec[0] + sign * ex, ec[1], ec[2]),
            "ANSUR II ear length, breadth and protrusion, at tragion height (DERIVED); on the head envelope's side; "
            "antero-posterior position at the head centre (PLACEHOLDER); ellipsoid; skin and cartilage in one piece")
    return out


def _side_point(a: Vec, b: Vec, r: float, sign: float) -> Vec:
    mid = tuple((a[i] + b[i]) / 2 for i in range(3))
    return (mid[0] + sign * r, mid[1], mid[2])
