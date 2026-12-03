"""Asset manifest contract (Decision 61, in force with the adjustments of Decision 90).

Synthetic manifests only: no real asset, no download. The canonical node names come from the committed
skeleton (208 nodes, AGENTS.md invariant 4), which this test only reads.
"""

import copy
import hashlib
import json
from pathlib import Path

import pytest

from character_engine.domain.anatomy.reference.source import ProvenanceState
from character_engine.domain.assets import (
    fit_tolerances,
    gate,
    template_mismatch,
    validate_manifest,
    verify_sha256,
)
from character_engine.domain.assets import licence as lic
from character_engine.domain.assets import manifest as mf
from character_engine.domain.assets.landmarks import LANDMARKS
from character_engine.domain.character.templates import load_canonical_bones
from character_engine.domain.quality import tolerances as quality

ROOT = Path(__file__).resolve().parents[2]
FILE_BYTES = b"synthetic femur bytes"


@pytest.fixture(scope="module")
def nodes():
    bones, containers = load_canonical_bones()
    names = [b["canonical_name"] for b in bones] + [c["canonical_name"] for c in containers]
    assert len(names) == 208
    return names


def _manifest():
    return {
        "asset_id": "femur_synthetic_v1", "file": "FEMUR.glb",
        "sha256": hashlib.sha256(FILE_BYTES).hexdigest(),
        "layer": "bone",
        "parts": [{"mesh": "Femur", "canonical_bone": "FEMUR", "side": "mirror",
                   "anchors": [{"landmark": "femoral_head_centre", "vertex_or_point": [0.0, 0.0, 0.45]},
                               {"landmark": "femoral_lateral_epicondyle", "vertex_or_point": [0.04, 0.0, 0.0]},
                               {"landmark": "femoral_medial_epicondyle", "vertex_or_point": [-0.04, 0.0, 0.0]}]}],
        "attachments": [{"muscle": "BICEPS_BRACHII", "origin_bone": "SCAPULA", "insertion_bone": "RADIUS"}],
        "source_units": "m", "up": "+Y", "forward": "+Z",
        "licence": "CC BY 4.0", "author": "Synthetic test author", "origin_url": "https://example.org/femur",
        "licence_terms": {"id": "CC-BY-4.0", "commercial_use": True, "attribution_required": True,
                          "share_alike": False, "internal_only": False,
                          "attribution_text": "Synthetic femur, (c) Synthetic test author, CC BY 4.0"},
        "provenance": "USER_INPUT", "quality_level": "Q2",
        "template": {"id": "human_male_adult", "stature_m": 1.8},
    }


def _ligament():
    raw = _manifest()
    raw.update(asset_id="acl_synthetic", layer="ligament",
               attachments=[{"ligament": "KNEE_ACL", "origin_bone": "FEMUR", "insertion_bone": "TIBIA"}])
    raw["parts"][0]["anchors"] = raw["parts"][0]["anchors"][:2]
    return raw


def test_synthetic_example_is_accepted_and_the_contract_is_in_force(nodes):
    report = validate_manifest(_manifest(), nodes)
    assert report.ok, report.issues
    assert report.status == "IN_FORCE"
    m = report.manifest
    assert m.provenance is ProvenanceState.USER_INPUT and m.unit_scale == 1.0
    assert m.quality_level == "Q2" and m.template == "human_male_adult" and m.stature_m == 1.8
    assert m.licence_terms.id == "CC-BY-4.0" and m.licence_terms.shippable
    assert m.parts[0].target_nodes() == ("FEMUR_L", "FEMUR_R")
    assert verify_sha256(m, FILE_BYTES)
    assert not verify_sha256(m, FILE_BYTES + b"tampered")


@pytest.mark.parametrize("value", ["", "…", "...", "unknown", "TBD", None, 4])
def test_rejects_licence_not_read(nodes, value):
    raw = _manifest()
    raw["licence"] = value
    assert "licence_not_read" in validate_manifest(raw, nodes).codes()


def test_rejects_missing_required_fields(nodes):
    raw = _manifest()
    for key in ("licence", "sha256", "licence_terms", "quality_level", "template"):
        del raw[key]
    report = validate_manifest(raw, nodes)
    assert not report.ok and report.manifest is None
    assert {i.path for i in report.issues if i.code == "missing_field"} == {
        "licence", "sha256", "licence_terms", "quality_level", "template"}


