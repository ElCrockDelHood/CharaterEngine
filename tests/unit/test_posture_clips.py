"""Postures, posture transitions and rest gestures (HARMONIC-001 F4, judo spec P2; Decision 98 amendment 3)."""

from __future__ import annotations

import hashlib
import json
import math
import struct
from collections import Counter
from pathlib import Path

import pytest

from character_engine.domain.animation import posture_clips as pc
from character_engine.export.gltf_game import game_skeleton_points

DATA = Path(__file__).resolve().parents[2] / "runtime" / "godot" / "addons" / "character_engine" / "data"
MAX_STEP_M = 0.05                     # 3 m/s at 60 Hz: no probe point may jump more than this in a frame


@pytest.fixture(scope="module")
def points():
    return game_skeleton_points(pose="tpose")


@pytest.fixture(scope="module")
def solved(points):
    return {cid: pc.solve_clip(points, c) for cid, c in pc.CLIPS.items()}


def _z(fr, bone, end=0):
    return fr.world[bone][end][2]


def test_every_clip_is_continuous_and_rests_on_the_mat(solved, points):
    clear = pc.ground_clearance(points)
    for cid, frames in solved.items():
        assert len(frames) == pc.CLIPS[cid].frames + 1
        assert pc.max_joint_step(frames) < MAX_STEP_M, cid
        for fr in frames:                       # the mannequin's feet / knees touch the mat, never sink into it
            assert pc.contact_low(points, fr) == pytest.approx(clear, abs=0.006), (cid, fr.frame)


def _key_frame(cid, pose):
    return next(k.frame for k in pc.CLIPS[cid].keys if k.pose is pose)


def test_planted_contacts_do_not_slide(solved):
    """Across each anchored key the planted ball of the foot or knee stays put; a planted ankle too (leg IK)."""
    for cid in ("stand_to_seiza", "seiza_to_stand"):
        clip, frames = pc.CLIPS[cid], solved[cid]
        for k, nxt in zip(clip.keys, clip.keys[1:]):
            for name in [k.anchor] * bool(k.anchor) + [f"foot_{s}" for s in k.plant]:
                start = pc.probe(frames[k.frame].world, name)
                for f in range(k.frame, nxt.frame + 1):
                    now = pc.probe(frames[f].world, name)
                    assert math.dist(start[:2], now[:2]) < pc.CLOSE_TOLERANCE_M, (cid, name, f)


def test_kneeling_rests_on_the_kneecaps_and_toes(solved, points):
    for cid, pose in (("stand_to_seiza", pc.KNEEL_LEFT), ("stand_to_seiza", pc.KIZA), ("seiza_to_stand", pc.KNEEL_UP)):
        fr = solved[cid][_key_frame(cid, pose)]
        assert pc.contact_low(points, fr, "l") < 0.01, (cid, "left knee and toes on the mat")
    fr = solved["seiza_idle"][0]
    for side in "lr":
        knee = min(pc.contact_low(points, fr, side), 1.0)
        assert knee < 0.01                                            # knee / instep within 1 cm of the mat
    down = solved["stand_to_seiza"]
    assert down[_key_frame("stand_to_seiza", pc.WEIGHT_RIGHT)].world["pelvis"][0][0] < -0.02   # weight onto the right


def test_the_hips_lead_and_the_arms_follow(solved, points):
    """Overlapping action: at a key the legs are on the key pose while the trunk, head and arms are still on their way."""
    cid, pose = "stand_to_seiza", pc.CROUCH_LEFT
    got = solved[cid][_key_frame(cid, pose)].bones_wxyz
    want = pc._rotations(points, pc.Key(0, pose))

    def angle(bone):
        d = abs(sum(x * y for x, y in zip(got.get(bone, pc.IDENTITY), want.get(bone, pc.IDENTITY))))
        return math.degrees(2 * math.acos(min(1.0, d)))

    assert angle("calf_r") < 0.01 and angle("thigh_l") < 0.01
    assert angle("spine_02") > 0.05 and angle("upperarm_l") > 1.0 and angle("lowerarm_l") > 0.5


