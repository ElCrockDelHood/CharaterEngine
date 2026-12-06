"""Decision 96: production face heads (realistic and stylized) from ICT-FaceKit Light, one shared topology, ARKit
morph targets, GLB writer, and the face-capture contract (MediaPipe -> ARKit weights -> shape keys).

Pure tests run everywhere. The committed contract (``assets/anatomy/face``) is checked here too; the GLBs themselves
live outside the repo (Decision 46) and are hash-checked only when present on this machine."""

import hashlib
import json
import math
import struct
from pathlib import Path

import pytest

from character_engine.domain.assets import face_heads as fh
from character_engine.domain.assets import manifest as mf
from character_engine.domain.assets.landmarks import LANDMARKS
from character_engine.domain.character.templates import load_canonical_bones
from character_engine.domain.rigging import face_capture as fc
from character_engine.domain.rigging.face import ARKIT_52, GAME_FACE_SHAPES
from character_engine.export.morph_glb import read_glb, write_glb
from character_engine.infrastructure.paths import asset

ROOT = Path(__file__).resolve().parents[2]
FACE = ROOT / "assets" / "anatomy" / "face"
GLB_DIR = asset("ICT-FaceKit", "out")


@pytest.fixture(scope="module")
def contract():
    return json.loads((FACE / "FACE_CONTRACT.json").read_text(encoding="utf-8"))


# --- shape mapping -------------------------------------------------------------------------------------------------

def test_arkit_mapping_covers_52_names_one_hand_modelled():
    assert set(fh.ARKIT_FROM_ICT) == set(ARKIT_52) and fh.MISSING == ()
    assert fh.HAND_MODELLED == ("tongueOut",) and "tongueOut" not in fh.ICT_EXPRESSIONS
    assert fh.ARKIT_FROM_ICT["eyeBlinkLeft"] == ("eyeBlink_L",)
    assert fh.ARKIT_FROM_ICT["browInnerUp"] == ("browInnerUp_L", "browInnerUp_R")
    assert fh.ARKIT_FROM_ICT["cheekPuff"] == ("cheekPuff_L", "cheekPuff_R")
    assert fh.ARKIT_FROM_ICT["jawLeft"] == ("jawLeft",) and fh.ARKIT_FROM_ICT["mouthRight"] == ("mouthRight",)
    assert set(GAME_FACE_SHAPES) <= set(fh.ARKIT_FROM_ICT)               # the game set is complete
    assert not set(fh.ICT_EXTRAS) & set(fh.ICT_EXPRESSIONS)


def test_tongue_out_clears_the_teeth_with_the_jaw_open(contract):
    t = contract["shapes"]["hand_modelled"]["tongueOut"]
    assert t["provenance"] == "PLACEHOLDER" and t["sculpted_on"] == "jawOpen"
    c = t["check_with_jawOpen"]
    assert c["dorsum_vertices"] > 100
    assert c["min_height_over_incisor_edge_cm"] >= fh.TONGUE["clearance_cm"] - 0.02     # passes over the incisors
    assert c["tip_ahead_of_incisor_edge_cm"] >= fh.TONGUE["reach_cm"] - 0.02            # and out of the mouth
    before, after = c["half_width_before_after_cm"]
    assert after < before                                                              # constant volume: narrower
    assert c["flipped_triangles"] == 0 and c["moved_outside_gums_and_tongue"] == 0


def test_split_shapes_are_summed_as_offsets():
    neutral = [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0)]
    halves = {"browInnerUp_L": [(0.0, 0.0, 0.1), (1.0, 0.0, 0.0)], "browInnerUp_R": [(0.0, 0.0, 0.2), (1.0, 0.0, 0.3)]}
    shapes = {n: halves.get(n, neutral) for n in fh.ICT_EXPRESSIONS}
    shapes["tongueOut"] = neutral
    shapes.update(halves)
    out = fh.arkit_shapes(neutral, shapes)
    assert out["browInnerUp"] == [(0.0, 0.0, pytest.approx(0.3)), (1.0, 0.0, pytest.approx(0.3))]


