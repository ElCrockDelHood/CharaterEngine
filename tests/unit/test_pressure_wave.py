"""Acoustic material data (materials/acoustics.py) and the pressure wave behind a wall (physics/pressure_wave.py)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from character_engine.domain.anatomy.reference.source import ProvenanceState
from character_engine.domain.materials import MaterialKind, OuterLayer, layered_capsule, material
from character_engine.domain.materials.acoustics import (
    ACOUSTICS,
    acoustic_table,
    acoustics,
    impedance,
    pressure_reflection,
    pressure_transmission,
    wood_sound_speed,
)
from character_engine.domain.materials.cavitation import CavitationMedium
from character_engine.domain.physics.body_strike import LayeredBody
from character_engine.domain.physics.pressure_wave import (
    GRADES,
    PLATE_RADIUS_M,
    SCHEMA,
    PressureWaveEvent,
    axial_ratio,
    blow_pressure_wave,
    depth_for_ratio,
    frames,
    front_depth_m,
    front_speed_m_s,
    piston_pressure_pa,
    pressure_at,
    pressure_wave_through,
    strike_pressure_wave,
)
from character_engine.domain.physics.strike_model import Striker, strike_blunt

DATA = Path(__file__).resolve().parents[2] / "src" / "character_engine" / "data" / "anatomy" / "human_adult_206.json"
PUNCH = Striker(2.9, 9.1, 0.04)
MACE = Striker(1.5, 20.0, 0.02)
PUSH = Striker(20.0, 2.0, 0.05)


def _points():
    bones = json.loads(DATA.read_text(encoding="utf-8"))["bones"]
    return {b["canonical_name"]: tuple(tuple(b[k][c] for c in "xyz") for k in ("head", "tail")) for b in bones}


@pytest.fixture(scope="module")
def body():
    return LayeredBody(_points())


@pytest.fixture(scope="module")
def padded():
    return LayeredBody(_points(), garments={"thorax": [OuterLayer("gambeson", MaterialKind.PADDED_CLOTH, 0.02, 0.0)]})


# --- acoustic material data ----------------------------------------------------------------------------------------

def test_every_medium_has_a_sound_speed_with_a_range_and_nothing_is_proven():
    assert set(ACOUSTICS) == set(CavitationMedium)
    for medium, par in ACOUSTICS.items():
        q = par.sound_speed
        assert 0.0 < q.low <= q.value <= q.high, medium
        assert q.provenance in (ProvenanceState.ESTIMATE, ProvenanceState.ASSUMED), medium
        assert par.impedance == pytest.approx(par.density_kg_m3 * q.value)
    assert [m for m, p in ACOUSTICS.items() if p.gas_filled] == [CavitationMedium.LUNG]
    assert len(acoustic_table()) == len(ACOUSTICS)


def test_lung_sound_speed_is_woods_equation_and_far_below_water_like_tissue():
    c = wood_sound_speed(300.0)
    phi = (1060.0 - 300.0) / (1060.0 - 1.1)
    assert c == pytest.approx(math.sqrt(1.4 * 101325.0 / (phi * 300.0)))
    assert acoustics(CavitationMedium.LUNG).sound_speed.value == pytest.approx(c, abs=0.05)
    assert 20.0 < c < 45.0
    assert acoustics(CavitationMedium.MUSCLE).sound_speed.value > 50.0 * c
    with pytest.raises(ValueError):
        wood_sound_speed(1100.0)


def test_catalogue_elastic_constants_cannot_give_the_sound_speed():
    # the reason the sound speed is its own column: E / (3 (1 - 2 nu)) of muscle is far too soft
    mech = material(MaterialKind.MUSCLE).mechanical
    bulk = mech.youngs_modulus.value / (3.0 * (1.0 - 2.0 * mech.poisson_ratio.value))
    assert math.sqrt(bulk / mech.density.value) < 100.0
    assert acoustics(CavitationMedium.MUSCLE).sound_speed.low > 1500.0


def test_interface_coefficients():
    assert pressure_transmission(5.0, 5.0) == pytest.approx(1.0)
    assert pressure_reflection(5.0, 5.0) == pytest.approx(0.0)
    z1, z2 = impedance(CavitationMedium.MUSCLE), impedance(CavitationMedium.LUNG)
    assert pressure_transmission(z1, z2) == pytest.approx(1.0 + pressure_reflection(z1, z2))
    assert pressure_reflection(z1, z2) < -0.99            # a short pulse comes back from the lung as tension
    assert pressure_transmission(z1, z2) < 0.01
    assert impedance(CavitationMedium.PADDED_CLOTH, 250.0) == pytest.approx(250.0 * 340.0)


# --- closed formulas -----------------------------------------------------------------------------------------------

def test_front_speed_is_acoustic_for_a_slow_piston_and_steepens_in_a_foam():
    assert front_speed_m_s(30.0, 1e-6, True) == pytest.approx(30.0, rel=1e-6)
    assert front_speed_m_s(30.0, 10.0, True) > 30.0
    assert front_speed_m_s(1500.0, 10.0, False) == 1500.0
    par = acoustics(CavitationMedium.LUNG)
    slow = piston_pressure_pa(CavitationMedium.LUNG, 0.01)
    assert slow == pytest.approx(par.impedance * 0.01, rel=1e-3)
    assert piston_pressure_pa(CavitationMedium.LUNG, 10.0) > par.impedance * 10.0


def test_axial_ratio_and_its_inverse():
    a = 0.08
    assert axial_ratio(0.0, a) == 1.0
    assert axial_ratio(a, a) == pytest.approx(1.0 - 0.5 ** 1.5)
    ratios = [axial_ratio(z, a) for z in (0.01, 0.05, 0.1, 0.3)]
    assert ratios == sorted(ratios, reverse=True)
    for r in (0.9, 0.5, 0.1):
        assert axial_ratio(depth_for_ratio(r, a), a) == pytest.approx(r)
    assert depth_for_ratio(1.0, a) == 0.0 and depth_for_ratio(0.0, a) == math.inf


# --- the wave behind the wall --------------------------------------------------------------------------------------

def test_thorax_blow_drives_a_wave_into_the_lung(body):
    outcome, wave = strike_pressure_wave(body, "thorax", PUNCH)
    assert outcome == strike_blunt(body, "thorax", PUNCH)                 # the strike model is untouched
    assert (wave.content, wave.regime, wave.lumped_valid) == ("lung", "wave", True)
    assert wave.wall_transit_s < 1e-4 < wave.content_transit_s < wave.loading_time_s
    assert [r.shell for r in wave.rows] == ["skin", "fat", "muscle", "tendon", "bone"]
    assert wave.patch_radius_m == pytest.approx(PUNCH.contact_radius_m + wave.wall_thickness_m, abs=1e-6)
    assert wave.patch_mass_kg == pytest.approx(
        math.pi * wave.patch_radius_m ** 2 * sum(r.areal_mass_kg_m2 for r in wave.rows), rel=1e-3)
    u = PUNCH.effective_mass_kg * PUNCH.speed_m_s / (PUNCH.effective_mass_kg + wave.patch_mass_kg)
    assert wave.wall_speed_m_s == pytest.approx(u, rel=1e-3)
    assert wave.wall_speed_m_s < PUNCH.speed_m_s
    assert wave.pressure_pa == pytest.approx(piston_pressure_pa(CavitationMedium.LUNG, wave.wall_speed_m_s), rel=1e-3)
    assert wave.front_speed_m_s > acoustics(CavitationMedium.LUNG).sound_speed.value
    assert wave.thresholds_pa == tuple(sorted(wave.thresholds_pa))
    assert wave.viscous_criterion_m_s == pytest.approx(
        wave.wall_speed_m_s * wave.deflection_m / (2.0 * body.capsules["thorax"].skin_radius), rel=1e-3)
    assert wave.interface_reflection < -0.99 and 0.0 < wave.short_pulse_transmission < 0.01


def test_grades_follow_the_blow(body):
    push = strike_pressure_wave(body, "thorax", PUSH)[1]
    punch = strike_pressure_wave(body, "thorax", PUNCH)[1]
    mace = strike_pressure_wave(body, "thorax", MACE)[1]
    assert push.pressure_pa < punch.pressure_pa < mace.pressure_pa
    assert GRADES.index(push.grade) <= GRADES.index(punch.grade) <= GRADES.index(mace.grade)
    assert (push.grade, push.contused, push.probability, push.zones) == ("none", False, 0.0, ())
    assert mace.contused and mace.grade in ("contusion", "severe") and mace.probability > 0.5
    assert not punch.contused and 0.0 < punch.probability < 0.5


def test_zones_are_nested_half_ellipsoids_inside_the_lung(body):
    mace = strike_pressure_wave(body, "thorax", MACE)[1]
    assert [z.grade for z in mace.zones] == list(GRADES[1:1 + len(mace.zones)])
    depths = [z.depth_m for z in mace.zones]
    assert depths == sorted(depths, reverse=True)
    for z in mace.zones:
        assert 0.0 < z.depth_m <= mace.content_depth_m
        assert z.volume_m3 == pytest.approx(2.0 / 3.0 * math.pi * z.radius_m ** 2 * z.depth_m, rel=1e-4)
        if z.depth_m < mace.content_depth_m:
            assert mace.pressure_pa * axial_ratio(z.depth_m, mace.patch_radius_m) == pytest.approx(z.threshold_pa,
                                                                                                   rel=1e-3)


def test_padding_slows_the_wall(body, padded):
    bare = strike_pressure_wave(body, "thorax", MACE)[1]
    worn = strike_pressure_wave(padded, "thorax", MACE)[1]
    assert worn.rows[0].shell == "gambeson"
    assert worn.patch_radius_m > bare.patch_radius_m and worn.patch_mass_kg > bare.patch_mass_kg
    assert worn.wall_speed_m_s < bare.wall_speed_m_s and worn.pressure_pa < bare.pressure_pa


def test_a_rigid_plate_moves_as_a_whole(body):
    lc = layered_capsule(body.placements["thorax"], (OuterLayer("cuirass", MaterialKind.ARMOR_STEEL, 0.002, 0.005),))
    hammer = Striker(2.5, 15.0, 0.005)
    bare = pressure_wave_through(body.capsules["thorax"], hammer, 8000.0, 2.3, 1.6e5)
    worn = pressure_wave_through(lc, hammer, 8000.0, 2.3, 1.6e5)
    assert worn.patch_radius_m >= PLATE_RADIUS_M > bare.patch_radius_m
    assert worn.wall_speed_m_s < bare.wall_speed_m_s
    assert [r.shell for r in worn.rows][:2] == ["cuirass", "cuirass_gap"]


def test_water_like_content_carries_no_wave_and_limbs_have_no_content(body):
    for segment, content in (("head", "brain"), ("abdomen", "hollow_viscus")):
        outcome, wave, event = blow_pressure_wave(body, segment, PUNCH)
        assert (wave.content, wave.regime) == (content, "quasi_static")
        assert wave.pressure_pa is None and wave.grade is None and wave.zones == () and event is None
        assert wave.content_transit_s < 0.1 * wave.loading_time_s
    with pytest.raises(ValueError):
        strike_pressure_wave(body, "thigh.L", PUNCH)


# --- event ---------------------------------------------------------------------------------------------------------

def test_event_round_trips_and_is_ordered(body):
    _, wave, event = blow_pressure_wave(body, "thorax", MACE)
    d = json.loads(json.dumps(event.to_dict()))
    assert d["schema"] == SCHEMA and PressureWaveEvent.from_dict(d) == PressureWaveEvent.from_dict(event.to_dict())
    assert PressureWaveEvent.from_dict(d).to_dict() == d
    with pytest.raises(ValueError):
        PressureWaveEvent.from_dict({**d, "schema": "ce-cavity/1"})
    x, y, z = event.frame_x, event.frame_y, event.frame_z
    for a, b in ((x, y), (y, z), (x, z)):
        assert sum(p * q for p, q in zip(a, b)) == pytest.approx(0.0, abs=1e-3)
    assert z == pytest.approx((0.0, 1.0, 0.0), abs=1e-6)                  # blow from the front goes inward
    s = event.samples
    assert s[0].z_m == 0.0 and s[0].arrival_s == pytest.approx(wave.wall_transit_s)
    assert s[-1].z_m == pytest.approx(wave.content_depth_m)
    assert all(a.arrival_s < b.arrival_s and a.peak_pressure_pa > b.peak_pressure_pa for a, b in zip(s, s[1:]))
    assert s[0].peak_pressure_pa == wave.pressure_pa and s[0].grade == wave.grade
    assert event.content_start_m == wave.wall_thickness_m
    assert event.duration_s == pytest.approx(s[-1].arrival_s + wave.loading_time_s)
    assert event.zones == wave.zones


def test_playback_is_a_half_sine_behind_a_moving_front(body):
    _, _, event = blow_pressure_wave(body, "thorax", MACE)
    first, t_p = event.samples[0], event.pulse_duration_s
    assert pressure_at(first, first.arrival_s - 1e-6, t_p) == 0.0
    assert pressure_at(first, first.arrival_s + 0.5 * t_p, t_p) == pytest.approx(first.peak_pressure_pa)
    assert pressure_at(first, first.arrival_s + t_p + 1e-6, t_p) == 0.0
    assert front_depth_m(event, 0.0) is None
    assert front_depth_m(event, event.duration_s) == event.samples[-1].z_m
    fr = frames(event, fps=24.0, slow_motion=50.0)
    assert len(fr) == math.ceil(event.duration_s * 24.0 * 50.0) + 3
    fronts = [f["front_z_m"] for f in fr if f["front_z_m"] is not None]
    assert fronts == sorted(fronts) and fronts[-1] == event.samples[-1].z_m
    assert all(len(f["pressure_pa"]) == len(event.samples) for f in fr)
    assert max(max(f["pressure_pa"]) for f in fr) <= first.peak_pressure_pa
    with pytest.raises(ValueError):
        frames(event, fps=0.0)
