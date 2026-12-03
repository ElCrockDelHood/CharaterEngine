# 08 — Blender / UPBGE Addon (Character Engine panel)

The addon lives in `src/character_engine/infrastructure/blender/addon/` and is the **production
side** of the pipeline (see `docs/architecture/PRODUCTION_VS_RUNTIME.md`). It builds the canonical
208-node armature from the domain, adds tissue proxies, an IK/FK control rig, mocap retargeting,
wound probes and exports.

**Supported versions** (Decision 20): Blender **3.6 LTS is the project reference** (3.6.23 portable
in `C:\DEV\Tools\Blender`); Blender 4.x and UPBGE 0.50 (Blender 5.0.1) are also supported. The only
API difference the addon depends on is bone grouping: `build.assign_bone_layer()` uses bone
collections `DEF`/`MCH`/`CTRL` on 4.x and armature layers 0/1/2 on 3.6; every bone also carries the
custom property `ce_layer` with its role, on both.

## Install

```bash
python scripts/install_blender_addon.py            # copies to every detected addons folder
python scripts/install_blender_addon.py --zip      # builds a zip for "Install from disk"
python scripts/install_blender_addon.py --blender C:/DEV/Tools/Blender/blender.exe   # that Blender's user addons ($CE_BLENDER also works)
python scripts/install_blender_addon.py --target "C:/DEV/Tools/UPBGE0.5/upbge-0.50-windows-x64/5.0/scripts/addons"
```

The installer writes `ce_src_path.txt` next to the addon so it can import the pure-Python domain
(`src/character_engine`). Alternatively set `CHARACTER_ENGINE_SRC=<repo>/src`.
Enable *Character Engine* in Preferences → Add-ons; the panel appears in the 3D viewport N-panel.

## Panels

| Panel | Operators | Notes |
|-------|-----------|-------|
| **Body** | Generate body | Template (`human_male_adult`, `human_female_adult`, `human_child_5y`, `human_child_10y`, `human_male_elderly_75y`; horse/dog listed but refused until data exists), stature override, pose `anatomical / tpose / apose`. Produces `CE_Skeleton` with 208 bones, `DEF` collection, provenance report in the console. |
| **Tissues** | Generate tissues | Bone proxies sized by osteometry (Trotter 1970 lengths) or fitted meshes from `assets/anatomy/meshes/<BONE>.{glb,gltf,obj,ply}`; 50 bilateral muscles with tendons from the attachment catalogue; skin envelope baked to a mesh. All weighted to the armature. |
| **Rig** | Build IK/FK rig, Set IK/FK | Adds `MCH`/`CTRL` collections: IK arms (target `CTRL-hand_ik.L/R`, auto-tuned pole), IK legs with foot roll, `arm_ik_L/R`, `leg_ik_L/R` blend properties (COPY_TRANSFORMS drivers), `CTRL-breath` driving sternum/ribs. |
| **Game rig (CE-GAME-v1)** | Build game rig, Hand pose, Weapon grip | `<armature>_GAME`: 66 game bones (DEF, UE5 Mannequin names), IK arms/legs + foot roll (`arm_ik_L/R`, `leg_ik_L/R`, pole angles refined so IK at rest is a no-op), one `MCH-anat_<BONE>` helper per canonical node. The canonical armature copies the helpers (`CE_GAME` constraints) and its bones are hidden: animate the game rig. Hand sliders per side (curl per finger, spread, thumb opposition, palm cup) pose the fingers through the domain hand model; *Hand pose* applies the library (`rest`, `relaxed`, `open`, `fist`, `point`, `grip_staff`, `grip_blade`, optional keys); *Weapon grip* picks the weapon's grip pose; *Retarget to game rig* imports a BVH / FBX / glTF clip (or uses the active armature) and bakes it in FK through a game bone map (`mixamo`, `cmu_bvh`, `rokoko`, `quaternius_ual`, `rigify_def`). Angle limits ASSUMED (RIG-GAME-001). |
| **Mocap** | Import mocap | BVH / FBX / glTF import + rest-to-rest retarget through a bone map (`mixamo`, `cmu_bvh`, `rokoko`, `rigify_def`, `quaternius_ual`). *Clip*: exact name first (`pick_clip`); an ambiguous partial name is refused with the candidates; empty = the file's default clip. Optional bake. |
| **Wounds** | Apply wound (click in viewport), Clear wounds | Raycast → nearest canonical bone → `assess_wound` (type, depth, width, energy). Marker sphere coloured by AIS severity, JSON report in `ce_report`. |
| **Export** | Export canonical GLB, Export scene GLB | Pure-Python exporter (skeleton contract) or Blender glTF exporter (meshes + active actions). |
| **Export → Equipment / Cinematic** | Add equipment sockets, Cinematic preset: full body, Workbench | Sockets `SOCKET-sabre_hip.L` / `SOCKET-hand_grip.R` as MCH bones (ASSUMED placement) + PLACEHOLDER sabre; floor, key/fill/rim lights, framed front camera, Workbench 1920×1080, optional render to `builds/renders/`. |
| **Runtime** | Set up UPBGE scene, Attach runtime logic, Launch game, Open Godot project | Arena + two fighters with `ce_combat.CEFighter` (UPBGE only, UI mode) and game properties; Godot shortcut opens `runtime/godot`. |

