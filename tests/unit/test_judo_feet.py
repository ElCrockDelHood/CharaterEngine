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


# ---- stage 2: two stances ----------------------------------------------------------------------------------------

def _stance(points, pose):
    """Knees (deg), ankles apart / leg length, pelvis / standing pelvis, right ankle ahead / standing pelvis."""
    w = place(points, forward_kinematics(points, pose_rotations(points, pose)), Root())

    def knee(s):
        h, k, a = w[f"thigh_{s}"][0], w[f"calf_{s}"][0], w[f"calf_{s}"][1]
        u, t = [h[i] - k[i] for i in range(3)], [a[i] - k[i] for i in range(3)]
        return math.degrees(math.acos(sum(x * y for x, y in zip(u, t)) / math.dist(h, k) / math.dist(a, k)))
    leg = math.dist(*points["thigh_l"]) + math.dist(*points["calf_l"])
    al, ar = w["calf_l"][1], w["calf_r"][1]
    hip = points["pelvis"][0][2]
    return knee("l"), knee("r"), math.dist(al[:2], ar[:2]) / leg, w["pelvis"][0][2] / hip, (al[1] - ar[1]) / hip


def test_migi_shizentai_is_in_the_kodokan_guard_ranges(points):
    from character_engine.domain.animation.judo_clips import MIGI_SHIZENTAI
    kl, kr, width, hip, ahead = _stance(points, MIGI_SHIZENTAI)
    assert 150 <= kl <= 165 and 150 <= kr <= 165
    assert 0.40 <= width <= 0.50 and 0.93 <= hip <= 0.97 and 0.20 <= ahead <= 0.30     # right (lapel-side) foot ahead
    jkl, _, jwidth, jhip, jahead = _stance(points, STAND)
    assert jkl < kl - 15 and jwidth > width and jhip < hip and abs(jahead) < 0.01       # jigotai: lower, wider, square


def test_throws_hand_off_in_jigotai_and_settle_into_shizentai():
    from character_engine.domain.animation.judo_clips import MIGI_SHIZENTAI, SETTLE_FRAME, TIME_SCALE
    for tid, clip in JUDO_CLIPS.items():
        first, settle = clip.keys[0], clip.keys[1]
        assert first.frame == 0 and first.tori.pose == STAND and first.uke.pose == STAND, tid   # locomotion hand-off
        assert settle.frame == round(SETTLE_FRAME * TIME_SCALE) and settle.phase == "kumikata", tid
        assert settle.tori.pose == MIGI_SHIZENTAI and settle.uke.pose == MIGI_SHIZENTAI, tid
        assert settle.uke.reach and settle.tori.reach, tid                                    # gripped
        kuzushi = next(k for k in clip.keys if k.phase == "kuzushi")
        assert all(kuzushi.tori.pose[b] == MIGI_SHIZENTAI[b] for b in ("thigh_l", "calf_l", "thigh_r", "calf_r")), tid


# ---- stage 3: absorption -----------------------------------------------------------------------------------------

def test_impact_accelerates_then_brakes_to_rest():
    from character_engine.domain.animation.judo_clips import BRAKE_FRAMES, FALL_ENTRY_SLOPE, impact
    for n in (9, 12, 21):
        d = BRAKE_FRAMES / n
        p = [impact(j / n, FALL_ENTRY_SLOPE, d) for j in range(n + 1)]
        v = [(b - a) * n for a, b in zip(p, p[1:])]
        assert p[0] == 0.0 and abs(p[-1] - 1.0) < 1e-9 and all(x > 0 for x in v)
        peak = v.index(max(v))
        assert all(a < b for a, b in zip(v[:peak], v[1:peak + 1]))        # speeds up all the way to the contact
        assert n - 1 - peak <= BRAKE_FRAMES and v[-1] < 0.2 * v[peak]       # and stops within the brake


def test_fall_keeps_moving_through_the_fall_key():
    from character_engine.domain.animation.judo_clips import FALL_ENTRY_SLOPE, hermite, impact
    n_in, n_out, m1 = 12, 12, 2.0
    v_in = (hermite(1.0, 0.0, m1) - hermite(1 - 1 / n_in, 0.0, m1)) * n_in
    v_out = (impact(1 / n_out, FALL_ENTRY_SLOPE, 4 / n_out) - 0.0) * n_out
    assert v_in > 1.5 and v_out > 0.3                                       # smoothstep would give 0 and 0


# ---- stage 4: footwork per throw ---------------------------------------------------------------------------------

def test_inner_attacks_pivot_on_the_back_foot_first():
    from character_engine.domain.animation.judo_clips import PIVOT_L
    for tid in ("o_uchi_gari", "ko_uchi_gari"):
        kuzushi = next(k for k in JUDO_CLIPS[tid].keys if k.phase == "kuzushi")
        assert all(kuzushi.tori.pose[b] == PIVOT_L[b] for b in PIVOT_L), tid
        yaw = math.degrees(math.atan2(PIVOT_L["ball_l"][0], -PIVOT_L["ball_l"][1]))
        assert 30 <= yaw <= 50                                               # turned out (to the left) on the ball


def test_o_uchi_reaps_low_and_ko_uchi_hooks_the_heel():
    reap = {k.tori.reach["leg_r"] for k in JUDO_CLIPS["o_uchi_gari"].keys if "leg_r" in k.tori.reach}
    assert {(t.bone, t.t) for t in reap} == {("calf_l", 0.9)}             # low on uke's left calf (was 0.75: a hook)
    hook = {k.tori.reach["leg_r"] for k in JUDO_CLIPS["ko_uchi_gari"].keys if "leg_r" in k.tori.reach}
    assert {(t.bone, t.t) for t in hook} == {("calf_r", 1.0)}             # uke's right heel
    from character_engine.domain.physics.judo import THROWS
    assert THROWS["ko_uchi_gari"].removed_foot == "r" and THROWS["ko_uchi_gari"].fall == "back"


