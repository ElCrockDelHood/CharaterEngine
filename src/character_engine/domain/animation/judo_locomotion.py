"""Judo footwork for the Q0 vertical slice (Decision 90): tsugi-ashi, ayumi-ashi and tai-sabaki turns, on CE-GAME-v1.

Spec: ``docs/architecture/JUDO_LOCOMOTION_Q0_PROPOSAL.md``. Pure Python (no ``bpy``, no I/O). The throws, grips and
falls belong to the judo thread (``judo_clips.py``, A36); this module only brings the two fighters to the first key of a
throw and hands over there.

How a clip is built
-------------------
* The stance is the judo thread's ``STAND`` pose (``judo_clips.STAND``), read at run time: every clip starts and ends in
  it, so any sequence of clips chains without blends and the last frame is the throw clips' frame 0.
* A clip is a list of foot **steps**. A foot is either planted (its ankle stays on one world point and keeps its yaw) or
  swinging: it rises first, travels only while it is higher than ``clip_qa`` contact height, and comes down vertically.
  So a planted foot never slides, and a swinging foot is never "in contact" while it moves.
* The pelvis follows the feet: its ground position is the middle of the two ankles plus the stance's own offset, its yaw
  the mean of the two foot yaws, its height that of the stance. The legs reach the ankles with two-bone IK
  (``foot_lock.two_bone_ik``); trunk, neck and arms keep the stance.
* Root motion is data: per frame the fighter's object transform in the clip's start frame (the pelvis at the origin,
  facing -Y). A runtime moves the character by it; the baked clip only rotates bones.

Every value is ``ASSUMED`` (owner 2026-11-26: stride 0.20 m and ~0.5 s per tsugi-ashi step, turns of 45 and 90 deg, the
approach walk must pass the foot-slide check; no source was given). MO-3 needs a mocap source and these clips have none:
it is reported as NOT_MEASURED, never judged (owner 2026-11-26; thresholds belong to Decision 89).
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

from ..anatomy.reference.source import ProvenanceState
from ..rigging.hand_poses import (
    HAND_POSES,
    IDENTITY,
    Quat,
    Vec,
    _sub,
    _unit,
    hand_pose_rotations,
    quat_axis_angle,
    quat_rotate,
)
from . import judo_clips as jc
from .clip_qa import DEFAULT_THRESHOLDS, feet_qa
from .foot_lock import two_bone_ik
from .leg_quality import percentile

PROVENANCE = ProvenanceState.ASSUMED
SCHEMA = "ce-judo-locomotion/1"
FPS = 60
Points = Mapping[str, Tuple[Vec, Vec]]

STRIDE_M = 0.20                 # tsugi-ashi step (owner 2026-11-26, ASSUMED)
STEP_FRAMES = 30                # ~0.5 s per tsugi-ashi step (owner 2026-11-26, ASSUMED)
AYUMI_STRIDE_M = 0.40           # ayumi-ashi step (ASSUMED): 0.80 m per clip
AYUMI_STEP_FRAMES = 24          # ASSUMED: ~0.86 m/s over the clip
TURN_STEP_FRAMES = 24           # ASSUMED, per foot of a tai-sabaki turn
#: Finer footwork (owner 2026-11-27: "muy cuadrado"): half steps and small turns, all ASSUMED.
HALF_STRIDE_M = STRIDE_M / 2
HALF_STEP_FRAMES = 20
SMALL_TURN_DEG = 22.5
SMALL_TURN_STEP_FRAMES = 16
LIFT_M = 0.05                   # ASSUMED: above clip_qa contact height (0.03 m) while the foot travels
RISE = 0.25                     # fraction of a swing spent rising (and coming down): no horizontal motion there
GRIP_BLEND_FRAMES = 6           # 0.1 s to close or open the hands (ASSUMED)
#: Hand pose of a closed grip: the judo thread's choice when it exists (``judo_clips.GRIP_HAND_POSE``), else "fist".
GRIP_HAND_POSE: str = getattr(jc, "GRIP_HAND_POSE", "fist")
REACH = 0.985                   # ASSUMED: fraction of thigh + shin a stepping leg may stretch to (slight knee bend)

POSITION_ID = "standing.jigotai"
ENGAGE_DISTANCE_M = -jc.UKE_Y   # pelvis to pelvis at the throws' frame 0 (judo thread, ASSUMED 0.78 m)
ENGAGE_TOL_M = STRIDE_M / 2     # gap left within half a stride: no step can bring it closer
ENGAGE_BEARING_DEG = 22.5       # half the smallest turn
TURN90_ABOVE_DEG = 67.5         # half-way between the two turns
SETTLE_FRAMES = 9               # 0.15 s: the residual is closed by a root blend (open item in the spec)

#: Opponent behaviour for the Godot arena (CEJudoOpponent), all ASSUMED (owner 2026-11-27: the opponent must seek a grip,
#: circle, vary distance and rhythm, not mirror). Probabilities per decision; the draw is seeded (Decision 44).
OPPONENT: Mapping[str, object] = {
    "aggression": 0.6,          # chance to close in when out of range
    "circle": 0.25,             # chance to step sideways (tai-sabaki around the opponent) at middle range
    "feint": 0.12,              # step in and straight back out
    "back_off": 0.35,           # chance to keep distance when the other steps in while already in range
    "hold": 0.7,                # chance to stay in guard once in range (otherwise re-adjust)
    "pause_frames": [0, 24],    # rhythm: idle frames drawn after each decision
    "preferred_side": "migi",   # right-handed: circles to its own left (towards the other's right sleeve)
    "step_jitter": 0.15,        # rhythm: each chosen clip plays 15 % slower or faster at most (drawn)
}

SIDES = ("l", "r")
FOOT_POINTS: Mapping[str, Tuple[str, ...]] = {"L": ("foot_l", "ball_l", "ball_l.tail"),
                                              "R": ("foot_r", "ball_r", "ball_r.tail")}
PROBES = ("pelvis", "head", "hand_l.tail", "hand_r.tail", "foot_l", "foot_r", "ball_l", "ball_r", "ball_l.tail",
          "ball_r.tail", "index_03_l", "index_03_r", "thumb_03_l", "thumb_03_r")


@dataclass(frozen=True)
class Spot:
    """Where a foot stands, in the clip frame: ankle ground position and yaw (deg, +Z, left turn positive)."""
    x: float
    y: float
    yaw: float = 0.0


@dataclass(frozen=True)
class Step:
    side: str                   # "l" | "r"
    start: int
    end: int
    to: Tuple[float, float, float]   # (dx, dy, dyaw) of the stance that this foot lands in, about the stance centre


@dataclass(frozen=True)
class LocoClip:
    clip_id: str
    frames: int
    loop: bool
    steps: Tuple[Step, ...]
    delta: Tuple[float, float, float]   # root motion over the clip: (dx, dy) in metres, dyaw in degrees
    hands: Tuple[float, float] = (0.0, 0.0)   # grip hand pose weight at the first and last frame (0 open, 1 closed)


def _fwd(d: float) -> Tuple[float, float]:
    return (0.0, -d)                    # forward is -Y in the fighter's own frame


def _tsugi(clip_id: str, lead: str, dx: float, dy: float, frames: int = STEP_FRAMES) -> LocoClip:
    trail = "r" if lead == "l" else "l"
    half = frames // 2
    d = (dx, dy, 0.0)
    return LocoClip(clip_id, frames, False, (Step(lead, 0, half, d), Step(trail, half, frames, d)), d)


def _turn(clip_id: str, deg: float, n: int = TURN_STEP_FRAMES) -> LocoClip:
    lead = "l" if deg > 0 else "r"       # the foot on the side of the turn opens first
    trail = "r" if lead == "l" else "l"
    d = (0.0, 0.0, deg)
    return LocoClip(clip_id, 2 * n, False, (Step(lead, 0, n, d), Step(trail, n, 2 * n, d)), d)


def _ayumi() -> LocoClip:
    n, s = AYUMI_STEP_FRAMES, AYUMI_STRIDE_M
    # right foot passes to one stride ahead, left passes it to two, right closes beside it: parallel stance again
    return LocoClip("ayumi_fwd", 3 * n, False, (
        Step("r", 0, n, (0.0, -s, 0.0)), Step("l", n, 2 * n, (0.0, -2 * s, 0.0)), Step("r", 2 * n, 3 * n, (0.0, -2 * s, 0.0))),
        (0.0, -2 * s, 0.0))


LOCO_CLIPS: Dict[str, LocoClip] = {c.clip_id: c for c in (
    LocoClip("jigotai_idle", 60, True, (), (0.0, 0.0, 0.0)),
    _tsugi("tsugi_fwd", "r", *_fwd(STRIDE_M)),
    _tsugi("tsugi_back", "l", *_fwd(-STRIDE_M)),
    _tsugi("tsugi_left", "l", STRIDE_M, 0.0),          # left is +X
    _tsugi("tsugi_right", "r", -STRIDE_M, 0.0),
    _turn("turn_l45", 45.0), _turn("turn_r45", -45.0), _turn("turn_l90", 90.0), _turn("turn_r90", -90.0),
    _tsugi("tsugi_fwd_half", "r", *_fwd(HALF_STRIDE_M), HALF_STEP_FRAMES),
    _tsugi("tsugi_back_half", "l", *_fwd(-HALF_STRIDE_M), HALF_STEP_FRAMES),
    _tsugi("tsugi_left_half", "l", HALF_STRIDE_M, 0.0, HALF_STEP_FRAMES),
    _tsugi("tsugi_right_half", "r", -HALF_STRIDE_M, 0.0, HALF_STEP_FRAMES),
    _turn("turn_l22", SMALL_TURN_DEG, SMALL_TURN_STEP_FRAMES), _turn("turn_r22", -SMALL_TURN_DEG, SMALL_TURN_STEP_FRAMES),
    _ayumi(),
    # Hands closing on the gi when the pair engages, holding, and letting go (owner 2026-11-27: "las manos quedan
    # abiertas"). The judo thread's throw clips carry their own fists; these are only for the guard around them.
    LocoClip("grip_close", GRIP_BLEND_FRAMES, False, (), (0.0, 0.0, 0.0), (0.0, 1.0)),
    LocoClip("grip_hold", 60, True, (), (0.0, 0.0, 0.0), (1.0, 1.0)),
    LocoClip("grip_open", GRIP_BLEND_FRAMES, False, (), (0.0, 0.0, 0.0), (1.0, 0.0)),
)}


# --------------------------------------------------------------------------------------------------------------------
# Geometry

def _zq(deg: float) -> Quat:
    return quat_axis_angle((0.0, 0.0, 1.0), math.radians(deg)) if deg else IDENTITY


def _rot2(x: float, y: float, deg: float) -> Tuple[float, float]:
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return (c * x - s * y, s * x + c * y)


def smoothstep(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return t * t * (3.0 - 2.0 * t)


@dataclass(frozen=True)
class Stance:
    """The judo thread's standing pose, grounded: what every clip starts and ends in."""
    pose: Mapping[str, Vec]
    pelvis_z: float
    spots: Mapping[str, Spot]           # ankle ground positions of the stance with the pelvis at the origin
    centre: Tuple[float, float]         # middle of the two ankles
    ankle_z: float
    hip_to_ankle_m: float               # the stance's own leg stretch: a step never sinks the pelvis below the stance