def test_hands_lie_flat_on_the_thighs_in_seiza_and_hang_beside_them_standing(solved, points):
    def palm(fr, s):
        wq = pc._world_quats(fr.bones_wxyz)
        return pc.quat_rotate(wq[f"hand_{s}"], pc.hand_frame(points, s)[2])

    seiza, stand = solved["seiza_idle"][0], solved["shizentai_idle"][0]
    for s, inward in (("l", -1.0), ("r", 1.0)):
        assert palm(seiza, s)[2] < -0.85                                       # palms down
        assert palm(stand, s)[0] * inward > 0.9                                # palms towards the thighs
        tip, knee = seiza.world[f"middle_03_{s}"][1], seiza.world[f"calf_{s}"][0]
        assert 0.0 < tip[1] - knee[1] < 0.08                                   # fingertips just behind the knee
    gi = solved["adjust_gi"][75].bones_wxyz                                     # fingers close on the lapels
    assert 2 * math.degrees(math.acos(min(1.0, abs(gi["middle_01_l"][0])))) > 50.0


def test_seiza_sits_on_the_heels_with_knees_down_and_hands_on_thighs(solved):
    fr = solved["seiza_idle"][0]
    stand = solved["shizentai_idle"][0]
    assert _z(fr, "pelvis") < 0.3 < _z(stand, "pelvis")
    assert _z(fr, "head") > 0.7                                        # trunk upright
    for side in "lr":
        assert _z(fr, f"calf_{side}") < 0.15                           # knee on the mat
        knee_y, toe_y = fr.world[f"calf_{side}"][0][1], fr.world[f"ball_{side}"][1][1]
        assert toe_y > fr.world["pelvis"][0][1] > knee_y                # knees in front (-Y), toes behind
        hand = fr.world[f"hand_{side}"][1]
        assert hand[2] < 0.45 and hand[1] < fr.world["pelvis"][0][1]    # resting on the thigh, in front of the hips


def test_sit_left_first_and_rise_right_first(solved):
    down = solved["stand_to_seiza"][_key_frame("stand_to_seiza", pc.KNEEL_LEFT)]
    assert _z(down, "calf_l") < _z(down, "calf_r") - 0.2
    up = solved["seiza_to_stand"][_key_frame("seiza_to_stand", pc.KNEEL_LEFT)]
    assert _z(up, "calf_r") > _z(up, "calf_l") + 0.2


def _same(a, b, tol=1e-5):
    return all(math.dist(a.world[n][0], b.world[n][0]) < tol for n in a.world)


def test_transitions_and_gestures_start_and_end_on_their_posture(solved):
    stand, seiza = solved["shizentai_idle"][0], solved["seiza_idle"][0]
    jigo = solved["shizentai_to_jigotai"][-1]
    assert _same(solved["stand_to_seiza"][0], stand) and _same(solved["stand_to_seiza"][-1], seiza)
    assert _same(solved["seiza_to_stand"][0], seiza) and _same(solved["seiza_to_stand"][-1], stand)
    assert _same(solved["jigotai_to_shizentai"][0], jigo) and _same(solved["jigotai_to_shizentai"][-1], stand)
    for c in pc.CLIPS.values():
        if c.kind == "gesture":
            base = seiza if c.posture == "seiza" else stand
            assert _same(solved[c.clip_id][0], base) and _same(solved[c.clip_id][-1], base), c.clip_id


