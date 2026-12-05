"""Write the start-up credits screen data from the credit registry and the asset manifests (Decision 97).

    python scripts/build_credits.py            # -> runtime/godot/credits/credits.json
    python scripts/build_credits.py --check    # exit 1 if the committed file is stale
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from character_engine.domain.assets.credits import build  # noqa: E402

OUT = ROOT / "runtime" / "godot" / "credits" / "credits.json"


def manifests():
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "assets").rglob("*.manifest.json"))]


def render() -> bytes:
    return (json.dumps(build(manifests()), indent=1, ensure_ascii=False) + "\n").encode("utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    data = render()
    if a.check:
        ok = OUT.exists() and OUT.read_bytes() == data
        print("OK: credits in sync" if ok else f"STALE: {OUT}")
        return 0 if ok else 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(data)
    print(f"wrote {OUT} ({len(json.loads(data)['credits'])} credits)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
