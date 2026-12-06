"""Two-handed sword guards (kamae) for CE-GAME-v1, weapon clear of the wielder's body (judo spec P3; Decision 98).

Owner's ask (2026-11-16): several guards with the weapon in front, behind and to the side, as samurai do, and the weapon
never through the wielder's own body. Five kamae of a two-handed sword (katana-like, ``KATANA``; sizes ASSUMED):

=========  ======================================================  ===========
guard      where the sword is                                       lead foot
=========  ======================================================  ===========
chudan     in front, left fist a fist in front of the navel,         right
           tip at throat height
jodan      above the head, tip back and up (morote jodan)             right
gedan      in front, tip down at knee height                          right
hasso      upright by the right shoulder, tsuba near the mouth        left
waki       at the right hip, tip back and down (blade hidden)         left
=========  ======================================================  ===========

Each guard names the sword, not the arms: the pommel point and the blade direction in the fighter's frame, relative to the
pelvis. The arms are solved for it (two-bone IK to each wrist, elbows down and out), and each hand gets the full rotation
that puts its grip channel (METACARPAL_5 -> METACARPAL_2 at rest, Decision 48, the axis ``CECharacter.equip_weapon``
mounts the weapon on) along the blade: right hand under the tsuba, left hand at the pommel. Transitions between guards
interpolate the sword (pommel point eased, blade direction slerped) and the legs, and re-solve the arms every frame.

Clearance: the sword (``KATANA`` capsule) against every block-body capsule of the wielder (``body_clearance``) except
the two hands that hold it must stay apart on every frame of every guard and transition (``clearance_report``).
Everything here is ASSUMED (no motion source); the review video (F5) is where the owner judges the guards by eye.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

from ..anatomy.reference.source import ProvenanceState
from ..rigging.hand_poses import (
    IDENTITY,
    HandPose,
    Quat,
    Vec,
    _add,
    _cross,
    _sub,
    _unit,
    hand_pose_rotations,
    quat_mul,
    quat_rotate,
)
from . import judo_clips as jc
from . import posture_clips as pc
from .body_clearance import body_capsules
from .foot_lock import two_bone_ik
from .weapon_clearance import segment_closest

PROVENANCE = ProvenanceState.ASSUMED
SCHEMA = "ce-weapon-guards/1"
FPS = 60
Points = Mapping[str, Tuple[Vec, Vec]]
v = jc.v


@dataclass(frozen=True)
class Sword:
    length_m: float = 0.97            # pommel to tip: handle 0.27 + blade 0.70 (ASSUMED, katana-like)
    handle_m: float = 0.27
    radius_m: float = 0.015           # capsule radius of the whole sword (blade width ~3 cm)
    right_from_tsuba_m: float = 0.05  # right grip centre below the tsuba
    left_from_pommel_m: float = 0.05  # left grip centre above the pommel

    @property
    def grip_fraction(self) -> float:
        """Where the right grip sits along the sword, from the pommel (``equip_weapon``'s ``grip_fraction``)."""
        return (self.handle_m - self.right_from_tsuba_m) / self.length_m


KATANA = Sword()

# Rest grip geometry of the CE-GAME-v1 hands (game T-pose; canonical metacarpals ride on hand_l / hand_r): the grip point
# is the middle of METACARPAL_3, the grip channel runs METACARPAL_5 -> METACARPAL_2. Both are -Y at rest for either hand.
GRIP_AXIS_REST: Vec = (0.0, -1.0, 0.0)
GRIP_ALONG_HAND = 0.046               # grip point from the wrist along the hand bone (0.873 - 0.827 m at rest)


@dataclass(frozen=True)
class Guard:
    guard_id: str
    pommel: Vec                       # (fwd, left, up) from the pelvis, metres
    blade: Vec                        # direction pommel -> tip, (fwd, left, up), any length
    lead: str                         # "right" or "left" foot forward
    trunk: Vec = (0.03, 0.0, 1.0)


GUARDS: Mapping[str, Guard] = {g.guard_id: g for g in (
    Guard("chudan", (0.26, 0.0, 0.10), (math.cos(math.radians(25)), 0.0, math.sin(math.radians(25))), "right"),
    Guard("jodan", (0.28, 0.0, 0.80), (-0.75, 0.0, 0.66), "right", (-0.02, 0.0, 1.0)),
    Guard("gedan", (0.20, 0.0, 0.06), (math.cos(math.radians(20)), 0.0, -math.sin(math.radians(20))), "right"),
    Guard("hasso", (0.18, -0.18, 0.42), (-0.15, -0.30, 1.0), "left"),
    Guard("waki", (0.16, -0.20, 0.06), (-1.0, -0.55, -0.40), "left"),
)}
GUARD_IDS: Tuple[str, ...] = tuple(GUARDS)

_STANCE: Mapping[str, Dict[str, Vec]] = {
    # kendo-like stance: lead foot flat and forward, rear heel raised on the ball of the foot (toes flat on the mat),
    # knees soft (ASSUMED; pulido Q2)
    "right": {**jc._legs(v(-0.25, 0.08, -1), v(-0.31, 0.0, -1), v(0.22, -0.08, -1), v(-0.05, 0.0, -1)),
              "foot_l": v(0.9, 0.0, -0.62), "ball_l": v(1.0, 0.0, 0.0), "foot_r": v(0.9, 0.0, -0.43),
              "ball_r": v(1.0, 0.0, 0.0)},
    "left": {**jc._legs(v(0.22, 0.08, -1), v(-0.05, 0.0, -1), v(-0.25, -0.08, -1), v(-0.31, 0.0, -1)),
             "foot_r": v(0.9, 0.0, -0.62), "ball_r": v(1.0, 0.0, 0.0), "foot_l": v(0.9, 0.0, -0.43),
             "ball_l": v(1.0, 0.0, 0.0)},
}
#: Tenouchi (pulido Q1): the little and ring fingers close hardest, the index stays light, the thumb points down the
#: handle; the left hand (at the pommel) grips a little firmer than the right. ASSUMED after kendo teaching.
TENOUCHI: Mapping[str, HandPose] = {
    "l": HandPose("tenouchi_l", {"thumb": 0.55, "index": 0.62, "middle": 0.80, "ring": 0.92, "pinky": 0.98},
                  opposition=0.7, cup=0.6),
    "r": HandPose("tenouchi_r", {"thumb": 0.50, "index": 0.55, "middle": 0.75, "ring": 0.88, "pinky": 0.95},
                  opposition=0.7, cup=0.5),
}


def _w(lfu_fwd: float, left: float, up: float) -> Vec:
    """(fwd, left, up) offset as a canonical vector (no normalising)."""
    return (left, -lfu_fwd, up)


@dataclass(frozen=True)
class SwordPlacement:
    pommel: Vec                       # canonical body-frame point
    blade: Vec                        # unit direction pommel -> tip


def _placement(g: Guard, pelvis: Vec) -> SwordPlacement:
    return SwordPlacement(_add(pelvis, _w(*g.pommel)), _unit(_w(*g.blade)))


def _quat_from_basis(m: Sequence[Sequence[float]]) -> Quat:
    """Unit quaternion (w, x, y, z) of a rotation matrix given as rows."""
    tr = m[0][0] + m[1][1] + m[2][2]
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        q = (0.25 * s, (m[2][1] - m[1][2]) / s, (m[0][2] - m[2][0]) / s, (m[1][0] - m[0][1]) / s)
    elif m[0][0] > m[1][1] and m[0][0] > m[2][2]:
        s = math.sqrt(1.0 + m[0][0] - m[1][1] - m[2][2]) * 2
        q = ((m[2][1] - m[1][2]) / s, 0.25 * s, (m[0][1] + m[1][0]) / s, (m[0][2] + m[2][0]) / s)
    elif m[1][1] > m[2][2]:
        s = math.sqrt(1.0 + m[1][1] - m[0][0] - m[2][2]) * 2
        q = ((m[0][2] - m[2][0]) / s, (m[0][1] + m[1][0]) / s, 0.25 * s, (m[1][2] + m[2][1]) / s)
    else:
        s = math.sqrt(1.0 + m[2][2] - m[0][0] - m[1][1]) * 2
        q = ((m[1][0] - m[0][1]) / s, (m[0][2] + m[2][0]) / s, (m[1][2] + m[2][1]) / s, 0.25 * s)
    n = math.sqrt(sum(c * c for c in q))
    return tuple(c / n for c in q)


def _frame_to_frame(a1: Vec, a2: Vec, b1: Vec, b2: Vec) -> Quat:
    """Rotation taking the orthonormal pair (a1, a2) to (b1, b2)."""
    a3, b3 = _cross(a1, a2), _cross(b1, b2)
    rows = [[b1[i] * a1[j] + b2[i] * a2[j] + b3[i] * a3[j] for j in range(3)] for i in range(3)]
    return _quat_from_basis(rows)


def _reject(a: Vec, axis: Vec) -> Vec:
    d = sum(x * y for x, y in zip(a, axis))
    return _unit(tuple(x - d * y for x, y in zip(a, axis)))


def _world_quats(rot: Mapping[str, Quat]) -> Dict[str, Quat]:
    out: Dict[Optional[str], Quat] = {None: IDENTITY}
    for g in jc.GAME_BONES:
        out[g.name] = quat_mul(out[g.parent], rot.get(g.name, IDENTITY))
    return out


def solve_rotations(points: Points, legs: Mapping[str, Vec], trunk: Vec, sword: SwordPlacement,
                    sw: Sword = KATANA) -> Dict[str, Quat]:
    """Rest-frame bone rotations of a body holding ``sword`` (body-frame placement) with both hands."""
    base = jc._pose({"trunk": trunk, "chest": trunk, "neck": _unit(_add(trunk, _w(0.08, 0.0, 0.0)))}, legs)
    body0 = jc.forward_kinematics(points, jc.pose_rotations(points, base))
    d = sword.blade
    grips = {"r": _add(sword.pommel, tuple(c * (sw.handle_m - sw.right_from_tsuba_m) for c in d)),
             "l": _add(sword.pommel, tuple(c * sw.left_from_pommel_m for c in d))}
    arms: Dict[str, Vec] = {}
    fingers: Dict[str, Vec] = {}
    for s in ("l", "r"):
        shoulder, elbow, wrist = body0[f"upperarm_{s}"][0], body0[f"lowerarm_{s}"][0], body0[f"hand_{s}"][0]
        g = grips[s]
        f = _reject(_sub(g, shoulder), d)                          # the fist continues the forearm, across the handle
        target = _sub(g, tuple(c * GRIP_ALONG_HAND for c in f))
        side = 1.0 if s == "l" else -1.0
        pole = _add(shoulder, (0.35 * side, 0.15, -0.6))           # elbows down, out and a little back
        ik = two_bone_ik(shoulder, elbow, wrist, target, pole)
        arms[f"upperarm_{s}"] = _unit(_sub(ik.knee, shoulder))
        arms[f"lowerarm_{s}"] = _unit(_sub(ik.ankle, ik.knee))
        fingers[s] = f
    rot = jc.pose_rotations(points, jc._pose(base, arms))
    world = _world_quats(rot)
    for s in ("l", "r"):
        rest_f = _unit(_sub(points[f"hand_{s}"][1], points[f"hand_{s}"][0]))
        want = _frame_to_frame(rest_f, GRIP_AXIS_REST, fingers[s], d)
        rot[f"hand_{s}"] = quat_mul(jc._conj(world[f"lowerarm_{s}"]), want)
        rot.update(hand_pose_rotations(TENOUCHI[s], points, s.upper()))
    return rot


@dataclass(frozen=True)
class GuardFrame:
    frame: int
    location: Vec
    bones_wxyz: Dict[str, Quat]
    world: Dict[str, Tuple[Vec, Vec]]
    pommel: Vec
    tip: Vec
    grip_r: Vec                       # right grip point as the posed hand carries it (where Godot mounts the sword)
    grip_l: Vec


def _grip_point(points: Points, world_q: Quat, posed_hand_head: Vec, side: str) -> Vec:
    h, t = points[f"hand_{side}"]
    rest = tuple(c * GRIP_ALONG_HAND for c in _unit(_sub(t, h)))
    return _add(posed_hand_head, quat_rotate(world_q, rest))


def pose_frame(points: Points, frame: int, legs: Mapping[str, Vec], trunk: Vec, sword: SwordPlacement,
               clearance: float, sw: Sword = KATANA) -> GuardFrame:
    rot = solve_rotations(points, legs, trunk, sword, sw)
    body = jc.forward_kinematics(points, rot)
    low = pc.lowest_contact(points, rot, pc.contacts_for(points))      # the mannequin's soles on the mat (Q2)
    shift = (-body["pelvis"][0][0], -body["pelvis"][0][1], clearance - low)
    world = {b: (_add(h, shift), _add(t, shift)) for b, (h, t) in body.items()}
    wq = _world_quats(rot)
    gr = _grip_point(points, wq["hand_r"], world["hand_r"][0], "r")
    gl = _grip_point(points, wq["hand_l"], world["hand_l"][0], "l")
    axis = quat_rotate(wq["hand_r"], GRIP_AXIS_REST)                 # the sword as the right hand carries it
    pommel = _sub(gr, tuple(c * sw.grip_fraction * sw.length_m for c in axis))
    tip = _add(pommel, tuple(c * sw.length_m for c in axis))
    return GuardFrame(frame, shift, rot, world, pommel, tip, gr, gl)


def ground_clearance(points: Points) -> float:
    return min(points[b][i][2] for b in ("foot_l", "ball_l", "foot_r", "ball_r") for i in (0, 1))


def guard_frame(points: Points, guard_id: str, frame: int = 0) -> GuardFrame:
    g = GUARDS[guard_id]
    return pose_frame(points, frame, _STANCE[g.lead], _unit(_w(*g.trunk)), _placement(g, points["pelvis"][0]),
                      ground_clearance(points))


# --------------------------------------------------------------------------------------------------------------------
# Clips: a held guard (loop) and the transitions chudan <-> every other guard

HOLD_FRAMES = 120
TRANSITION_FRAMES: Mapping[str, int] = {"jodan": 54, "gedan": 30, "hasso": 40, "waki": 45}   # ASSUMED


#: Where the sword passes between two guards when the straight path would cross the body (the tip goes over the head
#: in front of the face, not through it): (pommel, blade) like a guard, used in both directions.
VIA: Mapping[str, Tuple[Tuple[Vec, Vec], ...]] = {
    "jodan": (((0.46, 0.0, 0.50), (0.15, 0.0, 1.0)), ((0.40, 0.0, 0.78), (-0.30, 0.0, 1.0))),
}


@dataclass(frozen=True)
class Clip:
    clip_id: str
    a: str
    b: str
    frames: int
    loop: bool = False
    kind: str = "transition"


def _clips() -> Dict[str, Clip]:
    out = {f"{g}_hold": Clip(f"{g}_hold", g, g, HOLD_FRAMES, True, "guard") for g in GUARD_IDS}
    for g, n in TRANSITION_FRAMES.items():
        out[f"chudan_to_{g}"] = Clip(f"chudan_to_{g}", "chudan", g, n)
        out[f"{g}_to_chudan"] = Clip(f"{g}_to_chudan", g, "chudan", n)
    return out


CLIPS: Mapping[str, Clip] = _clips()


def _slerp_dir(a: Vec, b: Vec, t: float) -> Vec:
    return quat_rotate(jc.slerp(IDENTITY, jc._arc(a, b), t), a)


def _stations(points: Points, clip: Clip) -> List[SwordPlacement]:
    pelvis = points["pelvis"][0]
    other = clip.b if clip.a == "chudan" else clip.a
    via = [SwordPlacement(_add(pelvis, _w(*p)), _unit(_w(*d))) for p, d in VIA.get(other, ())]
    if clip.a != "chudan":
        via.reverse()
    return [_placement(GUARDS[clip.a], pelvis), *via, _placement(GUARDS[clip.b], pelvis)]


def _sword_at(stations: Sequence[SwordPlacement], t: float) -> SwordPlacement:
    """Eased overall progress ``t`` along the stations, equal time per leg, smooth through the via points."""
    x = t * (len(stations) - 1)
    i = min(int(x), len(stations) - 2)
    u = x - i
    a, b = stations[i], stations[i + 1]
    return SwordPlacement(tuple(p + (q - p) * u for p, q in zip(a.pommel, b.pommel)), _slerp_dir(a.blade, b.blade, u))


def solve_clip(points: Points, clip: Clip) -> List[GuardFrame]:
    ga, gb = GUARDS[clip.a], GUARDS[clip.b]
    stations = _stations(points, clip)
    la, lb = _STANCE[ga.lead], _STANCE[gb.lead]
    clear = ground_clearance(points)
    out = []
    for f in range(clip.frames + 1):
        t = jc.ease(f / clip.frames) if clip.a != clip.b else 0.0
        legs = {k: _slerp_dir(_unit(la[k]), _unit(lb[k]), t) for k in la}
        trunk = _slerp_dir(_unit(_w(*ga.trunk)), _unit(_w(*gb.trunk)), t)
        out.append(pose_frame(points, f, legs, trunk, _sword_at(stations, t), clear))
    return out


# --------------------------------------------------------------------------------------------------------------------
# Clearance: the sword against the wielder's own body (hands that hold it excluded)

HELD_BY = ("hand_l", "hand_r")
#: The handle runs between the two fists, so the forearms lie along it by construction: the handle is checked against the
#: body without the forearms, the blade (tsuba to tip) against everything but the hands.
HANDLE_SKIPS = HELD_BY + ("lowerarm_l", "lowerarm_r")


def sword_gap(fr: GuardFrame, sw: Sword = KATANA) -> Tuple[float, str]:
    """Smallest surface gap between the sword and the wielder's own body capsules (negative = inside)."""
    d = _unit(_sub(fr.tip, fr.pommel))
    tsuba = _add(fr.pommel, tuple(c * sw.handle_m for c in d))
    best, where = math.inf, ""
    for c in body_capsules(fr.world):
        if c.bone in HELD_BY:
            continue
        parts = [(tsuba, fr.tip)] if c.bone in HANDLE_SKIPS else [(fr.pommel, fr.tip)]
        for a, b in parts:
            gap = segment_closest(a, b, c.a, c.b)[0] - c.radius_m - sw.radius_m
            if gap < best:
                best, where = gap, c.bone
    return best, where


def grip_error(fr: GuardFrame) -> float:
    """How far the left grip point is from the sword's axis (the two hands on one handle)."""
    d = _unit(_sub(fr.tip, fr.pommel))
    rel = _sub(fr.grip_l, fr.pommel)
    along = sum(a * b for a, b in zip(rel, d))
    return math.dist(fr.grip_l, _add(fr.pommel, tuple(c * along for c in d)))


def clearance_report(points: Points) -> Dict[str, Dict[str, object]]:
    out = {}
    for c in CLIPS.values():
        frames = solve_clip(points, c) if c.kind == "transition" else [guard_frame(points, c.a)]
        gaps = [sword_gap(fr) for fr in frames]
        worst = min(range(len(gaps)), key=lambda i: gaps[i][0])
        out[c.clip_id] = {"min_gap_m": round(gaps[worst][0], 5), "nearest_bone": gaps[worst][1],
                          "at_frame": frames[worst].frame,
                          "grip_error_max_m": round(max(grip_error(fr) for fr in frames), 5)}
    return out


# --------------------------------------------------------------------------------------------------------------------
# Table for the bake and Godot

PROBES = ("pelvis", "head", "hand_l", "hand_r", "lowerarm_l", "lowerarm_r", "foot_l", "foot_r")
PROBE_EVERY = 5


def _r(vals: Sequence[float], nd: int = 6) -> List[float]:
    return [round(c, nd) for c in vals]


def _frames(points: Points, c: Clip) -> List[GuardFrame]:
    if c.kind == "transition":
        return solve_clip(points, c)
    fr = guard_frame(points, c.a)
    return [GuardFrame(f, fr.location, fr.bones_wxyz, fr.world, fr.pommel, fr.tip, fr.grip_r, fr.grip_l)
            for f in range(c.frames + 1)]


def clip_table(points: Points) -> Dict[str, object]:
    clips = {}
    for c in CLIPS.values():
        frames = _frames(points, c)
        gaps = [sword_gap(fr)[0] for fr in frames]
        clips[c.clip_id] = {"clip_id": c.clip_id, "kind": c.kind, "from": c.a, "to": c.b, "frames": c.frames,
                            "loop": c.loop, "root": [_r(fr.location) for fr in frames],
                            "min_gap_m": round(min(gaps), 5),
                            "grip_error_max_m": round(max(grip_error(fr) for fr in frames), 5),
                            "probes": {str(fr.frame): {**{n: _r(fr.world[n][0], 5) for n in PROBES},
                                                       "sword_pommel": _r(fr.pommel, 5), "sword_tip": _r(fr.tip, 5)}
                                       for fr in frames if fr.frame % PROBE_EVERY == 0 or fr.frame == c.frames}}
    return {"schema": SCHEMA, "fps": FPS, "provenance": PROVENANCE.value, "rest_pose": "tpose",
            "sword": {"weapon_id": "katana_guard_placeholder", "length_m": KATANA.length_m,
                      "grip_fraction": round(KATANA.grip_fraction, 6), "width_m": 2 * KATANA.radius_m,
                      "grip_bone": "METACARPAL_3_R", "category": "blade"},
            "guards": {g.guard_id: {"lead": g.lead} for g in GUARDS.values()}, "probe_every": PROBE_EVERY,
            "clips": clips}


def frame_rows(points: Points, clip_id: str) -> List[Dict[str, object]]:
    return [{"frame": fr.frame, "location": list(fr.location), "rotation_wxyz": [1.0, 0.0, 0.0, 0.0],
             "bones_wxyz": {b: list(q) for b, q in fr.bones_wxyz.items()},
             "probes": {n: list(fr.world[n][0]) for n in PROBES}}
            for fr in _frames(points, CLIPS[clip_id])]
