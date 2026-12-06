"""Generate data/harmonic.json for the Godot port of the harmonic layer, F1 breathing (HARMONIC-001).

    .venv\\Scripts\\python.exe runtime\\godot\\tests\\make_harmonic_reference.py

Reads only ``character_engine.domain.animation.harmonic``. The JSON carries (1) the parameters, the effort table and
the bones each offset moves, so the numbers live in one place (Python), and (2) reference runs (input segments and a
pose every ``SAMPLE_EVERY`` frames) that ``ce_test_runner.gd`` replays with ``CEHarmonic``.
"""

from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "src"))

from character_engine.domain.animation import harmonic as hm  # noqa: E402

OUT = REPO / "runtime" / "godot" / "addons" / "character_engine" / "data" / "harmonic.json"
SAMPLE_EVERY = 15
POSE_KEYS = ("frame", "phase", "fill", "rate_bpm", "depth", "effort", "fatigue", "temperance", "chest_share", "feint")

# (name, seed, temperance, fatigue, [(state, stamina_ratio, hits on the first frame, frames[, threat])])
CASES = [
    ("rest_composed", 1, 0.9, 0.0, [("idle", 1.0, 0, 900)]),
    ("rest_nervous", 2, 0.1, 0.0, [("idle", 1.0, 0, 900)]),
    ("fight_and_recover", 3, 0.6, 0.0, [("guard", 1.0, 0, 240), ("startup", 0.8, 0, 20), ("active", 0.7, 0, 10),
                                         ("recovery", 0.7, 0, 30), ("guard", 0.6, 2, 300), ("dodge", 0.4, 0, 24),
                                         ("hitstun", 0.4, 1, 30), ("idle", 0.5, 0, 600)]),
    ("tired_start", 4, 0.5, 0.8, [("walk", 0.9, 0, 300), ("idle", 1.0, 0, 300)]),
    ("guard_feints_nervous", 5, 0.1, 0.0, [("guard", 1.0, 0, 1200), ("guard", 1.0, 0, 60, True), ("guard", 1.0, 0, 600)]),
    ("guard_tired_sag", 6, 0.8, 0.9, [("guard", 0.5, 0, 900), ("guard", 0.5, 0, 30, True), ("startup", 0.4, 0, 20),
                                      ("guard", 0.4, 1, 600)]),
    ("strikes_on_the_breath", 7, 0.3, 0.5, [("guard", 0.9, 0, 300), ("startup", 0.8, 0, 18), ("active", 0.7, 0, 6),
                                            ("recovery", 0.7, 0, 30), ("guard", 0.7, 0, 120), ("startup", 0.6, 0, 18),
                                            ("active", 0.5, 0, 6), ("recovery", 0.5, 0, 30), ("guard", 0.5, 0, 300)]),
]


def _commit() -> str:
    try:
        return subprocess.check_output(["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"], text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def run_case(seed, temperance, fatigue, segments):
    inputs = []
    for state, stamina, hits, frames, *rest in segments:
        threat = bool(rest and rest[0])
        inputs += [hm.HarmonicInputs(state, stamina, hits, threat)]
        inputs += [hm.HarmonicInputs(state, stamina, 0, threat)] * (frames - 1)
    poses = hm.run(inputs, hm.new_state(seed, temperance, fatigue))
    out = []
    for pose in poses:
        if pose.frame % SAMPLE_EVERY == 0 or (pose.feint and pose.frame % 3 == 0) or 300 <= pose.frame <= 360:
            row = {k: getattr(pose, k) for k in POSE_KEYS}
            row.update(pose.offsets_m)
            row.update(pose.angles_deg)
            out.append(row)
    return out


def main() -> None:
    params = asdict(hm.HarmonicParams())
    params["fps"] = hm.FPS
    doc = {"schema": 1, "generator": "runtime/godot/tests/make_harmonic_reference.py", "repo_commit": _commit(),
           "spec": "HARMONIC-001 F1 (breathing) + F2 (guard sway, sag, feints) + F3 (strikes on the breath)",
           "provenance": "every parameter ESTIMATE / PLACEHOLDER",
           "params": params, "effort_by_state": dict(hm.EFFORT_BY_STATE),
           "offset_bones": {k: dict(v) for k, v in hm.OFFSET_BONES.items()},
           "angle_bones": {k: dict(v) for k, v in hm.ANGLE_BONES.items()},
           "guard_by_state": dict(hm.GUARD_BY_STATE), "feints": list(hm.FEINTS), "sample_every": SAMPLE_EVERY,
           "cases": [{"name": n, "seed": s, "temperance": t, "fatigue": f,
                      "segments": [list(x) for x in segs], "samples": run_case(s, t, f, segs)}
                     for n, s, t, f, segs in CASES]}
    OUT.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {OUT} ({len(doc['cases'])} cases)")


if __name__ == "__main__":
    main()
