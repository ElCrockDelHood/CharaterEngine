"""Engine-neutral table of the judo thread's throws for Godot playback (Decision 91).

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
                                 "5": "de_ashi_barai"}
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
            "per_frame": frames, "outcomes": outcomes}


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