@pytest.mark.parametrize("key", ["licnece", "colour", "status"])
def test_rejects_unknown_fields(nodes, key):
    raw = _manifest()
    raw[key] = "x"
    assert "unknown_field" in validate_manifest(raw, nodes).codes()
    raw = _manifest()
    raw["parts"][0][key] = "x"
    assert "unknown_field" in validate_manifest(raw, nodes).codes()


def test_note_is_an_allowed_optional_field(nodes):
    raw = _manifest()
    raw["note"] = "free comment"
    assert validate_manifest(raw, nodes).ok


@pytest.mark.parametrize("sha", ["", "abc", "Z" * 64, hashlib.sha256(b"x").hexdigest().upper()])
def test_rejects_malformed_hash(nodes, sha):
    raw = _manifest()
    raw["sha256"] = sha
    assert "bad_sha256" in validate_manifest(raw, nodes).codes()


@pytest.mark.parametrize("bone, side, code", [
    ("FEMUR_BONE", "mirror", "unknown_bone"),      # not a canonical node
    ("FEMUR", "midline", "unknown_bone"),          # bilateral bone has no midline node
    ("STERNUM", "L", "unknown_bone"),              # midline bone has no _L node
    ("FEMUR_L", "L", "bone_has_side"),             # side goes in 'side', not in the name
])
def test_rejects_unknown_canonical_bone(nodes, bone, side, code):
    raw = _manifest()
    raw["parts"][0].update(canonical_bone=bone, side=side)
    assert code in validate_manifest(raw, nodes).codes()


@pytest.mark.parametrize("bone, side", [("STERNUM", "midline"), ("FEMUR", "L"), ("FEMUR", "R"),
                                        ("ROOT_SKELETON", "midline")])
def test_accepts_every_valid_side(nodes, bone, side):
    raw = _manifest()
    raw["parts"][0].update(canonical_bone=bone, side=side)
    assert validate_manifest(raw, nodes).ok


@pytest.mark.parametrize("n", [0, 1, 2])
def test_rigid_part_needs_three_anchors(nodes, n):
    raw = _manifest()
    raw["parts"][0]["anchors"] = raw["parts"][0]["anchors"][:n]
    assert "too_few_anchors" in validate_manifest(raw, nodes).codes()


def test_rigid_part_rejects_collinear_anchors(nodes):
    raw = _manifest()
    for k, a in enumerate(raw["parts"][0]["anchors"]):
        a["vertex_or_point"] = [0.0, 0.0, 0.1 * k]
    assert "collinear_anchors" in validate_manifest(raw, nodes).codes()


def test_duplicate_or_bad_anchor(nodes):
    raw = _manifest()
    raw["parts"][0]["anchors"][1]["landmark"] = "femoral_head_centre"
    assert "duplicate_anchor" in validate_manifest(raw, nodes).codes()
    raw = _manifest()
    raw["parts"][0]["anchors"][0]["vertex_or_point"] = [0.0, float("nan"), 0.0]
    assert "bad_anchor" in validate_manifest(raw, nodes).codes()


def test_landmarks_come_from_the_closed_list(nodes):
    raw = _manifest()
    raw["parts"][0]["anchors"][1]["landmark"] = "lateral_epicondyle"     # not listed: add it with the asset
    assert "unknown_landmark" in validate_manifest(raw, nodes).codes()
    assert {"femoral_head_centre", "proxy_origin", "proxy_insertion", "proxy_equator"} <= set(LANDMARKS)
    assert all(isinstance(v, str) and v for v in LANDMARKS.values())


def test_muscle_attachments_follow_the_catalogue(nodes):
    raw = _manifest()
    raw["attachments"][0]["insertion_bone"] = "ULNA"
    assert "attachment_mismatch" in validate_manifest(raw, nodes).codes()
    raw["attachments"][0]["muscle"] = "NOT_A_MUSCLE"
    assert "unknown_muscle" in validate_manifest(raw, nodes).codes()
    raw = _manifest()
    raw["layer"], raw["attachments"] = "muscle", []
    assert "missing_attachments" in validate_manifest(raw, nodes).codes()


