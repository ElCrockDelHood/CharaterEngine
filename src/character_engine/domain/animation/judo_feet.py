"""Feet on the mat for the judo clips (stage 1 of ``docs/architecture/JUDO_FEET_GROUND_PROPOSAL.md``). Pure Python.

The throws are authored as bone directions plus a root that is interpolated on its own, so a foot "on the ground"
followed the pelvis and slid (up to 4.8 m per clip, 46 cm in one frame). :func:`plant_feet` is a pass over the solved
frames that, for every standing fighter and every foot touching the mat:

* holds the **ball** of the foot (the metatarsal head, the pivot point) on one point of the mat, foot flat, turning only
  about the ball (a fast turn lifts the heel: a pivot on the ball);
* turns a foot that must reach a new place into **suri-ashi**: heel up, ball and toes sliding on the mat, heel down at
  the new place; when both feet must move, one after the other;
* lifts the heel (the foot rolls onto the ball, up to 45 degrees) when the leg cannot reach a flat foot;
* leaves alone a leg with a reach target (a reap, a sweep, a hook) and a fighter who is not standing.

The leg is re-solved with ``foot_lock.two_bone_ik`` (hip fixed, knee kept in its plane) and the pose and the world
points are rebuilt together, so ``frame_table`` and a bake see the same feet. Every threshold is ASSUMED except the
step height, an ESTIMATE from the owner's reference study (the ankle rises 0-4 cm in suri-ashi).
"""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Dict, List, Mapping, Sequence, Tuple

from ..anatomy.reference.source import ProvenanceState
from ..rigging.hand_poses import Vec, _sub, _unit
from .foot_lock import two_bone_ik

PROVENANCE = ProvenanceState.ASSUMED

CONTACT_M = 0.03          # ASSUMED (clip_qa contact height): a foot whose lowest point is this close to the mat touches it
GUARD_HOVER_M = 0.10      # ASSUMED: while gripping and unbalancing, a foot hovering this low is put down (it floated)
GUARD_PHASES = ("kumikata", "kuzushi")
STEP_M = 0.03             # ASSUMED: two anchors farther apart than this are a step, closer they are one hold
STANDING = 0.60           # ASSUMED: pelvis at or above 60 % of its first-frame height counts as standing
STEP_HEEL_DEG = 15.0      # ASSUMED: heel lift while the foot slides in suri-ashi (reference: the foot rolls onto the ball)
PIVOT_HEEL_DEG = 20.0     # ASSUMED: heel lift while the foot turns about the ball
PIVOT_RATE_DEG = 1.0      # ASSUMED: a planted foot turning faster than this per frame is pivoting
MAX_HEEL_DEG = 45.0       # ASSUMED: the foot never rolls further onto the ball than this
HEEL_STEP_DEG = 5.0
ROLL = 0.25               # ASSUMED: share of a step spent rolling onto the ball (start) and back onto the heel (end)
STRIDE_M = 0.40           # ASSUMED: a foot moving farther than this between two anchors skims instead of sliding
SLIDE_PEAK_M = 0.08       # ASSUMED: peak sliding speed of a staggered foot, 4.8 m/s at 60 fps (a quick step)
STRIDE_LIFT_M = 0.03      # ESTIMATE (reference study: the ankle rises 0-4 cm): highest point of the ball in a stride
KNEE_POLE_M = 0.5         # ASSUMED: how strongly the knee is pulled to point along the foot
GROUND_Z = 0.0
REPLANS = 4               # re-planning rounds around frames where a planted leg would go into a body
KNEE_SLACK_DEG = 2.0      # ASSUMED: knee range excess accepted without looking further (the clips have up to 4)
CLEAR_LEGS_M = 0.005      # same tolerance as the clip clearance (CLEAR_M)
PUSHES_M = (0.0, 0.02, 0.04, 0.06, 0.08, 0.10)   # ASSUMED: how far a planted ball may be moved off to keep legs apart            # the mat; the ball head of the rest skeleton is at 0 (``Root`` puts the lowest point there)

SIDES = ("l", "r")


