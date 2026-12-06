"""The artist-mannequin body for the CE-GAME-v1 rig (pulido Q0)."""

from __future__ import annotations

import math

import pytest

from character_engine.domain.rigging import game_mannequin as gm
from character_engine.export.gltf_game import game_skeleton_points


@pytest.fixture(scope="module")
def points():
    return game_skeleton_points(pose="tpose")


@pytest.fixture(scope="module")
def pieces(points):
    return gm.mannequin(points)


def test_every_piece_is_closed_and_weighted_to_rig_bones(points, pieces):
    assert len({p.name for p in pieces}) == len(pieces)
    for p in pieces:
        assert gm.is_closed(p), p.name
        assert len(p.weights) == len(p.verts)
        for w in p.weights:
            assert abs(sum(x for _, x in w) - 1.0) < 1e-6, p.name
            assert all(b in points for b, _ in w), p.name
    assert gm.triangle_count(pieces) < 20000


def test_every_finger_bone_and_both_feet_have_a_piece(points, pieces):
    weighted = {b for p in pieces for w in p.weights for b, _ in w}
    fingers = {b for b in points if b.startswith(("thumb_", "index_", "middle_", "ring_", "pinky_"))
               and "metacarpal" not in b}
    assert fingers <= weighted
    assert {"foot_l", "foot_r", "ball_l", "ball_r", "jaw", "head", "neck_01"} <= weighted


def test_soles_rest_flat_on_the_floor(pieces):
    for p in pieces:
        if p.name.startswith(("foot_", "toes_")):
            low = min(v[2] for v in p.verts)
            assert abs(low) < 0.003, p.name
            flat = [v for v in p.verts if v[2] < 0.003]
            assert len(flat) >= 8, p.name                    # a sole, not a point
    assert min(v[2] for p in pieces for v in p.verts) > -0.003


def test_sizes_follow_ansur_within_five_percent(points, pieces):
    secs = gm.fitted_trunk_sections(points)
    for height, girth in gm.GIRTHS.items():
        z, a, b, _ = next(s for s in secs if abs(s[0] - gm.m(height)) < 1e-9)
        assert gm.section_perimeter(a, b, gm.TRUNK_EXPONENT) == pytest.approx(gm.m(girth), rel=0.05), girth
    top = max(v[2] for p in pieces for v in p.verts)
    assert top == pytest.approx(gm.STATURE_M, rel=0.05)
    foot = next(p for p in pieces if p.name == "foot_l")
    toes = next(p for p in pieces if p.name == "toes_l")
    ys = [v[1] for v in foot.verts + toes.verts]
    assert max(ys) - min(ys) == pytest.approx(gm.m("footlength"), rel=0.05)
    width = max(v[0] for v in foot.verts) - min(v[0] for v in foot.verts)
    assert width == pytest.approx(gm.m("footbreadthhorizontal"), rel=0.05)


def test_limbs_taper_from_the_root(points, pieces):
    by = {p.name: p for p in pieces}

    def radius_at(piece, bone, t):
        h, tl = points[bone]
        c = tuple(a + (b - a) * t for a, b in zip(h, tl))
        axis = tuple(b - a for a, b in zip(h, tl))
        n = math.sqrt(sum(x * x for x in axis))
        axis = tuple(x / n for x in axis)
        out = []
        for v in piece.verts:
            d = tuple(v[i] - c[i] for i in range(3))
            along = sum(d[i] * axis[i] for i in range(3))
            if abs(along) < 0.03:
                out.append(math.sqrt(max(0.0, sum(x * x for x in d) - along * along)))
        return max(out)

    for bone in ("upperarm_l", "lowerarm_l", "thigh_l"):
        assert radius_at(by[bone], bone, 0.3) > radius_at(by[bone], bone, 0.85), bone


def test_trunk_bends_without_tearing(points, pieces):
    trunk = next(p for p in pieces if p.name == "trunk")
    blended = [w for w in trunk.weights if len(w) == 2]
    assert blended and {b for w in blended for b, _ in w} >= {"pelvis", "spine_01", "spine_02", "spine_03"}
