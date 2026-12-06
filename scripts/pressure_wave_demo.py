"""Write sample pressure-wave events (schema ce-pressure-wave/1) for the Blender and Godot threads (A38).

    python scripts/pressure_wave_demo.py [--fps 24] [--slow 200]

Output: ``builds/pressure_waves/thorax_<case>.json`` (the event), ``..._frames.json`` (sampled playback, one entry per
rendered frame) and ``builds/pressure_waves/acoustic_materials.json`` (sound speed and impedance per medium). Draw one
in Blender with:

    blender -b --factory-startup --python runtime/blender/ce_pressure_wave.py -- \
        --input builds/pressure_waves/thorax_mace.json --out builds/pressure_waves/thorax_mace.blend

Read-only on everything else. The strikers are ASSUMED examples (effective mass, speed, contact radius), not the
move table. The head and the abdomen are listed to show that their content carries no wave (no event is written).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from character_engine.domain.materials import MaterialKind, OuterLayer  # noqa: E402
from character_engine.domain.materials.acoustics import acoustic_table  # noqa: E402
from character_engine.domain.physics.body_strike import LayeredBody  # noqa: E402
from character_engine.domain.physics.pressure_wave import blow_pressure_wave, frames  # noqa: E402
from character_engine.domain.physics.strike_model import Striker  # noqa: E402

DATA = ROOT / "src" / "character_engine" / "data" / "anatomy" / "human_adult_206.json"
OUT = ROOT / "builds" / "pressure_waves"
GAMBESON = (OuterLayer("gambeson", MaterialKind.PADDED_CLOTH, 0.02, 0.0),)
CASES = (("thorax", "push", Striker(20.0, 2.0, 0.05), False), ("thorax", "punch", Striker(2.9, 9.1, 0.04), False),
         ("thorax", "kick", Striker(8.0, 9.0, 0.05), False), ("thorax", "mace", Striker(1.5, 20.0, 0.02), False),
         ("thorax", "mace_gambeson", Striker(1.5, 20.0, 0.02), True),
         ("head", "punch", Striker(2.9, 9.1, 0.04), False), ("abdomen", "punch", Striker(2.9, 9.1, 0.04), False))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fps", type=float, default=24.0)
    ap.add_argument("--slow", type=float, default=200.0, help="slow-motion factor of the sampled playback")
    args = ap.parse_args()
    bones = json.loads(DATA.read_text(encoding="utf-8"))["bones"]
    pts = {b["canonical_name"]: tuple(tuple(b[k][c] for c in "xyz") for k in ("head", "tail")) for b in bones}
    bodies = {False: LayeredBody(pts), True: LayeredBody(pts, garments={"thorax": GAMBESON})}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "acoustic_materials.json").write_text(json.dumps({"acoustics": acoustic_table()}, indent=1) + "\n",
                                                 encoding="utf-8")
    print("| Segment | Case | Rib breaks | Content | Regime | Wall (m/s) | Pressure (kPa) | Grade | P(contusion) "
          "| Depth (cm) | VC (m/s) | Lasts (ms) | File |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for seg, name, striker, padded in CASES:
        o, w, e = blow_pressure_wave(bodies[padded], seg, striker)
        rel = "-"
        if e is not None:
            path = OUT / f"{seg}_{name}.json"
            path.write_text(json.dumps(e.to_dict(), indent=1) + "\n", encoding="utf-8")
            (OUT / f"{seg}_{name}_frames.json").write_text(
                json.dumps({"schema": "ce-pressure-wave-frames/1", "event": path.name, "fps": args.fps,
                            "slow_motion": args.slow, "sample_z_m": [s.z_m for s in e.samples],
                            "frames": frames(e, args.fps, args.slow)}) + "\n", encoding="utf-8")
            rel = path.relative_to(ROOT).as_posix()
        zone = next((z for z in w.zones if z.grade == "contusion"), None)
        print(f"| {seg} | {name} | {'yes' if o.fractured else 'no'} | {w.content} | {w.regime} | "
              f"{w.wall_speed_m_s:.1f} | {'-' if w.pressure_pa is None else format(w.pressure_pa / 1000, '.0f')} | "
              f"{w.grade or '-'} | {'-' if w.probability is None else format(w.probability, '.2f')} | "
              f"{'-' if zone is None else format(zone.depth_m * 100, '.1f')} | {w.viscous_criterion_m_s:.2f} | "
              f"{'-' if e is None else format(e.duration_s * 1000, '.1f')} | {rel} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
