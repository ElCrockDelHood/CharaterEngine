"""Two-handed sword guards, weapon clear of the wielder's body (judo spec P3; Decision 98 amendment 4)."""

from __future__ import annotations

import hashlib
import json
import math
import struct
from pathlib import Path

import pytest

from character_engine.domain.animation import posture_clips as pc
from character_engine.domain.animation import weapon_guards as wg
from character_engine.export.gltf_game import game_skeleton_points

DATA = Path(__file__).resolve().parents[2] / "runtime" / "godot" / "addons" / "character_engine" / "data"


@pytest.fixture(scope="module")
def points():
    return game_skeleton_points(pose="tpose")


@pytest.fixture(scope="module")
def solved(points):
    return {cid: wg._frames(points, c) for cid, c in wg.CLIPS.items()}


def test_sword_never_enters_the_wielder_and_both_hands_hold_it(solved):
    for cid, frames in solved.items():
        for fr in frames[::3] + frames[-1:]:
            gap, bone = wg.sword_gap(fr)
            assert gap > 0.0, (cid, fr.frame, bone, gap)
            assert wg.grip_error(fr) < 0.005, (cid, fr.frame)
            assert math.dist(fr.grip_r, fr.pommel) == pytest.approx(wg.KATANA.grip_fraction * wg.KATANA.length_m, abs=1e-9)


def _fwd_up(fr, p):
    """(forward, left, up) of a world point relative to the pelvis."""
    pel = fr.world["pelvis"][0]
    return (pel[1] - p[1], p[0] - pel[0], p[2] - pel[2])


def test_each_guard_puts_the_sword_where_its_name_says(points):
    g = {gid: wg.guard_frame(points, gid) for gid in wg.GUARD_IDS}
    head_z = {gid: fr.world["head"][0][2] for gid, fr in g.items()}
    tip = {gid: _fwd_up(fr, fr.tip) for gid, fr in g.items()}
    pommel = {gid: _fwd_up(fr, fr.pommel) for gid, fr in g.items()}
    # chudan: in front, tip about throat height
    assert tip["chudan"][0] > 0.7 and abs(g["chudan"].tip[2] - (head_z["chudan"] - 0.15)) < 0.2
    # jodan: hands above the head, tip back and up
    assert g["jodan"].pommel[2] > head_z["jodan"] and tip["jodan"][0] < pommel["jodan"][0] - 0.3
    assert g["jodan"].tip[2] > g["jodan"].pommel[2]
    # gedan: in front, tip low (below the hips)
    assert tip["gedan"][0] > 0.7 and tip["gedan"][2] < 0.0
    # hasso: upright beside the right shoulder (right is -left)
    assert tip["hasso"][2] > pommel["hasso"][2] + 0.7 and tip["hasso"][1] < -0.1
    # waki: tip behind and down, on the right
    assert tip["waki"][0] < -0.2 and tip["waki"][2] < pommel["waki"][2] and tip["waki"][1] < -0.2


def test_lead_foot_and_ground(points):
    for gid, guard in wg.GUARDS.items():
        fr = wg.guard_frame(points, gid)
        fl, fr_ = _fwd_up(fr, fr.world["foot_l"][0]), _fwd_up(fr, fr.world["foot_r"][0])
        lead_right = fr_[0] > fl[0]
        assert lead_right == (guard.lead == "right"), gid
        assert pc.contact_low(points, fr) == pytest.approx(wg.ground_clearance(points), abs=1e-6)
        lead, rear = ("r", "l") if guard.lead == "right" else ("l", "r")
        assert pc.contact_low(points, fr, lead) < 0.003 and pc.contact_low(points, fr, rear) < 0.003, gid  # both down
        assert fr.world[f"foot_{rear}"][0][2] > fr.world[f"foot_{lead}"][0][2] + 0.015, gid   # rear heel raised (Q2)


def test_tenouchi_closes_little_and_ring_fingers_hardest(points):
    fr = wg.guard_frame(points, "chudan")

    def bend(bone):
        q = fr.bones_wxyz.get(bone, (1.0, 0.0, 0.0, 0.0))
        return math.degrees(2 * math.acos(min(1.0, abs(q[0]))))

    for s in "lr":
        assert bend(f"pinky_01_{s}") > bend(f"ring_01_{s}") > bend(f"middle_01_{s}") > bend(f"index_01_{s}") > 30.0
    assert bend("pinky_01_l") > bend("pinky_01_r")                       # the left hand at the pommel grips firmest


def test_transitions_join_the_holds_and_are_continuous(solved):
    for c in wg.CLIPS.values():
        if c.kind != "transition":
            continue
        frames = solved[c.clip_id]
        a, b = solved[f"{c.a}_hold"][0], solved[f"{c.b}_hold"][0]
        assert math.dist(frames[0].tip, a.tip) < 1e-6 and math.dist(frames[-1].tip, b.tip) < 1e-6, c.clip_id
        tip_step = max(math.dist(x.tip, y.tip) for x, y in zip(frames, frames[1:]))
        hand_step = max(math.dist(x.world["hand_r"][0], y.world["hand_r"][0]) for x, y in zip(frames, frames[1:]))
        assert tip_step < 0.10 and hand_step < 0.04, (c.clip_id, tip_step, hand_step)


def test_jodan_goes_over_the_head_in_front_of_the_face(solved):
    head_y = [fr.world["head"][0][1] for fr in solved["chudan_to_jodan"]]
    for fr, hy in zip(solved["chudan_to_jodan"], head_y):
        if fr.tip[2] > fr.world["head"][0][2] and fr.pommel[2] < fr.world["head"][0][2]:
            assert fr.pommel[1] < hy - 0.05                 # while the blade rises past the face it is in front of it


def test_clip_table_is_json_and_in_sync_with_the_bake(points):
    doc = wg.clip_table(points)
    json.dumps(doc)
    assert all(c["min_gap_m"] > 0 for c in doc["clips"].values())
    table = DATA / "weapon_guards.json"
    committed = json.loads(table.read_text(encoding="utf-8"))
    assert committed == json.loads(json.dumps(doc)), "run scripts/bake_weapon_guards.py"
    raw = (DATA / "weapon_guards.glb").read_bytes()
    gl = json.loads(raw[20:20 + struct.unpack_from("<I", raw, 12)[0]])
    sha = hashlib.sha256(table.read_bytes()).hexdigest()
    shas = [n["extras"]["ce_clips_spec_sha256"] for n in gl["nodes"] if "ce_clips_spec_sha256" in n.get("extras", {})]
    assert shas == [sha], "weapon_guards.glb is stale: re-bake with scripts/bake_weapon_guards.py"
    assert {a["name"] for a in gl["animations"]} == set(wg.CLIPS)