# --- frames and the stylize warp -----------------------------------------------------------------------------------

def test_ict_to_canonical_is_a_rotation_to_z_up_minus_y_forward():
    k = 0.01
    assert fh.ict_to_canonical((0, 0, 10), k, (0, 0, 0)) == (0.0, -0.1, 0.0)    # ICT forward +Z -> canonical -Y
    assert fh.ict_to_canonical((0, 10, 0), k, (0, 0, 0)) == (0.0, 0.0, 0.1)     # ICT up +Y -> canonical +Z
    assert fh.ict_to_canonical((10, 0, 0), k, (0, 0, 0)) == (0.1, 0.0, 0.0)     # ICT +X = subject's left = +X


def _frame():
    return fh.WarpFrame(nasion_z=1.70, eye_centres=((0.033, -0.07, 1.68), (-0.033, -0.07, 1.68)), eye_radius=0.014,
                        nose_centre=(0.0, -0.08, 1.65), nose_radius=0.045, mouth_centre=(0.0, -0.09, 1.60),
                        mouth_radius=0.027)


def test_stylize_follows_the_baby_schema_directions():
    f, s = _frame(), fh.STYLIZED
    assert s.eye_scale > 1 and s.nose_scale < 1 and s.mouth_width < 1 and s.forehead > 1 and s.face_width > 1
    lid = (0.033, -0.075, 1.69)                                     # near the left eye: moves away from its centre
    out = fh.stylize_point(lid, f)
    c = (0.033 * s.face_width, -0.07, 1.68)
    assert math.dist(out, c) > math.dist((lid[0] * s.face_width, lid[1], lid[2]), c)
    back = (0.0, 0.10, 1.60)                                         # back of the head, below the nasion: untouched
    assert fh.stylize_point(back, f) == pytest.approx(back)
    top = (0.0, 0.0, 1.80)                                           # crown rises (taller forehead)
    assert fh.stylize_point(top, f)[2] > 1.80
    tip = (0.0, -0.11, 1.65)                                         # nose tip pulled towards the nose centre
    assert math.dist(fh.stylize_point(tip, f), f.nose_centre) < math.dist(tip, f.nose_centre)


def test_runs_and_triangles():
    assert fh.runs([5, 1, 2, 3, 7, 8]) == [[1, 3], [5, 5], [7, 8]]
    assert fh.triangles([[0, 1, 2, 3], [4, 5, 6]]) == [(0, 1, 2), (0, 2, 3), (4, 5, 6)]


def test_rg6_mesh_measures_presence_and_mirror_symmetry():
    neutral = [(0.01, 0, 0), (-0.01, 0, 0), (0, 0, 0.01)]
    left = [(0.012, 0, 0.001), (-0.01, 0, 0), (0, 0, 0.01)]
    right = [(0.01, 0, 0), (-0.012, 0, 0.001), (0, 0, 0.01)]
    mirror = fh.mirror_map(neutral, 0, 2)
    assert mirror == {0: 1, 1: 0, 2: 2}
    r = fh.rg6_mesh(neutral, {"eyeBlinkLeft": left, "eyeBlinkRight": right}, mirror,
                    ("eyeBlinkLeft", "eyeBlinkRight", "tongueOut"))
    assert r["present"] == 2 and r["missing"] == ["tongueOut"]
    assert r["mirror_error"]["eyeBlink"]["max_mm"] == pytest.approx(0.0, abs=1e-9)
    assert r["max_offset_mm"]["eyeBlinkLeft"] == pytest.approx(math.hypot(2, 1), rel=1e-3)


# --- GLB writer ------------------------------------------------------------------------------------------------------

