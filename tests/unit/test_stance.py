import math

import pytest

from character_engine.domain.animation.judo_locomotion import POSITION_ID
from character_engine.domain.animation.stance import (
    IN_TRANSITION,
    POSITION_IDS,
    POSITIONS,
    Facing,
    facing_for,
    feet_for,
    feet_from_points,
    free_foot,
    kuzushi_vector,
    position_of,
    positions_table,
    relative_direction,
    support_polygon,
)

UKE = Facing(0.0, 0.0, 0.0)          # facing -Y, his left is +X


def test_vocabulary_matches_the_spec_and_the_locomotion_id():
    assert set(POSITION_IDS) == {"kneeling.seiza", "standing.shizentai", "standing.shizentai_migi",
                                 "standing.shizentai_hidari", "standing.jigotai", "standing.hanmi", IN_TRANSITION}
    assert POSITION_ID in POSITIONS
    assert all(r["provenance"] in ("ESTIMATE", "ASSUMED") for r in positions_table())


def test_facing_axes():
    assert Facing(0, 0, 0).forward() == pytest.approx((0, -1))
    assert Facing(0, 0, 0).left() == pytest.approx((1, 0))
    assert Facing(0, 0, 90).forward() == pytest.approx((1, 0))
    assert facing_for("standing.shizentai", (0, 0), (0, -1)).yaw_deg == pytest.approx(0)
    assert facing_for("standing.shizentai", (0, 0), (1, 0)).yaw_deg == pytest.approx(90)


@pytest.mark.parametrize("fwd,left,ou,side", [(0.8, 0.0, "omote", ""), (-0.8, 0.0, "ura", ""),
                                              (0.5, 0.5, "omote", "l"), (0.5, -0.5, "omote", "r"),
                                              (-0.5, 0.5, "ura", "l"), (-0.5, -0.5, "ura", "r")])
def test_relative_direction_quadrants(fwd, left, ou, side):
    for yaw in (0.0, 37.0, -120.0):
        other = Facing(1.0, 2.0, yaw)
        F, L = other.forward(), other.left()
        me = (other.x + fwd * F[0] + left * L[0], other.y + fwd * F[1] + left * L[1])
        rel = relative_direction(me, other)
        assert (rel.omote_ura, rel.side) == (ou, side), yaw
        assert rel.distance_m == pytest.approx(math.hypot(fwd, left))


def test_uchi_inside_the_feet_soto_outside():
    feet = feet_for("standing.shizentai", UKE)
    assert relative_direction((0.05, -0.3), UKE, feet).uchi_soto == "uchi"      # between his feet
    assert relative_direction((0.35, -0.3), UKE, feet).uchi_soto == "soto"      # outside his left foot
    wide = feet_for("standing.jigotai", UKE)
    assert relative_direction((0.25, -0.3), UKE, wide).uchi_soto == "uchi"      # jigotai's wider base


def test_left_right_symmetry():
    a = relative_direction((0.3, -0.4), UKE)
    b = relative_direction((-0.3, -0.4), UKE)
    assert (a.side, b.side) == ("l", "r") and a.bearing_deg == pytest.approx(-b.bearing_deg)
    migi, hidari = feet_for("standing.shizentai_migi", UKE), feet_for("standing.shizentai_hidari", UKE)
    assert migi["r"].toe[1] < migi["l"].toe[1]            # right foot forward (-Y)
    assert hidari["l"].toe[1] < hidari["r"].toe[1]
    assert migi["r"].toe[0] == pytest.approx(-hidari["l"].toe[0])


def test_o_uchi_and_o_soto_entries():
    """The spec's examples: o-uchi-gari enters omote-uchi, o-soto-gari omote-soto."""
    uke_feet = feet_for("standing.shizentai", UKE)
    reaping_foot_ouchi = (0.02, -0.15)          # tori's foot between uke's feet, in front
    reaping_foot_osoto = (-0.40, -0.05)         # tori's foot outside uke's right leg
    a, b = relative_direction(reaping_foot_ouchi, UKE, uke_feet), relative_direction(reaping_foot_osoto, UKE, uke_feet)
    assert (a.omote_ura, a.uchi_soto) == ("omote", "uchi")
    assert (b.omote_ura, b.uchi_soto) == ("omote", "soto")


def test_feet_weight_and_polygon():
    for pid in POSITIONS:
        feet = feet_for(pid, Facing(0.3, -0.2, 25.0))
        assert sum(f.weight for f in feet.values()) == pytest.approx(1.0)
        hull = support_polygon(feet)
        assert len(hull) >= 3
        area = 0.5 * sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(hull, hull[1:] + hull[:1]))
        assert area > 0.0                                        # counter-clockwise, not degenerate
    assert free_foot(feet_for("standing.shizentai", UKE)) is None
    assert free_foot(feet_for("standing.hanmi", UKE)) == "l"     # the lead foot carries less (ASSUMED 40 %)


def test_feet_from_points_contact_and_weight():
    heels = {"l": (0.15, 0.0, 0.0), "r": (-0.15, 0.0, 0.0)}
    toes = {"l": (0.15, -0.26, 0.0), "r": (-0.15, -0.26, 0.0)}
    feet = feet_from_points(heels, toes, pelvis=(0.075, -0.13))
    assert feet["l"].weight == pytest.approx(0.75) and feet["r"].weight == pytest.approx(0.25)
    heels_up = dict(heels, r=(-0.15, 0.0, 0.10))
    toes_up = dict(toes, r=(-0.15, -0.26, 0.08))
    one = feet_from_points(heels_up, toes_up, pelvis=(0.0, -0.13))
    assert (one["l"].planted, one["r"].planted, one["l"].weight) == (True, False, 1.0)
    assert free_foot(one) == "r"


def test_position_of_recognises_each_layout():
    for pid, p in POSITIONS.items():
        facing = Facing(0.5, 0.5, 30.0)
        feet = feet_for(pid, facing)
        assert position_of(feet, facing, p.pelvis_height * 0.95, 0.95) == pid
    feet = feet_for("standing.shizentai", UKE)
    feet["r"] = feet["r"].__class__("r", (-0.2, 0.0, 0.1), (-0.2, -0.26, 0.1), False, 0.0)
    assert position_of(feet, UKE, 0.95, 0.95) == IN_TRANSITION


def test_kuzushi_vector_in_uke_frame():
    assert kuzushi_vector(UKE, "forward") == pytest.approx((0.0, -1.0))
    assert kuzushi_vector(UKE, "back_right") == pytest.approx((-math.sqrt(0.5), math.sqrt(0.5)))
    assert kuzushi_vector(Facing(0, 0, 90), "forward") == pytest.approx((1.0, 0.0))
