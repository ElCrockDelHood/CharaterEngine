"""Write sample cavity events (schema ce-cavity/1) for the Blender and Godot threads, and print a summary (A37).

    python scripts/cavity_events_demo.py [--fps 24] [--slow 200]

Output: ``builds/cavity_events/<segment>_<case>.json`` (the event) and ``..._frames.json`` (sampled playback, one
entry per rendered frame), plus ``builds/cavity_events/organ_materials.json`` (organ-level materials with their
OpenPBR look, same shape as the material table). Draw one in Blender with:

    blender -b --factory-startup --python runtime/blender/ce_cavity_event.py -- \
        --input builds/cavity_events/thorax_musket_400.json --out builds/cavity_events/thorax_musket_400.blend

Read-only on everything else. The musket ball is ASSUMED (17.5 mm lead ball; 400 m/s near the muzzle, 150 m/s spent).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from character_engine.domain.materials.cavitation import CavitationMedium, cavitation_table  # noqa: E402
from character_engine.domain.materials.organs import organ_table  # noqa: E402
from character_engine.domain.physics.body_strike import LayeredBody  # noqa: E402
from character_engine.domain.physics.cavitation import Projectile  # noqa: E402
from character_engine.domain.physics.cavity_event import frames, shot_cavity  # noqa: E402

DATA = ROOT / "src" / "character_engine" / "data" / "anatomy" / "human_adult_206.json"
OUT = ROOT / "builds" / "cavity_events"
CASES = (("head", "musket_400", 400.0, None), ("head", "musket_150", 150.0, None),
         ("thorax", "musket_400", 400.0, None), ("abdomen", "musket_400", 400.0, None),
         ("abdomen", "musket_400_liver", 400.0, CavitationMedium.SOLID_ORGAN),
         ("thigh.L", "musket_400", 400.0, None), ("thigh.L", "musket_150", 150.0, None),
         ("forearm.L", "musket_400", 400.0, None))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fps", type=float, default=24.0)
    ap.add_argument("--slow", type=float, default=200.0, help="slow-motion factor of the sampled playback")
    args = ap.parse_args()
    bones = json.loads(DATA.read_text(encoding="utf-8"))["bones"]
    pts = {b["canonical_name"]: tuple(tuple(b[k][c] for c in "xyz") for k in ("head", "tail")) for b in bones}
    body = LayeredBody(pts)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "organ_materials.json").write_text(
        json.dumps({"materials": organ_table(), "cavitation": cavitation_table()}, indent=1) + "\n", encoding="utf-8")
    print("| Segment | Case | In (J) | Left in body (J) | Exits | Cavity (cm) | Bruise (cm) | Tear (cm) | Burst "
          "| Lasts (ms) | Rings | Frames | File |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for seg, name, speed, viscera in CASES:
        r, e = shot_cavity(body, seg, Projectile.lead_ball(speed_m_s=speed), viscera=viscera)
        path = OUT / f"{seg}_{name}.json"
        path.write_text(json.dumps(e.to_dict(), indent=1) + "\n", encoding="utf-8")
        fr = frames(e, args.fps, args.slow)
        (OUT / f"{seg}_{name}_frames.json").write_text(
            json.dumps({"schema": "ce-cavity-frames/1", "event": path.name, "fps": args.fps,
                        "slow_motion": args.slow, "ring_s_m": [g.s_m for g in e.rings], "frames": fr}) + "\n",
            encoding="utf-8")
        burst = "skull" if r.confined and r.confined.burst else "segment" if r.segment_burst else "no"
        print(f"| {seg} | {name} | {r.energy_in_j:.0f} | {r.deposited_j:.0f} | {'yes' if r.exited else 'no'} | "
              f"{r.max_temporary_radius_m * 100:.1f} | {r.max_contusion_radius_m * 100:.1f} | "
              f"{r.max_rupture_radius_m * 100:.1f} | {burst} | {e.duration_s * 1000:.1f} | {len(e.rings)} | {len(fr)} | "
              f"{path.relative_to(ROOT).as_posix()} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