def test_glb_round_trip_with_named_morph_targets():
    verts = [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)]
    moved = [(0.0, 0.0, 0.0), (1.0, -0.5, 0.0), (0.0, 0.0, 1.0)]
    data = write_glb("tri", verts, [(0, 1, 2)], {"jawOpen": moved, "mouthClose": verts}, {"decision": 96})
    assert data == write_glb("tri", verts, [(0, 1, 2)], {"jawOpen": moved, "mouthClose": verts}, {"decision": 96})
    gltf, blob = read_glb(data)
    mesh = gltf["meshes"][0]
    assert mesh["extras"]["targetNames"] == ["jawOpen", "mouthClose"] and mesh["weights"] == [0.0, 0.0]
    prim = mesh["primitives"][0]
    acc = gltf["accessors"][prim["targets"][0]["POSITION"]]
    view = gltf["bufferViews"][acc["bufferView"]]
    offs = struct.unpack_from("<9f", blob, view["byteOffset"])
    assert offs[3:6] == pytest.approx((0.0, 0.0, 0.5))               # canonical -Y 0.5 -> glTF +Z 0.5
    pos = gltf["accessors"][prim["attributes"]["POSITION"]]
    assert pos["count"] == 3 and gltf["accessors"][prim["indices"]]["count"] == 3


# --- capture contract ------------------------------------------------------------------------------------------------

def test_mediapipe_names_are_arkit_minus_tongue_plus_neutral():
    assert len(fc.MEDIAPIPE_BLENDSHAPES) == 52 and fc.MEDIAPIPE_BLENDSHAPES[0] == "_neutral"
    assert set(fc.MEDIAPIPE_BLENDSHAPES) - {"_neutral"} == set(ARKIT_52) - {"tongueOut"}
    assert set(fc.MEDIAPIPE_BLENDSHAPES) - {"_neutral"} == set(fh.ARKIT_FROM_ICT) - {"tongueOut"}   # not capturable


def test_capture_from_mediapipe_validates_and_keys_with_clamping():
    row = [0.0] * len(fc.MEDIAPIPE_BLENDSHAPES)
    row[fc.MEDIAPIPE_BLENDSHAPES.index("jawOpen")] = 1.2
    row[0] = 0.9
    cap = fc.from_mediapipe([0.0, 1 / 30], [row, row], 30.0)
    assert fc.validate(cap) == [] and "_neutral" not in cap["frames"][0]["weights"]
    keys = fc.keyframes(cap, ["jawOpen", "eyeBlinkLeft"])
    assert keys["jawOpen"] == [(0.0, 1.0), (pytest.approx(1 / 30), 1.0)] and set(keys) == {"eyeBlinkLeft", "jawOpen"}
    cov = fc.coverage(cap, ["jawOpen"])
    assert cov["driven"] == ["jawOpen"] and cov["out_of_range_weights"] == 2 and "tongueOut" in cov["never_captured"]
    with pytest.raises(fc.CaptureError):
        fc.from_mediapipe([0.0], [[0.0] * 10], 30.0)


def test_capture_validation_rejects_bad_files():
    bad = {"format": "other", "fps": 0, "frames": [{"t": 1.0, "weights": {"smile": 1}}, {"t": 0.5, "weights": {}}]}
    issues = fc.validate(bad)
    assert any("format" in i for i in issues) and any("fps" in i for i in issues)
    assert any("'smile'" in i for i in issues) and any("non-decreasing" in i for i in issues)
    with pytest.raises(fc.CaptureError):
        fc.keyframes(bad, ARKIT_52)


# --- committed contract and manifests ------------------------------------------------------------------------------

def test_contract_topology_and_regions(contract):
    t = contract["topology"]
    assert t["vertices"] == fh.ICT_VERTICES == 26719 and t["triangles"] > 50000
    assert contract["source"]["licence"] == "MIT" and contract["source"]["commit"] == fh.SOURCE["commit"]
    seen = set()
    for name, rs in contract["regions"].items():
        idx = {i for a, b in rs for i in range(a, b + 1)}
        assert idx and not idx & seen, name
        assert all(fh.ICT_PARTS["face"][0] <= i <= fh.ICT_PARTS["face"][1] for i in idx)
        seen |= idx
    assert set(contract["regions"]) == {"eye_l", "eye_r", "brow_l", "brow_r", "nose", "mouth", "jaw", "cheek_l",
                                        "cheek_r"}
    assert contract["stylize"]["flipped_skin_triangles"] == 0


