# Character Engine

Engine-agnostic canonical anatomy system. The core is a **206-bone human skeleton** with
provenance-tracked reference data, modelled in pure Python and exported to neutral formats
(JSON, glTF 2.0) so that any runtime — Godot 4 (primary gameplay runtime, Decision 40), UPBGE/Blender, or others — can consume it
without depending on a particular DCC tool or engine.

The repository also contains the backend foundation (FastAPI + SQLAlchemy 2): configuration,
database models, users, accounts/identities, Argon2id authentication and RBAC authorization.

```
canonical JSON ──► domain (pure Python) ──► glTF 2.0 (.glb) ──► Godot 4 / UPBGE / …
   Z-up, metres        validation,            Y-up conversion       runtime validators
   provenance          reconstruction         at the boundary       (runtime/)
```

## Quick start

```bash
git clone <repo> && cd CharaterEngine
python scripts/bootstrap.py            # venv outside the repo + `pip install -e .[backend,dev,schema]`
python scripts/test.py                 # ~850 tests
python scripts/lint.py                 # ruff + architecture guard
python scripts/export_gltf.py          # builds/gltf/human_adult_206.glb
```

Requirements: Python 3.10 or 3.11 (contract runtime: **3.10.11**, `PHASE_C_EVIDENCE.md`). Blender/UPBGE and
Godot are optional and only needed for the runtime validators. Baseline PC and owner context: `docs/USER_PROFILE.md`.

## Repository map

| Path | Content |
|------|---------|
| `src/character_engine/domain/anatomy/` | Osteology, joints, landmarks, spine, hands, feet, proportions, reconstruction, reference data with provenance |
| `src/character_engine/data/anatomy/` | `human_adult_206.json` (canonical skeleton, 208 nodes), `references/` |
| `src/character_engine/{loader,dto,serialization,schema,validation,pipeline}/` | JSON ↔ DTO ↔ domain pipeline |
| `src/character_engine/export/gltf.py` | glTF 2.0 exporter (stdlib only), CLI `ce-export-gltf` |
| `src/character_engine/infrastructure/blender/` | Blender/UPBGE adapter (only place where `bpy` is allowed) |
| `runtime/godot/` | `ce_skeleton_validator.gd` + minimal project (Compatibility renderer) |
| `runtime/upbge/` | `ce_import_and_validate.py` headless GLB import + validation |
| `backend/` | Phases C1–C6: config, models, users, accounts, authentication, authorization |
| `tests/` | `anatomy`, `unit`, `integration`, `export`, `backend` |
| `docs/` | Audits (`docs/audit`), reorientation plan and decision log, engine guides |
| `scripts/` | Cross-platform tooling (`bootstrap`, `test`, `lint`, `format`, `clean`, `export_gltf`, `acceptance_gate`) |
| `AGENTS.md`, `.cursor/rules`, `.cursor/skills` | Guidance for AI agents working on the repo |

## Canonical contract

- **Skeleton**: 206 anatomical bones + `ROOT_SKELETON` + `CRANIUM` containers = 208 nodes,
  unique canonical names, acyclic hierarchy, single root.
- **Coordinate system**: Z-up, right-handed, -Y forward, metres, origin at the foot midline;
  the body's left is **+X** (`*_L` at +X, `*_R` at −X, Decision 33 / D-13).
  Exporters convert at the boundary (glTF/Godot: `(x, y, z) → (x, z, -y)`).
- **Fingerprint**: `tests/anatomy/test_contract_fingerprint.py` pins the canonical data files;
  changing them needs the owner's OK and a `DECISION_LOG.md` entry (Decision 52).
- **Provenance**: every value is `PROVEN`, `DERIVED`, `ESTIMATE`, `ASSUMED`, `PLACEHOLDER`
  or `UNKNOWN`. Data is never invented; missing data is marked as missing.

## Engine guides

- [docs/07_Godot.md](docs/07_Godot.md) — Godot 4 setup, recommended version, validator.
- [docs/06_UPBGE.md](docs/06_UPBGE.md) — UPBGE/Blender setup, recommended version, headless validation, gameplay component.
- [docs/08_Blender_Addon.md](docs/08_Blender_Addon.md) — Character Engine addon: body, tissues, IK/FK rig, mocap, wounds, export, runtime.
- [docs/19_Changelog.md](docs/19_Changelog.md) — changes per iteration.

