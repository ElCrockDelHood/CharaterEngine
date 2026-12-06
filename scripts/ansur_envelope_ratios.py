"""Recompute the ANSUR II ratios used by the skin-envelope proxies (Decision 94) and compare them with the code.

    python scripts/ansur_envelope_ratios.py --csv C:/DEV/Proyectos/CharacterEngine/assets/ANSUR_II/ANSUR_II_MALE_Public.csv
    python scripts/ansur_envelope_ratios.py --csv ... --check     # exit 1 if domain/assets/envelope.py differs

Men with stature 1.75-1.85 m (the canonical 1.80 m), mean of each measure divided by stature (mm / mm). The CSV stays
outside the repository (Decision 46); only these ratios enter the code.
"""

from __future__ import annotations

import argparse
import csv
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from character_engine.domain.assets.envelope import ANSUR_RATIOS  # noqa: E402

STATURE_MM = (1750.0, 1850.0)


def ratios(csv_path: Path) -> dict:
    with csv_path.open(encoding="latin-1", newline="") as f:
        rows = [r for r in csv.DictReader(f) if STATURE_MM[0] <= float(r["stature"]) <= STATURE_MM[1]]
    return {k: round(statistics.mean(float(r[k]) / float(r["stature"]) for r in rows), 4) for k in ANSUR_RATIOS}, len(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", type=Path, required=True)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    got, n = ratios(a.csv)
    diff = {k: (ANSUR_RATIOS[k], v) for k, v in got.items() if abs(ANSUR_RATIOS[k] - v) > 1e-4}
    for k, v in got.items():
        print(f"{k:28s} {v:.4f}  ({v * 1800:.1f} mm at 1.80 m)")
    print(f"n = {n}; {'in sync' if not diff else 'DIFFERS: ' + str(diff)}")
    return 1 if (a.check and diff) else 0


if __name__ == "__main__":
    sys.exit(main())
