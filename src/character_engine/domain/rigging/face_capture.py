"""Face-capture contract: per-frame ARKit weights from a face tracker drive the head's shape keys (Decision 96).

The owner's path for expressions is face motion capture in Blender (2026-12-05), not hand-made poses. Every capture
source is converted to one neutral file, ``ce-face-capture-1``::

    {"format": "ce-face-capture-1", "source": "<tracker>", "fps": 30.0,
     "frames": [{"t": 0.0, "weights": {"jawOpen": 0.42, "eyeBlinkLeft": 0.9, ...}}, ...]}

* names are the ARKit names of :data:`.face.ARKIT_52`; ``Left`` / ``Right`` are the **subject's** sides (MediaPipe
  documents this for its output; the head meshes use the same convention, Decision 96);
* weights are clamped to [0, 1]; a name absent from a frame means 0;
* MediaPipe Face Landmarker outputs 52 categories: ``_neutral`` plus 51 ARKit names, **without** ``tongueOut``
  (``mediapipe/tasks/cc/vision/face_landmarker/face_blendshapes_graph.cc``, Apache 2.0). ``_neutral`` is dropped.

RG-6 on captured data (:func:`coverage`) reports which shapes the capture drives, which it names but the mesh lacks,
and unknown names; thresholds are not set yet.
"""

from __future__ import annotations

import math
from typing import Dict, Iterable, List, Mapping, Sequence

from .face import ARKIT_52

FORMAT = "ce-face-capture-1"

#: MediaPipe Face Landmarker blendshape categories, in its output order (source above, read 2026-12-05).
MEDIAPIPE_BLENDSHAPES = (
    "_neutral", "browDownLeft", "browDownRight", "browInnerUp", "browOuterUpLeft", "browOuterUpRight", "cheekPuff",
    "cheekSquintLeft", "cheekSquintRight", "eyeBlinkLeft", "eyeBlinkRight", "eyeLookDownLeft", "eyeLookDownRight",
    "eyeLookInLeft", "eyeLookInRight", "eyeLookOutLeft", "eyeLookOutRight", "eyeLookUpLeft", "eyeLookUpRight",
    "eyeSquintLeft", "eyeSquintRight", "eyeWideLeft", "eyeWideRight", "jawForward", "jawLeft", "jawOpen", "jawRight",
    "mouthClose", "mouthDimpleLeft", "mouthDimpleRight", "mouthFrownLeft", "mouthFrownRight", "mouthFunnel",
    "mouthLeft", "mouthLowerDownLeft", "mouthLowerDownRight", "mouthPressLeft", "mouthPressRight", "mouthPucker",
    "mouthRight", "mouthRollLower", "mouthRollUpper", "mouthShrugLower", "mouthShrugUpper", "mouthSmileLeft",
    "mouthSmileRight", "mouthStretchLeft", "mouthStretchRight", "mouthUpperUpLeft", "mouthUpperUpRight",
    "noseSneerLeft", "noseSneerRight",
)
IGNORED = frozenset({"_neutral"})


class CaptureError(ValueError):
    pass


def from_mediapipe(timestamps_s: Sequence[float], scores: Sequence[Sequence[float]], fps: float,
                   source: str = "mediapipe-face-landmarker") -> dict:
    """Capture file from MediaPipe output: one score list per frame, in :data:`MEDIAPIPE_BLENDSHAPES` order."""
    frames = []
    for t, row in zip(timestamps_s, scores):
        if len(row) != len(MEDIAPIPE_BLENDSHAPES):
            raise CaptureError(f"frame at {t} s has {len(row)} scores, MediaPipe gives {len(MEDIAPIPE_BLENDSHAPES)}")
        frames.append({"t": float(t), "weights": {n: float(s) for n, s in zip(MEDIAPIPE_BLENDSHAPES, row)
                                                   if n not in IGNORED}})
    return {"format": FORMAT, "source": source, "fps": float(fps), "frames": frames}


def validate(capture: Mapping) -> List[str]:
    """Problems with a capture file (empty list = valid)."""
    issues = []
    if capture.get("format") != FORMAT:
        issues.append(f"format must be '{FORMAT}'")
    fps = capture.get("fps")
    if not isinstance(fps, (int, float)) or not fps > 0:
        issues.append("fps must be a positive number")
    frames = capture.get("frames")
    if not isinstance(frames, list) or not frames:
        return issues + ["frames must be a non-empty list"]
    last = -math.inf
    for k, f in enumerate(frames):
        t = f.get("t") if isinstance(f, Mapping) else None
        w = f.get("weights") if isinstance(f, Mapping) else None
        if not isinstance(t, (int, float)) or not math.isfinite(t) or t < last:
            issues.append(f"frames[{k}].t must be finite and non-decreasing")
        else:
            last = t
        if not isinstance(w, Mapping):
            issues.append(f"frames[{k}].weights must be an object")
            continue
        for n, v in w.items():
            if n not in ARKIT_52:
                issues.append(f"frames[{k}]: '{n}' is not an ARKit shape name")
            elif not isinstance(v, (int, float)) or not math.isfinite(v):
                issues.append(f"frames[{k}].{n} must be a finite number")
    return issues


def keyframes(capture: Mapping, available: Iterable[str]) -> Dict[str, List[tuple]]:
    """Per shape key: [(time_s, weight in [0, 1])] for every frame; only shapes the mesh has."""
    problems = validate(capture)
    if problems:
        raise CaptureError("; ".join(problems[:5]))
    have = [n for n in ARKIT_52 if n in set(available)]
    out: Dict[str, List[tuple]] = {n: [] for n in have}
    for f in capture["frames"]:
        for n in have:
            out[n].append((float(f["t"]), min(1.0, max(0.0, float(f["weights"].get(n, 0.0))))))
    return out


def coverage(capture: Mapping, available: Iterable[str], driven_above: float = 0.05) -> Dict[str, object]:
    """RG-6 on captured data: shapes driven above ``driven_above``, names the mesh lacks, out-of-range weights."""
    have = set(available)
    peak: Dict[str, float] = {}
    out_of_range = 0
    for f in capture.get("frames", []):
        for n, v in f.get("weights", {}).items():
            peak[n] = max(peak.get(n, 0.0), float(v))
            out_of_range += not (0.0 <= float(v) <= 1.0)
    driven = sorted(n for n, v in peak.items() if v > driven_above and n in ARKIT_52)
    return {"frames": len(capture.get("frames", [])), "driven": driven, "driven_count": len(driven),
            "named_but_missing_on_mesh": sorted(n for n in peak if n in ARKIT_52 and n not in have),
            "never_captured": sorted(n for n in ARKIT_52 if n not in peak),
            "out_of_range_weights": out_of_range}
