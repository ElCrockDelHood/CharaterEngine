"""Render the review take of the harmonic layer, seiza and the sword guards (HARMONIC-001 F5) with Blender 3.6.

    python scripts/render_harmonic_review.py                 # -> builds/review/harmonic_review.mp4 (+ .blend, rows)
    python scripts/render_harmonic_review.py --frames 600    # first 10 s only (quick look)
    python scripts/render_harmonic_review.py --blender PATH  # pick the Blender build
    python scripts/render_harmonic_review.py --body both     # capsules and the artist mannequin side by side
    python scripts/render_harmonic_review.py --body mannequin --still 1200   # one PNG of frame 1200

The take (``character_engine.pipeline.harmonic_review``): standing rest tired and nervous with gestures, sitting in
seiza and rising, the five sword guards and back, chudan tired / threatened / nervous, and the breath of three strikes.
Workbench, 1280x720, 30 fps, H.264 by Blender's bundled FFmpeg (nothing downloaded). Outputs are git-ignored.
Live output + logs/<UTC>_render_harmonic_review.log (docs/09_Debug_Consoles.md).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from _logrun import run_logged, utf8_console
from engine_tests import find_blender

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from character_engine.export.gltf_game import game_skeleton_points  # noqa: E402
from character_engine.pipeline.harmonic_review import rows  # noqa: E402

OUT = ROOT / "builds" / "review"


def main(argv=None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--blender", default=None)
    ap.add_argument("--frames", type=int, default=0)
    ap.add_argument("--step", type=int, default=2)
    ap.add_argument("--body", choices=("blocks", "mannequin", "both"), default="blocks")
    ap.add_argument("--still", type=int, default=None, help="render this frame to a PNG instead of the video")
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=720)
    a = ap.parse_args(argv)
    OUT.mkdir(parents=True, exist_ok=True)
    data = rows(game_skeleton_points(pose="tpose"))
    rows_path = OUT / "harmonic_review_rows.json"
    rows_path.write_text(json.dumps(data), encoding="utf-8")
    shots = []
    for r in data:
        if not shots or shots[-1][1] != r["caption"]:
            shots.append((r["frame"], r["caption"]))
    print(f"take: {len(data)} frames ({len(data) / 60:.1f} s), {len(shots)} shots")
    for f, c in shots:
        print(f"  {f / 60:5.1f} s  {c}")
    exe = find_blender(a.blender)
    if exe is None:
        print("Blender not found (set CE_BLENDER or pass --blender)")
        return 1
    stem = "harmonic_review" if a.body == "blocks" else f"harmonic_review_{a.body}"
    out = OUT / f"{stem}.mp4"
    extra = ["--body", a.body, "--width", str(a.width), "--height", str(a.height)]
    if a.still is not None:
        out = OUT / f"{stem}_f{a.still}.png"
        extra += ["--still", out, "--still-frame", str(a.still)]
    else:
        extra += ["--blend", OUT / f"{stem}.blend"]
    code, secs, log = run_logged([exe, "-b", "--factory-startup", "--python-exit-code", "1", "--python",
                                  ROOT / "runtime" / "blender" / "ce_review_harmonic.py", "--",
                                  "--rows", rows_path, "--out", out,
                                  "--step", str(a.step), "--frames", str(a.frames), *extra],
                                 "render_harmonic_review", env={"CHARACTER_ENGINE_SRC": str(ROOT / "src")}, timeout=3600)
    print(f"render exit {code} ({secs:.0f} s), output {out}, log {log}")
    return code


if __name__ == "__main__":
    sys.exit(main())
