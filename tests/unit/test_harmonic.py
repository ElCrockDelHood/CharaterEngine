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


def test_unknown_state_counts_as_idle():
    assert run([HarmonicInputs("dancing")] * 60) == run([IDLE] * 60)
