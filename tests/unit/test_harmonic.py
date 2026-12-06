import pytest

from character_engine.domain.animation.harmonic import (
    FPS,
    HarmonicInputs,
    HarmonicParams,
    breath_fill,
    new_state,
    noise,
    run,
    step,
    touches_legs,
)

IDLE = HarmonicInputs("idle")
WORK = HarmonicInputs("active", stamina_ratio=0.3)


def breaths(poses) -> int:
    """Completed cycles: the phase wraps from near 1 back to near 0."""
    return sum(1 for a, b in zip(poses, poses[1:]) if b.phase < a.phase)


def test_same_seed_same_curves_other_seed_other_curves():
    seq = [IDLE] * 300 + [WORK] * 300 + [HarmonicInputs("guard", hits_taken=1)] + [IDLE] * 300
    a = run(seq, new_state(seed=7, temperance=0.3))
    assert a == run(seq, new_state(seed=7, temperance=0.3))
    assert a != run(seq, new_state(seed=8, temperance=0.3))


def test_rest_rate_is_the_rest_estimate():
    poses = run([IDLE] * (60 * FPS), new_state(seed=1, temperance=1.0))
    assert 13 <= breaths(poses) <= 15          # 14 / min with full composure (no wobble)


def test_effort_and_fatigue_speed_up_and_deepen_the_breath():
    rest = run([IDLE] * (20 * FPS), new_state(seed=2))
    work = run([WORK] * (20 * FPS), new_state(seed=2))
    assert breaths(work) > 2 * breaths(rest)
    assert work[-1].depth > rest[-1].depth
    tired = run([IDLE] * (20 * FPS), new_state(seed=2, fatigue=0.8))
    assert tired[-1].rate_bpm > rest[-1].rate_bpm and tired[-1].depth > rest[-1].depth


def test_fatigue_builds_with_work_and_fades_slowly_at_rest():
    poses = run([WORK] * (60 * FPS) + [IDLE] * (60 * FPS))
    peak = poses[60 * FPS - 1].fatigue
    assert peak > 0.4
    assert 0.0 < poses[-1].fatigue < peak                  # recovers, but takes minutes
    assert poses[-1].fatigue > peak * 0.5


def test_low_temperance_makes_the_rhythm_irregular():
    def spread(t):
        poses = run([IDLE] * (90 * FPS), new_state(seed=3, temperance=t))
        wraps = [i for i, (a, b) in enumerate(zip(poses, poses[1:])) if b.phase < a.phase]
        gaps = [b - a for a, b in zip(wraps, wraps[1:])]
        return max(gaps) - min(gaps)
    assert spread(1.0) <= 1                                  # metronome (frame rounding only)
    assert spread(0.0) > 10


def test_hits_drop_temperance_and_calm_restores_it():
    s = new_state(temperance=0.8)
    s, pose = step(s, HarmonicInputs("guard", hits_taken=2))
    assert pose.temperance == pytest.approx(0.8 - 0.3, abs=0.01)
    poses = run([IDLE] * (40 * FPS), s)
    assert poses[-1].temperance == pytest.approx(0.8, abs=0.01)


def test_belly_when_composed_chest_and_shoulders_when_tired_or_nervous():
    calm = run([IDLE] * 200, new_state(temperance=1.0))
    nervous = run([IDLE] * 200, new_state(temperance=0.0))
    def peak(poses, k):
        return max(p.offsets_m[k] for p in poses)
    assert peak(calm, "belly_forward") > peak(nervous, "belly_forward")
    assert peak(calm, "shoulder_lift") == 0.0 < peak(nervous, "shoulder_lift")
    assert calm[-1].chest_share < 0.5 < nervous[-1].chest_share


def test_breath_shape_inhales_faster_than_it_exhales():
    assert breath_fill(0.0, 0.4) == pytest.approx(0.0)
    assert breath_fill(0.4, 0.4) == pytest.approx(1.0)
    assert breath_fill(0.999999, 0.4) == pytest.approx(0.0, abs=1e-6)
    assert breath_fill(0.2, 0.4) == pytest.approx(0.5)
    assert breath_fill(0.7, 0.4) == pytest.approx(0.5)