### Souls-like clips (STYLE-SOULS-001 step 4)

`python scripts/bake_souls_clips.py` runs Blender 3.6 headless (`runtime/blender/ce_bake_souls_clips.py`):
`game_rig.build_game_armature_from_points()` builds the bare 66-bone game armature at the Python game GLB's
T-pose points, `bake_souls_clips()` keys one action per clip from `domain/animation/souls_clips.py` and
`export_souls_clips()` writes `runtime/godot/addons/character_engine/data/souls_clips.glb` (game bones only, no
shape keys, spec SHA-256 in extras; pytest flags a stale bake). The bake prints its Blender-vs-Python parity.

### Block body for the game rig

`python scripts/bake_game_body.py` (Blender 3.6, `runtime/blender/ce_bake_game_body.py`): bare game armature at the
Python game GLB's points + `game_rig.build_game_body_mesh()` (one capsule per game bone from
`domain/rigging/game_body.py`, 100 % weighted to it, Armature modifier) → `export_game_body()` writes
`runtime/godot/addons/character_engine/data/human_game_v1_body.glb` (spec SHA-256 in extras; pytest flags a stale export).

## Provenance in the viewport

Every generated object carries custom properties (`ce_canonical`, `ce_rig_id`, `ce_report`,
`ce_layer`, template/provenance strings). Proxy meshes are **proxies**: only long-bone lengths are osteometric;
diameters, muscle bellies, skin thickness and tissue depths are ESTIMATE/PLACEHOLDER
(`docs/audit/A08_OSTEOMETRY_TISSUES_TPOSE.md`). Sculpt on top; the addon never invents anatomy.

## Batch export

```bash
python scripts/batch_export.py --check                       # validate scripts/batch_specs/default.json, list jobs
python scripts/batch_export.py                               # run it (Blender 3.6 in background)
python scripts/batch_export.py --spec scripts/batch_specs/ual1_local.json --validate-godot
python scripts/batch_export.py --spec scripts/batch_specs/ual_bodies_local.json --validate-godot   # 85 UAL clips x 3 bodies
python scripts/batch_export.py --spec scripts/batch_specs/tissues.json --validate-godot   # tissue layers, 3 bodies
python scripts/batch_export.py --only human_male_adult_1800mm_tpose
```

A spec (`scripts/batch_specs/*.json`) lists *matrices*; each is the product `templates × statures_m × poses × clips`
(`statures_m` omitted or `null` = the template's stature; `clips` omitted = no clip; a clip is
`{"path", "bone_map", "clip"}`, relative paths resolve against the repo root). `mesh` is `block_dummy` (default,
ESTIMATE radii), `tissues` (the panel's *Generate tissues* with its default options: bones, tendons, muscles, skin)
or `none`. The spec is validated in pure Python
(`character_engine.pipeline.batch_export`) before Blender starts: unknown or unavailable templates (horse, dog),
poses, bone maps, missing clip files or duplicate jobs refuse the whole run (exit 2), with every error listed.

Each job runs from an emptied scene through the panel's *Generate body* operator and the same import / retarget
functions as *Import & retarget animation*, plus the block dummy, and writes to the spec's `output_dir` (default
`builds/exports/batch/`, git-ignored). The clip is chosen by `pick_clip`, the same rule as the panel's
*Import & retarget animation*: exact name, else the shortest name starting with `<clip>_` (the glTF importer
appends `_<object>`), else a partial match only when exactly one clip contains the text; several partial matches
are refused with the candidates listed (the old first-match rule picked `Crouch_Idle_Loop` for `Idle_Loop`). The
name used and the rule are in the provenance (`clip_resolved`, `clip_rule`).

Local specs read files outside the repo in place (never copied): `ual1_local.json` (one clip) and
`ual_bodies_local.json` (all 85 distinct UAL1 + UAL2 clips × `human_male_adult`, `human_female_adult`,
`human_child_10y`, T-pose; UAL2's `A_TPose` is left out because UAL1 has a clip of the same name and the job names
would collide; output `builds/exports/batch_ual/`). The child's proportions stay `placeholder` in every sidecar.