def test_contract_rg6_and_shapes(contract):
    assert contract["shapes"]["missing"] == []
    assert contract["shapes"]["hand_modelled"]["tongueOut"]["provenance"] == "PLACEHOLDER"
    assert contract["shapes"]["game"] == list(GAME_FACE_SHAPES)
    for style, r in contract["rg6_on_mesh"].items():
        assert r["present"] == 52 and r["missing"] == [], style
        assert min(r["max_offset_mm"].values()) > 1.0, style                  # every shape moves something
        assert all(m["p95_mm"] < 1.0 for m in r["mirror_error"].values()), style


def test_contract_realistic_size_follows_the_sources(contract):
    m = contract["measures"]["realistic"]
    assert m["head_length_m"] == pytest.approx(m["ansur_head_length_m"], rel=0.05)
    assert m["head_breadth_m"] == pytest.approx(m["ansur_head_breadth_m"], rel=0.10)   # surface cut, not calipers


def test_manifests_validate_and_pass_the_game_licence_gate(contract):
    bones, containers = load_canonical_bones()
    nodes = [b["canonical_name"] for b in bones + containers]
    manifests = sorted(FACE.glob("*.manifest.json"))
    assert len(manifests) == 6                     # 2 styles x (game, game LOD1, cinema)
    valid = []
    for p in manifests:
        m = json.loads(p.read_text(encoding="utf-8"))
        rep = mf.validate_manifest(m, nodes)
        assert rep.ok, (p.name, rep.codes())
        assert contract["outputs"][m["file"]]["sha256"] == m["sha256"]
        assert m["licence_terms"]["id"] == "MIT" and m["quality_level"] in ("Q1", "Q3")
        assert {a["landmark"] for a in m["parts"][0]["anchors"]} <= set(LANDMARKS)
        valid.append(rep.manifest)
    assert mf.gate(valid, "game").ok


def test_glbs_on_this_machine_match_the_contract(contract):
    if not GLB_DIR.exists():
        pytest.skip(f"{GLB_DIR} not on this machine (scripts/build_face_heads.py writes it from the ICT download)")
    for name, out in contract["outputs"].items():
        data = (GLB_DIR / name).read_bytes()
        assert hashlib.sha256(data).hexdigest() == out["sha256"], name
        gltf, _ = read_glb(data)
        names = gltf["meshes"][0]["extras"]["targetNames"]
        assert names == (list(GAME_FACE_SHAPES) if "_game" in name else contract["shapes"]["cinema"])


def test_game_lod1_keeps_the_contract(contract):
    lod = contract["game_lod1"]
    assert lod is not None and lod["vertices"] < contract["topology"]["vertices"] // 3 + 1
    assert lod["binding_offset_mm"]["max"] < 1.0                               # LOD surface sits on the full head
    assert lod["flipped_triangles_stylized"] == 0
    assert set(lod["regions"]) == set(contract["regions"])
    for style, r in lod["rg6_on_mesh"].items():
        assert r["present"] == len(GAME_FACE_SHAPES) and r["missing"] == [], style
        assert min(r["max_offset_mm"].values()) > 1.0, style
        assert all(m["p95_mm"] < 1.0 for m in r["mirror_error"].values()), style


def test_binding_reproduces_points_on_the_mesh():
    verts = [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (1.0, 1.0, 0.0)]
    tris = [(0, 1, 2), (1, 3, 2)]
    pts = [(0.25, 0.25, 0.0), (0.75, 0.75, 0.01), (0.5, 0.2, -0.02)]
    b = fh.bind(pts, verts, tris)
    back = fh.apply_binding(b, verts, tris)
    for p, q in zip(pts, back):
        assert q == pytest.approx(p, abs=1e-9)
    moved = fh.apply_binding(b, [(x, y, z + 0.1) for x, y, z in verts], tris)
    assert moved[0][2] == pytest.approx(0.1)
