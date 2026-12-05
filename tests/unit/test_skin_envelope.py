"""Decision 94: Q0 skin-envelope proxies sized from ANSUR II, plus the patellar ligament, quadriceps tendon and
iliotibial band. Dimensions DERIVED, placement PLACEHOLDER where no source fixes it; nothing canonical changes."""

import json
import math

import pytest

from character_engine.domain.assets import envelope as ev
from character_engine.domain.assets.proxies import build, tube
from character_engine.domain.character.templates import load_canonical_bones
from character_engine.domain.tissue.muscles import MUSCLES


@pytest.fixture(scope="module")
def joints():
    bones, _ = load_canonical_bones()
    return {b["canonical_name"]: (tuple(b["head"].values()), tuple(b["tail"].values())) for b in bones}


@pytest.fixture(scope="module")
def files(joints):
    return build(joints)


def _obj(data):
    v, f = [], []
    for line in data.decode("utf-8").splitlines():
        if line.startswith("v "):
            v.append(tuple(float(x) for x in line.split()[1:]))
        elif line.startswith("f "):
            f.append(tuple(int(x) - 1 for x in line.split()[1:]))
    return v, f


def _volume(v, f):
    return sum(sum(a * b for a, b in zip(v[i], (v[j][1] * v[k][2] - v[j][2] * v[k][1],
                                                v[j][2] * v[k][0] - v[j][0] * v[k][2],
                                                v[j][0] * v[k][1] - v[j][1] * v[k][0]))) for i, j, k in f) / 6


def _inside_torso(p, sections):
    if not sections[0][0][2] <= p[2] <= sections[-1][0][2]:
        return None
    for (c0, a0, b0), (c1, a1, b1) in zip(sections, sections[1:]):
        if c0[2] <= p[2] <= c1[2]:
            t = (p[2] - c0[2]) / (c1[2] - c0[2])
            cy, a, b = c0[1] + (c1[1] - c0[1]) * t, a0 + (a1 - a0) * t, b0 + (b1 - b0) * t
            return (p[0] / a) ** 2 + ((p[1] - cy) / b) ** 2 <= 1.0


def test_torso_sections_carry_the_ansur_dimensions(joints):
    sec = ev.torso_sections(joints)
    z = [s[0][2] for s in sec]
    assert z == sorted(z) and z[0] == pytest.approx(0.4835 * 1.8) and z[-1] == pytest.approx(0.8202 * 1.8)
    waist = next(s for s in sec if s[0][2] == pytest.approx(0.6034 * 1.8))
    assert 2 * waist[1] == pytest.approx(0.1846 * 1.8) and 2 * waist[2] == pytest.approx(0.1341 * 1.8)
    assert 2 * math.pi * sec[-1][1] == pytest.approx(0.2446 * 1.8)            # neck base circumference
    # the elliptical waist (shape assumption) lands within 20 % of the ANSUR waist circumference it does not use
    assert ev.ellipse_perimeter(waist[1], waist[2]) == pytest.approx(1.0861, rel=0.20)


def test_the_trunk_skeleton_is_inside_the_torso(joints):
    sec = ev.torso_sections(joints)
    checked, outside = 0, []
    for n, (h, t) in joints.items():
        if n.startswith(("THORACIC", "LUMBAR", "STERNUM", "SACRUM", "RIB_", "COXAL", "CERVICAL_7")):
            for p in (h, t):
                r = _inside_torso(p, sec)
                if r is None:
                    continue
                checked += 1
                if not r:
                    outside.append(n)
    assert checked >= 70 and not outside, outside


def test_the_cranial_vault_is_inside_the_head_and_the_face_is_left_to_the_face_mesh(joints):
    y = (joints["FRONTAL"][0][1] + joints["OCCIPITAL"][0][1]) / 2
    zc, ax, ay, az = (1.566 + 1.8) / 2, ev.m("headbreadth") / 2, ev.m("headlength") / 2, (1.8 - 1.566) / 2
    outside = set()
    for n in ("FRONTAL", "PARIETAL_L", "PARIETAL_R", "TEMPORAL_L", "TEMPORAL_R", "OCCIPITAL", "SPHENOID", "ETHMOID",
              "MAXILLA_L", "ZYGOMATIC_L", "LACRIMAL_L", "PALATINE_L", "VOMER", "NASAL_L", "MANDIBLE"):
        for p in joints[n]:
            if (p[0] / ax) ** 2 + ((p[1] - y) / ay) ** 2 + ((p[2] - zc) / az) ** 2 > 1.0001:
                outside.add(n)
    # the vault ellipsoid leaves out the nose, the chin and the FRONTAL tail set at the vertex height (known, Q0)
    assert outside == {"FRONTAL", "NASAL_L", "MANDIBLE"}, outside


def test_ears_sit_on_the_side_of_the_head_at_tragion_height(files):
    for s, sign in (("l", 1), ("r", -1)):
        v, _ = _obj(files[f"proxy_skin_ear_{s}.obj"])
        zs, xs = [p[2] for p in v], [p[0] * sign for p in v]
        assert (min(zs) + max(zs)) / 2 == pytest.approx(1.8 - 0.0736 * 1.8, abs=1e-6)
        assert max(zs) - min(zs) == pytest.approx(0.0360 * 1.8, rel=1e-6)
        assert min(xs) == pytest.approx(0.0862 * 1.8 / 2, abs=1e-6)           # touches the head envelope


def test_limbs_follow_their_bone_with_ansur_circumferences(files, joints):
    v, _ = _obj(files["proxy_skin_thigh_l.obj"])
    fh, ft = joints["FEMUR_L"]
    t = (fh[2] - 0.4835 * 1.8) / (fh[2] - ft[2])
    assert v[0] == pytest.approx(tuple(fh[i] + (ft[i] - fh[i]) * t for i in range(3)), abs=1e-6)
    assert ev.radius("thighcircumference") == pytest.approx(0.3531 * 1.8 / (2 * math.pi))
    _, _, a, b = ev.limb(joints, "TIBIA_L", [(0.0, 0.05), (1.0, 0.03)], tube)
    assert a == pytest.approx(joints["TIBIA_L"][0]) and b == pytest.approx(joints["TIBIA_L"][1])


def test_every_new_piece_is_closed_and_outward(files):
    new = [n for n in files if n.endswith(".obj") and (n.startswith("proxy_skin_") or n.startswith(
        ("proxy_patellar", "proxy_quadriceps", "proxy_iliotibial")))]
    assert len(new) == 19
    for n in new:
        v, f = _obj(files[n])
        assert all(math.isfinite(c) for p in v for c in p) and _volume(v, f) > 0, n


def test_quadriceps_tendon_names_the_catalogue_muscle(files):
    m = json.loads(files["proxy_quadriceps_tendon_l.manifest.json"])
    spec = MUSCLES["QUADRICEPS_L"]
    assert m["attachments"] == [{"muscle": "QUADRICEPS", "origin_bone": spec.origin_bone[:-2],
                                 "insertion_bone": spec.insertion_bone[:-2]}]
    lig = json.loads(files["proxy_patellar_ligament_l.manifest.json"])
    assert lig["attachments"] == [{"ligament": "PATELLAR_LIGAMENT", "origin_bone": "PATELLA", "insertion_bone": "TIBIA"}]


def test_every_skin_manifest_states_its_sources(files):
    for n in files:
        if n.startswith("proxy_skin_") and n.endswith(".manifest.json"):
            m = json.loads(files[n])
            assert "ANSUR II" in m["note"] and m["quality_level"] == "Q0" and m["licence_terms"]["id"] == "project-generated"
