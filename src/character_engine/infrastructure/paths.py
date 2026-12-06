"""Where the material kept outside the repository lives on this machine (Decisions 46 and 62).

Since 2026-12-06 everything that belongs only to Character Engine sits in one folder::

    C:/DEV/Proyectos/CharacterEngine/
        repo/          this repository (main)
        ramas/<name>/  its git worktrees
        assets/        external downloads, each with its REGISTRO_DESCARGA.md
        referencias/   reading material
        archivo/       old material kept, not used

``assets_dir()`` finds ``assets/`` in this order:

1. ``$CE_ASSETS``;
2. ``assets/`` next to the repository (``repo/../assets``) or one level up (``ramas/<name>/../../assets``);
3. ``C:/DEV/Assets``, the layout used until 2026-12-06.

Tools (Blender, Godot, UPBGE) are shared with other projects and stay in ``C:/DEV/Tools``; ``scripts/engine_tests.py``
finds them.
"""
from __future__ import annotations

import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
LEGACY_ASSETS = Path("C:/DEV/Assets")
ASSETS_TOKEN = "${CE_ASSETS}"


def assets_dir() -> Path:
    env = os.environ.get("CE_ASSETS")
    if env:
        return Path(env)
    for candidate in (REPO.parent / "assets", REPO.parent.parent / "assets"):
        if candidate.is_dir():
            return candidate
    return LEGACY_ASSETS


def asset(*parts: str) -> Path:
    """A path under ``assets_dir()``, e.g. ``asset("ICT-FaceKit", "out")``."""
    return assets_dir().joinpath(*parts)


def expand(text: str) -> str:
    """Replace ``${CE_ASSETS}`` in a path written in a spec file."""
    return text.replace(ASSETS_TOKEN, assets_dir().as_posix()) if ASSETS_TOKEN in text else text
