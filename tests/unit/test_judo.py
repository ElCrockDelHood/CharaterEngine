"""Judo throw model and key poses (domain/physics/judo.py, domain/animation/judo_clips.py, A36)."""

from __future__ import annotations

import json
import math

import pytest

from character_engine.domain.animation.judo_clips import (
    JUDO_CLIPS,
    STAND,
    Root,
    _pose,
    clip_reference,
    forward_kinematics,
    place,
    pose_rotations,
    solve_clip,
    v,
)
from character_engine.domain.physics.head_kinematics import P_STEP_N_S, concussion_probability
from character_engine.domain.physics.judo import (
    KUZUSHI_DIRECTIONS,
    SCHEMA,
    THROWS,
    centre_of_mass,
    kuzushi,
    resolve_throw,
    resolve_ukemi,
    support_points,
)
from character_engine.domain.rigging.hand_poses import apply_hand_pose
from character_engine.export.gltf_game import game_skeleton_points

PHASES = ("kumikata", "kuzushi", "tsukuri", "kake", "fall", "landing", "osaekomi")


@pytest.fixture(scope="module")
def points():
    return game_skeleton_points(pose="anatomical")


@pytest.fixture(scope="module")
def solved(points):
    return {tid: solve_clip(points, c) for tid, c in JUDO_CLIPS.items()}


def test_centre_of_mass_of_the_standing_body(points):
    com = centre_of_mass(points)
    assert abs(com[0]) < 1e-6
    assert 0.52 < com[2] / 1.80 < 0.60                 # the usual 0.55-0.57 of stature, not asserted tighter


def test_standing_body_is_balanced_in_all_eight_directions(points):
    assert len(support_points(points)) == 8
    for d in KUZUSHI_DIRECTIONS:
        k = kuzushi(points, d)
        assert k.margin_m > 0 and not k.broken, d
        assert kuzushi(points, d, k.impulse_to_break_n_s + 0.1).broken


def test_impulse_to_break_matches_the_inverted_pendulum_by_hand(points):
    k = kuzushi(points, "forward")
    com = centre_of_mass(points)
    toe = min(points["ball_l"][1][1], points["ball_r"][1][1])          # forward is -Y
    expected = (com[1] - toe) * math.sqrt(9.81 / com[2]) * 75.0
    assert k.impulse_to_break_n_s == pytest.approx(expected)
    assert 0.5 * P_STEP_N_S < k.impulse_to_break_n_s < 4.0 * P_STEP_N_S   # same order as the step threshold (A16)


def test_margin_falls_linearly_with_impulse(points):
    a, b, c = (kuzushi(points, "back", j).margin_m for j in (0.0, 10.0, 20.0))
    assert a - b == pytest.approx(b - c)
    assert a > b > c


def test_reaped_foot_makes_the_throw_cheaper(points):
    for tid in ("o_soto_gari", "o_uchi_gari", "de_ashi_barai"):
        t = THROWS[tid]
        both = kuzushi(points, t.kuzushi)
        one = kuzushi(points, t.kuzushi, removed=(t.removed_foot,))
        assert one.impulse_to_break_n_s < both.impulse_to_break_n_s, tid
    assert not kuzushi(points, "back", removed=("l", "r")).supported


def test_throw_fails_with_a_weak_pull_and_succeeds_with_a_strong_one(points):
    t = THROWS["seoi_nage"]
    need = kuzushi(points, t.kuzushi).impulse_to_break_n_s
    weak, strong = resolve_throw(t, points, need * 0.5), resolve_throw(t, points, need * 1.5)
    assert not weak.thrown and weak.to_dict()["fall"] is None and weak.to_dict()["ukemi"] is None
    assert strong.thrown and strong.impact_speed_m_s > 0
    assert strong.fall_energy_j == pytest.approx(75.0 * 9.81 * (strong.release_com_height_m - 0.12))


