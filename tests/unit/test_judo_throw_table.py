"""Godot table of the judo thread's throws (Decision 91): phases, root rows, outcomes, built on a stub solve."""

from __future__ import annotations

import pytest

from character_engine.domain.animation import judo_clips as jc
from character_engine.domain.animation import judo_throw_table as T
from character_engine.domain.physics import judo as phys
from character_engine.domain.rigging.hand_poses import _sub, quat_rotate
from character_engine.export.gltf_game import game_skeleton_points


def test_phase_runs_merge_repeated_labels_and_keep_new_ones():
    runs = T.phase_runs(["kumikata"] * 3 + ["kuzushi"] * 2 + ["tsukuri", "tsukuri", "kake", "kake", "osaekomi"])
    assert [(r["name"], r["start"], r["end"]) for r in runs] == [
        ("kumikata", 0, 2), ("kuzushi", 3, 4), ("tsukuri", 5, 6), ("kake", 7, 8), ("osaekomi", 9, 9)]


def test_kuzushi_keys_cover_the_eight_directions():
    assert set(T.KUZUSHI_KEYS.values()) == set(phys.KUZUSHI_DIRECTIONS)
    assert T.KUZUSHI_KEYS["S"] == "forward" and T.KUZUSHI_KEYS["W"] == "back"     # pull brings uke forward
    assert set(T.THROW_KEYS.values()) == set(jc.JUDO_CLIPS)


def _stub_rows(points, clip):
    """Every frame = the throw's first key solved once (no in-betweens, no clearance): fast and enough for the table."""
    s = jc.solve_key(points, clip.keys[0])
    row = {}
    for who, world, pose in (("tori", s.tori, s.tori_pose), ("uke", s.uke, s.uke_pose)):
        rot = jc.pose_rotations(points, pose)
        body = jc.forward_kinematics(points, rot)
        q = jc.Root(*([0.0, 0.0] if who == "tori" else [0.0, jc.UKE_Y]), jc.FACING if who == "uke" else ()).rotation()
        row[who] = {"location": _sub(world["pelvis"][0], quat_rotate(q, body["pelvis"][0])), "rotation_wxyz": q,
                    "bones_wxyz": rot}
    labels = ["kumikata", "kumikata", "kuzushi", "kake", "kake", "osaekomi"]
    return [{"frame": i, "phase": p, "grips": {"tori.arm_l": "sode"}, **row} for i, p in enumerate(labels)]


def test_table_from_a_stub_solve():
    points = game_skeleton_points(pose="tpose")
    t = T.throw_table(points, frame_rows=_stub_rows, only=["o_soto_gari", "seoi_nage"])
    assert t["schema"] == T.SCHEMA and set(t["throws"]) == {"o_soto_gari", "seoi_nage"}
    e = t["throws"]["o_soto_gari"]
    assert e["kuzushi"] == phys.THROWS["o_soto_gari"].kuzushi and e["frames"] == 5
    assert [r["name"] for r in e["phases"]] == ["kumikata", "kuzushi", "kake", "osaekomi"]
    assert e["per_frame"][0]["grips"] == {"tori.arm_l": "sode"}
    assert e["actions"] == {"tori": "o_soto_gari__tori", "uke": "o_soto_gari__uke"}
    uke_pelvis = e["per_frame"][0]["uke"]["probes"]["pelvis"]
    assert uke_pelvis[1] == pytest.approx(jc.UKE_Y, abs=0.02)                    # uke in front of tori, pair frame
    for pull in t["pulls_n_s"]:
        for mode in T.UKEMI_SKILLS:
            ev = e["outcomes"][str(pull)][mode]
            assert ev["schema"] == phys.SCHEMA and ev["throw"] == "o_soto_gari"
    assert e["outcomes"]["60"]["ukemi"]["thrown"] and e["outcomes"]["60"]["no_ukemi"]["ukemi"]["correct"] is False


def test_committed_table_fights_keep_hands_under_the_step_cap():
    """The provisional grip fight never moves a hand more than HAND_STEP_MAX_M in one frame (no 18 cm pops)."""
    import json
    import math
    from pathlib import Path

    path = Path(__file__).resolve().parents[2] / "runtime" / "godot" / "addons" / "character_engine" / "data" / "judo_throws.json"
    table = json.loads(path.read_text(encoding="utf-8"))
    assert table["schema"] == T.SCHEMA and set(table["throws"]) == set(jc.JUDO_CLIPS) - {"kumikata_fight"}
    for fid, e in table["fights"].items():
        pf = e["per_frame"]
        step = max(math.dist(pf[i][w]["probes"][h], pf[i - 1][w]["probes"][h])
                   for i in range(1, len(pf)) for w in ("tori", "uke") for h in ("hand_l", "hand_r"))
        assert step <= T.HAND_STEP_MAX_M + 1e-4, (fid, step)
        assert {r["name"] for r in e["phases"]} <= set(T.FIGHT_PHASES)
    for tid, e in table["throws"].items():
        assert e["min_pull_n_s"] in table["pulls_n_s"], tid               # every throw goes through at some pull