def test_ligament_names_the_bones_of_both_ends(nodes):
    assert validate_manifest(_ligament(), nodes).ok
    raw = _ligament()
    raw["attachments"] = []
    assert "missing_attachments" in validate_manifest(raw, nodes).codes()
    raw = _ligament()
    raw["attachments"][0]["insertion_bone"] = "SHIN"
    assert "unknown_bone" in validate_manifest(raw, nodes).codes()
    raw = _ligament()
    raw["attachments"][0] = {"ligament": "CORACOACROMIAL", "origin_bone": "SCAPULA", "insertion_bone": "SCAPULA"}
    assert validate_manifest(raw, nodes).ok                         # two points of the same bone are allowed


@pytest.mark.parametrize("terms, code", [
    ({"id": "CC-BY-NC-4.0", "commercial_use": True, "attribution_required": True, "share_alike": False,
      "internal_only": False, "attribution_text": "x by y, CC BY-NC"}, "licence_flags_mismatch"),     # NC is not commercial
    ({"id": "CC-BY-4.0", "commercial_use": True, "attribution_required": True, "share_alike": False,
      "internal_only": False}, "attribution_not_read"),                                            # text missing
    ({"id": "GPL-3.0", "commercial_use": True, "attribution_required": False, "share_alike": True,
      "internal_only": False}, "unknown_licence"),
    ({"id": "proprietary-internal", "commercial_use": True, "attribution_required": False, "share_alike": False,
      "internal_only": True}, "licence_flags_mismatch"),
    ({"id": "CC0-1.0", "commercial_use": "yes", "attribution_required": False, "share_alike": False,
      "internal_only": False}, "bad_licence_terms"),
])
def test_licence_terms_agree_with_the_licence(nodes, terms, code):
    raw = _manifest()
    raw["licence_terms"] = terms
    assert code in validate_manifest(raw, nodes).codes()


def _terms(lid, **kw):
    base = dict(commercial_use=True, attribution_required=False, share_alike=False, internal_only=False)
    base.update(kw)
    return lic.LicenceTerms(lid, **base)


def test_gate_blocks_non_commercial_in_game_and_commercial_builds_and_warns_in_blender():
    assets = [("nc_muscle", _terms("CC-BY-NC-4.0", commercial_use=False, attribution_required=True,
                                   attribution_text="NC muscle, CC BY-NC")),
              ("internal_bone", _terms("proprietary-internal", commercial_use=False, internal_only=True)),
              ("ok_bone", _terms("CC-BY-4.0", attribution_required=True, attribution_text="Bone, CC BY 4.0"))]
    for target in ("game", "commercial"):
        g = lic.licence_gate(assets, target)
        assert not g.ok and {a for a, _ in g.blocked} == {"nc_muscle", "internal_bone"}
    b = lic.licence_gate(assets, "blender")
    assert b.ok and {a for a, _ in b.warnings} == {"nc_muscle", "internal_bone"}
    assert dict(b.attributions) == {"nc_muscle": "NC muscle, CC BY-NC", "ok_bone": "Bone, CC BY 4.0"}
    with pytest.raises(ValueError):
        lic.licence_gate(assets, "web")


def test_gate_over_validated_manifests(nodes):
    raw = _manifest()
    raw["licence_terms"] = {"id": "CC-BY-NC-4.0", "commercial_use": False, "attribution_required": True,
                            "share_alike": False, "internal_only": False, "attribution_text": "x by y, CC BY-NC"}
    m = validate_manifest(raw, nodes).manifest
    assert not gate([m], "game").ok and gate([m], "blender").ok


@pytest.mark.parametrize("key, value, code", [
    ("quality_level", "Q4", "bad_quality_level"), ("quality_level", "high", "bad_quality_level"),
    ("template", {"id": "human_giant", "stature_m": 1.8}, "unknown_template"),
    ("template", {"id": "human_male_adult", "stature_m": 18}, "bad_template"),
    ("template", "human_male_adult", "bad_template"),
])
def test_quality_level_and_template(nodes, key, value, code):
    raw = _manifest()
    raw[key] = value
    assert code in validate_manifest(raw, nodes).codes()


def test_template_mismatch_warns_when_an_adult_asset_meets_a_child(nodes):
    m = validate_manifest(_manifest(), nodes).manifest
    assert template_mismatch(m, "human_male_adult", 1.8) is None
    assert "human_child_5y" in template_mismatch(m, "human_child_5y", 1.10)
    assert "scaled" in template_mismatch(m, "human_male_adult", 1.70)


