"""Bake the judo footwork clips (Decision 91) with Blender 3.6 into the Godot data folder.

    python scripts/bake_judo_locomotion.py                 # -> runtime/godot/addons/character_engine/data/judo_locomotion.{json,glb}
    python scripts/bake_judo_locomotion.py --check         # exit 1 if the committed JSON is stale (no Blender)
    python scripts/bake_judo_locomotion.py --blender PATH  # pick the Blender build

Writes the engine-neutral table first (root motion, planted feet, probe points, quality, planner scenarios); the GLB
carries its SHA-256 (``ce_clips_spec_sha256``) so pytest can tell when the bake is stale. The .blend for looking at the
clips goes to builds/judo_locomotion/. Live output + logs/<UTC>_bake_judo_locomotion.log (docs/09_Debug_Consoles.md).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from _logrun import run_logged, utf8_console
from engine_tests import find_blender

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from character_engine.domain.animation.judo_locomotion import clip_table  # noqa: E402
from character_engine.export.gltf_game import game_skeleton_points  # noqa: E402

DATA = ROOT / "runtime" / "godot" / "addons" / "character_engine" / "data"
TABLE = DATA / "judo_locomotion.json"


def render() -> str:
    return json.dumps(clip_table(game_skeleton_points(pose="tpose")), sort_keys=True, separators=(",", ":")) + "\n"


def main(argv=None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--blender", default=None)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    text = render()
    if a.check:
        same = TABLE.exists() and TABLE.read_text(encoding="utf-8") == text
        print(f"{'OK' if same else 'STALE'}: {TABLE}")
        return 0 if same else 1
    TABLE.write_text(text, encoding="utf-8", newline="\n")
    table = json.loads(text)
    print(f"wrote {TABLE} ({TABLE.stat().st_size} bytes)")
    for cid, c in table["clips"].items():
        q = c["quality"]
        print(f"  {cid:13s} {c['frames']:3d} f  slide {q['slide_mean_m_s']:.4f} m/s  sole median {q['sole_median_m'] * 100:+.2f} cm"
              f"  p95 {q['sole_abs_p95_m'] * 100:.2f} cm  IK miss {q['ik_miss_max_m'] * 1000:.2f} mm")
    h = table["handoff"]
    print(f"  hand-off to the throws' frame 0: worst {h['worst_m'] * 1000:.1f} mm ({h['worst_point']})")
    for sid, s in table["scenarios"].items():
        r = s["result"]
        print(f"  scenario {sid}: engaged {r['engaged']} at frame {r['frame']}, residual {r['handoff']['residual']}")
    exe = find_blender(a.blender)
    if exe is None:
        print("Blender not found (set CE_BLENDER or pass --blender)")
        return 1
    sha = hashlib.sha256(TABLE.read_bytes()).hexdigest()
    code, secs, log = run_logged([exe, "-b", "--factory-startup", "--python-exit-code", "1", "--python",
                                  ROOT / "runtime" / "blender" / "ce_bake_judo_locomotion.py", "--",
                                  "--out", DATA / "judo_locomotion.glb", "--spec-sha256", sha,
                                  "--blend", ROOT / "builds" / "judo_locomotion" / "judo_locomotion.blend"],
                                 "bake_judo_locomotion", env={"CHARACTER_ENGINE_SRC": str(ROOT / "src")}, timeout=900)
    print(f"bake exit {code} ({secs:.0f} s), log {log}")
    return code


if __name__ == "__main__":
    sys.exit(main())