def test_ukemi_decides_the_head(points):
    t = THROWS["o_soto_gari"]
    good = resolve_throw(t, points, 200.0, ukemi_skill=1.0)
    bad = resolve_throw(t, points, 200.0, ukemi_skill=0.2)
    tired = resolve_throw(t, points, 200.0, ukemi_skill=0.8, fatigue=0.5)
    assert good.ukemi.correct and good.head_hits_ground is False
    assert not bad.ukemi.correct and bad.head_hits_ground is True
    assert not tired.ukemi.correct
    assert good.head.angular_rad_s2 < bad.head.angular_rad_s2
    assert concussion_probability(good.head.angular_rad_s2) < concussion_probability(bad.head.angular_rad_s2)
    assert resolve_ukemi(t, 1.0, attempted=False).correct is False


def test_unread_data_stays_unknown(points):
    ev = resolve_throw(THROWS["o_goshi"], points, 200.0, ukemi_skill=0.0)
    assert ev.head is None and ev.head_hits_ground is None
    assert ev.to_dict()["provenance"]["head"] == "UNKNOWN"


def test_event_is_json_and_deterministic(points):
    for t in THROWS.values():
        a = json.dumps(resolve_throw(t, points, 150.0).to_dict(), sort_keys=True)
        assert a == json.dumps(resolve_throw(t, points, 150.0).to_dict(), sort_keys=True)
        d = json.loads(a)
        assert d["schema"] == SCHEMA and d["throw"] == t.throw_id
        assert {g["bone"] for g in d["grips"]} <= set(points)


def test_every_throw_has_a_clip_with_the_seven_phases():
    assert set(JUDO_CLIPS) == set(THROWS)
    for c in JUDO_CLIPS.values():
        phases = [k.phase for k in c.keys]
        assert tuple(ph for i, ph in enumerate(phases) if i == 0 or ph != phases[i - 1]) == PHASES   # breakdowns repeat a phase
        frames = [k.frame for k in c.keys]
        assert frames == sorted(set(frames)) and frames[0] == 0


def test_pose_rotations_point_the_bones_where_asked(points):
    rot = pose_rotations(points, STAND)
    body = apply_hand_pose(points, rot)
    for bone, want in (("thigh_l", v(0.40, 0.50, -1)), ("lowerarm_r", v(1, 0.1, 0.2)), ("calf_l", v(-0.40, 0, -1))):   # jigotai
        h, t = body[bone]
        n = math.dist(h, t)
        got = tuple((t[i] - h[i]) / n for i in range(3))
        assert got == pytest.approx(want, abs=1e-6), bone
    for bone, (h, t) in body.items():                                    # bone lengths are kept
        assert math.dist(h, t) == pytest.approx(math.dist(*points[bone]), abs=1e-9), bone


def test_root_puts_the_body_on_the_ground_or_at_a_height(points):
    lying = place(points, points, Root(0.3, -1.0, (("x", 90.0),), clearance=0.11))
    # lying: each bone keeps its own body radius off the mat, capped at the clearance (the trunk's); one bone touches
    from character_engine.domain.animation.judo_clips import FINGER_RADIUS_M, _radii
    gaps = [min(h[2], t[2]) - min(0.11, _radii(points).get(b, FINGER_RADIUS_M)) for b, (h, t) in lying.items() if b != "root"]
    assert min(gaps) == pytest.approx(0.0, abs=1e-9)
    assert lying["pelvis"][0][:2] == pytest.approx((0.3, -1.0))
    assert lying["head"][1][1] < lying["pelvis"][0][1]                   # a turn of +90 about X lays the head towards -Y
    assert place(points, points, Root(z=0.5))["pelvis"][0][2] == pytest.approx(0.5)


def test_nobody_goes_through_the_floor(solved):
    for tid, keys in solved.items():
        for s in keys:
            low = min(min(h[2], t[2]) for pts in (s.tori, s.uke) for b, (h, t) in pts.items() if b != "root")
            assert low > -0.08, (tid, s.phase, low)