def stance(points: Points) -> Stance:
    """``judo_clips.STAND`` with the soles on the ground: the lowest foot point at its T-pose rest height."""
    pose = dict(jc.STAND)
    body = jc.forward_kinematics(points, jc.pose_rotations(points, pose))
    rest_low = min(points[b][i][2] for b in ("foot_l", "ball_l") for i in (0, 1))
    low = min(body[b][i][2] for b in ("foot_l", "ball_l", "foot_r", "ball_r") for i in (0, 1))
    dz = rest_low - low
    pz = points["pelvis"][0][2] + dz
    spots = {s: Spot(body[f"foot_{s}"][0][0], body[f"foot_{s}"][0][1]) for s in SIDES}
    centre = ((spots["l"].x + spots["r"].x) / 2, (spots["l"].y + spots["r"].y) / 2)
    return Stance(pose, pz, spots, centre, body["foot_l"][0][2] + dz, math.dist(body["thigh_l"][0], body["calf_l"][1]))


def stance_spot(st: Stance, side: str, d: Tuple[float, float, float]) -> Spot:
    """Where ``side``'s ankle stands after the stance is turned by dyaw about the pelvis and moved by (dx, dy): the
    pelvis then ends exactly at the clip's root motion ``delta``."""
    sp = st.spots[side]
    rx, ry = _rot2(sp.x, sp.y, d[2])
    return Spot(d[0] + rx, d[1] + ry, d[2])