def test_continuity_through_state_changes():
    seq = [IDLE] * 120 + [HarmonicInputs("active")] * 30 + [HarmonicInputs("recovery")] * 30 + \
          [HarmonicInputs("guard", hits_taken=3)] + [HarmonicInputs("guard")] * 200
    poses = run(seq, new_state(seed=5, temperance=0.2, fatigue=0.6))
    p = HarmonicParams()
    limit = p.sternum_travel_m * 0.12          # PLACEHOLDER: < 1.5 mm of sternum per frame at 60 fps
    for a, b in zip(poses, poses[1:]):
        for k in a.offsets_m:
            assert abs(b.offsets_m[k] - a.offsets_m[k]) < limit, (b.frame, k)


def test_never_touches_the_legs_and_noise_is_bounded():
    assert not touches_legs()
    assert all(-1.0 <= noise(9, i / 7.0, 0.13) <= 1.0 for i in range(500))


def test_unknown_state_breathes_as_idle():
    a, b = run([HarmonicInputs("dancing")] * 60), run([IDLE] * 60)
    assert [x.offsets_m for x in a] == [x.offsets_m for x in b]


# --------------------------------------------------------------------------- F2: guard sway and feints ----

GUARD = HarmonicInputs("guard")


def _feints(poses):
    return [p.frame for a, p in zip(poses, poses[1:]) if p.feint and not a.feint]


def test_guard_sway_only_in_guard_and_heavier_when_tired():
    idle_strike = run([HarmonicInputs("active")] * 300, new_state(seed=1))
    assert max(abs(p.angles_deg["trunk_roll"]) for p in idle_strike) < 1e-6       # no sway: the strike owns the body
    fresh = run([GUARD] * 600, new_state(seed=1, temperance=1.0))
    tired = run([GUARD] * 600, new_state(seed=1, temperance=1.0, fatigue=0.9))
    def peak(poses):
        return max(abs(p.angles_deg["trunk_roll"]) for p in poses[300:])
    assert peak(tired) > 1.3 * peak(fresh) > 0


def test_guard_sags_with_fatigue_and_snaps_up_on_a_threat():
    s = new_state(seed=2, fatigue=0.9)
    poses = run([GUARD] * 600, s)
    sagged = poses[-1].angles_deg["arms_pitch"]
    assert sagged > 5.0
    snapped = run([HarmonicInputs("guard", threat=True)] * 30, s.__class__(**{**s.__dict__, **{
        "guard_weight": 1.0, "guard_drop": 0.9}}))
    assert snapped[-1].angles_deg["arms_pitch"] < 0.05 * sagged + 0.1


def test_feints_nervous_more_often_and_shorter_tired_fewer():
    def stats(t, c):
        poses = run([GUARD] * (60 * FPS), new_state(seed=4, temperance=t, fatigue=c))
        starts = _feints(poses)
        lengths = []
        for f in starts:
            end = next((p.frame for p in poses[f:] if not p.feint), None)
            if end is not None:
                lengths.append(end - f)
        return len(starts), (sum(lengths) / len(lengths)) if lengths else 0
    nervous, calm, tired = stats(0.1, 0.0), stats(0.9, 0.0), stats(0.9, 0.9)
    assert nervous[0] > calm[0] > tired[0] > 0
    assert nervous[1] < calm[1]
    assert {p.feint for p in run([GUARD] * (60 * FPS), new_state(seed=4, temperance=0.1))} >= {"shoulder", "tip", "lean"}


def test_no_feint_under_threat_or_outside_guard():
    assert not _feints(run([HarmonicInputs("guard", threat=True)] * 1200, new_state(seed=5)))
    assert not _feints(run([IDLE] * 1200, new_state(seed=5)))


def test_guard_angles_continuous():
    seq = [IDLE] * 120 + [GUARD] * 600 + [HarmonicInputs("startup")] * 20 + [HarmonicInputs("active")] * 10 + \
          [HarmonicInputs("guard", threat=True)] * 60 + [GUARD] * 600
    poses = run(seq, new_state(seed=6, temperance=0.2, fatigue=0.5))
    for a, b in zip(poses, poses[1:]):
        for k in a.angles_deg:
            assert abs(b.angles_deg[k] - a.angles_deg[k]) < 1.5, (b.frame, k)      # PLACEHOLDER: deg per frame