def test_provenance_per_part_inherits_the_file(nodes):
    raw = _manifest()
    raw["parts"].append(copy.deepcopy(raw["parts"][0]))
    raw["parts"][1].update(mesh="Femur_detail", provenance="ESTIMATE")
    m = validate_manifest(raw, nodes).manifest
    assert m.part_provenance(m.parts[0]) is ProvenanceState.USER_INPUT
    assert m.part_provenance(m.parts[1]) is ProvenanceState.ESTIMATE
    raw["parts"][1]["provenance"] = "MEASURED"
    assert "bad_provenance" in validate_manifest(raw, nodes).codes()


def test_skinned_binding_is_defined_but_not_in_force(nodes):
    raw = _manifest()
    raw.update(layer="skin", binding="skinned", attachments=[])
    raw["parts"][0]["anchors"] = []
    assert "binding_not_in_force" in validate_manifest(raw, nodes).codes()
    raw["layer"] = "bone"
    assert "bad_binding" in validate_manifest(raw, nodes).codes()
    assert mf.SKINNED_IN_FORCE is False and mf.MAX_INFLUENCES == {"game": 4, "cinema": 8}
    good = [{"PELVIS": 0.5, "FEMUR_L": 0.5}]
    five = [{f"B{i}": 0.2 for i in range(5)}]
    assert mf.skin_weight_issues(good, "game") == ()
    assert mf.skin_weight_issues(five, "game") and not mf.skin_weight_issues(five, "cinema")
    assert mf.skin_weight_issues([{"PELVIS": 0.5, "FEMUR_L": 0.4}], "cinema")       # sums to 0.9


def test_soft_rigid_layer_without_anchors_is_still_accepted(nodes):
    raw = _manifest()
    raw.update(layer="skin", attachments=[])
    raw["parts"][0]["anchors"] = []
    assert validate_manifest(raw, nodes).ok                        # rigid-bound skin piece (no weights)


@pytest.mark.parametrize("key, value, code", [
    ("layer", "cartilage", "bad_layer"), ("source_units", "in", "bad_units"),
    ("up", "Y", "bad_axis"), ("forward", "+Y", "bad_axis"),          # +Y up and +Y forward: not perpendicular
    ("file", "../FEMUR.glb", "bad_file"), ("file", "FEMUR.blend", "bad_file"),
    ("asset_id", "Femur v1", "bad_asset_id"), ("provenance", "MEASURED", "bad_provenance"),
    ("parts", [], "no_parts"), ("origin_url", "…", "origin_not_read"), ("author", "", "author_not_read"),
])
def test_rejects_bad_fields(nodes, key, value, code):
    raw = _manifest()
    raw[key] = value
    assert code in validate_manifest(raw, nodes).codes()


@pytest.mark.parametrize("raw", [None, [], "manifest", 3])
def test_non_object_never_raises(nodes, raw):
    assert validate_manifest(raw, nodes).codes() == ("not_an_object",)


def test_validator_does_not_mutate_input(nodes):
    raw = _manifest()
    before = copy.deepcopy(raw)
    validate_manifest(raw, nodes)
    assert raw == before


def test_fit_tolerances_come_from_decision_89():
    t = fit_tolerances()
    assert t["anchor_rms"] is quality.tolerance("AN-1") and t["anchor_rms"].limit == {"rms_mm": 4.0}
    assert t["mirror_symmetry"] is quality.tolerance("AN-3")
    assert not hasattr(mf, "TOLERANCES")                           # no second copy of the numbers


def test_no_committed_asset_blocks_a_game_build(nodes):
    """Every manifest in the repository passes the game licence gate: an NC or internal asset turns CI red."""
    found = sorted((ROOT / "assets").rglob("*.manifest.json"))
    assert found
    manifests = []
    for p in found:
        report = validate_manifest(json.loads(p.read_text(encoding="utf-8")), nodes)
        assert report.ok, (p.name, report.codes())
        manifests.append(report.manifest)
    result = gate(manifests, "game")
    assert result.ok, result.blocked


def test_manifest_folder_is_outside_the_canonical_fingerprint():
    from tests.anatomy.test_contract_fingerprint import ANATOMY_DIR, CONTRACT_FINGERPRINTS
    manifests = ROOT / "assets" / "anatomy" / "manifests"
    assert manifests.is_dir()
    assert ANATOMY_DIR not in manifests.parents
    assert not any("assets" in Path(p).parts for p in CONTRACT_FINGERPRINTS)