def feet_at(st: Stance, clip: LocoClip, frame: int) -> Dict[str, Tuple[Spot, float, bool]]:
    """Per foot at ``frame``: (spot, lift above the stance height, planted?)."""
    out: Dict[str, Tuple[Spot, float, bool]] = {}
    for side in SIDES:
        here = st.spots[side]
        lift, planted = 0.0, True
        for s in clip.steps:
            if s.side != side or frame < s.start:
                continue
            dest = stance_spot(st, side, s.to)
            if frame >= s.end:
                here = dest
                continue
            u = (frame - s.start) / (s.end - s.start)
            h = smoothstep((u - RISE) / (1.0 - 2 * RISE))
            lift = LIFT_M * min(smoothstep(u / RISE), smoothstep((1.0 - u) / RISE))
            here = Spot(here.x + (dest.x - here.x) * h, here.y + (dest.y - here.y) * h, here.yaw + (dest.yaw - here.yaw) * h)
            planted = False
            break
        out[side] = (here, lift, planted)
    return out


@dataclass(frozen=True)
class LocoFrame:
    frame: int
    root: Tuple[float, float, float]            # pelvis ground position (x, y) and yaw (deg), clip frame
    location: Vec                               # object transform: world = R * body + location
    rotation_wxyz: Quat
    bones_wxyz: Dict[str, Quat]                 # rest-frame rotations (souls / judo convention)
    world: Dict[str, Tuple[Vec, Vec]]
    planted: Dict[str, bool]
    ik_miss_m: float


