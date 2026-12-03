"""Judo footwork for the Q0 slice (Decision 91): clip set, root motion, planted feet, MO-2, hand-off, planner, bake."""

from __future__ import annotations

import hashlib
import json
import math
import struct
from pathlib import Path

import pytest

from character_engine.domain.animation import judo_clips as jc
from character_engine.domain.animation import judo_locomotion as L
from character_engine.domain.quality.tolerances import tolerance
from character_engine.domain.rigging import GAME_BONES
from character_engine.export.gltf_game import game_skeleton_points

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "runtime" / "godot" / "addons" / "character_engine" / "data"
GAME_NAMES = {g.name for g in GAME_BONES}


@pytest.fixture(scope="module")
def points():
    return game_skeleton_points(pose="tpose")


@pytest.fixture(scope="module")
def solved(points):
    st = L.stance(points)
    return {cid: L.solve_clip(points, c, st) for cid, c in L.LOCO_CLIPS.items()}


def test_clip_set_is_the_owner_set():
    assert set(L.LOCO_CLIPS) == {"jigotai_idle", "tsugi_fwd", "tsugi_back", "tsugi_left", "tsugi_right",
                                 "turn_l45", "turn_r45", "turn_l90", "turn_r90", "ayumi_fwd",
                                 "grip_close", "grip_hold", "grip_open", "tsugi_fwd_half", "tsugi_back_half",
                                 "tsugi_left_half", "tsugi_right_half", "turn_l22", "turn_r22"}
    assert L.STRIDE_M == 0.20 and L.STEP_FRAMES / L.FPS == 0.5          # owner 2026-11-26
    assert L.PROVENANCE.value == "assumed"
    for cid in ("tsugi_fwd", "tsugi_back", "tsugi_left", "tsugi_right"):
        c = L.LOCO_CLIPS[cid]
        assert c.frames == L.STEP_FRAMES and math.hypot(*c.delta[:2]) == pytest.approx(L.STRIDE_M)
        h = L.LOCO_CLIPS[cid + "_half"]
        assert math.hypot(*h.delta[:2]) == pytest.approx(L.STRIDE_M / 2) and h.frames < c.frames
        assert [s.side for s in c.steps] in (["l", "r"], ["r", "l"])     # tsugi-ashi: the feet never cross
    assert {L.LOCO_CLIPS[c].delta[2] for c in ("turn_l45", "turn_r45", "turn_l90", "turn_r90")} == {45, -45, 90, -90}


def test_every_clip_starts_and_ends_in_the_stance_at_its_root_motion(solved):
    first = solved["jigotai_idle"][0]
    for cid, frames in solved.items():
        c = L.LOCO_CLIPS[cid]
        assert frames[0].root == pytest.approx((0.0, 0.0, 0.0), abs=1e-9), cid
        assert frames[-1].root == pytest.approx(c.delta, abs=1e-9), cid
        for a, b in ((frames[0], first), (frames[-1], first)):        # same pose, only moved by the root
            for bone in ("pelvis", "thigh_l", "calf_l", "foot_r", "upperarm_l"):
                assert b.bones_wxyz[bone] == pytest.approx(a.bones_wxyz[bone], abs=1e-6) or \
                    tuple(-x for x in b.bones_wxyz[bone]) == pytest.approx(a.bones_wxyz[bone], abs=1e-6), (cid, bone)


def test_feet_reach_their_spots_and_planted_feet_do_not_move(solved):
    for cid, frames in solved.items():
        assert max(f.ik_miss_m for f in frames) < 1e-4, cid
        for side in L.SIDES:
            for a, b in zip(frames, frames[1:]):
                if a.planted[side] and b.planted[side]:
                    assert math.dist(a.world[f"calf_{side}"][1], b.world[f"calf_{side}"][1]) < 1e-6, (cid, side, b.frame)


def test_batch_qa_foot_slide_passes_and_mo2_game(points, solved):
    mo2 = tolerance("MO-2", "game").limit["abs_m"]
    for cid, frames in solved.items():
        q = L.clip_quality(points, frames)
        assert q["slide_mean_m_s"] is not None and q["slide_mean_m_s"] < q["slide_fail_m_s"], cid
        assert abs(q["sole_median_m"]) <= mo2 and q["sole_abs_p95_m"] <= mo2, cid
        assert q["mo3"].startswith("NOT_MEASURED")


def test_swinging_foot_only_travels_above_contact_height(points, solved):
    rest = L.rest_probes(points)
    for cid, frames in solved.items():
        for side in L.SIDES:
            names = L.FOOT_POINTS[side.upper()]
            for a, b in zip(frames, frames[1:]):
                moved = max(math.hypot(L.probe(b.world, n)[0] - L.probe(a.world, n)[0],
                                       L.probe(b.world, n)[1] - L.probe(a.world, n)[1]) for n in names)
                low = min(min(L.probe(f.world, n)[2] - rest[n][2] for n in names) for f in (a, b))
                if moved > 1e-6:
                    assert low > 0.03, (cid, side, b.frame)


def test_handoff_is_the_throws_frame0(points):
    err = L.handoff_error(points)
    assert err["worst_m"] < 0.01                     # legs, feet and pelvis of tori at the throws' first key
    assert err["uke_distance_m"] == pytest.approx(L.ENGAGE_DISTANCE_M) and abs(err["uke_yaw_deg"]) == pytest.approx(180.0)
    assert L.stance(points).pose == dict(jc.STAND)    # follows the judo thread's stance, never a copy