| File | Content |
|------|---------|
| `<job>.glb` | Blender glTF export (`build.export_scene_glb`): 208-bone armature, block dummy, the retargeted clip (keyed, not re-sampled) |
| `<job>.provenance.json` | template, stature, pose, clip, bone map, provenance states (stature: template's or `user_input` when overridden; proportions; mesh), Blender and addon version, repo commit, GLB sha256 and size, clip source sha256. With `mesh: tissues`, `mesh` is `per_layer` and `layers` lists bone / tendon / muscle / skin with objects, vertices and the builders' own tags split per aspect (e.g. muscle `{attachments: proven, geometry: estimate}`; bone counts per bone: `DERIVED_LENGTH/ESTIMATE_SHAPE` for the osteometric long bones of adults, `ESTIMATE_LENGTH/ESTIMATE_SHAPE` for those of children since the regressions are adult-only (Decision 57), `ESTIMATE` for the rest) |
| `manifest_<spec>_<UTC>.json` | one per run: PASS/FAIL per job with error, timings, run id, Blender log path, optional Godot verdict; rewritten after every job of that run. Earlier runs are kept |
| `manifest.json` | copy of the newest run's manifest (until 2026-10-29 this single file was overwritten by every run) |

A failing job is recorded as FAIL and the next job runs. `--validate-godot` runs `runtime/godot/ce_skeleton_validator.gd
-- --glb <file>` on each PASS GLB (Godot via `$CE_GODOT` / `C:/Tools/Godot` / PATH) and marks every job SKIPPED when
Godot is not found. Logs: `logs/<UTC>_batch_export.log`, `logs/<UTC>_batch_godot.log`.

## Render views (automatic renders)

```bash
python scripts/render_views.py --check                        # validate scripts/render_specs/default.json
python scripts/render_views.py                                # Workbench: stills, contact sheet, turntable
python scripts/render_views.py --mp4                          # + turntable.mp4 (Blender's bundled FFmpeg)
python scripts/render_views.py --engine EEVEE                 # opt-in
python scripts/render_views.py --engine CYCLES --device AUTO  # opt-in; AUTO | CPU | GPU (CUDA)
```

A render spec (`scripts/render_specs/*.json`, `character_engine.pipeline.render_views`) takes the same body
matrices as the batch export (no clips yet) plus `engine`, `device`, `samples`, `resolution`, `views`
(`front` / `side` / `back`), `contact_sheet` and `turntable` (`frames`, `resolution`, `mp4`; `null` = none).
Each job builds the body with the batch builder, adds the *Cinematic preset* (floor, key / fill / rim lights,
camera) and orbits the camera around the body's vertical axis (front on −Y, side on the body's left +X, back on
+Y; lights stay fixed). The distance fits the body from every azimuth, so all views and turntable frames share
one scale. Outputs (git-ignored) in `builds/renders/views/<job>/`:

| File | Content |
|------|---------|
| `front.png`, `side.png`, `back.png` | stills at `resolution` (default 1920×1080) |
| `contact_sheet.png` | the stills side by side at half size |
| `turntable/0001.png…` | `frames` evenly spaced azimuths (default 24 at 960×540), loops without a repeated frame |
| `turntable.mp4` | only with `--mp4` / `"mp4": true`; encoded by Blender's bundled FFmpeg from the PNG frames (no re-render, nothing downloaded) |
| `render.json` | body provenance (as the batch sidecar), render settings, engine and device actually used, seconds per view, sha256 per file |

Engines: **WORKBENCH** (default; studio light, material colours, no textures or shaders), **EEVEE** and
**CYCLES** (opt-in). Measured on the reference PC in `docs/audit/RENDER-ENGINES-2026-10-29.md`: Workbench ≈ 2 s
per 1080p still, EEVEE ≈ 6 s, Cycles 32 samples several minutes (CUDA on the GT 740M works). CYCLES `GPU` is
refused when Cycles sees no CUDA device; `AUTO` falls back to CPU and records it. A failing job is recorded as
FAIL in `manifest_<spec>_<UTC>.json` (newest copied to `manifest.json`) and the next one runs. Log:
`logs/<UTC>_render_views.log`.

## Headless tests

```bash
python scripts/engine_tests.py blender      # background mode, 34 checks on vanilla Blender 3.6
python scripts/engine_tests.py blender --blender C:/DEV/Tools/Blender/blender.exe   # pick the Blender build
python scripts/engine_tests.py upbge        # UI mode (component registration) + blenderplayer smoke
python scripts/engine_tests.py              # blender -> upbge -> godot, each closed before the next
```

The test script is `runtime/blender/ce_addon_headless_test.py`; reports go to
`builds/tests/<engine>_addon_report.json`. Known UPBGE 0.50 limits: `bpy.ops.logic.*` and
`view3d.game_start` crash in background mode, so the UPBGE suite opens a small window and
runs the game through `blenderplayer.exe`.