def solve_frame(points: Points, st: Stance, clip: LocoClip, frame: int) -> LocoFrame:
    feet = feet_at(st, clip, frame)
    (sl, _, pl), (sr, _, pr) = feet["l"], feet["r"]
    # A turn is one motion of the hips over the whole clip, not two half-turns that stop between the feet (owner
    # 2026-11-27: "toco una sola vez y hace 2 movimientos de giro"); the feet still turn one after the other.
    yaw = clip.delta[2] * smoothstep(frame / clip.frames) if clip.delta[2] else (sl.yaw + sr.yaw) / 2
    cx, cy = (sl.x + sr.x) / 2, (sl.y + sr.y) / 2
    ox, oy = _rot2(-st.centre[0], -st.centre[1], yaw)          # the pelvis sits where it does over the stance centre
    px, py = cx + ox, cy + oy
    turns = (("z", yaw),) if yaw else ()
    pose = dict(st.pose)
    # A wide step can put an ankle out of the leg's reach at stance height: the pelvis sinks just enough (judo keeps the
    # hips low while stepping; REACH keeps a slight knee bend). Continuous in the feet, so it adds no jump.
    stand = jc.place(points, jc.forward_kinematics(points, jc.pose_rotations(points, pose)), jc.Root(px, py, turns, z=st.pelvis_z))
    sink = 0.0
    for side, (spot, lift, _) in feet.items():
        hip = stand[f"thigh_{side}"][0]
        reach = max(st.hip_to_ankle_m, REACH * (math.dist(*stand[f"thigh_{side}"]) + math.dist(*stand[f"calf_{side}"])))
        h = math.hypot(spot.x - hip[0], spot.y - hip[1])
        dz = hip[2] - (st.ankle_z + lift)
        if h < reach:
            sink = max(sink, dz - math.sqrt(reach * reach - h * h))
    root = jc.Root(px, py, turns, z=st.pelvis_z - sink)
    miss = 0.0
    for _ in range(2):                                         # the second pass sees the feet already turned
        world = jc.place(points, jc.forward_kinematics(points, jc.pose_rotations(points, pose)), root)
        for side, (spot, lift, _) in feet.items():
            hip, knee, ankle = world[f"thigh_{side}"][0], world[f"thigh_{side}"][1], world[f"calf_{side}"][1]
            goal = (spot.x, spot.y, st.ankle_z + lift)
            # knee over the toes (owner 2026-11-27, jigotai): the stance's own knee, kept where it is relative to the
            # foot and turned with the foot, not with the hips; a pivot then twists the hip, not the knee. With feet
            # and hips facing the same way this is exactly the stance's knee (the hand-off pose is unchanged).
            ko = _rot2(knee[0] - ankle[0], knee[1] - ankle[1], spot.yaw - yaw)
            pole = (goal[0] + ko[0], goal[1] + ko[1], goal[2] + knee[2] - ankle[2])
            ik = two_bone_ik(hip, knee, ankle, goal, pole)
            pose[f"thigh_{side}"] = quat_rotate(_zq(-yaw), _unit(_sub(ik.knee, hip)))
            pose[f"calf_{side}"] = quat_rotate(_zq(-yaw), _unit(_sub(ik.ankle, ik.knee)))
            for b in (f"foot_{side}", f"ball_{side}"):             # flat foot, turned to the spot's yaw
                pose[b] = quat_rotate(_zq(spot.yaw - yaw), _unit(_sub(points[b][1], points[b][0])))
    rot = jc.pose_rotations(points, pose)
    w = clip.hands[0] + (clip.hands[1] - clip.hands[0]) * smoothstep(frame / clip.frames) if clip.frames else clip.hands[0]
    if w > 0.0:
        for side in ("L", "R"):
            for b, q in hand_pose_rotations(HAND_POSES[GRIP_HAND_POSE], points, side).items():
                rot[b] = jc.slerp(IDENTITY, q, w)
    body = jc.forward_kinematics(points, rot)
    world = jc.place(points, body, root)
    for side, (spot, lift, _) in feet.items():
        miss = max(miss, math.dist(world[f"calf_{side}"][1], (spot.x, spot.y, st.ankle_z + lift)))
    q = root.rotation()
    loc = _sub(world["pelvis"][0], quat_rotate(q, body["pelvis"][0]))
    return LocoFrame(frame, (px, py, yaw), loc, q, rot, world, {"l": pl, "r": pr}, miss)


