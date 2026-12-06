"""Postures, posture transitions and rest gestures for CE-GAME-v1 (pure Python; HARMONIC-001 F4, judo spec P2).

Decision 98 (owner 2026-12-05, both specs approved): sitting is **seiza**; rest gestures are animated here as key
poses ("blocks"), no downloads. Every pose is a set of bone directions in the fighter's own frame, the vocabulary of
``judo_clips`` (``v(fwd, left, up)``, ``pose_rotations``, ``forward_kinematics``), so the judo clips, these clips and
the bake share one convention.

* Postures: ``SHIZENTAI`` (natural standing, feet about shoulder width, arms hanging) and ``SEIZA`` (kneeling on the
  insteps, sitting on the heels, hands on the thighs). The judo thread's ``STAND`` is jigotai.
* Transitions (``CLIPS``, kind "transition"): stand -> seiza lowers the left knee first, then the right (sa-za: sit
  left); seiza -> stand brings the right foot forward first (u-ki: rise right), so both pass through ``KNEEL_LEFT``.
  Shizentai <-> jigotai. Timing ASSUMED.
* Gestures (``GESTURES``): yawn, scratching the nape, stretching the neck, straightening the gi, looking around; each is
  an upper-body overlay played on either posture, so ``scratch_neck`` and ``seiza_scratch_neck`` share their keys.
  ``gesture_schedule`` picks them at seeded, irregular times: fatigue makes yawns likelier, low temperance the nervous
  ones (scratching, straightening the gi), high temperance the calm ones.

Grounding: each frame the body is set down so its lowest joint is at the T-pose's lowest foot height (``judo_clips.place``
with a clearance), so a kneeling body rests on knees and insteps and a standing one on its feet. Every pose and time
here is ASSUMED (no motion source); the head turn of "look around" is a twist about the head's own axis.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

from ..anatomy.reference.source import ProvenanceState
from ..rigging.hand_poses import IDENTITY, Quat, Vec, _sub, _unit, quat_axis_angle, quat_mul
from . import judo_clips as jc
from .harmonic import hash01

PROVENANCE = ProvenanceState.ASSUMED
SCHEMA = "ce-posture-clips/1"
FPS = 60
Pose = Mapping[str, Vec]
Points = Mapping[str, Tuple[Vec, Vec]]
v = jc.v

SHIZENTAI: Pose = jc._pose(
    {"trunk": v(0.02, 0, 1), "chest": v(0.02, 0, 1), "neck": v(0.06, 0, 1)},
    jc._legs(v(0.0, 0.06, -1), v(-0.02, 0, -1), v(0.0, -0.06, -1), v(-0.02, 0, -1)),
    {"upperarm_l": v(0.05, 0.12, -1), "lowerarm_l": v(0.2, 0.02, -1), "upperarm_r": v(0.05, -0.12, -1),
     "lowerarm_r": v(0.2, -0.02, -1)})
SEIZA: Pose = jc._pose(
    {"trunk": v(0.0, 0, 1), "chest": v(0.02, 0, 1), "neck": v(0.05, 0, 1)},
    jc._legs(v(1.0, 0.10, -0.12), v(-1.0, 0.0, -0.10), v(1.0, -0.10, -0.12), v(-1.0, 0.0, -0.10)),
    {"foot_l": v(-1.0, 0.0, -0.25), "ball_l": v(-1.0, 0.0, -0.05), "foot_r": v(-1.0, 0.0, -0.25),
     "ball_r": v(-1.0, 0.0, -0.05)},
    {"upperarm_l": v(0.25, 0.10, -1), "lowerarm_l": v(1.0, -0.05, -0.25), "upperarm_r": v(0.25, -0.10, -1),
     "lowerarm_r": v(1.0, 0.05, -0.25)})
#: Kneeling up on both knees, toes tucked, hips over the knees: the step between standing and seiza.
KNEEL_UP: Pose = jc._pose(SEIZA, {"trunk": v(0.05, 0, 1)},
                          jc._legs(v(0.15, 0.10, -1), v(-1.0, 0.0, -0.10), v(0.15, -0.10, -1), v(-1.0, 0.0, -0.10)),
                          {"foot_l": v(-0.4, 0.0, -1), "ball_l": v(-1.0, 0.0, 0.0), "foot_r": v(-0.4, 0.0, -1),
                           "ball_r": v(-1.0, 0.0, 0.0)})
#: Left knee down, right foot planted in front (half kneeling): the step of both "sit left" and "rise right".
KNEEL_LEFT: Pose = jc._pose(KNEEL_UP, {"trunk": v(0.08, 0, 1)},
                            jc._legs(v(0.15, 0.10, -1), v(-1.0, 0.0, -0.10), v(0.95, -0.08, -0.30), v(0.0, 0.0, -1)),
                            {"foot_r": v(0.5, 0.0, -1), "ball_r": v(1.0, 0.0, 0.0)})
POSTURES: Mapping[str, Pose] = {"shizentai": SHIZENTAI, "seiza": SEIZA, "jigotai": jc.STAND}


@dataclass(frozen=True)
class Key:
    frame: int
    pose: Pose
    head_twist_deg: float = 0.0       # turn of the head about its own axis (look around)


@dataclass(frozen=True)
class Clip:
    clip_id: str
    keys: Tuple[Key, ...]
    loop: bool = False
    kind: str = "transition"          # "posture", "transition" or "gesture"
    posture: str = ""                 # the posture a gesture is played on (start and end)

    @property
    def frames(self) -> int:
        return self.keys[-1].frame


def _over(base: Pose, *parts: Pose) -> Pose:
    return jc._pose(base, *parts)


# Upper-body overlays of the gestures, by key; (frame, overlay, head twist).
_GESTURE_KEYS: Mapping[str, Sequence[Tuple[int, Pose, float]]] = {
    "yawn": ((0, {}, 0.0),
             (65, {"neck": v(-0.35, 0, 1), "chest": v(-0.10, 0, 1), "upperarm_l": v(0.1, 0.55, 0.8),
                   "lowerarm_l": v(0.0, 0.2, 1), "upperarm_r": v(0.1, -0.55, 0.8), "lowerarm_r": v(0.0, -0.2, 1)}, 0.0),
             (135, {"neck": v(-0.45, 0, 1), "chest": v(-0.12, 0, 1), "upperarm_l": v(0.0, 0.7, 0.7),
                    "lowerarm_l": v(0.0, 0.3, 1), "upperarm_r": v(0.0, -0.7, 0.7), "lowerarm_r": v(0.0, -0.3, 1)}, 0.0),
             (215, {}, 0.0)),
    "scratch_neck": ((0, {}, 0.0),
                     (85, {"neck": v(0.28, 0, 1), "upperarm_r": v(0.3, -0.5, 0.8), "lowerarm_r": v(-0.3, 0.6, -0.3)}, 0.0),
                     (110, {"neck": v(0.30, 0.04, 1), "upperarm_r": v(0.3, -0.5, 0.8), "lowerarm_r": v(-0.3, 0.8, -0.3)}, 0.0),
                     (135, {"neck": v(0.28, 0, 1), "upperarm_r": v(0.3, -0.5, 0.8), "lowerarm_r": v(-0.3, 0.6, -0.3)}, 0.0),
                     (215, {}, 0.0)),
    "stretch_neck": ((0, {}, 0.0), (45, {"neck": v(0.05, 0.45, 1)}, 0.0), (95, {"neck": v(0.05, -0.45, 1)}, 0.0),
                     (130, {"neck": v(0.5, 0, 1)}, 0.0), (160, {}, 0.0)),
    "adjust_gi": ((0, {}, 0.0),
                  (45, {"upperarm_l": v(0.45, 0.2, -0.6), "lowerarm_l": v(0.55, -0.6, 0.6),
                        "upperarm_r": v(0.45, -0.2, -0.6), "lowerarm_r": v(0.55, 0.6, 0.6), "neck": v(0.3, 0, 1)}, 0.0),
                  (75, {"upperarm_l": v(0.35, 0.2, -0.8), "lowerarm_l": v(0.6, -0.55, 0.1),
                        "upperarm_r": v(0.35, -0.2, -0.8), "lowerarm_r": v(0.6, 0.55, 0.1), "neck": v(0.25, 0, 1),
                        "chest": v(-0.05, 0, 1)}, 0.0),
                  (140, {}, 0.0)),
    "look_around": ((0, {}, 0.0), (50, {}, 55.0), (90, {}, 55.0), (150, {}, -50.0), (190, {}, -50.0),
                    (230, {}, 0.0)),
}
GESTURE_IDS: Tuple[str, ...] = tuple(_GESTURE_KEYS)
NERVOUS = ("scratch_neck", "adjust_gi")
CALM = ("stretch_neck", "look_around")


def _gesture(gid: str, posture: str) -> Clip:
    base = POSTURES[posture]
    prefix = "" if posture == "shizentai" else f"{posture}_"
    keys = tuple(Key(f, _over(base, ov), tw) for f, ov, tw in _GESTURE_KEYS[gid])
    return Clip(f"{prefix}{gid}", keys, kind="gesture", posture=posture)


def _clips() -> Dict[str, Clip]:
    out = {
        "shizentai_idle": Clip("shizentai_idle", (Key(0, SHIZENTAI), Key(240, SHIZENTAI)), True, "posture", "shizentai"),
        "seiza_idle": Clip("seiza_idle", (Key(0, SEIZA), Key(240, SEIZA)), True, "posture", "seiza"),
        "stand_to_seiza": Clip("stand_to_seiza", (Key(0, SHIZENTAI), Key(50, KNEEL_LEFT), Key(100, KNEEL_UP),
                                                  Key(145, SEIZA))),
        "seiza_to_stand": Clip("seiza_to_stand", (Key(0, SEIZA), Key(45, KNEEL_UP), Key(95, KNEEL_LEFT),
                                                  Key(145, SHIZENTAI))),
        "shizentai_to_jigotai": Clip("shizentai_to_jigotai", (Key(0, SHIZENTAI), Key(30, jc.STAND))),
        "jigotai_to_shizentai": Clip("jigotai_to_shizentai", (Key(0, jc.STAND), Key(30, SHIZENTAI))),
    }
    for gid in GESTURE_IDS:
        for posture in ("shizentai", "seiza"):
            c = _gesture(gid, posture)
            out[c.clip_id] = c
    return out


CLIPS: Mapping[str, Clip] = _clips()


# --------------------------------------------------------------------------------------------------------------------
# Solving: per frame, slerp the rest-frame rotations of the two keys around it (smoothstep), FK, ground.

def _rotations(points: Points, key: Key) -> Dict[str, Quat]:
    rot = jc.pose_rotations(points, key.pose)
    if key.head_twist_deg:
        axis = _unit(_sub(points["head"][1], points["head"][0]))
        rot["head"] = quat_mul(rot.get("head", IDENTITY), quat_axis_angle(axis, math.radians(key.head_twist_deg)))
    return rot


def ground_clearance(points: Points) -> float:
    """Height of the T-pose's lowest foot point: a standing body's lowest joint stays there."""
    return min(points[b][i][2] for b in ("foot_l", "ball_l", "foot_r", "ball_r") for i in (0, 1))


@dataclass(frozen=True)
class Frame:
    frame: int
    location: Vec                      # object transform (pelvis placement), world = R * body + location
    bones_wxyz: Dict[str, Quat]
    world: Dict[str, Tuple[Vec, Vec]]


def solve_frame(points: Points, clip: Clip, frame: int, clearance: Optional[float] = None) -> Frame:
    keys = clip.keys
    i = max(k for k in range(len(keys)) if keys[k].frame <= frame) if frame < keys[-1].frame else len(keys) - 1
    a = keys[i]
    b = keys[min(i + 1, len(keys) - 1)]
    t = 0.0 if b.frame == a.frame else jc.ease((frame - a.frame) / (b.frame - a.frame))
    ra, rb = _rotations(points, a), _rotations(points, b)
    rot = {n: jc.slerp(ra.get(n, IDENTITY), rb.get(n, IDENTITY), t) for n in set(ra) | set(rb)}
    body = jc.forward_kinematics(points, rot)
    clear = ground_clearance(points) if clearance is None else clearance
    world = jc.place(points, body, jc.Root(0.0, 0.0, z=None, clearance=clear))
    loc = _sub(world["pelvis"][0], body["pelvis"][0])
    return Frame(frame, loc, rot, world)


def solve_clip(points: Points, clip: Clip) -> List[Frame]:
    clear = ground_clearance(points)
    return [solve_frame(points, clip, f, clear) for f in range(clip.frames + 1)]


PROBES = ("pelvis", "head", "hand_l.tail", "hand_r.tail", "foot_l", "foot_r", "ball_l.tail", "ball_r.tail",
          "calf_l", "calf_r")


def probe(world: Mapping[str, Tuple[Vec, Vec]], name: str) -> Vec:
    bone, _, end = name.partition(".")
    return world[bone][1 if end == "tail" else 0]


def max_joint_step(frames: Sequence[Frame]) -> float:
    """Largest frame-to-frame move of any probe point (metres): the continuity check."""
    worst = 0.0
    for a, b in zip(frames, frames[1:]):
        for n in PROBES:
            worst = max(worst, math.dist(probe(a.world, n), probe(b.world, n)))
    return worst


def lowest_point(fr: Frame) -> float:
    return min(min(h[2], t[2]) for bone, (h, t) in fr.world.items() if bone != "root")


# --------------------------------------------------------------------------------------------------------------------
# Gesture scheduler (seeded; GDScript port in ce_idle_gestures.gd)

GESTURE_GAP_S = 8.0                   # ASSUMED: mean time between rest gestures at temperance 0.5


def gesture_weights(fatigue: float, temperance: float) -> Dict[str, float]:
    """Relative likelihood of each gesture: yawns with fatigue, nervous ones with low temperance, calm ones with high."""
    w = {}
    for g in GESTURE_IDS:
        if g == "yawn":
            w[g] = 0.1 + 1.5 * fatigue
        elif g in NERVOUS:
            w[g] = 0.1 + (1.0 - temperance)
        else:
            w[g] = 0.1 + temperance
    return w


def pick_gesture(seed: int, n: int, fatigue: float, temperance: float) -> str:
    w = gesture_weights(fatigue, temperance)
    u = hash01(seed, 7919 + 2 * n) * sum(w.values())
    for g in GESTURE_IDS:
        u -= w[g]
        if u < 0.0:
            return g
    return GESTURE_IDS[-1]


def gesture_gap_frames(seed: int, n: int, temperance: float) -> int:
    return int(GESTURE_GAP_S * (0.5 + temperance) * (0.5 + hash01(seed, 7920 + 2 * n)) * FPS)


def gesture_schedule(seed: int, frames: int, fatigue: float, temperance: float, posture: str = "shizentai"
                     ) -> List[Tuple[int, str]]:
    """(start frame, clip id) of the rest gestures over ``frames`` frames of rest in ``posture``."""
    out, f, n = [], gesture_gap_frames(seed, 0, temperance), 0
    prefix = "" if posture == "shizentai" else f"{posture}_"
    while f < frames:
        clip = f"{prefix}{pick_gesture(seed, n, fatigue, temperance)}"
        out.append((f, clip))
        n += 1
        f += CLIPS[clip].frames + gesture_gap_frames(seed, n, temperance)
    return out


# --------------------------------------------------------------------------------------------------------------------
# Table for the bake and Godot

PROBE_EVERY = 5                       # probe points in the table every 5 frames (Godot parity check)


def _r(vals: Sequence[float], nd: int = 6) -> List[float]:
    return [round(c, nd) for c in vals]


def clip_table(points: Points) -> Dict[str, object]:
    clips = {}
    for c in CLIPS.values():
        frames = solve_clip(points, c)
        clips[c.clip_id] = {"clip_id": c.clip_id, "kind": c.kind, "posture": c.posture, "frames": c.frames,
                            "seconds": round(c.frames / FPS, 4), "loop": c.loop,
                            "keys": [k.frame for k in c.keys],
                            "root": [_r(fr.location) for fr in frames],
                            "probes": {str(fr.frame): {n: _r(probe(fr.world, n), 5) for n in PROBES}
                                       for fr in frames if fr.frame % PROBE_EVERY == 0 or fr.frame == c.frames},
                            "max_joint_step_m": round(max_joint_step(frames), 6),
                            "lowest_m": [round(min(lowest_point(fr) for fr in frames), 6),
                                         round(max(lowest_point(fr) for fr in frames), 6)]}
    return {"schema": SCHEMA, "fps": FPS, "provenance": PROVENANCE.value, "rest_pose": "tpose",
            "probe_bones": list(PROBES), "gestures": list(GESTURE_IDS), "nervous": list(NERVOUS), "calm": list(CALM),
            "gesture_gap_s": GESTURE_GAP_S, "probe_every": PROBE_EVERY, "clips": clips,
            "schedule_reference": {f"{s}_{c}_{t}": [[f, g] for f, g in gesture_schedule(s, 60 * FPS, c, t)]
                                   for s, c, t in ((1, 0.0, 0.9), (2, 0.8, 0.5), (3, 0.1, 0.1))}}


def frame_rows(points: Points, clip_id: str) -> List[Dict[str, object]]:
    """What the bake keys per frame (judo bake convention: object location, rest-frame bone rotations)."""
    return [{"frame": fr.frame, "location": list(fr.location), "rotation_wxyz": [1.0, 0.0, 0.0, 0.0],
             "bones_wxyz": {b: list(q) for b, q in fr.bones_wxyz.items()},
             "probes": {n: list(probe(fr.world, n)) for n in PROBES}}
            for fr in solve_clip(points, CLIPS[clip_id])]
