"""Start-up credits (Decision 97): the screen lists every source in NOTICE and every attribution a manifest requires."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

from character_engine.domain.assets import credits

ROOT = Path(__file__).resolve().parents[2]


def _manifests():
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "assets").rglob("*.manifest.json"))]


def _shown_text(data) -> str:
    return "\n".join(line for c in data["credits"] for line in [c["title"], *c["lines"]])


def test_every_notice_section_has_a_credit():
    sections = {int(n) for n in re.findall(r"^(\d+)\. ", (ROOT / "NOTICE").read_text(encoding="utf-8"), re.M)}
    assert sections == set(range(1, max(sections) + 1))
    assert sections <= {c.notice for c in credits.CREDITS}


def test_every_required_attribution_is_on_screen_verbatim():
    manifests = _manifests()
    required = credits.required_texts(manifests)
    assert required, "expected manifests with attribution (BodyParts3D, ICT-FaceKit)"
    shown = _shown_text(credits.build(manifests))
    missing = [t for t in required if t not in shown]
    assert not missing, missing


def test_known_sources_are_credited():
    shown = _shown_text(credits.build(_manifests()))
    for name in ("BodyParts3D", "ICT-FaceKit", "MediaPipe", "ANSUR II", "Wu G.", "Glocker", "Godot", "Blender"):
        assert name in shown, name


def test_every_credit_says_what_and_terms():
    for c in credits.CREDITS:
        assert c.lines and c.licence and c.used_for, c.id
    assert len({c.id for c in credits.CREDITS}) == len(credits.CREDITS)


def test_screen_timing_is_the_owner_rule():
    data = credits.build([])
    assert data["seconds"] == 5
    assert "{s}" in data["countdown_label"]


def test_unknown_source_with_attribution_gets_its_own_credit():
    m = {"asset_id": "x_asset", "origin_url": "https://example.org/x",
         "licence_terms": {"id": "CC-BY-4.0", "attribution_required": True, "attribution_text": "X by Y, CC BY 4.0"}}
    data = credits.build([m])
    entry = next(c for c in data["credits"] if c["id"] == "asset_x_asset")
    assert entry["lines"][0] == "X by Y, CC BY 4.0"


def test_godot_credits_file_is_in_sync():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_credits.py"), "--check"], capture_output=True,
                       text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_credits_scene_is_the_first_screen():
    project = (ROOT / "runtime" / "godot" / "project.godot").read_text(encoding="utf-8")
    assert 'run/main_scene="res://credits/credits_screen.tscn"' in project
    nxt = re.search(r'credits/next_scene="res://([^"]+)"', project)
    assert nxt and (ROOT / "runtime" / "godot" / nxt.group(1)).exists()


def test_every_audio_tool_is_on_screen():
    shown = _shown_text(credits.build([])).lower()
    for tool in credits.AUDIO_TOOLS:
        name = tool[len("RX 12 "):] if tool.startswith("RX 12 ") else tool      # shown as "iZotope RX 12: a, b, ..."
        assert name.lower() in shown, tool
    assert "izotope rx 12" in shown
    assert "REAPER 7.78" in shown.upper()
    notice = (ROOT / "NOTICE").read_text(encoding="utf-8")
    assert "Lubomir I. Ivanov" in notice and "Lubomir I. Ivanov" in _shown_text(credits.build([]))   # credit required