def solve_clip(points: Points, clip: LocoClip, st: Optional[Stance] = None) -> List[LocoFrame]:
    st = st or stance(points)
    return [solve_frame(points, st, clip, f) for f in range(clip.frames + 1)]


def probe(world: Mapping[str, Tuple[Vec, Vec]], name: str) -> Vec:
    bone, _, end = name.partition(".")
    return world[bone][1 if end == "tail" else 0]


# --------------------------------------------------------------------------------------------------------------------
# Quality (MO-2 sole height, foot slide; MO-3 not measured) and hand-off

def rest_probes(points: Points) -> Dict[str, Vec]:
    return {n: probe(points, n) for pts in FOOT_POINTS.values() for n in pts}


def clip_quality(points: Points, frames: Sequence[LocoFrame]) -> Dict[str, object]:
    """Foot slide with the batch QA definition (``clip_qa.feet_qa``, world frame with root motion) and MO-2's sole height
    on the frames where the foot is planted. MO-3 is NOT_MEASURED: there is no mocap source to compare the knee with."""
    rest = rest_probes(points)
    samples = [{n: probe(fr.world, n) for n in rest} for fr in frames]
    qa = feet_qa(samples, rest, FOOT_POINTS, 1.0 / FPS)
    soles = [min(s[n][2] - rest[n][2] for n in FOOT_POINTS[side.upper()])
             for s, fr in zip(samples, frames) for side in SIDES if fr.planted[side]]
    slide = qa["slide_mean_m_s"]
    return {"provenance": PROVENANCE.value, "stance_samples": len(soles),
            "sole_median_m": round(statistics.median(soles), 6) if soles else None,
            "sole_abs_p95_m": round(percentile([abs(x) for x in soles], 95), 6) if soles else None,
            "slide_mean_m_s": None if slide is None else round(slide, 6),
            "slide_fail_m_s": DEFAULT_THRESHOLDS.slide_fail_m_s,
            "ground_offset_m": round(qa["ground_offset_m"], 6),
            "ik_miss_max_m": round(max(fr.ik_miss_m for fr in frames), 6),
            "mo3": "NOT_MEASURED: procedural clip, no mocap source (owner 2026-11-26)"}


