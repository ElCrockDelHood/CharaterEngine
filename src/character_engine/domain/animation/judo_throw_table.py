"""Engine-neutral table of the judo thread's throws for Godot playback (Decision 92).

Reads, never edits, the judo thread's output: the solved frames of ``judo_clips.frame_table`` (A36) and the throw
resolution of ``physics/judo.py`` (``ce-throw/1``). Pure Python (no ``bpy``, no I/O); the bake script writes the result.

What a runtime needs and the judo data does not give in one place:

* **Phases** as runs of frames. The per-frame label can repeat (breakdown keys) and the label set can grow (the judo
  thread is adding ``osaekomi``): runs are built from the labels as they are, consecutive equal labels merged.
* **Root motion** of both fighters in the pair frame (tori at the origin facing -Y at frame 0), per frame, and the
  **grips** of each frame when the judo data carries them.
* **Outcomes**: one ``ce-throw/1`` event per throw, tori pull level (``judo.TORI_PULL_N_S``, ASSUMED) and ukemi
  (correct / missed), resolved on uke's pose at the throw's first frame. The arena picks one from the player's pull and
  only counts the attempt when the chosen kuzushi direction is the throw's own.
* **Kuzushi keys**: tori's movement keys while gripping, mapped to uke's eight directions (happo-no-kuzushi): pulling
  brings uke forward, pushing sends uke back, tori's left is uke's right.
"""

from __future__ import annotations

from typing import Callable, Dict, List, Mapping, Optional, Sequence

from ..physics import judo as phys
from . import judo_clips as jc

SCHEMA = "ce-judo-throws-godot/1"
THROW_KEYS: Mapping[str, str] = {"1": "seoi_nage", "2": "o_goshi", "3": "o_soto_gari", "4": "o_uchi_gari",
                                 "5": "de_ashi_barai", "6": "ko_uchi_gari"}
#: Tori's keys (W push, S pull, A / D sideways from tori's view) -> uke's kuzushi direction (``judo.KUZUSHI_DIRECTIONS``).
KUZUSHI_KEYS: Mapping[str, str] = {"S": "forward", "W": "back", "A": "right", "D": "left", "SA": "forward_right",
                                   "SD": "forward_left", "WA": "back_right", "WD": "back_left"}
UKEMI_SKILLS: Mapping[str, float] = {"ukemi": 1.0, "no_ukemi": 0.0}     # ASSUMED: the two ends of judo.resolve_ukemi
PROBES = ("pelvis", "head", "foot_l", "foot_r", "hand_l", "hand_r")

FrameRows = Callable[[Mapping, object], List[Mapping[str, object]]]


def phase_runs(labels: Sequence[str]) -> List[Dict[str, object]]:
    """Consecutive frames with the same label as one run: ``[{"name", "start", "end"}]`` (end inclusive)."""
    runs: List[Dict[str, object]] = []
    for i, name in enumerate(labels):
        if runs and runs[-1]["name"] == name and runs[-1]["end"] == i - 1:
            runs[-1]["end"] = i
        else:
            runs.append({"name": name, "start": i, "end": i})
    return runs


def _r(v: Sequence[float], nd: int = 6) -> List[float]:
    return [round(float(c), nd) for c in v]


def throw_entry(points: Mapping, throw_id: str, rows: Sequence[Mapping[str, object]]) -> Dict[str, object]:
    """One throw: phases, per-frame root of both fighters, grips, probe points (parity), outcomes."""
    frames = []
    for r in rows:
        f = {"phase": r["phase"], "grips": dict(r.get("grips", {}) or {})}
        for who in ("tori", "uke"):
            d = r[who]
            w = _world_points(points, d)
            f[who] = {"root": _r([*d["location"], *d["rotation_wxyz"]]), "probes": {b: _r(w[b][0], 5) for b in PROBES}}
        frames.append(f)
    throw = phys.THROWS[throw_id]
    uke_points = _world_points(points, rows[0]["uke"])
    outcomes = {f"{int(p)}": {k: phys.resolve_throw(throw, uke_points, p, ukemi_skill=s).to_dict()
                              for k, s in UKEMI_SKILLS.items()} for p in phys.TORI_PULL_N_S}
    return {"throw": throw_id, "name": throw.name, "family": throw.family, "kuzushi": throw.kuzushi,
            "frames": len(rows) - 1, "phases": phase_runs([r["phase"] for r in rows]),
            "actions": {"tori": f"{throw_id}__tori", "uke": f"{throw_id}__uke"},
            "per_frame": frames, "outcomes": outcomes,
            "min_pull_n_s": next((int(p) for p in phys.TORI_PULL_N_S if outcomes[f"{int(p)}"]["ukemi"]["thrown"]), None)}


