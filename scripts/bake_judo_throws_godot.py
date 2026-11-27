"""Bake the judo thread's throws for Godot (Decision 91): table + GLB in the Godot data folder.

    python scripts/bake_judo_throws_godot.py                      # all five throws (~15 min solve on the GT 740M PC)
    python scripts/bake_judo_throws_godot.py --only o_soto_gari   # one throw (the table then holds only it)
    python scripts/bake_judo_throws_godot.py --blender PATH

Solves every frame with the judo thread's ``judo_clips.frame_table`` on the T-pose game-rig points (read-only use of
their module), writes ``data/judo_throws.json`` (``ce-judo-throws-godot/1``: phases, root motion of both fighters,
grips, probe points, ``ce-throw/1`` outcomes) and the bone rows to ``builds/judo_godot/rows.json``, then bakes
``data/judo_throws.glb`` in Blender 3.6 (``runtime/blender/ce_bake_judo_throws_godot.py``). The GLB carries the table's
SHA-256. Live output + logs/<UTC>_bake_judo_throws_godot.log (docs/09_Debug_Consoles.md).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

from _logrun import run_logged, utf8_console
from engine_tests import find_blender

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from character_engine.domain.animation import judo_clips as jc  # noqa: E402
from character_engine.domain.animation.judo_throw_table import (  # noqa: E402
    PROBES,
    fight_entry,
    fight_rows,
    kumikata_fight_clips,
    throw_entry,
)
from character_engine.domain.animation.judo_throw_table import throw_table as _empty_table  # noqa: E402
from character_engine.domain.rigging.hand_poses import apply_hand_pose, quat_rotate  # noqa: E402
from character_engine.export.gltf_game import game_skeleton_points  # noqa: E402

DATA = ROOT / "runtime" / "godot" / "addons" / "character_engine" / "data"
TABLE = DATA / "judo_throws.json"
ROWS = ROOT / "builds" / "judo_godot" / "rows.json"


def main(argv=None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--blender", default=None)
    ap.add_argument("--only", nargs="*", default=[])
    a = ap.parse_args(argv)
    exe = find_blender(a.blender)
    if exe is None:
        print("Blender not found (set CE_BLENDER or pass --blender)")
        return 1
    points = game_skeleton_points(pose="tpose")
    table = _empty_table(points, frame_rows=lambda p, c: [], only=["__none__"])
    actions = {}

    def add_actions(entry, rows):
        for who in ("tori", "uke"):
            out = []
            for r in rows:
                d = r[who]
                body = apply_hand_pose(points, d["bones_wxyz"])
                out.append({"frame": r["frame"], "location": list(d["location"]), "rotation_wxyz": list(d["rotation_wxyz"]),
                            "bones_wxyz": {b: list(q) for b, q in d["bones_wxyz"].items()},
                            "probes": {b: [quat_rotate(d["rotation_wxyz"], body[b][0])[i] + d["location"][i] for i in range(3)]
                                       for b in PROBES}})
            actions[entry["actions"][who]] = out

    table["fights"] = {}
    for fid, clip in kumikata_fight_clips().items():
        t0 = time.time()
        rows = fight_rows(points, clip)
        table["fights"][fid] = entry = fight_entry(points, fid, rows)
        add_actions(entry, rows)
        print(f"solved {fid}: {len(rows)} frames in {time.time() - t0:.0f} s; phases "
              + " ".join(f"{p['name']}[{p['start']}-{p['end']}]" for p in entry["phases"]), flush=True)
    for tid, clip in jc.JUDO_CLIPS.items():
        if tid.startswith("kumikata_fight"):
            continue
        if a.only and tid not in a.only:
            continue
        t0 = time.time()
        rows = jc.frame_table(points, clip)
        rows = [{**r, "frame": i} for i, r in enumerate(rows)]
        table["throws"][tid] = entry = throw_entry(points, tid, rows)
        add_actions(entry, rows)
        runs = " ".join(f"{p['name']}[{p['start']}-{p['end']}]" for p in entry["phases"])
        o = entry["outcomes"]
        print(f"solved {tid}: {len(rows)} frames in {time.time() - t0:.0f} s; phases {runs}; "
              f"thrown at pull {[k for k, v in o.items() if v['ukemi']['thrown']]} N s", flush=True)
    TABLE.write_text(json.dumps(table, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    ROWS.parent.mkdir(parents=True, exist_ok=True)
    ROWS.write_text(json.dumps({"actions": actions}), encoding="utf-8")
    sha = hashlib.sha256(TABLE.read_bytes()).hexdigest()
    print(f"wrote {TABLE} ({TABLE.stat().st_size} bytes), rows {ROWS}")
    code, secs, log = run_logged([exe, "-b", "--factory-startup", "--python-exit-code", "1", "--python",
                                  ROOT / "runtime" / "blender" / "ce_bake_judo_throws_godot.py", "--",
                                  "--rows", ROWS, "--out", DATA / "judo_throws.glb", "--spec-sha256", sha],
                                 "bake_judo_throws_godot", env={"CHARACTER_ENGINE_SRC": str(ROOT / "src")}, timeout=1800)
    print(f"bake exit {code} ({secs:.0f} s), log {log}")
    return code


if __name__ == "__main__":
    sys.exit(main())