def throw_frame0(points: Points) -> Dict[str, object]:
    """The judo thread's frame 0 (the same for every throw): tori's leg and pelvis points and uke's authored root."""
    clip = next(iter(jc.JUDO_CLIPS.values()))
    key = clip.keys[0]
    s = jc.solve_key(points, key)
    uke = key.uke.root
    yaw = math.degrees(2 * math.atan2(uke.rotation()[3], uke.rotation()[0]))
    return {"throw": clip.throw_id, "phase": key.phase, "tori": {n: probe(s.tori, n) for n in PROBES if n.startswith(("pelvis", "foot_", "ball_"))},
            "uke_root": (uke.x, uke.y, yaw)}


def handoff_error(points: Points) -> Dict[str, float]:
    """How far the idle stance (where every clip ends) is from tori at the throws' frame 0: legs, feet and pelvis."""
    ref = throw_frame0(points)
    ours = solve_frame(points, stance(points), LOCO_CLIPS["jigotai_idle"], 0).world
    errs = {n: math.dist(probe(ours, n), p) for n, p in ref["tori"].items()}
    worst = max(errs, key=errs.get)
    return {"worst_m": errs[worst], "worst_point": worst, "uke_distance_m": math.hypot(*ref["uke_root"][:2]),
            "uke_yaw_deg": ref["uke_root"][2]}


# --------------------------------------------------------------------------------------------------------------------
# Settling into grip range: a planner that the Godot arena ports (CEJudoLocomotion) and replays against Python.

@dataclass
class Fighter:
    fighter_id: str
    x: float                                     # pelvis on the ground, arena frame (canonical, metres)
    y: float
    yaw: float                                   # degrees; forward = Rz(yaw) * (0, -1)
    clip: str = "jigotai_idle"
    start: int = 0                               # arena frame where the clip started
    history: List[Tuple[int, str]] = field(default_factory=list)   # (frame, clip) of every clip that was not idle


def compose(base: Tuple[float, float, float], d: Tuple[float, float, float]) -> Tuple[float, float, float]:
    dx, dy = _rot2(d[0], d[1], base[2])
    return (base[0] + dx, base[1] + dy, base[2] + d[2])


def destination(f: Fighter) -> Tuple[float, float, float]:
    return compose((f.x, f.y, f.yaw), LOCO_CLIPS[f.clip].delta)


def relative(me: Tuple[float, float, float], other: Tuple[float, float, float]) -> Tuple[float, float, float]:
    """The other in my frame: (ahead, to my left, angle in degrees from my forward, left positive)."""
    rx, ry = _rot2(other[0] - me[0], other[1] - me[1], -me[2])
    return -ry, rx, math.degrees(math.atan2(rx, -ry))


