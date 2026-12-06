"""Review timeline of the harmonic layer, postures and sword guards (HARMONIC-001 F5; Decision 98).

One continuous take on the CE-GAME-v1 block body, for the owner to judge by eye (the poses and timings are ASSUMED):

1. Standing rest, tired and nervous: breathing with the chest, a yawn, scratching the nape, looking around.
2. Sitting in seiza (left knee first), calm: belly breathing, stretching the neck, straightening the gi; rising (right
   foot first).
3. The sword: chudan, then each guard and back (jodan, gedan, hasso, waki), with the guard sway.
4. Chudan tired (the guard sags; snaps up on a threat), then nervous (feints).
5. The breath and trunk of three strikes from chudan (inhale, exhale on impact, recovery). The cut itself is a Souls
   clip and is not part of this take.

``timeline(points)`` gives, per 60 Hz frame, the bone rotations (posture / guard clip with the harmonic angles on top,
the way ``CEHarmonic`` applies them), the harmonic translations of the bones it moves, the object location (grounding),
whether the sword is in the hand and a caption. ``runtime/blender/ce_review_harmonic.py`` keys it and renders it.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

from ..domain.animation import harmonic as hm
from ..domain.animation import posture_clips as pc
from ..domain.animation import weapon_guards as wg
from ..domain.rigging.game_rig import canonical_to_game
from ..domain.rigging.hand_poses import Quat, Vec, quat_axis_angle, quat_mul

FPS = 60
Points = Mapping[str, Tuple[Vec, Vec]]

# CEHarmonic's axes (Godot skeleton space +X left, +Y up, +Z forward) in the canonical frame (+X left, -Y forward, +Z up).
OFFSET_DIRS: Mapping[str, Vec] = {"sternum_forward": (0.0, -1.0, 0.0), "belly_forward": (0.0, -1.0, 0.0),
                                  "shoulder_lift": (0.0, 0.0, 1.0)}
ANGLE_AXES: Mapping[str, Vec] = {"trunk_pitch": (1.0, 0.0, 0.0), "trunk_roll": (0.0, 1.0, 0.0),
                                 "trunk_twist": (0.0, 0.0, 1.0), "arms_pitch": (1.0, 0.0, 0.0)}


def _game_targets(pattern: str, c2g: Mapping[str, str]) -> List[str]:
    if pattern.endswith("*"):
        return sorted({g for c, g in c2g.items() if c.startswith(pattern[:-1])})
    return [c2g[pattern]] if pattern in c2g else []


def harmonic_bones() -> Tuple[Dict[str, Dict[str, float]], Dict[str, Dict[str, float]]]:
    """(offset key -> game bone -> gain (max), angle key -> game bone -> share (sum)), as ``CEHarmonic._resolve``."""
    c2g = canonical_to_game()
    offs: Dict[str, Dict[str, float]] = {}
    for key, table in hm.OFFSET_BONES.items():
        gains: Dict[str, float] = {}
        for pattern, gain in table.items():
            for g in _game_targets(pattern, c2g):
                gains[g] = max(gains.get(g, 0.0), gain)
        offs[key] = gains
    angs: Dict[str, Dict[str, float]] = {}
    for key, table in hm.ANGLE_BONES.items():
        shares: Dict[str, float] = {}
        for canon, share in table.items():
            for g in _game_targets(canon, c2g):
                shares[g] = shares.get(g, 0.0) + share
        angs[key] = shares
    return offs, angs


@dataclass(frozen=True)
class Shot:
    """A stretch of the take: what the body plays and what drives the harmonic layer."""
    caption: str
    clip: str                          # posture_clips or weapon_guards clip id
    frames: Optional[int] = None       # None: the clip's own length (a hold loops for the given frames)
    state: str = "idle"                # harmonic state
    stamina: float = 1.0
    threat: bool = False
    set_fatigue: Optional[float] = None       # set at the start of the shot (the review jumps between conditions)
    set_temperance: Optional[float] = None


def _guards_tour() -> List[Shot]:
    out = [Shot("Chūdan, fresco: balanceo de guardia", "chudan_hold", 150, "guard", set_fatigue=0.0, set_temperance=0.8)]
    for g in ("jodan", "gedan", "hasso", "waki"):
        out += [Shot(f"Chūdan → {g}", f"chudan_to_{g}", None, "guard"),
                Shot(f"{g.capitalize()}", f"{g}_hold", 75, "guard"),
                Shot(f"{g.capitalize()} → chūdan", f"{g}_to_chudan", None, "guard")]
    return out


def _strikes() -> List[Shot]:
    out = [Shot("Golpes: respiración y tronco (el tajo es el clip Souls, no está aquí)", "chudan_hold", 60, "guard",
                stamina=0.8, set_fatigue=0.4, set_temperance=0.4)]
    for i in range(3):
        out += [Shot(f"Golpe {i + 1}: inhalar en la preparación", "chudan_hold", 18, "startup", 0.8 - 0.1 * i),
                Shot(f"Golpe {i + 1}: exhalar en el impacto", "chudan_hold", 6, "active", 0.7 - 0.1 * i),
                Shot(f"Golpe {i + 1}: recuperación", "chudan_hold", 30, "recovery", 0.7 - 0.1 * i),
                Shot("Vuelta a la guardia", "chudan_hold", 50, "guard", 0.7 - 0.1 * i)]
    return out


SHOTS: Tuple[Shot, ...] = (
    Shot("Reposo de pie, cansado y nervioso: respira con el pecho", "shizentai_idle", 90, set_fatigue=0.7,
         set_temperance=0.25),
    Shot("Bostezo", "yawn"), Shot("Reposo", "shizentai_idle", 40), Shot("Se rasca la nuca", "scratch_neck"),
    Shot("Reposo", "shizentai_idle", 40), Shot("Mira alrededor", "look_around"),
    Shot("Se sienta en seiza (rodilla izquierda primero)", "stand_to_seiza", None, set_fatigue=0.2, set_temperance=0.9),
    Shot("Seiza, sereno: respira con el vientre", "seiza_idle", 120), Shot("Estira el cuello", "seiza_stretch_neck"),
    Shot("Se acomoda el gi", "seiza_adjust_gi"), Shot("Seiza", "seiza_idle", 40),
    Shot("Se levanta (pie derecho primero)", "seiza_to_stand"),
    Shot("Toma la espada", "chudan_hold", 30, "guard"),
    *_guards_tour(),
    Shot("Chūdan, cansado: la guardia cae", "chudan_hold", 240, "guard", stamina=0.4, set_fatigue=0.9,
         set_temperance=0.7),
    Shot("Amenaza: la guardia sube de golpe", "chudan_hold", 45, "guard", stamina=0.4, threat=True),
    Shot("Chūdan, cansado", "chudan_hold", 90, "guard", stamina=0.4),
    Shot("Chūdan, nervioso: fintas", "chudan_hold", 330, "guard", set_fatigue=0.1, set_temperance=0.05),
    *_strikes(),
)


@dataclass(frozen=True)
class ReviewFrame:
    frame: int
    caption: str
    location: Vec
    bones_wxyz: Dict[str, Quat]
    offsets_m: Dict[str, Vec]          # game bone -> rest-relative translation (canonical axes)
    sword: bool
    harmonic: Dict[str, float]


def _clip_len(cid: str) -> int:
    return pc.CLIPS[cid].frames if cid in pc.CLIPS else wg.CLIPS[cid].frames


def _solver(points: Points):
    """clip id -> list of (location, rotations) per clip frame, solved once."""
    cache: Dict[str, List[Tuple[Vec, Dict[str, Quat]]]] = {}

    def get(cid: str) -> List[Tuple[Vec, Dict[str, Quat]]]:
        if cid not in cache:
            if cid in pc.CLIPS:
                cache[cid] = [(f.location, f.bones_wxyz) for f in pc.solve_clip(points, pc.CLIPS[cid])]
            else:
                c = wg.CLIPS[cid]
                if c.kind == "guard":
                    fr = wg.guard_frame(points, c.a)
                    cache[cid] = [(fr.location, fr.bones_wxyz)]
                else:
                    cache[cid] = [(f.location, f.bones_wxyz) for f in wg.solve_clip(points, c)]
        return cache[cid]

    return get


def timeline(points: Points, shots: Sequence[Shot] = SHOTS, seed: int = 11) -> List[ReviewFrame]:
    offs, angs = harmonic_bones()
    get = _solver(points)
    state = hm.new_state(seed, 0.7, 0.0)
    out: List[ReviewFrame] = []
    for shot in shots:
        if shot.set_fatigue is not None:
            state = replace(state, fatigue=shot.set_fatigue)
        if shot.set_temperance is not None:
            state = replace(state, temperance_base=shot.set_temperance, temperance=shot.set_temperance,
                            composure=shot.set_temperance)
        rows = get(shot.clip)
        n = shot.frames if shot.frames is not None else _clip_len(shot.clip)
        last = len(rows) - 1
        loops = shot.clip.endswith("_idle") or shot.clip.endswith("_hold")
        for i in range(n if loops or shot.frames is not None else n + 1):
            loc, rot = rows[(i % len(rows)) if loops else min(i, last)]
            state, pose = hm.step(state, hm.HarmonicInputs(shot.state, shot.stamina, 0, shot.threat))
            turned = dict(rot)
            for key, shares in angs.items():
                rad = math.radians(pose.angles_deg.get(key, 0.0))
                for bone, share in shares.items():
                    if abs(rad * share) > 1e-9:
                        turned[bone] = quat_mul(quat_axis_angle(ANGLE_AXES[key], rad * share),
                                                turned.get(bone, (1.0, 0.0, 0.0, 0.0)))
            moved: Dict[str, Vec] = {}
            for key, gains in offs.items():
                amount = pose.offsets_m.get(key, 0.0)
                for bone, gain in gains.items():
                    d = OFFSET_DIRS[key]
                    prev = moved.get(bone, (0.0, 0.0, 0.0))
                    moved[bone] = tuple(p + c * amount * gain for p, c in zip(prev, d))
            out.append(ReviewFrame(len(out), shot.caption, loc, turned, moved, shot.clip in wg.CLIPS,
                                   {"fill": pose.fill, "rate_bpm": pose.rate_bpm, "fatigue": pose.fatigue,
                                    "temperance": pose.temperance, "chest_share": pose.chest_share,
                                    "feint": 1.0 if pose.feint else 0.0}))
    return out


def rows(points: Points) -> List[Dict[str, object]]:
    """JSON rows for the Blender script."""
    return [{"frame": f.frame, "caption": f.caption, "location": list(f.location), "sword": f.sword,
             "bones_wxyz": {b: list(q) for b, q in f.bones_wxyz.items()},
             "offsets_m": {b: list(o) for b, o in f.offsets_m.items()},
             "harmonic": {k: round(x, 4) for k, x in f.harmonic.items()}}
            for f in timeline(points)]
