"""Cavity event ``ce-cavity/1`` (domain/physics/cavity_event.py) and organ-level materials (materials/organs.py)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from character_engine.domain.anatomy.reference.source import ProvenanceState
from character_engine.domain.materials import MATERIALS, MaterialKind, material, material_table
from character_engine.domain.materials.cavitation import CavitationMedium, cavitation
from character_engine.domain.materials.organs import (
    ORGAN_BY_REGION,
    ORGANS,
    OrganKind,
    bulk_density_kg_m3,
    organ,
    organ_for,
    organ_table,
)
from character_engine.domain.physics.body_strike import LayeredBody
from character_engine.domain.physics.cavitation import P_ATM_PA, Projectile
from character_engine.domain.physics.cavity_event import (
    SCHEMA,
    CavityEvent,
    frames,
    projectile_position_m,
    radius_at,
    rayleigh_time_s,
    shot_cavity,
)
from character_engine.domain.tissue import BodyRegion

DATA = Path(__file__).resolve().parents[2] / "src" / "character_engine" / "data" / "anatomy" / "human_adult_206.json"


@pytest.fixture(scope="module")
def body():
    bones = json.loads(DATA.read_text(encoding="utf-8"))["bones"]
    pts = {b["canonical_name"]: tuple(tuple(b[k][c] for c in "xyz") for k in ("head", "tail")) for b in bones}
    return LayeredBody(pts)


@pytest.fixture(scope="module")
def thorax(body):
    return shot_cavity(body, "thorax", Projectile.lead_ball())


# --- organ-level materials -----------------------------------------------------------------------------------------

def test_organs_have_ranges_openpbr_looks_and_no_proven_value():
    for kind, m in ORGANS.items():
        for name in m.mechanical.__dataclass_fields__:
            q = getattr(m.mechanical, name)
            if q is not None:
                assert q.low <= q.value <= q.high, (kind, name)
                assert q.provenance not in (ProvenanceState.PROVEN, ProvenanceState.DERIVED), (kind, name)
        assert m.optical.provenance == ProvenanceState.ASSUMED
        assert all(0.0 <= c <= 1.0 for c in m.optical.base_color)
    table = json.loads(json.dumps(organ_table()))
    assert {row["kind"] for row in table} == {k.value for k in OrganKind}
    assert set(table[0]) == set(material_table()[0])                 # same shape as the catalogue dump


def test_the_catalogue_is_untouched_by_the_organs():
    assert {k.value for k in MATERIALS} == {k.value for k in MaterialKind}
    assert not {k.value for k in OrganKind} & {k.value for k in MaterialKind}
    assert material(MaterialKind.VISCERA).mechanical.density.value == 600.0


def test_brain_is_not_a_lung_and_cavities_resolve_by_region():
    assert organ(OrganKind.BRAIN).mechanical.density.value > 1000.0 > organ(OrganKind.LUNG).mechanical.density.value
    assert ORGAN_BY_REGION[BodyRegion.HEAD] is OrganKind.BRAIN and organ_for(BodyRegion.THORAX) is OrganKind.LUNG
    assert organ_for(BodyRegion.ABDOMEN) is OrganKind.HOLLOW_VISCUS
    for kind in OrganKind:                                           # cavitation reads the organ values, no copies
        assert cavitation(CavitationMedium(kind.value)).density is organ(kind).mechanical.density


def test_garment_bulk_density_comes_from_the_areal_density():
    wool = material(MaterialKind.CLOTH_WOOL).mechanical
    assert bulk_density_kg_m3(wool, 0.003) == pytest.approx(0.35 / 0.003)
    assert bulk_density_kg_m3(wool, 0.003) < wool.density.value / 10.0
    padded = material(MaterialKind.PADDED_CLOTH).mechanical
    assert bulk_density_kg_m3(padded, 0.02) == pytest.approx(padded.density.value)
    muscle = material(MaterialKind.MUSCLE).mechanical
    assert bulk_density_kg_m3(muscle, 0.03) == muscle.density.value


# --- event ---------------------------------------------------------------------------------------------------------

def test_event_round_trips_through_json(thorax):
    _, e = thorax
    d = json.loads(json.dumps(e.to_dict()))
    assert d["schema"] == SCHEMA and d["pulse"] == "half_sine"
    assert CavityEvent.from_dict(d).to_dict() == e.to_dict()
    with pytest.raises(ValueError):
        CavityEvent.from_dict({**d, "schema": "ce-cavity/0"})


def test_frame_is_orthonormal_and_points_into_the_body(body, thorax):
    _, e = thorax
    x, y, z = e.frame_x, e.frame_y, e.frame_z
    dot = lambda a, b: sum(p * q for p, q in zip(a, b))  # noqa: E731
    for v in (x, y, z):
        assert dot(v, v) == pytest.approx(1.0, abs=1e-5)
    assert dot(x, y) == pytest.approx(0.0, abs=1e-5) and dot(y, z) == pytest.approx(0.0, abs=1e-5)
    assert z == pytest.approx((0.0, 1.0, 0.0), abs=1e-6)             # shot from the front (-Y) goes towards +Y
    lc = body.capsules["thorax"]
    assert lc.signed_distance(e.entry_point_m) == pytest.approx(0.0, abs=1e-3)   # the block axis is not exactly vertical
    inside = tuple(e.entry_point_m[i] + 0.05 * z[i] for i in range(3))
    assert lc.signed_distance(inside) < 0.0


def test_rings_follow_the_result(thorax):
    r, e = thorax
    assert e.path_length_m == pytest.approx(2.0 * 0.13, abs=1e-6) and e.rings[-1].s_m == e.path_length_m
    s = [g.s_m for g in e.rings]
    t = [g.arrival_s for g in e.rings]
    assert s == sorted(s) and t == sorted(t) and t[0] > 0.0
    assert max(g.cavity_radius_m for g in e.rings if not g.sheet) == pytest.approx(r.max_temporary_radius_m, rel=0.02)
    assert e.path_length_m / 400.0 < t[-1] < e.path_length_m / e.summary["exit_speed_m_s"]
    for g in e.rings:
        if g.medium in ("bone", "air"):
            assert g.cavity_radius_m == 0.0 and g.duration_s == 0.0
        if g.cavity_radius_m > 0.0:
            assert g.cavity_radius_m > g.permanent_radius_m and 1.0e-4 < g.duration_s < 0.05
    assert e.summary["exited"] and e.summary["confined"] is None and e.summary["wound_width_m"] == 0.0175
    assert e.duration_s == pytest.approx(max(g.arrival_s + g.duration_s for g in e.rings))


def test_pulse_opens_to_the_peak_and_closes_to_the_channel(thorax):
    _, e = thorax
    g = max(e.rings, key=lambda ring: ring.cavity_radius_m)
    assert radius_at(g, g.arrival_s - 1e-6) == 0.0
    assert radius_at(g, g.arrival_s) == pytest.approx(g.permanent_radius_m)
    assert radius_at(g, g.arrival_s + 0.5 * g.duration_s) == pytest.approx(g.cavity_radius_m)
    assert radius_at(g, g.arrival_s + g.duration_s + 1e-6) == g.permanent_radius_m
    par = cavitation(CavitationMedium(g.medium))
    t_r = rayleigh_time_s(g.cavity_radius_m, par.density.value, P_ATM_PA + par.cavity_strength.value)
    assert g.duration_s == pytest.approx(2.0 * t_r, rel=1e-4)
    assert rayleigh_time_s(0.05, 1000.0, 1.0e5) == pytest.approx(0.915 * 0.05 * math.sqrt(1000.0 / 1.0e5))


def test_frames_play_the_whole_event_in_slow_motion(thorax):
    _, e = thorax
    fr = frames(e, fps=24.0, slow_motion=200.0)
    assert fr[0]["projectile_s_m"] == 0.0 and all(r == 0.0 for r in fr[0]["radii_m"])
    assert len(fr[0]["radii_m"]) == len(e.rings)
    assert fr[-1]["t_s"] >= e.duration_s and fr[-1]["projectile_s_m"] is None
    assert fr[-1]["radii_m"] == [g.permanent_radius_m for g in e.rings]
    assert max(max(f["radii_m"]) for f in fr) > 0.8 * max(g.cavity_radius_m for g in e.rings)
    assert len(frames(e, 24.0, 400.0)) > len(fr)
    with pytest.raises(ValueError):
        frames(e, 0.0)


def test_a_ball_that_stops_stays_where_it_stopped(body):
    r, e = shot_cavity(body, "thigh.L", Projectile.lead_ball(speed_m_s=150.0))
    assert not r.exited and e.summary["stopped_in"] == "bone" and e.summary["exit_speed_m_s"] == 0.0
    assert e.path_length_m < 2.0 * body.capsules["thigh.L"].skin_radius
    assert projectile_position_m(e, 1.0) == e.path_length_m
    assert projectile_position_m(e, 0.0) == 0.0


def test_head_event_carries_the_confined_burst(body):
    _, e = shot_cavity(body, "head", Projectile.lead_ball())
    c = e.summary["confined"]
    assert c["burst"] and c["overpressure_pa"] > c["burst_pressure_pa"] and e.summary["segment_burst"]
    assert any(g.outcome == "rupture" and not g.sheet for g in e.rings)


def test_liver_event_differs_from_the_bowel_event(body):
    _, bowel = shot_cavity(body, "abdomen", Projectile.lead_ball())
    _, liver = shot_cavity(body, "abdomen", Projectile.lead_ball(), viscera=CavitationMedium.SOLID_ORGAN)
    assert {g.medium for g in liver.rings} >= {"solid_organ"} and "solid_organ" not in {g.medium for g in bowel.rings}
    assert liver.summary["wound_width_m"] > bowel.summary["wound_width_m"]
