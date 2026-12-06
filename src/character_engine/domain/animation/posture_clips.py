"""Postures, posture transitions and rest gestures for CE-GAME-v1 (pure Python; HARMONIC-001 F4, judo spec P2).

Decision 98 (owner 2026-12-05, both specs approved): sitting is **seiza**; rest gestures are animated here as key
poses ("blocks"), no downloads. Every pose is a set of bone directions in the fighter's own frame, the vocabulary of
``judo_clips`` (``v(fwd, left, up)``, ``pose_rotations``, ``forward_kinematics``), so the judo clips, these clips and
the bake share one convention.

* Postures: ``SHIZENTAI`` (natural standing, feet about shoulder width, arms hanging) and ``SEIZA`` (kneeling on the
  insteps, sitting on the heels, hands on the thighs). The judo thread's ``STAND`` is jigotai.
* Transitions (``CLIPS``, kind "transition"): stand -> seiza is sa-za (sit left): the weight goes onto the right foot,
  the left foot draws back onto its toes on a lifted arc, the body crouches on the right leg, the left knee comes down,
  the right knee beside it, the hips sit back onto the heels with the toes tucked (kiza), then the insteps go flat, left
  first, each shin lifting a little off the mat to turn the foot. Seiza -> stand is u-ki (rise right), the same steps
  backwards with the right foot forward first. Shizentai <-> jigotai. Timing ASSUMED (pulido, Decision 99).
* Gestures (``GESTURES``): yawn, scratching the nape, stretching the neck, straightening the gi, looking around; each is
  an upper-body overlay played on either posture, so ``scratch_neck`` and ``seiza_scratch_neck`` share their keys.
  ``gesture_schedule`` picks them at seeded, irregular times: fatigue makes yawns likelier, low temperance the nervous
  ones (scratching, straightening the gi), high temperance the calm ones.

Grounding (Decision 99): each frame the body is set down on the surface of the artist mannequin's feet, toes, knees and
shins (``rigging.game_mannequin``), so a kneeling body rests on its kneecaps and insteps, not on joint centres. A key may
``anchor`` a contact (the ball of the right foot, the left knee): until the next key the pelvis moves so that contact does
not slide, and the hips trace the arc the legs make about it. A key may also ``plant`` an ankle or ``swing`` one to its
next place on a lifted arc (two-bone leg IK). In transitions the hips lead: the spine, head and arms run a few frames late
and catch up by the end (``LAG_FRAMES``). Hands (``HAND_SETS``): fingers relaxed and palms towards the thighs standing,
flat on the thighs palms down in seiza, a pose of their own inside each gesture. Every pose and time here is ASSUMED (no
motion source); the head turn of "look around" is a twist about the head's own axis.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

from ..anatomy.reference.source import ProvenanceState
from ..rigging.hand_poses import (
    HAND_POSES,
    IDENTITY,
    HandPose,
    Quat,
    Vec,
    _add,
    _sub,
    _unit,
    hand_frame,
    hand_pose_rotations,
    quat_axis_angle,
    quat_mul,
    quat_rotate,
)
from . import judo_clips as jc
from .foot_lock import two_bone_ik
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
#: Hands resting on the thighs, palms down, fingers together (seiza and the kneeling steps).
_HANDS_ON_THIGHS: Pose = {"upperarm_l": v(-0.30, 0.0, -1), "lowerarm_l": v(1.0, -0.20, -1.0),
                          "hand_l": v(1.0, -0.08, -0.30), "upperarm_r": v(-0.30, 0.0, -1),
                          "lowerarm_r": v(1.0, 0.20, -1.0), "hand_r": v(1.0, 0.08, -0.30)}
SEIZA: Pose = jc._pose(
    {"trunk": v(0.0, 0, 1), "chest": v(0.02, 0, 1), "neck": v(0.05, 0, 1)},
    jc._legs(v(1.0, 0.10, -0.42), v(-1.0, 0.0, 0.05), v(1.0, -0.10, -0.42), v(-1.0, 0.0, 0.05)),
    {"foot_l": v(-1.0, 0.0, -0.22), "ball_l": v(-1.0, -0.15, -0.05), "foot_r": v(-1.0, 0.0, -0.22),
     "ball_r": v(-1.0, 0.15, -0.05)},
    _HANDS_ON_THIGHS)
#: Kiza: both knees down, sitting on the heels with the toes tucked under (the step before the insteps go flat).
KIZA: Pose = jc._pose(SEIZA, {"trunk": v(0.03, 0, 1)},
                      jc._legs(v(1.0, 0.10, -0.62), v(-1.0, 0.0, 0.24), v(1.0, -0.10, -0.62), v(-1.0, 0.0, 0.24)),
                      {"foot_l": v(-0.30, 0.0, -1), "ball_l": v(1.0, 0.0, 0.0), "foot_r": v(-0.30, 0.0, -1),
                       "ball_r": v(1.0, 0.0, 0.0)})
#: Seiza with only the left instep flat yet (sitting: the left foot goes down first).
FLAT_LEFT: Pose = jc._pose(KIZA, {"calf_l": SEIZA["calf_l"], "foot_l": SEIZA["foot_l"], "ball_l": SEIZA["ball_l"]})
#: The shin lifted about the knee so the foot can turn between tucked toes and a flat instep without scraping the mat.
_SHIN_UP: Pose = {"calf_l": v(-1.0, 0.0, 0.38), "foot_l": v(-1.0, 0.0, -0.9), "ball_l": v(-1.0, 0.0, -0.6),
                  "calf_r": v(-1.0, 0.0, 0.38), "foot_r": v(-1.0, 0.0, -0.9), "ball_r": v(-1.0, 0.0, -0.6)}
LIFT_LEFT: Pose = jc._pose(KIZA, {k: d for k, d in _SHIN_UP.items() if k.endswith("_l")})
LIFT_RIGHT: Pose = jc._pose(FLAT_LEFT, {k: d for k, d in _SHIN_UP.items() if k.endswith("_r")})
LIFT_BOTH: Pose = jc._pose(SEIZA, {"thigh_l": KIZA["thigh_l"], "thigh_r": KIZA["thigh_r"]}, _SHIN_UP)
#: Kneeling up on both knees, toes tucked, hips over the knees.
KNEEL_UP: Pose = jc._pose(KIZA, {"trunk": v(0.06, 0, 1)},
                          jc._legs(v(0.10, 0.10, -1), v(-1.0, 0.0, 0.22), v(0.10, -0.10, -1), v(-1.0, 0.0, 0.22)))
#: Left knee down, right foot planted in front (half kneeling): the step of both "sit left" and "rise right".
KNEEL_LEFT: Pose = jc._pose(KNEEL_UP, {"trunk": v(0.08, 0, 1)},
                            jc._legs(v(0.05, 0.10, -1), v(-1.0, 0.0, 0.22), v(1.0, -0.08, 0.05), v(-0.45, 0.0, -1)),
                            {"foot_r": v(0.9, 0.0, -0.43), "ball_r": v(1.0, 0.0, 0.0),
                             "upperarm_l": v(0.25, 0.10, -1), "lowerarm_l": v(0.5, -0.05, -1),
                             "upperarm_r": v(0.35, -0.05, -1), "lowerarm_r": v(1.0, 0.15, -0.6),
                             "hand_r": v(1.0, 0.05, -0.6)})
#: Going down: the right leg bent deep, the left knee a hand above the mat, its toes tucked.
CROUCH_LEFT: Pose = jc._pose(KNEEL_LEFT, {"trunk": v(0.12, 0, 1)},
                             jc._legs(v(0.06, 0.10, -1), v(-1.0, 0.0, -0.14), v(1.0, -0.08, -0.35),
                                      v(-0.40, 0.0, -1)))
#: Weight over the right foot before the left one moves (anticipation): the feet stay, the pelvis shifts about 3 cm.
WEIGHT_RIGHT: Pose = jc._pose(SHIZENTAI, jc._legs(v(0.0, 0.10, -1), v(-0.02, 0.04, -1), v(0.0, -0.02, -1),
                                                v(-0.02, 0.04, -1)))
#: First step of sitting: the left foot draws back onto its toes, the right knee softens.
STEP_BACK_LEFT: Pose = jc._pose(
    SHIZENTAI, {"trunk": v(0.04, 0, 1)},
    jc._legs(v(-0.35, 0.06, -1), v(-0.90, 0.0, -1), v(0.22, 0.02, -1), v(-0.20, 0.0, -1)),
    {"foot_l": v(0.30, 0.0, -1), "ball_l": v(1.0, 0.0, 0.0), "foot_r": v(0.9, 0.0, -0.43), "ball_r": v(1.0, 0.0, 0.0)})
POSTURES: Mapping[str, Pose] = {"shizentai": SHIZENTAI, "seiza": SEIZA, "jigotai": jc.STAND}


@dataclass(frozen=True)
class Key:
    frame: int
    pose: Pose
    head_twist_deg: float = 0.0       # turn of the head about its own axis (look around)
    anchor: str = ""                  # contact held still on the floor from this key to the next ("ball_r", "calf_l")
    plant: str = ""                   # sides ("l", "r", "lr") whose ankles are also held still to the next key (leg IK)
    swing: str = ""                   # sides whose ankles travel to their place at the next key on an arc (leg IK)
    lift: float = 0.0                 # height of that arc (m); the swinging leg does not set the body's height
    hands: str = "free"               # HAND_SETS entry: finger pose and which way the palms face (pulido Q1)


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


#: Hands in the middle of each gesture (its first and last keys keep the posture's hands).
GESTURE_HANDS: Mapping[str, str] = {"yawn": "stretch", "scratch_neck": "scratch", "stretch_neck": "",
                                    "adjust_gi": "lapels", "look_around": ""}
POSTURE_HANDS: Mapping[str, str] = {"shizentai": "hang", "seiza": "thighs", "jigotai": "free"}


def _gesture(gid: str, posture: str) -> Clip:
    base = POSTURES[posture]
    prefix = "" if posture == "shizentai" else f"{posture}_"
    rows = _GESTURE_KEYS[gid]
    rest = POSTURE_HANDS[posture]
    keys = tuple(Key(f, _over(base, ov), tw, hands=rest if i in (0, len(rows) - 1) else (GESTURE_HANDS[gid] or rest))
                 for i, (f, ov, tw) in enumerate(rows))
    return Clip(f"{prefix}{gid}", keys, kind="gesture", posture=posture)


def _clips() -> Dict[str, Clip]:
    out = {
        "shizentai_idle": Clip("shizentai_idle", (Key(0, SHIZENTAI, hands="hang"), Key(240, SHIZENTAI, hands="hang")),
                               True, "posture", "shizentai"),
        "seiza_idle": Clip("seiza_idle", (Key(0, SEIZA, hands="thighs"), Key(240, SEIZA, hands="thighs")), True,
                           "posture", "seiza"),
        # Sa-za (sit left): weight onto the right foot, the left foot draws back onto its toes, crouch on the right
        # leg, left knee down, right knee beside it, sit back on the heels with the toes tucked (kiza), lay the insteps
        # flat (left first).
        "stand_to_seiza": Clip("stand_to_seiza", (
            Key(0, SHIZENTAI, anchor="ball_r", hands="hang"),
            Key(12, WEIGHT_RIGHT, anchor="ball_r", swing="l", lift=0.04, hands="hang"),
            Key(34, STEP_BACK_LEFT, anchor="ball_r", swing="l", lift=0.02, hands="hang"),
            Key(56, CROUCH_LEFT, anchor="ball_r", plant="l"),
            Key(74, KNEEL_LEFT, anchor="calf_l", swing="r", lift=0.06),
            Key(106, KNEEL_UP, anchor="calf_l", hands="thighs"), Key(128, KIZA, anchor="calf_l", hands="thighs"),
            Key(137, LIFT_LEFT, anchor="calf_l", hands="thighs"), Key(146, FLAT_LEFT, anchor="calf_l", hands="thighs"),
            Key(155, LIFT_RIGHT, anchor="calf_l", hands="thighs"), Key(166, SEIZA, hands="thighs"))),
        # U-ki (rise right): toes tucked (kiza), hips up onto the knees, right foot forward, stand on it, left foot up.
        "seiza_to_stand": Clip("seiza_to_stand", (
            Key(0, SEIZA, anchor="calf_l", hands="thighs"), Key(12, LIFT_BOTH, anchor="calf_l", hands="thighs"),
            Key(24, KIZA, anchor="calf_l", hands="thighs"),
            Key(48, KNEEL_UP, anchor="calf_l", swing="r", lift=0.06, hands="thighs"),
            Key(82, KNEEL_LEFT, anchor="ball_r", plant="l"),
            Key(106, CROUCH_LEFT, anchor="ball_r", swing="l", lift=0.02),
            Key(132, STEP_BACK_LEFT, anchor="ball_r", swing="l", lift=0.04, hands="hang"),
            Key(150, WEIGHT_RIGHT, anchor="ball_r", hands="hang"), Key(164, SHIZENTAI, hands="hang"))),
        "shizentai_to_jigotai": Clip("shizentai_to_jigotai", (Key(0, SHIZENTAI, hands="hang"), Key(30, jc.STAND))),
        "jigotai_to_shizentai": Clip("jigotai_to_shizentai", (Key(0, jc.STAND), Key(30, SHIZENTAI, hands="hang"))),
    }
    for gid in GESTURE_IDS:
        for posture in ("shizentai", "seiza"):
            c = _gesture(gid, posture)
            out[c.clip_id] = c
    return out


CLIPS: Mapping[str, Clip] = _clips()


# --------------------------------------------------------------------------------------------------------------------
# Solving: per frame, slerp the rest-frame rotations of the two keys around it (smoothstep), FK, ground.

# Hands (pulido Q1): a finger pose for both hands and, optionally, the world direction each palm faces (the hand rolls
# about its own axis to it). All ASSUMED.
_FLAT_HAND = HandPose("flat_on_thigh", {"thumb": 0.05, "index": 0.15, "middle": 0.15, "ring": 0.17, "pinky": 0.19},
                 opposition=0.1)
_SCRATCH = HandPose("scratch", {"thumb": 0.3, "index": 0.45, "middle": 0.45, "ring": 0.5, "pinky": 0.5},
                    opposition=0.3)
_STRETCH = HandPose("stretch", {"thumb": 0.05, "index": 0.05, "middle": 0.05, "ring": 0.08, "pinky": 0.1}, spread=0.8)
HAND_SETS: Mapping[str, Tuple[HandPose, Optional[Vec], Optional[Vec]]] = {
    "free": (HAND_POSES["relaxed"], None, None),
    "hang": (HAND_POSES["relaxed"], v(0.0, -1.0, 0.0), v(0.0, 1.0, 0.0)),       # palms towards the thighs
    "thighs": (_FLAT_HAND, v(0.0, 0.0, -1.0), v(0.0, 0.0, -1.0)),                   # flat on the thighs, palms down
    "stretch": (_STRETCH, None, None),
    "scratch": (_SCRATCH, None, None),
    "lapels": (HAND_POSES["grip_staff"], None, None),
}


def _roll_palm(points: Points, rot: Dict[str, Quat], side: str, want: Vec) -> None:
    """Turn the hand about its own axis so its palm faces ``want`` as nearly as it can."""
    wq = _world_quats(rot)
    hand = f"hand_{side}"
    rest_dir, _, rest_palm = hand_frame(points, side)
    d = quat_rotate(wq[hand], rest_dir)
    palm = quat_rotate(wq[hand], rest_palm)

    def flat(x: Vec) -> Vec:
        k = sum(a * b for a, b in zip(x, d))
        return tuple(a - k * b for a, b in zip(x, d))  # type: ignore[return-value]

    p, w = flat(palm), flat(want)
    if math.hypot(*p) < 1e-6 or math.hypot(*w) < 1e-6:
        return
    p, w = _unit(p), _unit(w)
    ang = math.atan2(sum(a * b for a, b in zip(jc._cross(p, w), d)), sum(a * b for a, b in zip(p, w)))
    turned = quat_mul(quat_axis_angle(d, ang), wq[hand])
    rot[hand] = quat_mul(_conj(wq[_PARENT[hand]]), turned)


def _rotations(points: Points, key: Key) -> Dict[str, Quat]:
    rot = jc.pose_rotations(points, key.pose)
    if key.head_twist_deg:
        axis = _unit(_sub(points["head"][1], points["head"][0]))
        rot["head"] = quat_mul(rot.get("head", IDENTITY), quat_axis_angle(axis, math.radians(key.head_twist_deg)))
    fingers, palm_l, palm_r = HAND_SETS[key.hands]
    for side, want in (("l", palm_l), ("r", palm_r)):
        if want is not None:
            _roll_palm(points, rot, side, want)
        rot.update(hand_pose_rotations(fingers, points, side.upper()))
    return rot


def ground_clearance(points: Points) -> float:
    """Height of the T-pose's lowest foot point: a standing body's lowest joint stays there."""
    return min(points[b][i][2] for b in ("foot_l", "ball_l", "foot_r", "ball_r") for i in (0, 1))


# Contact with the floor: the surface of the mannequin's feet, toes, knees and shins (``game_mannequin``), so a kneeling
# body rests on its kneecaps and insteps, not on its joint centres.
_CONTACT_PIECES = ("foot_", "toes_", "knee_", "calf_")
_CONTACT_EVERY = 2


def contact_points(points: Points) -> Dict[str, Tuple[Vec, ...]]:
    """bone -> rest-frame surface points that may touch the floor (every other vertex of the low pieces)."""
    from ..rigging.game_mannequin import mannequin
    out: Dict[str, List[Vec]] = {}
    for piece in mannequin(points):
        if piece.name.startswith(_CONTACT_PIECES):
            bone = piece.weights[0][0][0]
            out.setdefault(bone, []).extend(piece.verts[::_CONTACT_EVERY])
    return {b: tuple(vs) for b, vs in out.items()}


def world_transforms(points: Points, rotations: Mapping[str, Quat]) -> Dict[str, Tuple[Tuple[float, ...], Vec]]:
    """bone -> (row-major 3x3, translation) taking rest points to posed points (``jc.forward_kinematics``'s chain)."""
    ident = jc._mat(IDENTITY)
    xf: Dict[Optional[str], Tuple[Quat, Tuple[float, ...], Vec]] = {None: (IDENTITY, ident, (0.0, 0.0, 0.0))}
    out: Dict[str, Tuple[Tuple[float, ...], Vec]] = {}
    for g in jc.GAME_BONES:
        pq, pm, pt = xf[g.parent]
        q = rotations.get(g.name)
        if q is None:
            xf[g.name] = (pq, pm, pt)
        else:
            m = jc._mat(q)
            h = points[g.name][0]
            local_t = _sub(h, jc._mv(m, h))
            wq = quat_mul(pq, q)
            xf[g.name] = (wq, jc._mat(wq), _add(jc._mv(pm, local_t), pt))
        out[g.name] = xf[g.name][1:]
    return out


def lowest_contact(points: Points, rotations: Mapping[str, Quat], contacts: Mapping[str, Sequence[Vec]]) -> float:
    """Lowest height of the contact surface in the body frame (before placing)."""
    xf = world_transforms(points, rotations)
    return min(jc._mv(xf[b][0], p)[2] + xf[b][1][2] for b, ps in contacts.items() for p in ps)


# Overlapping action in the transitions (Q3): the hips lead, the trunk follows, the head and the arms arrive last.
LAG_FRAMES: Mapping[str, int] = {"spine_01": 2, "spine_02": 3, "spine_03": 4, "neck_01": 6, "head": 7, "jaw": 7,
                                 "clavicle_": 6, "upperarm_": 8, "lowerarm_": 10, "hand_": 11}


def _lag(bone: str) -> int:
    for prefix, n in LAG_FRAMES.items():
        if bone == prefix or (prefix.endswith("_") and bone.startswith(prefix)):
            return n
    if bone.startswith(("thumb_", "index_", "middle_", "ring_", "pinky_")):
        return LAG_FRAMES["hand_"]
    return 0


@dataclass(frozen=True)
class Frame:
    frame: int
    location: Vec                      # object transform (pelvis placement), world = R * body + location
    bones_wxyz: Dict[str, Quat]
    world: Dict[str, Tuple[Vec, Vec]]


def _key_index(keys: Sequence[Key], frame: float) -> int:
    return max(k for k in range(len(keys)) if keys[k].frame <= frame) if frame < keys[-1].frame else len(keys) - 1


def _interp(points: Points, keys: Sequence[Key], frame: float, cache: Dict[int, Dict[str, Quat]]) -> Dict[str, Quat]:
    i = _key_index(keys, frame)
    a, b = keys[i], keys[min(i + 1, len(keys) - 1)]
    t = 0.0 if b.frame == a.frame else jc.ease((frame - a.frame) / (b.frame - a.frame))
    for k in (i, min(i + 1, len(keys) - 1)):
        if k not in cache:
            cache[k] = _rotations(points, keys[k])
    ra, rb = cache[i], cache[min(i + 1, len(keys) - 1)]
    return {n: jc.slerp(ra.get(n, IDENTITY), rb.get(n, IDENTITY), t) for n in set(ra) | set(rb)}


def clip_rotations(points: Points, clip: Clip, frame: int, cache: Optional[Dict[int, Dict[str, Quat]]] = None
                   ) -> Dict[str, Quat]:
    """Bone rotations at ``frame``; in a transition each bone runs ``_lag`` frames late, catching up by the end."""
    cache = {} if cache is None else cache
    base = _interp(points, clip.keys, frame, cache)
    if clip.kind != "transition":
        return base
    total = clip.frames
    out = dict(base)
    shifted: Dict[int, Dict[str, Quat]] = {}
    for bone in base:
        lag = _lag(bone)
        if lag:
            f = max(0.0, frame - lag * (1.0 - frame / total))
            if lag not in shifted:
                shifted[lag] = _interp(points, clip.keys, f, cache)
            out[bone] = shifted[lag].get(bone, base[bone])
    return out


def contacts_for(points: Points) -> Mapping[str, Sequence[Vec]]:
    """``contact_points`` cached for the last ``points``."""
    key = id(points)
    if _CONTACT_CACHE.get("key") != key:
        _CONTACT_CACHE.clear()
        _CONTACT_CACHE.update({"key": key, "contacts": contact_points(points)})
    return _CONTACT_CACHE["contacts"]


_CONTACT_CACHE: Dict[str, object] = {}


def _place(points: Points, rot: Mapping[str, Quat], xy: Tuple[float, float], clear: float,
           skip: str = "") -> Tuple[Vec, Dict]:
    body = jc.forward_kinematics(points, rot)
    contacts = contacts_for(points)
    if skip:
        contacts = {b: ps for b, ps in contacts.items() if b[-1] not in skip}
    low = lowest_contact(points, rot, contacts)
    pel = body["pelvis"][0]
    loc = (xy[0] - pel[0], xy[1] - pel[1], clear - low)
    world = {b: (_add(h, loc), _add(t, loc)) for b, (h, t) in body.items()}
    return loc, world


_PARENT: Dict[str, Optional[str]] = {g.name: g.parent for g in jc.GAME_BONES}


def _world_quats(rot: Mapping[str, Quat]) -> Dict[str, Quat]:
    out: Dict[Optional[str], Quat] = {None: IDENTITY}
    for g in jc.GAME_BONES:
        out[g.name] = quat_mul(out[g.parent], rot.get(g.name, IDENTITY))
    return out


def _conj(q: Quat) -> Quat:
    return (q[0], -q[1], -q[2], -q[3])


def lock_ankle(points: Points, rot: Mapping[str, Quat], world: Mapping[str, Tuple[Vec, Vec]], side: str,
               target: Vec) -> Dict[str, Quat]:
    """Rotations with the ``side`` leg bent (two-bone IK, knee in its own plane) so its ankle reaches ``target``; the
    foot keeps its world orientation."""
    th, ca, fo = f"thigh_{side}", f"calf_{side}", f"foot_{side}"
    hip, knee, ankle = world[th][0], world[ca][0], world[fo][0]
    ik = two_bone_ik(hip, knee, ankle, target)
    wq = _world_quats(rot)
    turn_t = jc._arc(_unit(_sub(knee, hip)), _unit(_sub(ik.knee, hip)))
    wt = quat_mul(turn_t, wq[th])
    cur_c = jc.quat_rotate(turn_t, _unit(_sub(ankle, knee)))
    wc = quat_mul(jc._arc(cur_c, _unit(_sub(ik.ankle, ik.knee))), quat_mul(turn_t, wq[ca]))
    out = dict(rot)
    out[th] = quat_mul(_conj(wq[_PARENT[th]]), wt)
    out[ca] = quat_mul(_conj(wt), wc)
    out[fo] = quat_mul(_conj(wc), wq[fo])
    return out


def solve_clip(points: Points, clip: Clip) -> List[Frame]:
    """Every frame of ``clip``. The body is set on the floor by its contact surface; across a key with an ``anchor``
    the pelvis moves so that contact stays where it was at that key (the planted foot or knee does not slide); a
    ``plant`` ankle stays put and a ``swing`` ankle travels on a lifted arc to its next place, both by leg IK."""
    first = _solve(points, clip, None)
    arcs: Dict[Tuple[int, str], Tuple[Vec, Vec]] = {}
    for i, k in enumerate(clip.keys[:-1]):
        for side in k.swing:
            nxt = clip.keys[i + 1].frame
            arcs[(i, side)] = (first[k.frame].world[f"foot_{side}"][0], first[nxt].world[f"foot_{side}"][0])
    frames = _solve(points, clip, arcs) if arcs else first
    return _close(clip, frames)


def _close(clip: Clip, frames: List[Frame]) -> List[Frame]:
    """A transition into standing ends with the pelvis over (0, 0): the few millimetres the key poses leave are spread
    over the clip (a planted contact creeps by less than ``CLOSE_TOLERANCE_M`` in all)."""
    if clip.kind != "transition" or _end_posture(clip) == "seiza":
        return frames
    end = frames[-1].world["pelvis"][0]
    if math.hypot(end[0], end[1]) < 1e-9:
        return frames
    total = clip.frames
    out = []
    for fr in frames:
        k = fr.frame / total
        d = (-end[0] * k, -end[1] * k, 0.0)
        out.append(Frame(fr.frame, _add(fr.location, d), fr.bones_wxyz,
                         {b: (_add(h, d), _add(t, d)) for b, (h, t) in fr.world.items()}))
    return out


CLOSE_TOLERANCE_M = 0.005


def _end_posture(clip: Clip) -> str:
    end = clip.clip_id.split("_to_")[-1]
    return "shizentai" if end == "stand" else end


def _solve(points: Points, clip: Clip, arcs: Optional[Mapping[Tuple[int, str], Tuple[Vec, Vec]]]) -> List[Frame]:
    clear = ground_clearance(points)
    cache: Dict[int, Dict[str, Quat]] = {}
    xy = posture_origin(points, clip.posture if clip.kind != "transition" else _start_posture(clip))
    out: List[Frame] = []
    held: Optional[Tuple[str, Vec]] = None
    planted: List[Tuple[str, Vec]] = []
    for f in range(clip.frames + 1):
        rot = clip_rotations(points, clip, f, cache)
        ki = _key_index(clip.keys, f)
        k = clip.keys[ki]
        skip = k.swing if k.frame < f else ""
        loc, world = _place(points, rot, xy, clear, skip)
        if held is not None:
            now = probe(world, held[0])
            xy = (xy[0] + held[1][0] - now[0], xy[1] + held[1][1] - now[1])
            loc, world = _place(points, rot, xy, clear, skip)
        targets = list(planted)
        for side in (k.swing if k.frame < f and arcs is not None else ""):
            a, b = arcs[(ki, side)]
            t = (f - k.frame) / (clip.keys[ki + 1].frame - k.frame)
            e = jc.ease(t)
            p = tuple(a[i] + (b[i] - a[i]) * e for i in range(3))
            targets.append((side, (p[0], p[1], p[2] + k.lift * math.sin(math.pi * t))))
        if targets:
            for side, goal in targets:
                rot = lock_ankle(points, rot, world, side, goal)
                body = jc.forward_kinematics(points, rot)
                world = {b: (_add(h, loc), _add(t, loc)) for b, (h, t) in body.items()}
        if k.frame == f:
            held = (k.anchor, probe(world, k.anchor)) if k.anchor else None
            planted = [(side, world[f"foot_{side}"][0]) for side in k.plant]
        out.append(Frame(f, loc, rot, world))
    return out


def _start_posture(clip: Clip) -> str:
    start = clip.clip_id.split("_to_")[0]
    return "shizentai" if start == "stand" else start


def posture_origin(points: Points, posture: str) -> Tuple[float, float]:
    """Pelvis (x, y) of a posture: standing over (0, 0); seiza where stand_to_seiza lands it (no drift on rising)."""
    if posture != "seiza":
        return (0.0, 0.0)
    key = ("seiza_origin", id(points))
    if key not in _ORIGINS:
        last = solve_clip(points, CLIPS["stand_to_seiza"])[-1]
        _ORIGINS[key] = (last.world["pelvis"][0][0], last.world["pelvis"][0][1])
    return _ORIGINS[key]


_ORIGINS: Dict[Tuple[str, int], Tuple[float, float]] = {}


def solve_frame(points: Points, clip: Clip, frame: int, clearance: Optional[float] = None) -> Frame:
    return solve_clip(points, clip)[frame]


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


def contact_low(points: Points, fr: Frame, side: str = "") -> float:
    """Lowest point of the mannequin's contact surface (feet, toes, knees, shins) in the world; ``side`` "l" / "r"
    for one leg only."""
    contacts = contacts_for(points)
    if side:
        contacts = {b: ps for b, ps in contacts.items() if b.endswith(f"_{side}")}
    return lowest_contact(points, fr.bones_wxyz, contacts) + fr.location[2]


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
                            "contact_low_m": [round(min(contact_low(points, fr) for fr in frames), 6),
                                              round(max(contact_low(points, fr) for fr in frames), 6)]}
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
