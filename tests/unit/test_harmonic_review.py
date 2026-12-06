"""The review take of the harmonic layer, seiza and the sword guards (HARMONIC-001 F5)."""

from __future__ import annotations

import json

import pytest

from character_engine.domain.animation import weapon_guards as wg
from character_engine.export.gltf_game import game_skeleton_points
from character_engine.pipeline import harmonic_review as hr


@pytest.fixture(scope="module")
def take():
    return hr.timeline(game_skeleton_points(pose="tpose"))


def test_take_covers_every_shot_in_order_and_holds_the_sword_only_in_guard_shots(take):
    captions = []
    for f in take:
        if not captions or captions[-1] != f.caption:
            captions.append(f.caption)
    assert captions == [s.caption for s in hr.SHOTS]
    assert [f.frame for f in take] == list(range(len(take)))
    assert 50 * hr.FPS < len(take) < 70 * hr.FPS
    for f in take:
        assert f.sword == f.caption.startswith(("Toma", "Chūdan", "Jodan", "Gedan", "Hasso", "Waki", "Amenaza",
                                                "Golpe", "Vuelta")), f.caption


def test_harmonic_layer_moves_the_chest_and_never_a_leg(take):
    offs, angs = hr.harmonic_bones()
    assert offs["sternum_forward"] == {"spine_03": 1.0}
    assert set(angs["arms_pitch"]) == {"upperarm_l", "upperarm_r"}
    moved = {b for f in take for b in f.offsets_m}
    assert moved == {"spine_03", "clavicle_l", "clavicle_r"}
    assert max(abs(c) for f in take for o in f.offsets_m.values() for c in o) < 0.03
    assert any(f.harmonic["feint"] for f in take)                            # the nervous chudan feints


def test_rows_are_json(take):
    rows = hr.rows(game_skeleton_points(pose="tpose"))
    json.dumps(rows[:5])
    assert len(rows) == len(take) and set(rows[0]) >= {"bones_wxyz", "offsets_m", "location", "sword", "caption"}
    assert wg.KATANA.length_m > 0.9