def test_grips_touch_until_the_throw(solved):
    for tid, keys in solved.items():
        for s in keys:
            if s.phase in ("kumikata", "kuzushi", "tsukuri", "kake"):
                for limb, miss in s.miss_m.items():
                    assert miss < 0.15, (tid, s.phase, limb, miss)


def test_uke_starts_balanced_is_broken_at_kake_and_ends_on_the_mat(solved):
    for tid, keys in solved.items():
        t = THROWS[tid]
        by = {s.phase: s for s in keys}
        assert kuzushi(by["kumikata"].uke, t.kuzushi).margin_m > 0, tid
        assert kuzushi(by["kake"].uke, t.kuzushi, removed=(t.removed_foot,) if t.removed_foot else ()).broken, tid
        end = by["osaekomi"].uke
        assert end["pelvis"][0][2] < 0.40, tid
        assert abs(end["head"][0][2] - end["pelvis"][0][2]) < 0.40, tid      # lying, not sitting
        tori_end = by["osaekomi"].tori                                       # tori ends sitting beside uke in kesa-gatame
        assert 0.6 < tori_end["head"][1][2] < 1.3, tid
        assert math.dist(tori_end["pelvis"][0], end["spine_03"][0]) < 0.6, tid


def test_clip_reference_is_stable_json(points):
    a = json.dumps(clip_reference(points), sort_keys=True)
    assert a == json.dumps(clip_reference(points), sort_keys=True)
    d = json.loads(a)
    assert d["schema"] == "ce-judo-clips/1" and d["provenance"] == "placeholder"
    q = d["clips"]["seoi_nage"]["keys"][3]["uke"]["root"]["rotation_wxyz"]
    assert sum(c * c for c in q) == pytest.approx(1.0, abs=1e-5)


@pytest.fixture(scope="module")
def seoi_frames(points):
    from character_engine.domain.animation.judo_clips import frame_table, solve_frames

    clip = JUDO_CLIPS["de_ashi_barai"]                  # the shortest throw: every frame is solved (about 2 minutes)
    return clip, solve_frames(points, clip), frame_table(points, clip)


def test_every_frame_is_solved_and_keys_are_kept(points, seoi_frames):
    clip, frames, _ = seoi_frames
    assert [s.frame for s in frames] == list(range(clip.frames + 1))
    keyed = {s.frame: s for s in solve_clip(points, clip)}
    for s in frames:
        if s.frame in keyed:
            for who, bone in (("tori", "head"), ("uke", "pelvis")):
                for i in (0, 1):
                    assert getattr(s, who)[bone][i] == pytest.approx(getattr(keyed[s.frame], who)[bone][i])


def test_ukemi_hand_reaches_the_mat_first_and_the_fall_brakes_without_a_shove(seoi_frames):
    from character_engine.domain.animation.judo_clips import FINGER_RADIUS_M, _arm_low

    clip, frames, _ = seoi_frames
    landing = next(k.frame for k in clip.keys if k.phase == "landing")
    fall = next(k.frame for k in clip.keys if k.phase == "fall")
    by = {s.frame: s for s in frames}
    side = "l" if _arm_low(by[landing].uke, "l") <= _arm_low(by[landing].uke, "r") else "r"
    hand = next(f for f in range(fall, landing + 1) if _arm_low(by[f].uke, side) <= FINGER_RADIUS_M + 0.005)
    rest = by[landing].uke["pelvis"][0][2]
    trunk = next(f for f in range(fall, landing + 1) if by[f].uke["pelvis"][0][2] <= rest + 0.02)
    assert hand < trunk <= landing, (hand, trunk, landing)              # the slap first (yoko ukemi, de-ashi-barai)
    pel = [by[f].uke["pelvis"][0] for f in range(fall, landing + 1)]
    speed = [math.dist(a, b) for a, b in zip(pel, pel[1:])]
    assert speed[-4] > speed[-3] > speed[-2] > speed[-1] < 0.25 * max(speed), speed   # brakes in 4 frames, no shove