def plan(me: Tuple[float, float, float], other: Tuple[float, float, float]) -> str:
    """Next clip for a fighter standing at ``me`` that wants the other (at its destination) straight ahead in grip
    range: turn first, then the long approach, then square up sideways, then the last forward / back steps."""
    ahead, left, ang = relative(me, other)
    if abs(ang) > TURN90_ABOVE_DEG:
        return "turn_l90" if ang > 0 else "turn_r90"
    if abs(ang) > ENGAGE_BEARING_DEG:
        return "turn_l45" if ang > 0 else "turn_r45"
    gap = ahead - ENGAGE_DISTANCE_M
    if gap > 2 * AYUMI_STRIDE_M + ENGAGE_TOL_M:
        return "ayumi_fwd"
    if abs(left) > ENGAGE_TOL_M:
        return "tsugi_left" if left > 0 else "tsugi_right"
    if gap > ENGAGE_TOL_M:
        return "tsugi_fwd"
    if gap < -ENGAGE_TOL_M:
        return "tsugi_back"
    return "jigotai_idle"


def engaged(a: Tuple[float, float, float], b: Tuple[float, float, float]) -> bool:
    """Both in grip range of the other: ahead within half a stride of the throws' distance, sideways within half a
    stride, facing within half the smallest turn."""
    for me, other in ((a, b), (b, a)):
        ahead, left, ang = relative(me, other)
        if abs(ahead - ENGAGE_DISTANCE_M) > ENGAGE_TOL_M or abs(left) > ENGAGE_TOL_M or abs(ang) > ENGAGE_BEARING_DEG:
            return False
    return True


def settle(start: Dict[str, Tuple[float, float, float]], max_frames: int = 1800) -> Dict[str, object]:
    """Both fighters step until they are in grip range facing each other. Tori decides first on a shared frame; each
    fighter plans against where the other will be when its current clip ends. Idle fighters replan every frame."""
    fighters = {fid: Fighter(fid, *p) for fid, p in start.items()}
    order = ("tori", "uke")
    frame = 0
    while frame < max_frames:
        for fid in order:
            f = fighters[fid]
            if f.clip != "jigotai_idle" and frame - f.start < LOCO_CLIPS[f.clip].frames:
                continue
            if f.clip != "jigotai_idle":                         # clip over: the fighter now stands at its end
                f.x, f.y, f.yaw = destination(f)
            other = fighters["uke" if fid == "tori" else "tori"]
            nxt = plan((f.x, f.y, f.yaw), destination(other))
            if nxt != "jigotai_idle" or f.clip != "jigotai_idle":
                f.clip, f.start = nxt, frame
                if nxt != "jigotai_idle":
                    f.history.append((frame, nxt))
        t, u = fighters["tori"], fighters["uke"]
        if t.clip == u.clip == "jigotai_idle" and engaged((t.x, t.y, t.yaw), (u.x, u.y, u.yaw)):
            break
        frame += 1
    t, u = fighters["tori"], fighters["uke"]
    return {"frame": frame, "engaged": engaged((t.x, t.y, t.yaw), (u.x, u.y, u.yaw)),
            "fighters": {fid: {"x": f.x, "y": f.y, "yaw": f.yaw, "clips": [list(h) for h in f.history]}
                         for fid, f in fighters.items()},
            "handoff": handoff(fighters["tori"], fighters["uke"])}


def handoff(tori: Fighter, uke: Fighter) -> Dict[str, object]:
    """The ``ce-judo-engage/1`` event: position id, each fighter's facing, the pair frame (tori's root) and the residual
    between where uke stands and where the throws' frame 0 puts uke (closed by a SETTLE_FRAMES root blend)."""
    rx, ry = _rot2(uke.x - tori.x, uke.y - tori.y, -tori.yaw)
    want = (0.0, -ENGAGE_DISTANCE_M, 180.0)
    dyaw = ((uke.yaw - tori.yaw) - want[2] + 180.0) % 360.0 - 180.0
    return {"schema": "ce-judo-engage/1", "position_id": POSITION_ID,
            "pair_frame": {"x": tori.x, "y": tori.y, "yaw": tori.yaw},
            "facing": {"tori": tori.yaw, "uke": uke.yaw},
            "uke_in_pair_frame": [rx, ry, uke.yaw - tori.yaw],
            "residual": {"dx": want[0] - rx, "dy": want[1] - ry, "dyaw": -dyaw}, "settle_frames": SETTLE_FRAMES}


