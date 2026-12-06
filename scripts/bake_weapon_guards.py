"""Bake the two-handed sword guards and their transitions (judo spec P3) with Blender 3.6 for Godot.

    python scripts/bake_weapon_guards.py                 # -> runtime/godot/addons/character_engine/data/weapon_guards.{json,glb}
    python scripts/bake_weapon_guards.py --check         # exit 1 if the committed JSON is stale (no Blender)
    python scripts/bake_weapon_guards.py --blender PATH  # pick the Blender build

Writes the engine-neutral table first (grounding, probe points with the sword's ends, the sword's gap to the body); the GLB
carries its SHA-256 (``ce_clips_spec_sha256``) so pytest can tell when the bake is stale. The .blend for looking at the
clips goes to builds/weapon_guards/. Live output + logs/<UTC>_bake_weapon_guards.log (docs/09_Debug_Consoles.md).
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

from character_engine.domain.animation.weapon_guards import clip_table  # noqa: E402
from character_engine.export.gltf_game import game_skeleton_points  # noqa: E402

DATA = ROOT / "runtime" / "godot" / "addons" / "character_engine" / "data"
TABLE = DATA / "weapon_guards.json"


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
        print(f"  {cid:16s} {c['kind']:10s} {c['frames']:3d} f  sword gap to own body {c['min_gap_m'] * 100:5.2f} cm"
              f"  left grip off the handle {c['grip_error_max_m'] * 1000:.1f} mm")
    exe = find_blender(a.blender)
    if exe is None:
        print("Blender not found (set CE_BLENDER or pass --blender)")
        return 1
    sha = hashlib.sha256(TABLE.read_bytes()).hexdigest()
    code, secs, log = run_logged([exe, "-b", "--factory-startup", "--python-exit-code", "1", "--python",
                                  ROOT / "runtime" / "blender" / "ce_bake_weapon_guards.py", "--",
                                  "--out", DATA / "weapon_guards.glb", "--spec-sha256", sha,
                                  "--blend", ROOT / "builds" / "weapon_guards" / "weapon_guards.blend"],
                                 "bake_weapon_guards", env={"CHARACTER_ENGINE_SRC": str(ROOT / "src")}, timeout=900)
    print(f"bake exit {code} ({secs:.0f} s), log {log}")
    return code


if __name__ == "__main__":
    sys.exit(main())