def test_in_betweens_stay_above_the_mat_and_keep_the_grips(seoi_frames):
    _, frames, _ = seoi_frames
    for s in frames:
        low = min(min(h[2], t[2]) for pts in (s.tori, s.uke) for b, (h, t) in pts.items() if b != "root")
        assert low > -1e-6, (s.frame, low)
        if s.phase in ("kumikata", "kuzushi"):
            assert max(s.miss_m.values()) < 0.10, (s.frame, s.miss_m)


def test_motion_is_continuous(seoi_frames):
    _, frames, _ = seoi_frames
    for a, b in zip(frames, frames[1:]):
        for who in ("tori", "uke"):
            for bone in ("head", "hand_l", "hand_r", "foot_l", "foot_r"):
                step = math.dist(getattr(a, who)[bone][1], getattr(b, who)[bone][1])
                # 0.30 m per frame = 18 m/s. The fastest points are the thrown body's feet as it turns over tori (about
                # 17.5 m/s) and tori's reaping foot (about 17 m/s): above the fastest kick measured, 14.3 m/s (Vagner
                # 2023, A17). A jump in the in-betweens (a grip switching target) gave 22-28 m/s and fails here.
                assert step < 0.30, (who, bone, a.frame, step)


def test_frame_table_rebuilds_the_solved_world(points, seoi_frames):
    from character_engine.domain.rigging.hand_poses import quat_rotate

    _, frames, table = seoi_frames
    for s, row in zip(frames[::7], table[::7]):
        for who in ("tori", "uke"):
            d = row[who]
            body = apply_hand_pose(points, d["bones_wxyz"])
            for b in ("head", "hand_l", "foot_r"):
                got = tuple(quat_rotate(d["rotation_wxyz"], body[b][1])[i] + d["location"][i] for i in range(3))
                assert got == pytest.approx(getattr(s, who)[b][1], abs=1e-6), (who, b, s.frame)


def test_slerp_takes_the_short_arc():
    from character_engine.domain.animation.judo_clips import ease, slerp
    from character_engine.domain.rigging.hand_poses import quat_axis_angle

    a, b = quat_axis_angle((1, 0, 0), math.radians(-170)), quat_axis_angle((1, 0, 0), math.radians(90))
    mid = slerp(a, b, 0.5)
    assert abs(mid[0]) == pytest.approx(abs(math.cos(math.radians(-220) / 2)), abs=1e-9)   # through -220, not through -40
    assert ease(0.0) == 0.0 and ease(1.0) == 1.0 and ease(0.5) == 0.5


# ---- clearance: the bodies do not go into each other (owner, 2026-11-24) -------------------------------------------

def test_capsule_overlap_by_hand(points):
    from character_engine.domain.animation.body_clearance import penetrations, self_penetrations

    assert self_penetrations(points) == []                                       # the rest pose is clean
    moved = {b: (tuple(h[i] + (0.25 if i == 0 else 0.0) for i in range(3)), tuple(t[i] + (0.25 if i == 0 else 0.0) for i in range(3)))
             for b, (h, t) in points.items()}
    found = penetrations(points, moved)                                          # the same body 25 cm to the side
    trunk = [p for p in found if p.bone_a == "spine_03" and p.bone_b == "spine_03"]
    assert trunk and trunk[0].depth_m == pytest.approx(0.13 * 2 - 0.25, abs=1e-9)
    assert trunk[0].normal == pytest.approx((1.0, 0.0, 0.0))


# Keys still over 5 mm (A36 section 2d): seoi-nage tsukuri (tori's forearm under uke's arm) and o-goshi kake (hikite across
# tori's own chest), 1.4-1.6 cm; kesa-gatame keys about 7 mm (the forearm under uke's neck). Bound them, do not hide them.
KEY_OVERLAP_MAX_M = 0.02


