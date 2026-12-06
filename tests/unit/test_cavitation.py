"""Cavitation (A37): material face (domain/materials/cavitation.py) and models (domain/physics/cavitation.py)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from character_engine.domain.anatomy.reference.source import ProvenanceState
from character_engine.domain.materials import MaterialKind, OuterLayer, layered_capsule
from character_engine.domain.materials.cavitation import (
    CAVITATION,
    CONTUSION,
    RUPTURE,
    CavitationMedium,
    cavitation,
    cavitation_table,
    medium_for,
)
from character_engine.domain.physics.body_strike import LayeredBody
from character_engine.domain.physics.cavitation import (
    GENT_FACTOR,
    P_ATM_PA,
    P_VAPOUR_37C_PA,
    Projectile,
    contrecoup,
    contrecoup_of,
    gunshot_wound,
    hoop_stretch,
    stretch_onset_speed_m_s,
    stretch_radius_ratio,
    temporary_cavity_through,
    temporary_radius_ratio,
    tension_threshold_pa,
)
from character_engine.domain.physics.head_kinematics import head_kinematics
from character_engine.domain.tissue import BodyRegion
from character_engine.domain.trauma import WoundType, assess_wound

DATA = Path(__file__).resolve().parents[2] / "src" / "character_engine" / "data" / "anatomy" / "human_adult_206.json"
M = CavitationMedium
NO_CAVITATION = (M.BONE, M.ARMOR_STEEL, M.CLOTH_WOOL, M.PADDED_CLOTH, M.AIR)


@pytest.fixture(scope="module")
def body():
    bones = json.loads(DATA.read_text(encoding="utf-8"))["bones"]
    pts = {b["canonical_name"]: tuple(tuple(b[k][c] for c in "xyz") for k in ("head", "tail")) for b in bones}
    return LayeredBody(pts)


# --- material face -------------------------------------------------------------------------------------------------

def test_every_catalogue_material_has_a_cavitation_answer():
    for kind in MaterialKind:
        for region in (None, BodyRegion.HEAD, BodyRegion.THORAX, BodyRegion.ABDOMEN):
            par = cavitation(medium_for(kind, region))
            assert par.temporary_cavity or par.tension_cavitation or par.reason, kind


def test_media_that_cannot_cavitate_say_why():
    for medium in NO_CAVITATION:
        par = cavitation(medium)
        assert not par.temporary_cavity and not par.tension_cavitation
        assert par.reason.startswith("no cavitation"), medium
        assert tension_threshold_pa(medium) is None and stretch_onset_speed_m_s(medium) is None


def test_viscera_is_resolved_by_region():
    assert medium_for(MaterialKind.VISCERA, BodyRegion.HEAD) is M.BRAIN
    assert medium_for(MaterialKind.VISCERA, BodyRegion.THORAX) is M.LUNG
    assert medium_for(MaterialKind.VISCERA, BodyRegion.ABDOMEN) is M.HOLLOW_VISCUS
    assert medium_for(MaterialKind.VISCERA, BodyRegion.ABDOMEN, viscera=M.SOLID_ORGAN) is M.SOLID_ORGAN


def test_no_value_is_proven_and_every_value_has_a_range():
    for par in CAVITATION.values():
        for q in (par.density, par.youngs_modulus, par.cavity_strength, par.failure_stretch):
            if q is not None:
                assert q.provenance is not ProvenanceState.PROVEN and q.low <= q.value <= q.high
        if par.failure_stretch is not None:
            assert par.failure_stretch.low > 1.0 and par.stretch_outcome in (CONTUSION, RUPTURE)
    assert len(json.loads(json.dumps(cavitation_table()))) == len(CavitationMedium)


def test_catalogue_materials_reuse_the_catalogue_density_and_modulus():
    from character_engine.domain.materials import material
    for kind, medium in ((MaterialKind.MUSCLE, M.MUSCLE), (MaterialKind.BONE, M.BONE), (MaterialKind.SKIN, M.SKIN)):
        assert cavitation(medium).density is material(kind).mechanical.density
        assert cavitation(medium).youngs_modulus is material(kind).mechanical.youngs_modulus


# --- temporary cavity ----------------------------------------------------------------------------------------------

def test_radius_ratio_matches_the_energy_balance():
    par = cavitation(M.MUSCLE)
    v, cd = 350.0, 0.3
    p_c = P_ATM_PA + par.cavity_strength.value
    ratio = temporary_radius_ratio(M.MUSCLE, v, cd)
    assert math.pi * (ratio ** 2 - 1.0) * p_c == pytest.approx(0.5 * par.density.value * cd * math.pi * v * v)
    assert temporary_radius_ratio(M.MUSCLE, 0.0) == 1.0
    assert temporary_radius_ratio(M.MUSCLE, 400.0) > temporary_radius_ratio(M.MUSCLE, 200.0) > 1.0


def test_stretch_radius_is_where_the_hoop_stretch_equals_the_failure_stretch():
    r_p = 0.005
    for medium in (M.MUSCLE, M.BRAIN, M.SOLID_ORGAN, M.LUNG):
        cavity = r_p * temporary_radius_ratio(medium, 400.0)
        r_d = r_p * stretch_radius_ratio(medium, 400.0)
        assert hoop_stretch(r_d, cavity, r_p) == pytest.approx(cavitation(medium).failure_stretch.value)
        v_star = stretch_onset_speed_m_s(medium)
        assert stretch_radius_ratio(medium, v_star) == pytest.approx(1.0)


def test_lung_tolerates_the_cavity_better_than_muscle_and_muscle_better_than_liver_and_brain():
    lung, muscle, liver, brain = (stretch_radius_ratio(m, 400.0) for m in (M.LUNG, M.MUSCLE, M.SOLID_ORGAN, M.BRAIN))
    assert lung < muscle < liver < brain
    assert cavitation(M.LUNG).stretch_outcome == CONTUSION and cavitation(M.MUSCLE).stretch_outcome == CONTUSION
    assert cavitation(M.SOLID_ORGAN).stretch_outcome == RUPTURE and cavitation(M.BRAIN).stretch_outcome == RUPTURE


def test_hand_weapons_stay_below_the_stretch_threshold_of_the_body_wall():
    melee_speed = 30.0                                   # faster than any blade tip or fist in the move tables
    for medium in (M.SKIN, M.MUSCLE, M.TENDON):
        assert stretch_onset_speed_m_s(medium, drag_coefficient=1.0) > melee_speed
        assert stretch_radius_ratio(medium, melee_speed, 1.0) < 1.0
    # where the threshold is passed (fat, organs) the zone is a fraction of a 2 mm blade half-thickness
    for medium in (M.FAT, M.BRAIN, M.SOLID_ORGAN, M.HOLLOW_VISCUS):
        assert 0.002 * (stretch_radius_ratio(medium, melee_speed, 1.0) - 1.0) < 0.005


def test_musket_ball_energy_is_conserved_and_split(body):
    ball = Projectile.lead_ball()
    assert ball.mass_kg == pytest.approx(0.0318, abs=5e-4)
    for name, lc in body.capsules.items():
        r = temporary_cavity_through(lc, ball)
        assert r.deposited_j + r.residual_j == pytest.approx(r.energy_in_j, abs=1e-2), name
        assert sum(row.crush_j + row.radial_j for row in r.rows) == pytest.approx(r.deposited_j, rel=1e-3), name
        assert r.exited == (r.stopped_in == "through") and (r.residual_j > 0.0) == r.exited
        speeds = [row.speed_in_m_s for row in r.rows] + [r.rows[-1].speed_out_m_s]
        assert speeds == sorted(speeds, reverse=True), name


def test_a_slow_ball_stops_inside_and_a_fast_one_makes_a_wider_cavity(body):
    lc = body.capsules["thigh.L"]
    slow = temporary_cavity_through(lc, Projectile.lead_ball(speed_m_s=150.0))
    fast = temporary_cavity_through(lc, Projectile.lead_ball(speed_m_s=400.0))
    assert not slow.exited and slow.residual_j == 0.0 and slow.stopped_in == "bone"
    assert fast.max_temporary_radius_m > slow.max_temporary_radius_m > slow.permanent_radius_m
    assert fast.max_contusion_radius_m > slow.max_contusion_radius_m > 0.0
    assert fast.max_rupture_radius_m == 0.0              # muscle bruises, it does not tear
    assert fast.wound_width_m == pytest.approx(2.0 * fast.permanent_radius_m)


def test_bone_and_garments_form_no_cavity_and_thin_layers_are_sheets(body):
    pl = body.placements["thorax"]
    lc = layered_capsule(pl, (OuterLayer("vest", MaterialKind.PADDED_CLOTH, 0.02, 0.0),
                              OuterLayer("coat", MaterialKind.CLOTH_WOOL, 0.002, 0.01)))
    r = temporary_cavity_through(lc, Projectile.lead_ball())
    by_medium = {}
    for row in r.rows:
        by_medium.setdefault(row.medium, []).append(row)
    for medium in ("bone", "cloth_wool", "padded_cloth", "air"):
        assert all(row.temporary_radius_m == 0.0 and row.stretch_outcome is None for row in by_medium[medium])
    assert all(row.sheet for row in by_medium["skin"] + by_medium["tendon"])
    assert by_medium["lung"][0].stretch_outcome == CONTUSION and not by_medium["lung"][0].sheet
    bare = temporary_cavity_through(body.capsules["thorax"], Projectile.lead_ball())
    assert r.residual_j < bare.residual_j                # the garments only slow the ball


def test_steel_plate_is_rejected(body):
    lc = layered_capsule(body.placements["forearm.L"], (OuterLayer("bracer", MaterialKind.ARMOR_STEEL, 0.0015, 0.0),))
    with pytest.raises(ValueError, match="steel"):
        temporary_cavity_through(lc, Projectile.lead_ball())


def test_liver_shot_tears_and_bowel_shot_bruises(body):
    lc = body.capsules["abdomen"]
    bowel = temporary_cavity_through(lc, Projectile.lead_ball())
    liver = temporary_cavity_through(lc, Projectile.lead_ball(), viscera=M.SOLID_ORGAN)
    assert bowel.max_rupture_radius_m == 0.0 and bowel.max_contusion_radius_m > 0.0
    assert liver.max_rupture_radius_m > liver.permanent_radius_m
    assert liver.wound_width_m > bowel.wound_width_m


def test_skull_confines_the_cavity_and_bursts_only_above_an_energy(body):
    lc = body.capsules["head"]
    fast = temporary_cavity_through(lc, Projectile.lead_ball(speed_m_s=400.0))
    slow = temporary_cavity_through(lc, Projectile.lead_ball(speed_m_s=150.0))
    assert fast.confined is not None and fast.confined.burst and not slow.confined.burst
    c = fast.confined
    assert c.overpressure_pa == pytest.approx(math.sqrt(2.0 * 2.2e9 * c.radial_j / c.volume_m3), rel=1e-3)
    assert fast.max_rupture_radius_m <= lc.shell("viscera").r_outer + 1e-9
    assert temporary_cavity_through(body.capsules["thorax"], Projectile.lead_ball()).confined is None


def test_gunshot_wound_goes_through_the_unchanged_assessment(body):
    lc = body.capsules["thorax"]
    r = temporary_cavity_through(lc, Projectile.lead_ball())
    w = gunshot_wound(lc.placement.weight_bone, r)
    assert w.wound_type is WoundType.GUNSHOT and w.energy_j == r.deposited_j and w.width_m == round(r.wound_width_m, 4)
    a = assess_wound(w, lc.profile)
    assert "cavity_penetration" in a.tags and a.is_lethal


def test_projectile_rejects_nonsense():
    with pytest.raises(ValueError):
        Projectile(0.0, 100.0, 0.01)
    with pytest.raises(ValueError):
        Projectile(0.01, -1.0, 0.01)


# --- tension cavitation --------------------------------------------------------------------------------------------

def test_tension_threshold_is_ambient_minus_vapour_plus_the_elastic_limit():
    assert tension_threshold_pa(M.BLOOD).value == pytest.approx(P_ATM_PA - P_VAPOUR_37C_PA)
    brain = tension_threshold_pa(M.BRAIN)
    e = cavitation(M.BRAIN).youngs_modulus
    assert brain.value == pytest.approx(P_ATM_PA - P_VAPOUR_37C_PA + GENT_FACTOR * e.value)
    assert brain.low < brain.value < brain.high and brain.provenance is ProvenanceState.ESTIMATE
    assert tension_threshold_pa(M.MUSCLE).value > brain.value          # stiffer solid, harder to cavitate
    for medium in (M.TENDON, M.LUNG):
        assert tension_threshold_pa(medium) is None and cavitation(medium).reason


def test_contrecoup_onset_needs_more_than_a_hundred_g():
    low, high = contrecoup(60.0), contrecoup(200.0)
    assert not low.onset_possible and high.onset_possible
    assert 100.0 < low.critical_g < 150.0 and low.critical_g == high.critical_g
    assert contrecoup(low.critical_g + 0.5).onset_possible and not contrecoup(low.critical_g - 0.5).onset_possible
    assert high.min_absolute_pressure_pa < 0.0 < low.min_absolute_pressure_pa
    assert contrecoup(100.0, neutral_fraction=1.0).tension_pa == pytest.approx(2.0 * contrecoup(100.0).tension_pa)
    with pytest.raises(ValueError):
        contrecoup(50.0, medium=M.LUNG)
    with pytest.raises(ValueError):
        contrecoup(-1.0)


def test_contrecoup_of_a_head_blow_uses_the_cranial_cavity(body):
    lc = body.capsules["head"]
    punch = contrecoup_of(head_kinematics(3900.0, 5.2), lc)             # hard punch, about 76 g
    club = contrecoup_of(head_kinematics(9000.0, 5.2), lc)              # about 176 g
    assert punch.span_m == pytest.approx(2.0 * lc.shell("viscera").r_outer)
    assert not punch.onset_possible and club.onset_possible
    assert punch.index < 1.0 < club.index