def _ease(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return t * t * (3.0 - 2.0 * t)


def _foot_points(world: Mapping[str, Tuple[Vec, Vec]], s: str) -> Tuple[Vec, Vec, Vec]:
    """Ankle, ball and toe tip of one foot (the heads and tails of ``foot_*`` and ``ball_*``)."""
    return world[f"foot_{s}"][0], world[f"foot_{s}"][1], world[f"ball_{s}"][1]


def _low(world: Mapping[str, Tuple[Vec, Vec]], s: str) -> float:
    return min(p[2] for p in _foot_points(world, s))


def _yaw(world: Mapping[str, Tuple[Vec, Vec]], s: str) -> float:
    ankle, ball, toe = _foot_points(world, s)
    d = (toe[0] - ankle[0], toe[1] - ankle[1])
    return math.atan2(d[1], d[0])


class _Geometry:
    """Rest lengths and angles of one fighter's foot (the same for both sides of the game rig)."""

    def __init__(self, points: Mapping[str, Tuple[Vec, Vec]]):
        ankle, ball = points["foot_l"]
        toe = points["ball_l"][1]
        self.foot = math.dist(ankle, ball)
        self.toe = math.dist(ball, toe)
        self.rest_pitch = math.asin((ankle[2] - ball[2]) / self.foot)                 # ankle above the ball
        horiz = math.hypot(toe[0] - ball[0], toe[1] - ball[1]) or 1.0
        self.toe_slope = math.atan2(toe[2] - ball[2], horiz)                          # rest toes: flat on the mat


def _held(key, who: str, limb: str) -> Tuple:
    """Leg reach targets in force at a key: this fighter's own leg, and the other fighter's legs on this leg."""
    own = getattr(key, who).reach.get(limb)
    other = getattr(key, "uke" if who == "tori" else "tori")
    side = limb[-1]
    on_me = tuple(t for lb, t in other.reach.items() if lb.startswith("leg") and t.bone in (f"thigh_{side}", f"calf_{side}",
                                                                                           f"foot_{side}", f"ball_{side}"))
    return (own,) + on_me if own is not None or on_me else ()


def _reaching(keys: Sequence, who: str, limb: str, f: int) -> bool:
    """True when the leg reaps, sweeps or hooks, or is being reaped, swept or hooked, on both keys around frame ``f``."""
    before = max((k for k in keys if k.frame <= f), key=lambda k: k.frame)
    after = min((k for k in keys if k.frame >= f), key=lambda k: k.frame)
    a = _held(before, who, limb)
    if before.frame == f:
        return bool(a)
    return bool(a) and bool(set(a) & set(_held(after, who, limb)))


def _runs(flags: Sequence[bool]) -> List[Tuple[int, int]]:
    out, start = [], None
    for i, c in enumerate(list(flags) + [False]):
        if c and start is None:
            start = i
        elif not c and start is not None:
            out.append((start, i - 1))
            start = None
    return out


Plan = Dict[int, Tuple[Tuple[float, float], float, float]]   # frame index -> (ball xy, heel lift in degrees, ball height)
Step = Tuple[int, int, Tuple[float, float], Tuple[float, float]]   # from, to (frame indices), ball xy at each end


def _pitch(world, s: str) -> float:
    """Foot pitch in degrees: how far the ankle -> ball line points down."""
    ankle, ball, _ = _foot_points(world, s)
    return math.degrees(math.asin(max(-1.0, min(1.0, (ankle[2] - ball[2]) / max(1e-9, math.dist(ankle, ball))))))


def _plan_foot(frames, keys, who: str, s: str, stand_z: float, excluded: set = frozenset()) -> Tuple[Plan, List[Step]]:
    """Ball target and heel lift per planted frame of one foot (holds and pivots), and its steps."""
    key_frames = {k.frame for k in keys}
    ok = []
    for i, fr in enumerate(frames):
        w = getattr(fr, who)
        ok.append(i not in excluded and w["pelvis"][0][2] >= STANDING * stand_z and not _reaching(keys, who, f"leg_{s}", fr.frame)
                  and _low(w, s) < (GUARD_HOVER_M if fr.phase in GUARD_PHASES else CONTACT_M))
    plan: Plan = {}
    steps: List[Step] = []
    yaw = [_yaw(getattr(fr, who), s) for fr in frames]
    pitch = [_pitch(getattr(fr, who), s) for fr in frames]
    lift = [max(0.0, p - pitch[0]) for p in pitch]                  # a heel the clip itself raises (on the balls) stays up
    for a, b in _runs(ok):
        idx = sorted({a, b} | {i for i in range(a, b + 1) if frames[i].frame in key_frames})
        anchors: List[Tuple[int, Tuple[float, float]]] = []
        for i in idx:
            p = getattr(frames[i], who)[f"foot_{s}"][1]
            xy = (p[0], p[1])
            if anchors and math.dist(anchors[-1][1], xy) < STEP_M:
                xy = anchors[-1][1]                                  # the same hold
            anchors.append((i, xy))
        for i in range(a, b + 1):                                    # holds; the steps overwrite their frames later
            plan[i] = (max((x for x in anchors if x[0] <= i), key=lambda x: x[0])[1], lift[i], 0.0)
        for (ia, pa), (ib, pb) in zip(anchors, anchors[1:]):
            if pa == pb:
                continue
            steps.append((ia, ib, pa, pb))
        for i in [i for i in range(a, b + 1) if i in plan]:          # turning fast on a planted foot: pivot on the ball
            r = 0.0
            for j in (i - 1, i + 1):
                if a <= j <= b:
                    d = (yaw[j] - yaw[i] + math.pi) % (2 * math.pi) - math.pi
                    r = max(r, abs(math.degrees(d)))
            if r > PIVOT_RATE_DEG:
                plan[i] = (plan[i][0], max(lift[i], PIVOT_HEEL_DEG * min(1.0, (r - PIVOT_RATE_DEG) / 2.0)), 0.0)
    return plan, steps


def _fill_steps(plan: Plan, steps: Sequence[Step], windows: Mapping[Tuple[int, int], Tuple[float, float]]) -> None:
    """Suri-ashi between two anchors: the ball slides on the mat at the pace of the body (smoothstep over the window),
    the heel rolls up as the foot starts to move and down as it stops; it stays up only between two steps that follow
    each other without a pause (outside its window the foot is flat and carries the weight)."""
    win = {(ia, ib): windows.get((ia, ib), (0.0, 1.0)) for ia, ib, _, _ in steps}
    flowing_in = {ia for (ia, ib), (s0, _) in win.items() if s0 <= 0.0}       # steps that start moving at once
    flowing_out = {ib for (ia, ib), (_, s1) in win.items() if s1 >= 1.0}      # steps that move until their end
    for ia, ib, pa, pb in steps:
        s0, s1 = win[(ia, ib)]
        rise = not (s0 <= 0.0 and ia in flowing_out)       # no step running into this one: roll onto the ball first
        fall = not (s1 >= 1.0 and ib in flowing_in)        # no step running on from it: put the heel down at the end
        for i in range(ia, ib + 1):
            u = (i - ia) / max(1, ib - ia)
            w = min(1.0, max(0.0, (u - s0) / max(1e-6, s1 - s0)))
            t = _ease(w)
            xy = (pa[0] + (pb[0] - pa[0]) * t, pa[1] + (pb[1] - pa[1]) * t)
            heel = STEP_HEEL_DEG
            if rise:
                heel *= _ease(w / ROLL)
            if fall:
                heel *= _ease((1.0 - w) / ROLL)
            # a long step (a stride) skims: the ball leaves the mat by at most STRIDE_LIFT_M at mid-step, toes low
            z = STRIDE_LIFT_M * math.sin(math.pi * t) if math.dist(pa, pb) > STRIDE_M else 0.0
            plan[i] = (xy, max(heel, plan[i][1]), z)


def _windows(steps_l, steps_r) -> Dict[str, Dict[Tuple[int, int], Tuple[float, float]]]:
    """When both feet step in overlapping intervals, the one going farther moves first, the other after it."""
    out: Dict[str, Dict[Tuple[int, int], Tuple[float, float]]] = {"l": {}, "r": {}}
    for al, bl, pal, pbl in steps_l:
        for ar, br, par, pbr in steps_r:
            dl, dr = math.dist(pal, pbl), math.dist(par, pbr)
            n = min(bl - al, br - ar)
            fast = 1.5 * max(dl, dr) / max(1.0, 0.4 * n) > SLIDE_PEAK_M      # halving the window would rush the foot
            if al < br and ar < bl and max(dl, dr) <= STRIDE_M and not fast:
                first, second = (("l", (al, bl)), ("r", (ar, br))) if dl >= dr else (("r", (ar, br)), ("l", (al, bl)))
                out[first[0]][first[1]] = (0.1, 0.5)
                out[second[0]][second[1]] = (0.5, 0.9)
    return out


def _leg_world(geo: _Geometry, world, s: str, xy: Tuple[float, float], heel_deg: float, yaw: float, z: float = 0.0,
               knee_pole: float = KNEE_POLE_M):
    """New knee, ankle, ball and toe for a ball on ``xy``; the heel rises further while the ankle is out of reach."""
    hip, knee, ankle = world[f"thigh_{s}"][0], world[f"calf_{s}"][0], world[f"calf_{s}"][1]
    hx, hy = math.cos(yaw), math.sin(yaw)
    ball = (xy[0], xy[1], GROUND_Z + z)
    toe = (ball[0] + hx * geo.toe * math.cos(geo.toe_slope), ball[1] + hy * geo.toe * math.cos(geo.toe_slope),
           ball[2] + geo.toe * math.sin(geo.toe_slope))
    # the knee goes over the toes: bend it towards where the foot points (its own side kept as a tie-break)
    pole = (knee[0] + knee_pole * hx, knee[1] + knee_pole * hy, knee[2]) if knee_pole else None
    lift = heel_deg
    while True:
        pitch = geo.rest_pitch + math.radians(lift)
        target = (ball[0] - hx * geo.foot * math.cos(pitch), ball[1] - hy * geo.foot * math.cos(pitch),
                  ball[2] + geo.foot * math.sin(pitch))
        ik = two_bone_ik(hip, knee, ankle, target, pole)
        if ik.reached or lift >= MAX_HEEL_DEG:
            break
        lift = min(MAX_HEEL_DEG, lift + HEEL_STEP_DEG)
    if not ik.reached:                     # still short: the ball follows the clamped ankle, the foot does not stretch
        d = _sub(ik.ankle, target)
        ball, toe = tuple(ball[i] + d[i] for i in range(3)), tuple(toe[i] + d[i] for i in range(3))
    return ik.knee, ik.ankle, ball, toe


_LEG_BONES = tuple(f"{b}_{s}" for b in ("thigh", "calf", "foot", "ball") for s in SIDES)


def _legs_overlap(world, other_world) -> float:
    """Deepest overlap of a leg with the other leg of the same body or with any part of the other fighter (metres)."""
    from .body_clearance import penetrations, self_penetrations

    worst = 0.0
    for p in self_penetrations(world):
        if p.bone_a in _LEG_BONES and p.bone_b in _LEG_BONES and p.bone_a[-1] != p.bone_b[-1]:
            worst = max(worst, p.depth_m)
    for p in penetrations(world, other_world):
        if p.bone_a in _LEG_BONES:
            worst = max(worst, p.depth_m)
    return worst


def _knee_excess(world, points) -> float:
    from .joint_limits import hinge_checks

    return sum(h.over_deg for h in hinge_checks(world, points) if h.joint.startswith("knee"))


def plant_feet(points, clip, frames: List) -> List:
    """The solved frames with every standing foot planted, stepping in suri-ashi and rolling onto the ball.

    A frame where no planted leg stays clear of the bodies is taken out of the plan and the plan is made again, so the
    foot steps back to its authored place around it instead of jumping there (at most ``REPLANS`` times)."""
    if not frames:
        return frames
    geo = _Geometry(points)
    out = list(frames)
    for who in ("tori", "uke"):
        excluded: set = set()
        for _ in range(REPLANS):
            planted, failed = _plant_fighter(points, geo, clip.keys, frames, out, who, excluded)
            if not failed:
                break
            excluded |= failed
        out = planted
    return out


def _build(points, geo: _Geometry, world, pose0, q, todo, push: float, knee_pole: float):
    """One candidate: the planted legs re-solved, the pose and the world points rebuilt together."""
    from .judo_clips import Root, _local, forward_kinematics, place, pose_rotations

    pose = dict(pose0)
    root = Root(quat=q)
    for s, (xy, heel, z) in todo.items():
        if push:                                  # move the ball away from the other foot (legs must not cross)
            o = world[f"foot_{'r' if s == 'l' else 'l'}"][1]
            d = (xy[0] - o[0], xy[1] - o[1])
            n = math.hypot(*d) or 1.0
            xy = (xy[0] + d[0] / n * push, xy[1] + d[1] / n * push)
        knee, ankle, ball, toe = _leg_world(geo, world, s, xy, heel, _yaw(world, s), z, knee_pole)
        hip = world[f"thigh_{s}"][0]
        pose[f"thigh_{s}"] = _local(root, _unit(_sub(knee, hip)))
        pose[f"calf_{s}"] = _local(root, _unit(_sub(ankle, knee)))
        pose[f"foot_{s}"] = _local(root, _unit(_sub(ball, ankle)))
        pose[f"ball_{s}"] = _local(root, _unit(_sub(toe, ball)))
    pel = world["pelvis"][0]
    return place(points, forward_kinematics(points, pose_rotations(points, pose)), Root(pel[0], pel[1], z=pel[2], quat=q)), pose


def _plant_fighter(points, geo: _Geometry, keys, frames: List, out: List, who: str, excluded: set):
    from .judo_clips import _frame_from, forward_kinematics, pose_rotations

    out = list(out)
    failed = set()
    stand_z = getattr(frames[0], who)["pelvis"][0][2]
    plans, steps = {}, {}
    for s in SIDES:
        plans[s], steps[s] = _plan_foot(frames, keys, who, s, stand_z, excluded)
    win = _windows(steps["l"], steps["r"])
    for s in SIDES:
        _fill_steps(plans[s], steps[s], win[s])
    other = "uke" if who == "tori" else "tori"
    for i, fr in enumerate(out):
        todo = {s: plans[s][i] for s in SIDES if i in plans[s]}
        if not todo:
            continue
        world = getattr(fr, who)
        pose0 = getattr(fr, f"{who}_pose")
        q = _frame_from(forward_kinematics(points, pose_rotations(points, pose0)), world)
        base = _legs_overlap(world, getattr(fr, other))

        # candidates: the knee in its authored plane or pulled over the toes, the ball pushed off the other foot;
        # the first with legs apart and knees in range wins, otherwise the cheapest (clip clearance weights)
        best = None
        for push in PUSHES_M:
            for knee_pole in (0.0, KNEE_POLE_M):
                new_world, pose = _build(points, geo, world, pose0, q, todo, push, knee_pole)
                over = _legs_overlap(new_world, getattr(fr, other))
                bent = _knee_excess(new_world, points)
                cost = 10.0 * max(0.0, over - CLEAR_LEGS_M) + 0.03 * bent + push
                if best is None or cost < best[0]:
                    best = (cost, new_world, pose, over)
                if over <= max(base, CLEAR_LEGS_M) and bent <= KNEE_SLACK_DEG:
                    break
            else:
                continue
            break
        if best[3] > max(base, CLEAR_LEGS_M) + CLEAR_LEGS_M:
            failed.add(i)                 # planting would put a leg into a body: re-plan around this frame
            continue
        out[i] = replace(out[i], **{who: best[1], f"{who}_pose": best[2]})
    return out, failed


def foot_report(frames: List, who: str, s: str) -> Dict[str, float]:
    """Penetration, sliding of a weighted planted foot and the steepest heel lift, for tests and the audit."""
    pen, slide_max, slide_total, prev = 0.0, 0.0, 0.0, None
    for fr in frames:
        w = getattr(fr, who)
        pen = min(pen, _low(w, s))
        ankle, ball, _ = _foot_points(w, s)
        flat = ankle[2] - ball[2] < 0.09                     # ball down, heel not lifted much: carrying weight
        if ball[2] < CONTACT_M and flat:
            if prev is not None:
                m = math.hypot(ball[0] - prev[0], ball[1] - prev[1])
                slide_total += m
                slide_max = max(slide_max, m)
            prev = ball
        else:
            prev = None
    return {"penetration_m": pen, "slide_max_m": slide_max, "slide_total_m": slide_total}