@pytest.mark.parametrize("sid", sorted(L.SCENARIOS))
def test_settle_scenarios_end_engaged_with_a_small_residual(sid):
    r = L.settle(dict(L.SCENARIOS[sid]))
    assert r["engaged"] and r["frame"] < 600, r
    res = r["handoff"]["residual"]
    assert math.hypot(res["dx"], res["dy"]) <= math.hypot(L.ENGAGE_TOL_M, L.ENGAGE_TOL_M)
    assert abs(res["dyaw"]) <= L.ENGAGE_BEARING_DEG
    assert r["handoff"]["position_id"] == L.POSITION_ID and r["handoff"]["schema"] == "ce-judo-engage/1"


def test_planner_turns_first_then_approaches():
    assert L.plan((0, 0, 0), (0, 3, 0)) in ("turn_l90", "turn_r90")      # behind
    assert L.plan((0, 0, 0), (2, -2, 0)) == "turn_l45"                     # ahead-left at 45 deg
    assert L.plan((0, 0, 0), (0, -3, 0)) == "ayumi_fwd"
    assert L.plan((0, 0, 0), (0, -1.1, 0)) == "tsugi_fwd"
    assert L.plan((0, 0, 0), (0, -0.5, 0)) == "tsugi_back"
    assert L.plan((0, 0, 0), (0.25, -0.78, 0)) == "tsugi_left"
    assert L.plan((0, 0, 0), (0, -0.8, 0)) == "jigotai_idle"


def _glb_json(path: Path) -> dict:
    data = path.read_bytes()
    n = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:20 + n])


def _same(a, b, tol=1e-5):
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k], tol) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_same(x, y, tol) for x, y in zip(a, b))
    if isinstance(a, bool) or isinstance(b, bool) or not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return a == b
    return abs(a - b) <= tol


def test_committed_table_is_in_sync(points):
    committed = json.loads((DATA / "judo_locomotion.json").read_text(encoding="utf-8"))
    current = json.loads(json.dumps(L.clip_table(points)))
    assert _same(committed, current), "run scripts/bake_judo_locomotion.py"


def test_committed_blender_bake_matches_the_table():
    glb = DATA / "judo_locomotion.glb"
    assert glb.exists(), "run scripts/bake_judo_locomotion.py (Blender 3.6)"
    doc = _glb_json(glb)
    sha = hashlib.sha256((DATA / "judo_locomotion.json").read_bytes()).hexdigest()
    shas = [n["extras"]["ce_clips_spec_sha256"] for n in doc["nodes"] if "ce_clips_spec_sha256" in n.get("extras", {})]
    assert shas == [sha], "judo_locomotion.glb is stale: re-bake with scripts/bake_judo_locomotion.py"
    assert len(doc["skins"]) == 1 and len(doc["skins"][0]["joints"]) == 66
    acc = doc["accessors"]
    anims = {a["name"]: a for a in doc["animations"]}
    assert set(anims) == set(L.LOCO_CLIPS)
    for cid, anim in anims.items():
        bones = {doc["nodes"][c["target"]["node"]]["name"] for c in anim["channels"]
                 if c["target"]["path"] == "rotation" and doc["nodes"][c["target"]["node"]]["name"] in GAME_NAMES}
        assert {"thigh_l", "calf_r", "foot_l"} <= bones, cid
        t_end = max(acc[s["input"]]["max"][0] for s in anim["samplers"])
        assert t_end * 60 == pytest.approx(L.LOCO_CLIPS[cid].frames, abs=1e-3), cid


def test_grip_clips_close_and_open_the_hands(points, solved):
    fist = solved["grip_hold"][0].bones_wxyz
    idle = solved["jigotai_idle"][0].bones_wxyz
    fingers = [b for b in fist if b.startswith(("index_", "middle_", "thumb_"))]
    assert fingers and all(b not in idle for b in fingers)                 # open hands carry no finger rotation
    assert solved["grip_close"][0].bones_wxyz.keys() == idle.keys()        # starts open
    assert solved["grip_close"][-1].bones_wxyz[fingers[0]] == pytest.approx(fist[fingers[0]])
    assert solved["grip_open"][-1].bones_wxyz.keys() == idle.keys()         # ends open again
    assert L.GRIP_HAND_POSE == getattr(jc, "GRIP_HAND_POSE", "fist")


def test_locomotion_follows_a_lower_wider_stand(points, monkeypatch):
    """The stance comes from the judo thread's STAND at run time: a lower, wider jigotai re-solves cleanly."""
    v = jc.v
    low = dict(jc.STAND)
    low.update({"thigh_l": v(0.40, 0.50, -1), "calf_l": v(-0.40, 0, -1), "thigh_r": v(0.40, -0.50, -1),
                "calf_r": v(-0.40, 0, -1)})
    monkeypatch.setattr(jc, "STAND", low)
    st = L.stance(points)
    assert st.pelvis_z < 0.90 and st.spots["l"].x > 0.20                  # lower centre, wider feet, from STAND
    for cid in ("tsugi_fwd", "tsugi_left", "turn_l90", "ayumi_fwd"):
        frames = L.solve_clip(points, L.LOCO_CLIPS[cid], st)
        q = L.clip_quality(points, frames)
        assert q["ik_miss_max_m"] < 1e-4 and q["slide_mean_m_s"] < 1e-6, cid
        assert frames[-1].root == pytest.approx(L.LOCO_CLIPS[cid].delta, abs=1e-9)