def _world_points(points: Mapping, d: Mapping[str, object]):
    """Bone (head, tail) in the pair frame for one fighter of a frame row."""
    from ..rigging.hand_poses import apply_hand_pose, quat_rotate

    body = apply_hand_pose(points, d["bones_wxyz"])
    loc = d["location"]
    return {b: (tuple(quat_rotate(d["rotation_wxyz"], h)[i] + loc[i] for i in range(3)),
                tuple(quat_rotate(d["rotation_wxyz"], t)[i] + loc[i] for i in range(3))) for b, (h, t) in body.items()}


def throw_table(points: Mapping, frame_rows: Optional[FrameRows] = None, only: Sequence[str] = ()) -> Dict[str, object]:
    """Every throw of ``judo_clips.JUDO_CLIPS`` (or ``only``), solved by ``frame_rows`` (default the judo thread's
    ``frame_table``; tests pass a stub)."""
    frame_rows = frame_rows or jc.frame_table
    throws = {}
    for tid, clip in jc.JUDO_CLIPS.items():
        if only and tid not in only:
            continue
        throws[tid] = throw_entry(points, tid, frame_rows(points, clip))
    return {"schema": SCHEMA, "fps": jc.FPS, "provenance": {"poses": jc.PROVENANCE.value, "outcomes": "see ce-throw/1"},
            "rest_pose": "tpose", "throw_keys": dict(THROW_KEYS), "kuzushi_keys": dict(KUZUSHI_KEYS),
            "pulls_n_s": [int(p) for p in phys.TORI_PULL_N_S], "ukemi_skills": dict(UKEMI_SKILLS),
            "probes": list(PROBES), "throws": throws}


# --------------------------------------------------------------------------------------------------------------------
# Provisional grip fight (kumikata), until the judo thread's "kumikata_fight" clip lands: same phase names (reach, cut,
# break, settle) and the same per-frame grips map, built with their own pose / reach machinery (read-only use of
# judo_clips: STAND, Target, FighterKey, Key, ThrowClip, solve_frames). PLACEHOLDER: timings and the order of who grips
# first are ASSUMED; two variants, the arena picks one with its seed.

FIGHT_PHASES = ("reach", "cut", "break", "settle")
GRIP_IDS: Mapping[str, str] = {"lowerarm_r": "sode", "spine_03": "eri"}   # the cut swipe (lowerarm_l) is not a grip
GRIP_HOLD_M = 0.07                 # ASSUMED: at 0.78 m the stance arm stops 4-6 cm short of the lapel (their key 0 too)


def _fk(reach: Mapping[str, object], uke: bool = False) -> jc.FighterKey:
    root = jc.Root(0.0, jc.UKE_Y, jc.FACING) if uke else jc.Root()
    return jc.FighterKey(dict(jc.STAND), root, dict(reach))


def kumikata_fight_clips() -> Dict[str, jc.ThrowClip]:
    """``kumikata_fight_a``: tori takes the sleeve, uke cuts it off with its free hand, both settle into the standard
    grip. ``kumikata_fight_b``: uke takes the sleeve first, tori cuts and both settle. The judo thread's own
    ``kumikata_fight`` (when ``JUDO_CLIPS`` has it) replaces both."""
    if "kumikata_fight" in jc.JUDO_CLIPS:
        return {"kumikata_fight": jc.JUDO_CLIPS["kumikata_fight"]}
    sleeve, lapel = jc.SLEEVE, jc.LAPEL
    cut_tori = jc.Target("lowerarm_l", 0.35, pole=(0.3, 0.0, -1.0))   # the free hand swipes the gripping forearm
    std = {"arm_l": sleeve, "arm_r": lapel}
    a = jc.ThrowClip("kumikata_fight_a", (
        jc.Key(0, "reach", _fk({}), _fk({}, True)),
        jc.Key(12, "reach", _fk({"arm_l": sleeve}), _fk({}, True)),
        jc.Key(20, "cut", _fk({"arm_l": sleeve}), _fk({"arm_r": cut_tori}, True)),
        jc.Key(28, "break", _fk({}), _fk({}, True)),
        jc.Key(40, "settle", _fk(std), _fk(std, True)),
        jc.Key(48, "settle", _fk(std), _fk(std, True)),
    ))
    b = jc.ThrowClip("kumikata_fight_b", (
        jc.Key(0, "reach", _fk({}), _fk({}, True)),
        jc.Key(12, "reach", _fk({}), _fk({"arm_l": sleeve}, True)),
        jc.Key(20, "cut", _fk({"arm_r": cut_tori}), _fk({"arm_l": sleeve}, True)),
        jc.Key(28, "break", _fk({}), _fk({}, True)),
        jc.Key(40, "settle", _fk(std), _fk(std, True)),
        jc.Key(48, "settle", _fk(std), _fk(std, True)),
    ))
    return {"kumikata_fight_a": a, "kumikata_fight_b": b}


