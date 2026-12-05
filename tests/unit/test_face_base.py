"""Decision 95: neutral base heads, realistic and stylized, with one shared topology so the 52 ARKit shapes sculpted on
one style transfer to the other. Realistic dimensions DERIVED (ANSUR II) / PROVEN (Drillis); stylized ASSUMED; no blend
shapes are generated (they are to be sculpted)."""

import json

import pytest

from character_engine.domain.assets import face_base as fb
from character_engine.domain.assets.proxies import build
from character_engine.domain.character.templates import load_canonical_bones
from character_engine.domain.rigging.face import ARKIT_52


@pytest.fixture(scope="module")
def joints():
    bones, _ = load_canonical_bones()
    return {b["canonical_name"]: (tuple(b["head"].values()), tuple(b["tail"].values())) for b in bones}


@pytest.fixture(scope="module")
def files(joints):
    return build(joints)


@pytest.fixture(scope="module")
def y_head(joints):
    return (joints["FRONTAL"][0][1] + joints["OCCIPITAL"][0][1]) / 2


def _obj(data):
    v, f = [], []
    for line in data.decode("utf-8").splitlines():
        if line.startswith("v "):
            v.append(tuple(float(x) for x in line.split()[1:]))
        elif line.startswith("f "):
            f.append(tuple(int(x) - 1 for x in line.split()[1:]))
    return v, f


def _volume(v, f):
    return sum(v[i][0] * (v[j][1] * v[k][2] - v[j][2] * v[k][1]) + v[i][1] * (v[j][2] * v[k][0] - v[j][0] * v[k][2])
               + v[i][2] * (v[j][0] * v[k][1] - v[j][1] * v[k][0]) for i, j, k in f) / 6


def test_both_styles_share_the_topology(files):
    meshes = {s: _obj(files[f"proxy_face_base_{s}.obj"]) for s in ("realistic", "stylized")}
    (vr, fr), (vs, fs) = meshes["realistic"], meshes["stylized"]
    assert len(vr) == len(vs) == 2 + fb.RINGS * fb.SEGMENTS
    assert fr == fs                                                # same triangles, same order
    assert vr != vs                                                # but a different neutral shape


def test_closed_and_outward(files):
    for s in ("realistic", "stylized"):
        v, f = _obj(files[f"proxy_face_base_{s}.obj"])
        edges = {}
        for a, b, c in f:
            for e in ((a, b), (b, c), (c, a)):
                edges[e] = edges.get(e, 0) + 1
        assert all(edges.get((b, a)) == 1 for a, b in edges)       # every edge shared once, opposite direction
        assert _volume(v, f) > 0


def test_realistic_dimensions_follow_the_sources(y_head):
    v = fb.neutral("realistic", y_head)
    xs, zs = [p[0] for p in v], [p[2] for p in v]
    breadth = fb.ANSUR["headbreadth"] * fb.STATURE_M               # no grid ring sits exactly on the equator
    assert 0.99 * breadth < max(xs) - min(xs) <= breadth
    assert max(zs) == pytest.approx(fb.STATURE_M, abs=1e-9)        # vertex at stature (PROVEN)
    assert min(zs) == pytest.approx(fb.CHIN * fb.STATURE_M, abs=1e-9)
    assert fb.STYLES["realistic"].head_scale == 1.0 and fb.STYLES["realistic"].eye_spacing == 1.0


def test_regions_identical_exclusive_and_populated(files, y_head):
    topo = json.loads(files["FACE_TOPOLOGY.json"])
    assert topo["regions"] == {k: list(v) for k, v in fb.regions(y_head).items()}
    seen = set()
    for name, idx in topo["regions"].items():
        assert idx, name
        assert not seen & set(idx), name
        seen |= set(idx)
    assert topo["vertices"] == 2 + fb.RINGS * fb.SEGMENTS and topo["styles"] == ["realistic", "stylized"]


def test_shape_contract_is_declared_but_not_generated(files):
    topo = json.loads(files["FACE_TOPOLOGY.json"])
    assert topo["shape_names"] == list(ARKIT_52) and len(topo["shape_names"]) == 52
    assert set(topo["game_shapes"]) <= set(ARKIT_52) and len(topo["game_shapes"]) <= 20
    assert "NOT sculpted" in topo["status"]
    for s in ("realistic", "stylized"):                           # one object, no extra shape objects
        objs = [ln for ln in files[f"proxy_face_base_{s}.obj"].decode("utf-8").splitlines() if ln.startswith("o ")]
        assert objs == [f"o proxy_face_base_{s}"]


def test_manifests_state_provenance(files):
    r = json.loads(files["proxy_face_base_realistic.manifest.json"])
    s = json.loads(files["proxy_face_base_stylized.manifest.json"])
    assert r["provenance"] == "ESTIMATE" and s["provenance"] == "ASSUMED"
    assert r["layer"] == s["layer"] == "skin" and r["quality_level"] == s["quality_level"] == "Q0"
    assert "NO blend shapes" in r["note"] and "NO blend shapes" in s["note"]