def test_every_key_of_every_throw_is_clear(points):
    from character_engine.domain.animation.judo_clips import CLEAR_M, clear_clip_keys, overlaps

    over = []
    for tid, clip in JUDO_CLIPS.items():
        for key, s in clear_clip_keys(points, clip):
            found = overlaps(key, s)
            d = found[0][2].depth_m if found else 0.0
            assert d <= KEY_OVERLAP_MAX_M, (tid, s.frame, found[0][2].bone_a, found[0][2].bone_b, d)
            if d > CLEAR_M:
                over.append((tid, s.frame))
    assert len(over) <= 10, over                                  # 6 kesa keys + 2 named above, with margin


def test_elbows_and_knees_bend_their_own_way_at_the_keys(points):
    from character_engine.domain.animation.joint_limits import hinge_checks
    from character_engine.domain.animation.judo_clips import clear_clip_keys

    for tid in ("o_soto_gari", "de_ashi_barai"):                 # clean; the others are bounded below (A36 2d)
        for _, s in clear_clip_keys(points, JUDO_CLIPS[tid]):
            for who in ("tori", "uke"):
                assert all(h.over_deg == 0.0 for h in hinge_checks(getattr(s, who), points)), (tid, s.frame, who)
    for tid in JUDO_CLIPS:
        for _, s in clear_clip_keys(points, JUDO_CLIPS[tid]):
            for who in ("tori", "uke"):
                # worst today: seoi-nage tsukuri breakdown, tori's hikite elbow 33 deg past the ASSUMED range (A36 2d)
                assert all(h.over_deg <= 35.0 for h in hinge_checks(getattr(s, who), points)), (tid, s.frame, who)


def test_hinge_check_by_hand(points):
    from character_engine.domain.animation.joint_limits import hinge_checks

    body = forward_kinematics(points, pose_rotations(points, STAND))
    assert {h.joint for h in hinge_checks(body, points)} == {"elbow_l", "elbow_r", "knee_l", "knee_r"}
    assert all(h.over_deg == 0.0 for h in hinge_checks(body, points))           # jigotai bends both the natural way
    bad = forward_kinematics(points, pose_rotations(points, _pose(STAND, {"thigh_l": v(0.3, 0.3, -1), "calf_l": v(0.6, 0, -1)})))
    knee = next(h for h in hinge_checks(bad, points) if h.joint == "knee_l")    # shin forward of the thigh: knee bent backwards
    assert knee.over_deg > 60.0


def test_every_frame_of_de_ashi_barai_is_nearly_clear(seoi_frames):
    from character_engine.domain.animation.judo_clips import CLEAR_M, Key, overlaps

    clip, frames, _ = seoi_frames
    over = []
    for s in frames:
        k = max((k for k in clip.keys if k.frame <= s.frame), key=lambda k: k.frame)
        found = overlaps(Key(s.frame, s.phase, k.tori, k.uke), s)
        d = found[0][2].depth_m if found else 0.0
        if d > CLEAR_M:
            over.append((s.frame, round(d, 3)))
    # the walk into kesa-gatame still brushes uke's arm in a few frames (A36 2d): bounded, not hidden
    assert len(over) <= 12 and all(d <= 0.12 for _, d in over), over


def test_grips_rest_on_the_surface(points):
    from character_engine.domain.animation.judo_clips import Root, Target, _target_point, body_radius

    p = _target_point(points, Root(), Target("lowerarm_r", 0.5), reach_from=(0.0, -1.0, 1.0), end_radius=0.04)
    h, t = points["lowerarm_r"]
    axis = tuple((h[i] + t[i]) / 2 for i in range(3))
    assert math.dist(p, axis) == pytest.approx(body_radius("lowerarm_r") + 0.04, abs=1e-6)
    assert p[1] < axis[1]                                                         # on the side facing the reaching shoulder
