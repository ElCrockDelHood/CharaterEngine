"""Where the material outside the repository is found (infrastructure/paths.py, folder layout of 2026-12-06)."""
from pathlib import Path

from character_engine.infrastructure import paths


def test_env_variable_wins(monkeypatch, tmp_path):
    monkeypatch.setenv("CE_ASSETS", str(tmp_path))
    assert paths.assets_dir() == tmp_path
    assert paths.asset("ICT-FaceKit", "out") == tmp_path / "ICT-FaceKit" / "out"


def test_sibling_assets_folder_then_legacy(monkeypatch, tmp_path):
    monkeypatch.delenv("CE_ASSETS", raising=False)
    repo = tmp_path / "CharacterEngine" / "repo"
    repo.mkdir(parents=True)
    monkeypatch.setattr(paths, "REPO", repo)
    assert paths.assets_dir() == paths.LEGACY_ASSETS
    (tmp_path / "CharacterEngine" / "assets").mkdir()
    assert paths.assets_dir() == tmp_path / "CharacterEngine" / "assets"


def test_worktree_under_ramas_finds_the_same_assets(monkeypatch, tmp_path):
    monkeypatch.delenv("CE_ASSETS", raising=False)
    (tmp_path / "assets").mkdir()
    worktree = tmp_path / "ramas" / "physics"
    worktree.mkdir(parents=True)
    monkeypatch.setattr(paths, "REPO", worktree)
    assert paths.assets_dir() == tmp_path / "assets"


def test_expand_only_touches_the_token(monkeypatch, tmp_path):
    monkeypatch.setenv("CE_ASSETS", str(tmp_path))
    assert paths.expand("${CE_ASSETS}/descargas/a.glb") == f"{tmp_path.as_posix()}/descargas/a.glb"
    assert paths.expand("C:/other/a.glb") == "C:/other/a.glb"
    assert Path(paths.REPO / "src" / "character_engine").is_dir()