#: Arena starts for the reference scenarios (canonical, arena frame): replayed by the Godot runner.
SCENARIOS: Mapping[str, Dict[str, Tuple[float, float, float]]] = {
    "face_to_face_3m": {"tori": (0.0, 0.0, 0.0), "uke": (0.0, -3.0, 180.0)},
    "uke_turned_away": {"tori": (0.0, 0.0, 0.0), "uke": (0.4, -2.2, 0.0)},
    "side_by_side": {"tori": (0.0, 0.0, 0.0), "uke": (1.6, 0.0, 90.0)},
    "too_close": {"tori": (0.0, 0.0, 0.0), "uke": (0.0, -0.4, 180.0)},
}


# --------------------------------------------------------------------------------------------------------------------
# Engine-neutral table for the bake (Blender) and the playback (Godot)

def _r(v: Sequence[float], nd: int = 6) -> List[float]:
    return [round(c, nd) for c in v]


def clip_table(points: Points) -> Dict[str, object]:
    st = stance(points)
    clips: Dict[str, object] = {}
    for c in LOCO_CLIPS.values():
        frames = solve_clip(points, c, st)
        clips[c.clip_id] = {
            "clip_id": c.clip_id, "frames": c.frames, "seconds": round(c.frames / FPS, 4), "loop": c.loop,
            "delta": _r(c.delta), "steps": [{"side": s.side, "start": s.start, "end": s.end} for s in c.steps],
            "root": [_r([*fr.location, *fr.rotation_wxyz]) for fr in frames],
            "planted": [[fr.planted["l"], fr.planted["r"]] for fr in frames],
            "probes": [{n: _r(probe(fr.world, n), 5) for n in PROBES} for fr in frames],
            "quality": clip_quality(points, frames)}
    return {"schema": SCHEMA, "fps": FPS, "provenance": PROVENANCE.value, "position_id": POSITION_ID,
            "probe_bones": list(PROBES), "rest_pose": "tpose",
            "stance": {"pelvis_z": round(st.pelvis_z, 6), "centre": _r(st.centre), "ankle_z": round(st.ankle_z, 6)},
            "opponent": dict(OPPONENT),
            "grip_hand_pose": GRIP_HAND_POSE,
            "engage": {"distance_m": ENGAGE_DISTANCE_M, "tol_m": ENGAGE_TOL_M, "bearing_deg": ENGAGE_BEARING_DEG,
                       "ayumi_stride_m": AYUMI_STRIDE_M, "turn90_above_deg": TURN90_ABOVE_DEG,
                       "settle_frames": SETTLE_FRAMES},
            "handoff": {k: (round(v, 6) if isinstance(v, float) else v) for k, v in handoff_error(points).items()},
            "clips": clips,
            "scenarios": {sid: {"start": {k: _r(v) for k, v in s.items()}, "result": _round_all(settle(dict(s)))}
                          for sid, s in SCENARIOS.items()}}


def _round_all(x):
    if isinstance(x, float):
        return round(x, 6)
    if isinstance(x, dict):
        return {k: _round_all(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_round_all(v) for v in x]
    return x


def frame_rows(points: Points, clip_id: str) -> List[Dict[str, object]]:
    """What a bake keys per frame: the object transform and the rest-frame bone rotations (judo bake convention)."""
    return [{"frame": fr.frame, "location": list(fr.location), "rotation_wxyz": list(fr.rotation_wxyz),
             "bones_wxyz": {b: list(q) for b, q in fr.bones_wxyz.items()},
             "probes": {n: list(probe(fr.world, n)) for n in PROBES}}
            for fr in solve_clip(points, LOCO_CLIPS[clip_id])]