def test_hash_is_uniform_enough_and_stable():
    from character_engine.domain.animation.harmonic import hash01
    xs = [hash01(7, n) for n in range(4000)]
    assert all(0.0 <= x < 1.0 for x in xs)
    assert abs(sum(xs) / len(xs) - 0.5) < 0.02
    assert hash01(7, 123) == hash01(7, 123) != hash01(8, 123)


def test_every_layer_bone_lands_on_a_game_bone():
    """The 2026-12-05 slip: 'L3' / 'T12' are display names; the canonical names are LUMBAR_3 / THORACIC_12."""
    from character_engine.domain.animation.harmonic import ANGLE_BONES, OFFSET_BONES
    from character_engine.domain.rigging.game_rig import canonical_to_game
    game = canonical_to_game()
    for table in (OFFSET_BONES, ANGLE_BONES):
        for bones in table.values():
            for b in bones:
                assert any(c.startswith(b[:-1]) for c in game) if b.endswith("*") else b in game, b


# --------------------------------------------------------------------------- F3: strikes on the breath ----

def _strike(guard_frames=240, startup=20, active=8, recovery=30, after=240, **kw):
    seq = ([GUARD] * guard_frames + [HarmonicInputs("startup")] * startup + [HarmonicInputs("active")] * active
           + [HarmonicInputs("recovery")] * recovery + [GUARD] * after)
    return run(seq, new_state(**kw)), guard_frames


def test_inhale_in_the_startup_exhale_on_impact():
    poses, g = _strike(seed=3)
    end_startup, end_active = poses[g + 19], poses[g + 27]
    assert end_startup.fill > 0.85
    assert end_active.fill < 0.25
    assert end_active.fill < end_startup.fill - 0.6


def test_recovery_breath_deeper_when_tired_and_arms_droop():
    fresh, g = _strike(seed=3, fatigue=0.0)
    tired, _ = _strike(seed=3, fatigue=0.9)
    rec = slice(g + 28, g + 58)
    assert max(p.depth for p in tired[rec]) > max(p.depth for p in fresh[rec]) * 1.3
    assert max(p.angles_deg["arms_pitch"] for p in tired[rec]) > max(p.angles_deg["arms_pitch"] for p in fresh[rec]) + 3


def test_windup_bigger_when_the_sway_was_going_back():
    from math import cos, pi

    from character_engine.domain.animation.harmonic import step
    def windup_at(frames):
        s = new_state(seed=9, temperance=1.0)
        for _ in range(frames):
            s, _ = step(s, GUARD)
        going_back = -cos(2 * pi * s.sway_phase)
        for _ in range(20):
            s, pose = step(s, HarmonicInputs("startup"))
        return going_back, pose.angles_deg["trunk_pitch"]
    samples = [windup_at(f) for f in range(200, 520, 40)]
    back = min(samples, key=lambda x: -x[0])            # sway most clearly going back
    fwd = min(samples, key=lambda x: x[0])              # going forward
    assert back[0] > 0 > fwd[0]
    assert back[1] < fwd[1]                             # drawn back further (more negative pitch)


def test_low_temperance_strikes_tremble():
    calm, g = _strike(seed=4, temperance=1.0)
    nervous, _ = _strike(seed=4, temperance=0.0)
    seg = slice(g + 5, g + 50)
    assert max(abs(p.angles_deg["trunk_twist"]) for p in calm[seg]) < 1e-9
    assert max(abs(p.angles_deg["trunk_twist"]) for p in nervous[seg]) > 0.5


def test_back_to_the_guard_without_a_jump():
    for kw in ({"seed": 1}, {"seed": 2, "temperance": 0.1, "fatigue": 0.8}):
        poses, _ = _strike(**kw)
        for a, b in zip(poses, poses[1:]):
            assert abs(b.fill - a.fill) < 0.3, b.frame            # the impact exhale is sharp, not a jump
            for k in a.angles_deg:
                assert abs(b.angles_deg[k] - a.angles_deg[k]) < 1.5, (b.frame, k)