```bash
python scripts/install_blender_addon.py   # install the Blender/UPBGE addon
python scripts/export_gameplay_data.py    # regenerate the Godot gameplay table
python scripts/engine_tests.py            # Blender -> UPBGE -> Godot suites (each closed before the next)
```

## Environment variables

| Variable | Values | Effect |
|----------|--------|--------|
| `CHARACTER_ENGINE_ENV` | `development` (default), `test`, `production` | Argon2 parameters, DB URL defaults |
| `CHARACTER_ENGINE_TEST_DB_FILE` | path | Use a file-based SQLite in tests instead of in-memory |
| `DATABASE_PASSWORD`, `SECRET_KEY` | secrets | Injected into `backend/config` (never stored in JSON config files) |

## Engine tools installed locally

`C:\DEV\Tools\Blender\blender.exe` (3.6.23, reference) ·
`C:\DEV\Tools\Godot4.7\Godot_v4.7.2-stable_win64_console.exe` ·
`C:\DEV\Tools\UPBGE0.5\upbge-0.50-windows-x64\blender.exe` — the validators PASS on the
1.80 m canonical skeleton (first run 2026-09-29 on an Intel HD 620 machine; on the GT 740M baseline
`blenderplayer.exe` cannot run, Decision 39).

## Folder layout on the baseline PC (since 2026-12-06)

Everything that belongs only to Character Engine lives in `C:\DEV\Proyectos\CharacterEngine`:
`repo\` (this repository), `ramas\<name>\` (its git worktrees), `assets\` (external downloads, each with its
`REGISTRO_DESCARGA.md`, never committed; reading material in `assets\References\`), `tools\` (tools used only
by CE, such as `face_capture_venv`) and `archivo\` (old material kept, not used: backups, git bundles, move logs). Code finds `assets\` through `src/character_engine/infrastructure/paths.py`: `$CE_ASSETS`, then
`assets\` next to the repository or next to `ramas\`, then the old `C:\DEV\Assets`. Local batch specs write
`${CE_ASSETS}` in clip paths. The engines above are shared with other projects and stay in `C:\DEV\Tools`.

## Status

Domain phases A02–A11 audited; canonical stature 1.80 m with Drillis & Contini (1966) joint
heights (`docs/audit/A07_STATURE_RETARGET_180.md`); osteometry, T-pose, tissue/wound layers,
character templates, IK/FK rig, mocap maps and Shenmue-style gameplay across Blender, UPBGE and
Godot (`docs/audit/A08_OSTEOMETRY_TISSUES_TPOSE.md`); left = +X (Decision 33), hand and forearm layout
(A10, A11), foot (A13), fibula (A21), hip joint centres (A23), shoulder girdle (A24), spine (A26, A27), thorax (A28) and skull (A30); asset fitting
against a real skeleton (F0–F2, A18–A22); strike physics and head kinematics (A14–A17, opt-in). Audit index:
`docs/audit/INDEX.md`; start here for new work: `docs/reorientation/HANDOFF.md`. Godot is the primary gameplay
runtime, UPBGE optional (Decision 40); Blender is the production line (Decision 42). Backend phases C1–C6
implemented and tested.
Open gaps (events, rewards, assets API, HTTP layer) are tracked in
`docs/reorientation/OPEN_GAPS.md`. The production/runtime split and the roadmap (character
editor, IK/FK rig, mocap, runtime IK, simulation extraction, animals) are in
[docs/architecture/PRODUCTION_VS_RUNTIME.md](docs/architecture/PRODUCTION_VS_RUNTIME.md).

## Licence and attribution

The project's own code is under the [MIT License](LICENSE) (Decision 77). Third-party attributions are in [NOTICE](NOTICE).
Part of the canonical skeleton adapts values measured from BodyParts3D, © The Database Center for Life Science licensed under
CC Attribution 4.0 International; those values keep CC BY 4.0 and their reuse must keep that attribution (Decision 76). ANSUR II
and Busscher et al. 2010 are cited under their own terms (Busscher: CC BY-NC, no commercial use of its values). No third-party
mesh is in this repository.
