"""List the audio tools the owner uses in REAPER and check that the credits name them all (Decision 97).

Read-only. It reads the REAPER version, the recent-FX list (``reaper-recentfx.ini``) and the FX lines of the projects in
REAPER's recent list. It never reads the registration file and never writes anything in REAPER.

    python scripts/scan_reaper.py            # print what is used
    python scripts/scan_reaper.py --check    # exit 1 if an FX or the REAPER version is not in the credits

It runs on the owner's PC only (no REAPER on CI), so it is not part of pytest.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from character_engine.domain.assets.credits import AUDIO_TOOLS, CREDITS  # noqa: E402

CONFIG = Path(os.environ.get("APPDATA", "")) / "REAPER"
INSTALL = Path("C:/Program Files/REAPER (x64)")
_FX_LINE = re.compile(r'^\s*<(?:VST|JS|CLAP|AU|DX)\s+"?([^"\r\n]+)', re.M)


def _version() -> str:
    p = CONFIG / "reaper-install-rev.txt"
    m = re.search(r"\d+(?:\.\d+)+", p.read_text(encoding="utf-8", errors="replace")) if p.exists() else None
    return m.group(0) if m else ""


def _recent_fx() -> list:
    p = CONFIG / "reaper-recentfx.ini"
    if not p.exists():
        return []
    names = re.findall(r"^Name\d+=(.+)$", p.read_text(encoding="utf-8", errors="replace"), re.M)
    return [Path(n.split("<")[0]).stem if ("\\" in n or "/" in n and n.lower().endswith((".dll", ".vst3")))
            else n.split("<")[0] for n in names]


def _projects() -> list:
    p = CONFIG / "REAPER.ini"
    if not p.exists():
        return []
    return [Path(m) for m in re.findall(r"^recent\d+=(.+\.rpp)\s*$", p.read_text(encoding="utf-8", errors="replace"),
                                        re.M | re.I)]


def _project_fx(rpp: Path) -> list:
    if not rpp.exists():
        return []
    return [m.strip() for m in _FX_LINE.findall(rpp.read_text(encoding="utf-8", errors="replace"))]


def scan() -> dict:
    fx = set(_recent_fx())
    for rpp in _projects():
        fx.update(_project_fx(rpp))
    return {"version": _version(), "fx": sorted(fx)}


def uncredited(found: dict) -> list:
    out = [f for f in found["fx"] if not any(t.lower() in f.lower() for t in AUDIO_TOOLS)]
    titles = " ".join(c.title for c in CREDITS)
    if found["version"] and f"REAPER {found['version']}" not in titles:
        out.append(f"REAPER {found['version']}")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    found = scan()
    print(f"REAPER {found['version'] or '(not found)'}")
    for f in found["fx"]:
        print("  ", f)
    missing = uncredited(found)
    if missing:
        print("NOT CREDITED:", "; ".join(missing))
    elif found["fx"]:
        print("OK: every tool is credited")
    return 1 if (a.check and missing) else 0


if __name__ == "__main__":
    sys.exit(main())