def fight_rows(points: Mapping, clip: jc.ThrowClip) -> List[Dict[str, object]]:
    """``frame_table`` rows of the fight with the per-frame grips map (a hand on its sleeve / lapel point within
    ``GRIP_HOLD_M``; a cut or broken grip drops out) and closed fingers on the gripping hands."""
    from ..rigging.hand_poses import HAND_POSES, hand_pose_rotations

    solved = jc.solve_frames(points, clip)
    rows = jc.frame_table(points, clip)
    fist = {s: hand_pose_rotations(HAND_POSES[getattr(jc, "GRIP_HAND_POSE", "fist")], points, s) for s in ("L", "R")}
    keys = list(clip.keys)
    out = []
    for i, (row, s) in enumerate(zip(rows, solved)):
        key = max((k for k in keys if k.frame <= s.frame), key=lambda k: k.frame)
        grips: Dict[str, str] = dict(row.get("grips", {}) or {})
        if not grips:
            for who, fk in (("tori", key.tori), ("uke", key.uke)):
                for limb, tgt in fk.reach.items():
                    gid = GRIP_IDS.get(tgt.bone)
                    if gid and limb.startswith("arm") and s.miss_m.get(f"{who}.{limb}", 1.0) <= GRIP_HOLD_M:
                        grips[f"{who}.{limb}"] = gid
            for g in grips:
                who, limb = g.split(".")
                side = limb[-1].upper()
                row[who]["bones_wxyz"] = {**row[who]["bones_wxyz"], **fist[side]}
        out.append({**row, "frame": i, "phase": key.phase, "grips": grips})
    return smooth_hands(points, out)


HAND_STEP_MAX_M = 0.05            # ASSUMED: 3 m/s at 60 fps; faster hand frames of the provisional fight are blended
HAND_BLEND_FRAMES = 8             # frames before a jump over which the arm moves into the next key's pose


def _hand_step(points: Mapping, a: Mapping[str, object], b: Mapping[str, object], hand: str) -> float:
    import math

    return math.dist(_world_points(points, a)[hand][0], _world_points(points, b)[hand][0])


def smooth_hands(points: Mapping, rows: List[Dict[str, object]]) -> List[Dict[str, object]]:
    """Where a hand jumps more than ``HAND_STEP_MAX_M`` in one frame (in the provisional fight: an in-between keeps the
    clearance search shifted uke sideways on the in-betweens and the key puts it back), the frames before the jump are
    blended (root lerp, bones slerp) from the pose ``HAND_BLEND_FRAMES`` earlier to the pose after it."""
    for who in ("tori", "uke"):
        for i in range(1, len(rows)):
            if max(_hand_step(points, rows[i - 1][who], rows[i][who], h) for h in ("hand_l", "hand_r")) <= HAND_STEP_MAX_M:
                continue
            j0 = max(0, i - HAND_BLEND_FRAMES)
            a0, a1 = rows[j0][who], rows[i][who]
            start, end = a0["bones_wxyz"], a1["bones_wxyz"]
            names = set(start) | set(end)
            # the jump can be the whole body: the clearance search moved uke sideways on the in-betweens and the key
            # puts it back; blend root and every bone, the feet stay on the mat (same height, root moves on the ground)
            for j in range(j0 + 1, i):
                w = (j - j0) / (i - j0)
                bones = {b: jc.slerp(start.get(b, (1.0, 0.0, 0.0, 0.0)), end.get(b, (1.0, 0.0, 0.0, 0.0)), w) for b in names}
                loc = [a0["location"][k] + (a1["location"][k] - a0["location"][k]) * w for k in range(3)]
                rot = jc.slerp(a0["rotation_wxyz"], a1["rotation_wxyz"], w)
                rows[j] = {**rows[j], who: {**rows[j][who], "bones_wxyz": bones, "location": loc, "rotation_wxyz": rot}}
    return rows


def fight_entry(points: Mapping, fight_id: str, rows: Sequence[Mapping[str, object]]) -> Dict[str, object]:
    """A grip fight in the same shape as a throw (no outcomes): phases, root rows, grips, probes, actions."""
    frames = []
    for r in rows:
        f = {"phase": r["phase"], "grips": dict(r.get("grips", {}) or {})}
        for who in ("tori", "uke"):
            d = r[who]
            w = _world_points(points, d)
            f[who] = {"root": _r([*d["location"], *d["rotation_wxyz"]]), "probes": {b: _r(w[b][0], 5) for b in PROBES}}
        frames.append(f)
    return {"fight": fight_id, "name": fight_id, "frames": len(rows) - 1, "phases": phase_runs([r["phase"] for r in rows]),
            "actions": {"tori": f"{fight_id}__tori", "uke": f"{fight_id}__uke"}, "per_frame": frames,
            "provenance": "PLACEHOLDER (provisional, this branch) until the judo thread's kumikata_fight"
            if fight_id != "kumikata_fight" else jc.PROVENANCE.value}