def test_gestures_move_the_upper_body_only(solved):
    for c in pc.CLIPS.values():
        if c.kind != "gesture":
            continue
        frames = solved[c.clip_id]
        legs = max(math.dist(frames[0].world[b][1], fr.world[b][1]) for fr in frames
                   for b in ("thigh_l", "thigh_r", "calf_l", "calf_r", "foot_l", "foot_r"))
        assert legs < 1e-6, c.clip_id
    yawn = solved["yawn"]
    assert max(_z(fr, "hand_l", 1) for fr in yawn) > _z(yawn[0], "head")                  # arms up, the stretch
    scratch = solved["scratch_neck"][110]
    neck = [(a + b) / 2 for a, b in zip(*scratch.world["neck_01"])]
    nape = (neck[0], neck[1] + 0.07, neck[2])                                             # behind the neck (+Y)
    assert math.dist(scratch.world["hand_r"][1], nape) < 0.12                             # the fingers reach the nape
    look = solved["look_around"]
    assert look[70].bones_wxyz["head"] != look[0].bones_wxyz.get("head", pc.IDENTITY)    # the head turns


def test_scheduler_is_seeded_and_never_overlaps():
    a = pc.gesture_schedule(5, 600 * pc.FPS, 0.3, 0.5)
    assert a == pc.gesture_schedule(5, 600 * pc.FPS, 0.3, 0.5)
    assert a != pc.gesture_schedule(6, 600 * pc.FPS, 0.3, 0.5)
    for (f0, c0), (f1, _) in zip(a, a[1:]):
        assert f1 >= f0 + pc.CLIPS[c0].frames
    seiza = pc.gesture_schedule(5, 600 * pc.FPS, 0.3, 0.5, "seiza")
    assert all(c.startswith("seiza_") for _, c in seiza)


def _mix(fatigue, temperance):
    out = Counter()
    for seed in range(1, 21):
        out.update(c for _, c in pc.gesture_schedule(seed, 600 * pc.FPS, fatigue, temperance))
    return out


def test_fatigue_brings_yawns_and_low_temperance_nervous_gestures():
    fresh, tired = _mix(0.0, 0.5), _mix(1.0, 0.5)
    assert tired["yawn"] / sum(tired.values()) > 2 * fresh["yawn"] / sum(fresh.values())
    calm, nervous = _mix(0.2, 0.95), _mix(0.2, 0.05)
    share = lambda m, ids: sum(m[i] for i in ids) / sum(m.values())  # noqa: E731
    assert share(nervous, pc.NERVOUS) > 2 * share(calm, pc.NERVOUS)
    assert share(calm, pc.CALM) > 2 * share(nervous, pc.CALM)
    assert sum(nervous.values()) > sum(calm.values())                  # the nervous fidget more often


def test_clip_table_is_json(points):
    doc = pc.clip_table(points)
    json.dumps(doc)
    assert set(doc["clips"]) == set(pc.CLIPS)
    assert doc["clips"]["stand_to_seiza"]["max_joint_step_m"] < MAX_STEP_M
    rows = pc.frame_rows(points, "seiza_yawn")
    assert len(rows) == pc.CLIPS["seiza_yawn"].frames + 1 and "head" in rows[0]["probes"]


def _json_same(a, b, tol=1e-5):
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_json_same(a[k], b[k], tol) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_json_same(x, y, tol) for x, y in zip(a, b))
    if isinstance(a, bool) or isinstance(b, bool) or not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return a == b
    return abs(a - b) <= tol


def test_committed_table_and_blender_bake_are_in_sync(points):
    table = DATA / "posture_clips.json"
    committed = json.loads(table.read_text(encoding="utf-8"))
    assert _json_same(committed, json.loads(json.dumps(pc.clip_table(points)))), "run scripts/bake_posture_clips.py"
    raw = (DATA / "posture_clips.glb").read_bytes()
    doc = json.loads(raw[20:20 + struct.unpack_from("<I", raw, 12)[0]])
    sha = hashlib.sha256(table.read_bytes()).hexdigest()
    shas = [n["extras"]["ce_clips_spec_sha256"] for n in doc["nodes"] if "ce_clips_spec_sha256" in n.get("extras", {})]
    assert shas == [sha], "posture_clips.glb is stale: re-bake with scripts/bake_posture_clips.py"
    assert {a["name"] for a in doc["animations"]} == set(pc.CLIPS)
