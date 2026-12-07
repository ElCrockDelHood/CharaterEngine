"""Feet on the mat for the judo clips (stage 1, ``docs/architecture/JUDO_FEET_GROUND_PROPOSAL.md``)."""

import math

import pytest

from character_engine.domain.animation import judo_feet as jf
from character_engine.domain.animation.judo_clips import (
    JUDO_CLIPS,
    STAND,
    FighterKey,
    Key,
    Root,
    SolvedKey,
    ThrowClip,
    forward_kinematics,
    place,
    pose_rotations,
    solve_frames,
)
from character_engine.export.gltf_game import game_skeleton_points

FAR = -3.0          # uke stands far away in the synthetic clips, so nothing overlaps


@pytest.fixture(scope="module")
def points():
    return game_skeleton_points(pose="anatomical")


def _glide(points, distance: float, frames: int = 30):
    """A standing tori whose pelvis glides ``distance`` metres forward between two keys: the raw feet slide with it."""
    body = forward_kinematics(points, pose_rotations(points, STAND))
    uke = place(points, body, Root(0.0, FAR, (("z", 180.0),)))
    out = []
    for f in range(frames + 1):
        y = -distance * f / frames
        out.append(SolvedKey(f, "kuzushi", place(points, body, Root(0.0, y)), uke, dict(STAND), dict(STAND), {}))
    keys = (Key(0, "kuzushi", FighterKey(STAND, Root()), FighterKey(STAND, Root(0.0, FAR))),
            Key(frames, "kuzushi", FighterKey(STAND, Root(0.0, -distance)), FighterKey(STAND, Root(0.0, FAR))))
    return ThrowClip("glide", keys), out


def _ball(fr, s):
    return fr.tori[f"foot_{s}"][1]


def _heel_deg(fr, s):
    ankle, ball = fr.tori[f"foot_{s}"]
    return math.degrees(math.asin((ankle[2] - ball[2]) / math.dist(ankle, ball)))


def test_a_planted_foot_holds_its_ball_on_the_mat(points):
    clip, raw = _glide(points, 0.02)                     # under STEP_M: one hold
    new = jf.plant_feet(points, clip, raw)
    for s in "lr":
        assert math.dist(_ball(raw[0], s), _ball(raw[-1], s)) == pytest.approx(0.02, abs=1e-6)   # raw slid
        start = _ball(new[0], s)
        for fr in new:
            assert math.dist(_ball(fr, s)[:2], start[:2]) < 1e-6
            assert abs(_ball(fr, s)[2]) < 1e-6


def test_a_longer_move_is_suri_ashi_one_foot_after_the_other(points):
    clip, raw = _glide(points, 0.20)
    new = jf.plant_feet(points, clip, raw)
    rest_heel = _heel_deg(new[0], "l")
    moving = {s: [i for i in range(1, len(new)) if math.dist(_ball(new[i], s), _ball(new[i - 1], s)) > 1e-4] for s in "lr"}
    for s in "lr":
        assert math.dist(_ball(new[-1], s)[:2], _ball(raw[-1], s)[:2]) < 1e-6     # it arrives where the key puts it
        assert moving[s]
        for fr in new:
            assert abs(_ball(fr, s)[2]) < 1e-6                 # the ball and toes never leave the mat
        mid = new[(moving[s][0] + moving[s][-1]) // 2]
        assert _heel_deg(mid, s) - rest_heel > 10.0           # the heel is up while the foot slides
        assert _heel_deg(new[-1], s) == pytest.approx(rest_heel, abs=0.5)       # and down again at the end
    first, second = sorted(moving.values(), key=lambda m: m[0])
    assert first[-1] <= second[0]                             # one foot always carries the weight


def test_a_stride_skims_a_few_centimetres(points):
    clip, raw = _glide(points, 0.60, frames=40)
    new = jf.plant_feet(points, clip, raw)
    for s in "lr":
        top = max(_ball(fr, s)[2] for fr in new)
        assert 0.01 < top <= jf.STRIDE_LIFT_M + 1e-6


def test_the_leg_keeps_its_bones_and_its_hip(points):
    clip, raw = _glide(points, 0.20)
    new = jf.plant_feet(points, clip, raw)
    for a, b in zip(raw, new):
        for bone in ("thigh_l", "calf_l", "foot_l", "ball_l", "thigh_r", "calf_r"):
            assert math.dist(*b.tori[bone]) == pytest.approx(math.dist(*a.tori[bone]), abs=1e-6)
        for bone in ("pelvis", "head", "hand_l", "hand_r"):
            assert b.tori[bone][1] == pytest.approx(a.tori[bone][1], abs=1e-9)


def test_an_out_of_reach_foot_rolls_onto_the_ball(points):
    body = forward_kinematics(points, pose_rotations(points, STAND))
    world = place(points, body, Root())
    geo = jf._Geometry(points)
    ball = world["foot_l"][1]
    far = (ball[0], ball[1] + 0.45)                         # the ball 45 cm behind: a flat foot is out of reach
    knee, ankle, b, toe = jf._leg_world(geo, world, "l", far, 0.0, jf._yaw(world, "l"))
    heel = math.degrees(math.asin((ankle[2] - b[2]) / geo.foot)) - math.degrees(geo.rest_pitch)
    assert heel > 5.0 and abs(b[2]) < 1e-6
    assert math.dist(knee, world["thigh_l"][0]) == pytest.approx(math.dist(*world["thigh_l"]), abs=1e-6)


def test_a_reaping_leg_and_the_reaped_leg_are_left_alone():
    clip = JUDO_CLIPS["o_uchi_gari"]
    hooked = [k for k in clip.keys if "leg_r" in k.tori.reach]
    assert hooked
    f = hooked[0].frame
    assert jf._reaching(clip.keys, "tori", "leg_r", f)
    target = hooked[0].tori.reach["leg_r"].bone            # the leg of uke that is reaped
    assert jf._reaching(clip.keys, "uke", f"leg_{target[-1]}", f)


@pytest.fixture(scope="module")
def de_ashi(points):
    return JUDO_CLIPS["de_ashi_barai"], solve_frames(points, JUDO_CLIPS["de_ashi_barai"])   # about 2 minutes


def test_de_ashi_barai_feet_hold_before_the_throw(de_ashi):
    _, frames = de_ashi
    for who in ("tori", "uke"):
        stand = getattr(frames[0], who)["pelvis"][0][2]
        for s in "lr":
            total, prev = 0.0, None
            for fr in frames:
                w = getattr(fr, who)
                ankle, ball, _ = jf._foot_points(w, s)
                flat = ankle[2] - ball[2] < 0.09
                if fr.phase in ("kumikata", "kuzushi", "tsukuri", "kake") and ball[2] < jf.CONTACT_M and flat \
                        and w["pelvis"][0][2] >= jf.STANDING * stand:
                    if prev is not None:
                        step = math.hypot(ball[0] - prev[0], ball[1] - prev[1])
                        assert step < 0.07, (who, s, fr.frame, step)
                        total += step
                    prev = ball
                else:
                    prev = None
            # before stage 1 these feet slid 43-91 cm while flat on the mat (A39); the swept leg still slides
            assert total < 0.15, (who, s, total)