def test_o_goshi_loads_on_the_balls_with_feet_together(points):
    from character_engine.domain.animation.judo_clips import OGOSHI_LOAD
    w = place(points, forward_kinematics(points, pose_rotations(points, OGOSHI_LOAD)), Root())
    rest = place(points, forward_kinematics(points, pose_rotations(points, STAND)), Root())
    leg = math.dist(*points["thigh_l"]) + math.dist(*points["calf_l"])
    assert math.dist(w["calf_l"][1][:2], w["calf_r"][1][:2]) / leg <= 0.35
    for s in "lr":
        assert jf._pitch(w, s) - jf._pitch(rest, s) >= 20                    # heels up: on the balls


# ---- stage 5: migi / hidari --------------------------------------------------------------------------------------

def test_hidari_is_the_mirror_and_mirrors_back(points):
    from character_engine.domain.animation.judo_clips import hidari, solve_key, throw_clip, yotsu
    from character_engine.domain.character.templates import CharacterParameters
    for tid, clip in JUDO_CLIPS.items():
        assert hidari(hidari(clip)) == clip, tid
        assert throw_clip(tid, "hidari").throw_id == tid + "_hidari" and throw_clip(tid) is clip
    clip = JUDO_CLIPS["o_uchi_gari"]
    for key, mkey in zip(clip.keys[:6], hidari(clip).keys[:6]):
        a, b = solve_key(points, key), solve_key(points, mkey)
        for who in ("tori", "uke"):
            wa, wb = getattr(a, who), getattr(b, who)
            for bone, (h, t) in wa.items():
                if bone == "root":
                    continue
                m = wb[bone[:-2] + ("_r" if bone.endswith("_l") else "_l") if bone.endswith(("_l", "_r")) else bone]
                for p, q in ((h, m[0]), (t, m[1])):
                    assert math.dist((-p[0], p[1], p[2]), q) < 0.005, (key.frame, who, bone)
        assert sorted(a.grips.values()) == sorted(b.grips.values())
    assert yotsu("migi", "migi") == yotsu("hidari", "hidari") == "ai-yotsu" and yotsu("migi", "hidari") == "kenka-yotsu"
    assert CharacterParameters(stature_m=1.8).judo_side == "migi"


def _front_foot_and_share(uke):
    """Uke faces +y (toward tori): which foot is ahead, and where the pelvis sits between the feet (0 right, 1 left)."""
    fl, fr, pel = uke["foot_l"][0], uke["foot_r"][0], uke["pelvis"][0]
    return ("l" if fl[1] > fr[1] else "r"), (pel[1] - fr[1]) / (fl[1] - fr[1])


def test_kenka_yotsu_o_uchi_loads_the_back_leg_then_reaps_the_front(points):
    from character_engine.domain.animation.judo_clips import (
        CLEAR_M,
        HIDARI_SHIZENTAI,
        KENKA_CLIPS,
        MIGI_SHIZENTAI,
        _mirror_pose,
        clear_clip_keys,
        hidari,
        overlaps,
        throw_clip,
    )

    assert _mirror_pose(HIDARI_SHIZENTAI) == MIGI_SHIZENTAI
    clip = throw_clip("o_uchi_gari", "migi", "hidari")
    assert clip is KENKA_CLIPS["o_uchi_gari"] and clip.throw_id == "o_uchi_gari_kenka"
    assert throw_clip("o_uchi_gari", "hidari", "migi").throw_id == "o_uchi_gari_kenka_hidari"
    assert hidari(hidari(clip)) == clip
    with pytest.raises(ValueError):
        throw_clip("seoi_nage", "migi", "hidari")                     # no kenka entry without a source yet
    solved = clear_clip_keys(points, clip)
    for key, s in solved:
        found = overlaps(key, s)
        assert (found[0][2].depth_m if found else 0.0) <= 2 * CLEAR_M, (s.frame, found[:1])
        assert min(min(h[2], t[2]) for w in (s.tori, s.uke) for b, (h, t) in w.items() if b != "root") > -1e-6
    by_phase = [(k.phase, s) for k, s in solved]
    settle = by_phase[1][1]
    assert _front_foot_and_share(settle.uke)[0] == "l"                # hidari: the left foot forward
    assert {g for g in settle.grips.values()} == {"sode", "eri"} and len(settle.grips) == 4
    kuzushi = [s for p, s in by_phase if p == "kuzushi"]
    loaded, back = _front_foot_and_share(kuzushi[0].uke)[1], _front_foot_and_share(kuzushi[1].uke)[1]
    assert loaded < 0.3 < 0.5 < back                                  # onto the back leg, then the weight comes back
    reap = next(s for k, s in solved if "leg_r" in k.tori.reach)
    assert reap.miss_m["tori.leg_r"] < 0.03                           # the reap takes the (front) left calf


def test_guard_change_ends_in_kenka_yotsu(points):
    from character_engine.domain.animation.judo_clips import KENKA_CLIPS, clear_clip_keys

    solved = clear_clip_keys(points, KENKA_CLIPS["kumikata_kenka"])
    assert _front_foot_and_share(solved[1][1].uke)[0] == "r"         # settled ai-yotsu migi
    end = solved[-1][1]
    assert _front_foot_and_share(end.uke)[0] == "l" and len(end.grips) == 4
    assert {k for k in end.grips} == {"tori.arm_l", "tori.arm_r", "uke.arm_l", "uke.arm_r"}
