# CHARACTER ENGINE - DECISION LOG

**Document**: DECISION_LOG.md  
**Date**: 2026-09-02  
**Status**: POST-REORIENTATION AUDIT  
**Purpose**: Record all architectural and design decisions made during reorientation

---

## 1. FUNDAMENTAL DECISIONS

### 1.1 Source of Truth Decision

**Decision**: The source of truth is NOT Blender

**Rationale**: Blender is a production tool, not a data management system. The canonical source must be DATA + SCHEMAS + PARAMETERS + RELATIONSHIPS + PROVENANCE.

**Impact**: All architectural decisions must prioritize data management over Blender dependency.

**Date**: 2026-09-02
**Status**: FINAL

---

### 1.2 Architecture Direction Decision

**Decision**: Change from SKELETON-FIRST to MESH-FIRST architecture

**Rationale**: The target production flow requires DATA → ANATOMY → MORPHOLOGY → MESH → SKELETON, not SKELETON → BLENDER.

**Impact**: Requires complete architectural reorientation and new mesh infrastructure.

**Date**: 2026-09-02
**Status**: FINAL

---

### 1.3 Backend Priority Decision

**Decision**: Backend foundation is P0-P1 priority, higher than mesh infrastructure

**Rationale**: Without backend foundation (identity, events, rewards, security, assets), the production workflow (Blender → Backend → UPBGE) cannot function.

**Impact**: Backend foundation must be implemented before or in parallel with mesh infrastructure.

**Date**: 2026-09-02
**Status**: FINAL

---

## 2. DOMAIN LAYER DECISIONS

### 2.1 Anatomical Domain Decision

**Decision**: Keep existing `domain/anatomy/` as canonical anatomical domain

**Rationale**: The anatomical domain is well-implemented with 262 passing tests, frozen dataclasses, and A0.5 provenance enforcement.

**Impact**: No changes to anatomical domain required, only refactoring for provenance integration.

**Date**: 2026-09-02
**Status**: FINAL

---

### 2.2 Coordinate System Decision

**Decision**: Maintain Z-UP, right-handed coordinate system

**Rationale**: Z-UP is the established standard, consistent with Blender and UPBGE.

**Impact**: All new components must use Z-UP coordinate system.

**Date**: 2026-09-02
**Status**: FINAL

---

### 2.3 Provenance System Decision

**Decision**: Use A0.5 provenance system (PROVEN, DERIVED, ESTIMATE, ASSUMED, PLACEHOLDER, UNKNOWN)

**Rationale**: A0.5 implemented strict provenance enforcement with ReconstructionEligibilityValidator, which is critical for preventing placeholder data contamination.

**Impact**: All new components must use A0.5 provenance system. PLACEHOLDER/ASSUMED/UNKNOWN cannot enter canonical reconstruction.

**Date**: 2026-09-02
**Status**: FINAL

---

## 3. BACKEND DECISIONS

### 3.1 Identity Separation Decision

**Decision**: Separate USER, ACCOUNT, IDENTITY, SESSION, DEVICE, API CLIENT as distinct concepts

**Rationale**: Mixing these concepts creates architectural confusion and security vulnerabilities.

**Impact**: Backend must implement separate models with clear relationships.

**Date**: 2026-09-02
**Status**: FINAL

---

### 3.2 Event System Decision

**Decision**: Implement event-driven architecture with server-generated sequence numbers

**Rationale**: Server-generated sequences prevent client manipulation and ensure event ordering.

**Impact**: Event system must include server_sequence, integrity_hash, previous_hash, idempotency_key.

**Date**: 2026-09-02
**Status**: FINAL

---

### 3.3 Reward System Decision

**Decision**: Implement configurable reward system (not hardcoded)

**Rationale**: Hardcoded rewards are inflexible and difficult to maintain. Configurable rewards allow easy modification.

**Impact**: Reward definitions must be data/configuration, not code.

**Date**: 2026-09-02
**Status**: FINAL

---

### 3.4 First Reward Decision

**Decision**: First reward is FIRST_USER ("Eres el Primer Usuario")

**Rationale**: Provides immediate user engagement and validates the reward system.

**Impact**: Reward system must support this specific reward.

**Date**: 2026-09-02
**Status**: FINAL

---

## 4. MESH DECISIONS

### 4.1 Mesh Domain Model Decision

**Decision**: Create first-class HumanMesh domain model, independent from Blender

**Rationale**: Domain must not depend on bpy. Mesh must be a domain concept, not a Blender concept.

**Impact**: Must implement HumanMesh, MeshVertex, MeshEdge, MeshFace, SurfaceRegion, MeshTopology in domain layer.

**Date**: 2026-09-02
**Status**: FINAL

---

### 4.2 Mesh Generation Decision

**Decision**: Do NOT invent anatomical geometry. Build contracts to receive geometry from specialists.

**Rationale**: The Blender team will be responsible for 3D production. Engineering should focus on contracts and infrastructure.

**Impact**: Mesh infrastructure must be designed to receive geometry from Blender team, not generate it.

**Date**: 2026-09-02
**Status**: FINAL

---

## 5. SECURITY DECISIONS

### 5.1 Security Architecture Decision

**Decision**: Implement layered security: INTERNET → TLS → REVERSE PROXY → RATE LIMITING → AUTHENTICATION → AUTHORIZATION → API → SERVICES → DATABASE

**Rationale**: Defense-in-depth strategy provides comprehensive security.

**Impact**: Must implement each security layer with appropriate middleware.

**Date**: 2026-09-02
**Status**: FINAL

---

### 5.2 Error Handling Decision

**Decision**: Never expose stack traces, database errors, API keys, tokens, secrets, filesystem paths, or infrastructure information

**Rationale**: Information disclosure is a security vulnerability.

**Impact**: All error handling must use safe, generic error messages.

**Date**: 2026-09-02
**Status**: FINAL

---

## 6. DATA DECISIONS

### 6.1 Reference Data Decision

**Decision**: Mark all current reference data as PLACEHOLDER, require real data acquisition

**Rationale**: Current reference data is 100% placeholder with ASSUMPTION provenance. This violates A0.5 rules.

**Impact**: Must acquire real reference data (NHANES, WHO_BMI, ISB, FORENSIC) before production.

**Date**: 2026-09-02
**Status**: FINAL

---

### 6.2 Anatomical Data Decision

**Decision**: Keep 206-bone JSON as structurally valid but anatomically incomplete

**Rationale**: The JSON structure is valid but contains anatomical issues (incorrect height, insufficient spine curvature, etc.).

**Impact**: Must acquire real osteometric data to correct anatomical issues.

**Date**: 2026-09-02
**Status**: FINAL

---

## 7. HISTORICAL CHARACTER DECISIONS

### 7.1 Historical Character Approach Decision

**Decision**: Historical/social categories must NOT become rigid biological presets

**Rationale**: A woman must not be "male model + modifier". Must have complete anatomical model.

**Impact**: Must implement separate anatomical models for different demographics.

**Date**: 2026-09-02
**Status**: FINAL

---

### 7.2 Identity Separation Decision

**Decision**: Separate IDENTITY, ANATOMY, MORPHOLOGY, GENEALOGY, HISTORICAL CONTEXT, CULTURAL CONTEXT, CLOTHING, EQUIPMENT, BEHAVIOR

**Rationale**: Mixing these concepts creates architectural confusion and data integrity issues.

**Impact**: Must implement separate models for each concept with clear relationships.

**Date**: 2026-09-02
**Status**: FINAL

---

## 8. CONSOLIDATION DECISIONS

### 8.1 Skeleton Consolidation Decision

**Decision**: Consolidate all skeleton implementations to `domain/anatomy/osteology/`

**Rationale**: Three different skeleton implementations exist (anatomy/, skeleton/, domain/anatomy/osteology/). This creates confusion and maintenance burden.

**Impact**: Deprecate `anatomy/` and `skeleton/` directories, use `domain/anatomy/osteology/` as canonical.

**Date**: 2026-09-02
**Status**: FINAL

---

### 8.2 Parameter Consolidation Decision

**Decision**: Consolidate all parameter systems to `domain/anatomy/parameters/`

**Rationale**: Four different parameter systems exist. Consolidation reduces duplication and maintenance burden.

**Impact**: Deprecate `anatomy/measurements.py`, use `domain/anatomy/parameters/` as canonical.

**Date**: 2026-09-02
**Status**: FINAL

---

## 9. IMPLEMENTATION DECISIONS

### 9.1 Incremental Migration Decision

**Decision**: Migrate incrementally without breaking existing functionality

**Rationale**: Big-bang migration is high-risk. Incremental migration with testing at each step is safer.

**Impact**: Must implement new components alongside existing ones, then gradually migrate.

**Date**: 2026-09-02
**Status**: FINAL

---

### 9.2 Parallel Implementation Decision

**Decision**: Implement backend and mesh infrastructure in parallel where possible

**Rationale**: Backend and mesh infrastructure are largely independent. Parallel implementation reduces timeline.

**Impact**: Phase 1 (backend) and Phase 2 (mesh) can proceed in parallel.

**Date**: 2026-09-02
**Status**: FINAL

---

## 10. VALIDATION DECISIONS

### 10.1 End-to-End Test Decision

**Decision**: First end-to-end test must validate: Create user → Generate USER_REGISTERED → Server assigns sequence=1 → Reward engine detects FIRST_USER → Generate reward grant → Generate audit trail

**Rationale**: This test validates the entire backend foundation workflow.

**Impact**: Must implement this test before considering backend foundation complete.

**Date**: 2026-09-02
**Status**: FINAL

---

## 11. NO-BUNKER DECISION

### 11.1 Separation Decision

**Decision**: CHARACTER ENGINE is independent of BÚNKER. Do not mix architecture, models, databases, events, trading, finance, or risk management.

**Rationale**: Domain mixing creates architectural confusion and maintenance burden.

**Impact**: Must keep CHARACTER ENGINE strictly independent.

**Date**: 2026-09-02
**Status**: FINAL

---

## 12. DATA INVENTION RULE DECISION

### 12.1 Critical Rule Decision

**Decision**: NEVER fill a scientific/anatomical/historical gap with an invented number just to make the system work

**Rationale**: Invented data undermines evidence-grade reconstruction and creates technical debt.

**Impact**: If information is missing, use UNKNOWN, PLACEHOLDER, or REFERENCE_DATA_REQUIRED.

**Date**: 2026-09-02
**Status**: FINAL

---

## 13. SUCCESS CRITERIA DECISION

### 13.1 Success Definition Decision

**Decision**: Work is complete when ARCHITECTURE + DATA + SECURITY + EVENTS + PROVENANCE + ASSETS + VALIDATION + EVIDENCE are coherently connected and demonstrable

**Rationale**: Success is not defined by compilation, tests passing, or file count. Success is defined by architectural coherence and validation.

**Impact**: Must prioritize architectural correctness over feature count.

**Date**: 2026-09-02
**Status**: FINAL

---

## 15. CANONICAL STATURE RETARGET DECISION

### 15.1 Base Stature and Proportion Source

**Decision**: The canonical skeleton `human_adult_206.json` is retargeted from the 3.08 m placeholder
scale to a **base stature of 1.80 m**, using the segment-length / joint-height ratios of
Drillis & Contini (1966) as reproduced in Winter (2009) Fig. 4.1 (`source_id = DRILLIS_CONTINI_1966`).

**Rationale**: 3.08 m was a documented anatomical failure (A02). 1.80 m is a project design parameter
(`USER_INPUT`), not a population statistic. Drillis & Contini is the most widely used published
proportionality set and is self-consistent (shoulder − upper arm = elbow, etc.).

**Method**: `scripts/retarget_stature.py` — three monotonic piecewise-linear Z maps (axial / arm / leg)
through the sourced landmarks; uniform XY scale to the biacromial breadth 0.259H. Topology unchanged.
Report: `docs/audit/A07_STATURE_RETARGET_REPORT.json`. Audit: `docs/audit/A07_STATURE_RETARGET_180.md`.

**Provenance**: ratios PROVEN; landmark heights DERIVED; every interpolated bone position ESTIMATE;
XY scale ESTIMATE. This does **not** violate Decision 12: no number was invented, and non-sourced
positions are labelled ESTIMATE, not upgraded.

**Impact**: `tests/anatomy` fixtures that encode the 3.08 m baseline stay as a *known-bad* regression
fixture. Godot/UPBGE validators check orientation, not stature. Future data (ISB joint centres,
osteometric tables) may refine individual bones without changing this decision.

**Date**: 2026-09-29
**Status**: FINAL (stature value revisable by the project owner; method fixed)

---

## 16. OSTEOMETRY DRIVES MESH EXTENTS, NOT JOINTS

**Decision**: Long-bone lengths from forensic regressions (Trotter 1970 / Trotter & Gleser,
`references/osteometry.json`) size **bone meshes** (proxies or fitted assets) in the Blender addon.
They never move joint centres of `human_adult_206.json`, which stay governed by Decision 15.

**Rationale**: the regressions describe *maximum length on an osteometric board* (with epiphyses),
a different measurement from joint-centre distance; mixing them would silently corrupt the retarget.

**Provenance**: male-white regressions PROVEN (verified in three secondary sources); derived lengths
DERIVED; midshaft diameters ESTIMATE; female white and female Black long-bone regressions PROVEN
(Trotter & Gleser 1952:495, A08 update); child segment ratios PLACEHOLDER; male Black Trotter 1970
not mixed with 1952. Audit: `docs/audit/A08_OSTEOMETRY_TISSUES_TPOSE.md`.

**Date**: 2026-09-29 · **Status**: FINAL

---

## 17. LEFT/RIGHT LABELLING VERSUS −Y FORWARD (CLOSED — Decision 33)

**Finding**: with Z-up, right-handed axes and the character facing **−Y**, the anatomical right
is `forward × up = (0,−1,0) × (0,0,1) = (−1,0,0)`, i.e. **−X**. The canonical data places every
`*_R` bone at **+X** (`HUMERUS_R.head.x = +0.2331`) and `domain/anatomy/coordinate_system.py`
documents "+X = right". Either the character actually faces +Y, or the labels are mirrored.
Blender's convention (character faces −Y, `.L` at +X) agrees with the geometric reading; glTF/Godot
preserve the mirror (`(x, z, −y)` keeps X).

**Decision**: **not** silently flipped. Exporters, addon and runtimes keep the current labels; the
rule `.cursor/rules/coordinate-system.mdc` states the discrepancy. Resolution (flip X in data + tests,
or redefine forward as +Y) requires the project owner's call and an A02-style forensic pass, because
it touches every landmark, muscle attachment and hitbox side.

**Impact until resolved**: mirror-symmetric content is unaffected; side-specific gameplay (a
right-hand jab reaching the opponent's left jaw) is consistent *within* the engine but may be
mirrored relative to a photo reference.

**Resolution (2026-10-24, owner decision D-13, option A)**: mirror X and keep −Y forward, so `*_L` bones
are at **+X** and `*_R` at −X (Blender / glTF / Mixamo convention). The anatomy confirmed −Y as the
front (nasal, sternum, patella at y < 0). Migration with `scripts/mirror_canonical_x.py`
(deterministic, reversible; report `docs/audit/A09_D17_MIRROR_X_REPORT.json`); side signs fixed in
`pose/tpose.py`, `rigging/rig_definition.py`, `coordinate_system.py`, `reconstruction/landmark_positioner.py`;
the addon's BVH import now passes the opposite of the clip's facing axis (it had imported Mixamo-style
clips turned round to face +Y, which only matched the mirrored labels by reversing front/back).
`human_adult_206_backup.json` is a frozen audit fixture and keeps the old labels.
Tests: `tests/unit/test_left_right_convention.py`, addon mocap side/direction check.

**Date**: 2026-09-29 · **Status**: CLOSED 2026-10-24 (Decision 33 / D-13)

---

## 18. TISSUE / WOUND MODEL IS AN ESTIMATE-GRADE GAMEPLAY LAYER

**Decision**: `domain/tissue` and `domain/trauma` (layer thicknesses, AIS-like severity 1–6, regional
lethality caps, `REFERENCE_BLUNT_ENERGY_J = 400`, health costs) are **gameplay/simulation
abstractions** with `provenance = ESTIMATE`. They are not clinical models and must not be upgraded
without a sourced literature pass. Muscle *attachment topology* (origin/insertion bones) is textbook
anatomy; muscle geometry is PLACEHOLDER (spindle proxies).

**Date**: 2026-09-29 · **Status**: FINAL (values revisable with sources)

---

## 19. RUNTIMES CONSUME GENERATED DATA; UPBGE EMBEDS PYTHON

**Decision**: Godot never imports the Python domain. The gameplay table
(`runtime/godot/addons/character_engine/data/gameplay_shenmue.json`) is generated by
`scripts/export_gameplay_data.py` and checked for staleness by pytest; the GDScript combat port must
replay the reference fights identically (verified: 7/7). UPBGE, whose runtime *is* Python, embeds
`character_engine.domain.gameplay` directly through `runtime/upbge/components/ce_combat.py`.

**Known engine limit recorded**: UPBGE 0.50 crashes (`EXCEPTION_ACCESS_VIOLATION`) when registering
Python components or logic bricks in background mode and when starting the embedded game from an app
timer; the UPBGE suite therefore runs in UI mode and uses `blenderplayer.exe` for the game smoke.

**Date**: 2026-09-29 · **Status**: FINAL

---

## 20. BLENDER 3.6 LTS IS THE REFERENCE VERSION; 4.x SUPPORTED

**Decision**: The Blender addon targets **Blender 3.6 LTS** (3.6.23, portable in `C:\DEV\Tools\Blender`)
as the project reference version and keeps working on Blender 4.x and UPBGE 0.50 (Blender 5.0.1).
`bl_info["blender"] = (3, 6, 0)`. Version-specific API is confined to small compatibility helpers in
`infrastructure/blender/addon/` (today only bone grouping: bone collections on 4.x, armature layers
0/1/2 on 3.6, plus the `ce_layer` bone property on both).

**Rationale**: The development machine (ASUS N56VB, GeForce GT 740M / Intel HD 4000) showed a black
screen with Blender 5.2; Blender 3.6 is the version the owner works with. UPBGE 0.50 (Blender 5.0.1)
remains the game runtime, so dropping 4.x support would break the Runtime panel.

**Rule**: tool versions are not changed without a concrete compatibility test and the owner's
authorization; new Blender versions are evaluated as isolated candidates first.

**Evidence**: addon headless suite 20/20 on Blender 3.6.23 and 20/20 on Blender 4.2.23 LTS (background).

**Date**: 2026-10-24 · **Status**: FINAL (decided by the project owner)

---

## 21–34. MATHEMATICAL CONTRACTS (owner decisions D-01 … D-14)

**Context**: `docs/audit/S2-D1-R21-MATHEMATICAL-DECISION-REGISTER.md` (R21) listed the open quaternion /
transform contracts. On 2026-10-24 the project owner approved the **recommended option** for each of
them (decision record D-01 … D-14). Q-010 is a defect found after R21 by direct execution: SLERP/NLERP
negate `q2` for the shortest path, but the `UnitQuaternion` constructor re-canonicalised `w ≥ 0` and
undid the negation (slerp t=0.5 between rotations 0.399 rad apart landed 2.94 rad from both ends).

| # | Owner ID | R21 IDs | Decision | Status |
|---|----------|---------|----------|--------|
| 21 | D-01 | QI-001, QI-003, QI-005 | `Quaternion.inverse()` = q* / ‖q‖² (general quaternions); unit quaternions keep q⁻¹ = q*. | FINAL |
| 22 | D-02 | Q-007, Q-008, QI-004 | Degenerate quaternions (‖q‖ < `NORM_TOLERANCE` = 1e-9) raise `DegenerateQuaternionError` (subclass of `ValueError`) in `normalize()` / `inverse()` / `UnitQuaternion`; never a silent identity. Tolerances: `NORM_TOLERANCE` 1e-9 (unit check, degeneracy), `EQUALITY_TOLERANCE` 1e-9. The unused `RENORMALIZATION_TRIGGER` is removed. | FINAL |
| 23 | D-03 | TI-003, TI-004, TI-006, TI-007 | `Transform.inverse()` is exact: (−(1/s)·R⁻¹⊙p, R⁻¹, 1/s). With uniform scale it is always representable as TRS. | FINAL |
| 24 | D-04 | TC-003, TC-004, TC-005 | `Transform.compose()` is exact: (p₁ + s₁·R₁⊙p₂, R₁·R₂, s₁·s₂), equal to the 4×4 matrix product. | FINAL |
| 25 | D-05 | TR-001, TC-006 | `Transform` is TRS with **uniform** scale; no shear. Non-uniform scale raises in `compose()`/`inverse()` (a separate affine type will be introduced only when a module needs it). | FINAL |
| 26 | D-06 | Q-005, Q-006 | Angular velocity is expressed in the **spatial (world) frame**: q̇ = ½·ω_world·q (left multiplication), consistent with q_global = q_parent·q_local. | FINAL |
| 27 | D-07 | NP-001 | Angles are **radians** everywhere in the domain; degrees only at interfaces, with a `_deg` suffix. | FINAL |
| 28 | D-08 | Q-009, NP-002 | Double cover: q and −q are the same rotation. The `w ≥ 0` canonical form is applied **only when comparing or serialising**, never inside arithmetic; integration keeps sign continuity with the previous state. | FINAL |
| 29 | D-09 | NP-003 | Point3 vs Vector3: deferred (Vector3 only). | DEFERRED |
| 30 | D-10 | NP-004 | Dimensional validation: deferred. | DEFERRED |
| 31 | D-11 | NP-005 | Unit conversion: `UnitConverter` (`domain/anatomy/coordinate_system.py`) is the only conversion path and is used at the boundaries. | DEFERRED (rule recorded) |
| 32 | D-12 | NP-006 | Semantic types: deferred. | DEFERRED |
| 33 | D-13 | Decision 17 | Left/right vs −Y forward: option A — mirror X, `*_L` at +X (see §17 resolution). | FINAL (applied 2026-10-24) |
| 34 | D-14 | Q-010 (new) | SLERP/NLERP must take the shortest path; the negation is never undone by canonicalisation. | FINAL |

**Evidence**: each code decision lands in its own commit with tests that distinguish the cases
(non-unit inverse, degenerate input, frame of ω, exact TRS vs matrix product, SLERP counter-example).

**Date**: 2026-10-24 · **Status**: as per table (decided by the project owner)

---

## 35. FINDING A10 — HAND LAYOUT REBUILT FROM SOURCED LENGTH AND ATLAS TOPOLOGY

**Finding**: metacarpals and phalanges of both hands sat 15–20 cm medial to the wrist (by the thigh),
carpals ~10 cm below the wrist, metacarpals/proximal phalanges parented to the radius.

**Decision** (owner, 2026-10-24): rebuild the 27 hand bones per side with `scripts/rebuild_hand_layout.py`:
wrist anchor = radius tail, fingertips at 0.377 H (Drillis & Contini, PROVEN → hand length 0.108 H
DERIVED), atlas topology for carpal rows, metacarpal articulations and phalangeal chains (PROVEN). The
split carpal row : metacarpal : phalanx = 2 : 4 : 3 and the 0.0133 m spacing are the **pre-existing
PLACEHOLDER values**, re-arranged only; a sourced set (`HAND_SEGMENT_PROPORTIONS`) is required before
they can be upgraded (Decision 12). Audit: `docs/audit/A10_HAND_LAYOUT.md`.

**Date**: 2026-10-24 · **Status**: FINAL (layout); proportions PLACEHOLDER, source pending

---

## 36. FINDING A11 — RADIUS LATERAL TO ULNA

**Finding**: in the anatomical position the radius was in front of the ulna (Y) instead of lateral to it (X).

**Decision** (owner, 2026-10-24): `scripts/fix_forearm_layout.py` keeps midpoints, lengths and z and moves
the pre-existing PLACEHOLDER half-separation (0.0333 m) from Y to X with the lateral sign; the hand is
re-anchored on the radius tail (`rebuild_hand_layout.py`). `FOREARM_INTEROSSEOUS_WIDTH` registered as
pending. Audit: `docs/audit/A11_FOREARM_LAYOUT.md`.

**Date**: 2026-10-24 · **Status**: FINAL (topology); separation PLACEHOLDER, source pending

---

## 37. CINE-GR-001 STEP 1 — EQUIPMENT SOCKETS AND FULL-BODY WORKBENCH PRESET

**Decision** (owner, 2026-10-24): equipment attaches through **sockets**, a control-layer contract like the rig
(`domain/rigging/sockets.py`, pure data): `SOCKET-sabre_hip.L` on `COXAL_L` and `SOCKET-hand_grip.R` on
`METACARPAL_3_R`, placement ASSUMED, written in anatomical axes, rotated with the parent and scaled with its
length. The addon builds them as non-deforming MCH bones; equipment is parented to the socket bone. Until a
modelled sabre exists, a 0.90 m **PLACEHOLDER** box stands in. The production preset *Cinematic preset: full
body, Workbench* (floor, key/fill/rim, framed front camera, 1920×1080) is the baseline render for this row.

**Evidence**: headless addon test on Blender 3.6.23 24/24 — (a) 208/208 bones in frame, no occluder;
(b) sockets and sabre follow the parent in T-pose and anatomical pose (max Δ 8.9e-08); (c) sabre AABB clear of
192 bone-proxy AABBs; (d) render 2.38 s; pytest 753; canonical data unchanged.

**Date**: 2026-10-24 · **Status**: FINAL (placements ASSUMED, sabre PLACEHOLDER)

---

## 38. INTEGRATOR CONVERGENCE — R10 CRITERION CORRECTED, TOLERANCES MEASURED

**Finding (CE-Q4 review F-1, 2026-10-24)**: R10 §4.3 required first order for the fixed-axis case
(|r − 2| < 0.1). Explicit Euler + renormalisation on a constant-axis rotation is an exact rotation about
the right axis by 2·atan(ω·dt/2) instead of ω·dt (O(dt³) local error), so the global error is **second
order**; the integrator is correct and the criterion was wrong.

**Decision** (owner, 2026-10-24): case 1 (fixed axis) — observed order ≥ 1, norm error < 1e-12;
case 2 (variable axis ω(t) = (sin t, cos t, 0.5)) — |r − 2| < 0.1. Tests:
`tests/math/test_quaternion_convergence.py`.

**Measured** (T = 1 s, dt = 0.1 / 0.05 / 0.025 / 0.0125):
case 1 E_ang = 3.218e-3 / 8.067e-4 / 2.018e-4 / 5.046e-5 rad (ratio 3.99–4.00), E_norm ≤ 1.1e-16;
case 2 E_ang = 4.351e-2 / 2.175e-2 / 1.087e-2 / 5.433e-3 rad vs dt = 1e-5 reference (ratio 2.00).
With R13 "integrator authorised" this closes R10 #10–#11.

**Date**: 2026-10-24 · **Status**: FINAL

---

## 39. CE-Q4: blenderplayer SMOKE CHECK DISPENSED (HARDWARE / DRIVER LIMIT)

**Finding** (2026-10-24): the UPBGE 0.50 suite on the owner's PC passed 26/27; the only failure is
"UPBGE blenderplayer: autoplay combat smoke" — `blenderplayer.exe` exits with 0xC0000005 before writing its
report. `builds/tests/upbge_blenderplayer.log` shows the NVIDIA 388.73 driver (GeForce GT 740M, Kepler)
rejecting four UPBGE 0.50 EEVEE shaders (`eevee_deferred_light_single/double/triple`,
`eevee_deferred_combine`, 13 × error C1317). Reproduced read-only with the 2026-09-29 `.blend` (before any
change of the day) and even without loading Character Engine code (import of `ce_combat` failing): same
shader errors, same crash. The test path that launches the player did not change since 028c803. The
2026-09-29 pass ran on another machine (Intel HD 620). The combat itself passes inside UPBGE (component
and logic bricks: 6 hits, opponent health 67) and all CINE-GR-001 checks pass in UPBGE.

**Decision** (owner, 2026-10-24): the owner explicitly **dispenses** this check for CE-Q4 as an
environment limitation (GPU driver), not a Character Engine defect. The check stays in the suite and keeps
reporting FAIL on this PC; a driver update (R470, 474.xx) would allow re-running it.

**Date**: 2026-10-24 · **Status**: FINAL (waiver for CE-Q4; check unchanged)

---

## 40. GODOT IS THE PRIMARY RUNTIME; UPBGE IS OPTIONAL

**Decision** (owner, 2026-10-24): **Godot 4** is the primary runtime and the **only runtime that gates CE-Q4
and later phases**. UPBGE remains supported but **optional and non-blocking**: its code
(`runtime/upbge/`, addon `runtime_upbge.py`) and its tests (`engine_tests.py upbge`, the UPBGE branches of
`runtime/blender/ce_addon_headless_test.py`) stay untouched and are re-run when another machine or GPU
driver allows it (Decision 39: blenderplayer cannot run on the GT 740M / NVIDIA 388.73). This supersedes the
"UPBGE remains the game runtime" wording of Decision 20 for gating purposes; Blender 3.6 stays the authoring
reference and the addon keeps 3.6 + 4.x support.

**Follow-up (not done yet)**: verify Godot **windowed** play on the GT 740M. The Godot project already
requests the Compatibility renderer (`runtime/godot/project.godot`: `rendering_method="gl_compatibility"`);
the automated suite runs `--headless`, so on-screen rendering on this GPU is still unverified.

**Date**: 2026-10-24 · **Status**: FINAL

---

## 41. CE-Q4 UNBLOCKED (RG-005) — OWNER APPROVAL

**Decision** (owner, 2026-10-24): CE-Q4 is **UNBLOCKED**. Conditions met, per
`docs/audit/CE-Q4-GATE-REVIEW-2026-10-24.md`:
* repository integrity (RG-001) and R19 edits (RG-002) accepted; architecture review approved (RG-004);
* mathematical contracts D-01…D-14 implemented and independently verified (Decisions 21–34);
* integrator authorised: convergence tests with the corrected R10 criterion (Decision 38);
* runtime gate: Godot 4.7.2 suite 21/21 (Decision 40); UPBGE optional; blenderplayer smoke waived as an
  environment limit (Decision 39);
* full suite green (pytest, ruff, architecture guard) at the time of approval.
Open, non-blocking follow-ups: geodesic_distance docstring (F-4), legacy degree parameters (NP-001),
integrator sign-branch coverage (F-3), Godot windowed play on the GT 740M (Decision 40).

**Date**: 2026-10-24 · **Status**: FINAL

**Follow-up — Godot windowed play on the GT 740M: DONE (owner run, 2026-10-24).** The editor ran windowed
with `OpenGL API 3.3.0 NVIDIA 388.73 - Compatibility - Using Device: NVIDIA - GeForce GT 740M`, no shader
errors, plugin loaded (`[CE] Character Engine ready`), 0 errors / 0 warnings in Output. The owner created the
arena in a new Node3D scene (saved as `res://arena_play.tscn`, Autoplay demo on), validated the T-pose GLB
(`PASS (bones 208, height 1.76 m)`) and pressed F6: the game window (1152×648) ran the Shenmue-style free
battle to frame 180 with the HUD (player HP 100.0 recovery, 0 wounds; opponent HP 66.0 hitstun, 4 wounds),
two 208-bone skeletons in T-pose on the 12×12 m floor. Observed, not defects:
* the characters render as thin bone proxies (glTF skeleton display) — no body mesh exists yet (CINE-GR-001
  next steps);
* `height 1.76 m` vs stature 1.80 m is expected: the validator measures the extent of joint origins (bone
  heads; top head = FRONTAL head at z 1.7666 m), while stature is reached by the FRONTAL tail (vertex,
  z 1.800 m) in `human_adult_206.json`. No data changed;
* the opponent is AI-driven in the arena, so its HP at frame 180 is not comparable with the scripted
  reference fight `autoplay_180` (63.5 HP).
FPS not captured yet. `arena_play.tscn` is untracked (not committed); saving in Godot 4.7 also rewrote
`runtime/godot/project.godot` (features 4.3 → 4.7, header comments and the explicit 60 Hz physics tick
dropped, an animation compatibility key added) — left uncommitted pending the owner's decision.

---

## 42. PRODUCTION LINE IN BLENDER, GAMEPLAY RUNTIME IN GODOT

**Statement** (owner, 2026-10-24): the whole production line — modelling, anatomy assets, rigging,
animation, cinematography and render — is done in **Blender** (3.6 reference, Decision 20); **Godot** is the
**gameplay runtime** (Decision 40). The two exchange only canonical files (glTF / JSON) as described in
`docs/architecture/PRODUCTION_VS_RUNTIME.md`. UPBGE stays optional. No new requirement is implied.

**Clarification** (owner, 2026-10-24, after the windowed Godot run): modelling **and simulation**
(PBD/XPBD, materials) **and** cinematography are done in Blender; their results are then passed to Godot,
where the **fight engagement system** (gameplay runtime) lives. What travels from Blender to Godot are
canonical files (glTF / JSON) carrying baked results. The specific bake/export format for simulation results
is **NOT yet specified** (pending decision), and the fight engagement system has no specification yet
(scope to be defined by the owner before any code).

**Date**: 2026-10-24 · **Status**: FINAL

---

## 43. GODOT 4.7 PROJECT FILE AND ARENA AS MAIN SCENE

**Decision** (owner, 2026-10-24): keep the rewrite of `runtime/godot/project.godot` made by the Godot 4.7.2
editor when the owner saved the arena scene — `config/features` 4.3 → **4.7** (version change explicitly
authorized), header comments removed, explicit `physics/common/physics_ticks_per_second=60` dropped (60 is the
engine default, behaviour unchanged), `animation/compatibility/default_parent_skeleton_in_mesh_instance_3d=true`
added. `res://arena_play.tscn` (Node3D + `CEArena`, autoplay 180 frames) is committed and set as
`run/main_scene`, so F5 (or launching the project without a scene argument) plays the arena directly.
The headless suite (`res://tests/ce_test_runner.gd`) does not depend on the main scene. Godot 4.3 stays
installed but is no longer the project's declared version; tests use 4.7.2.

**Date**: 2026-10-24 · **Status**: FINAL

---

## 44. ENGAGEMENT SYSTEM — THREE-LAYER DESIGN CONFIRMED

**Decision** (owner, 2026-10-24, "elijo A"): the engagement system (`docs/product/ENGAGEMENT-SYSTEM-DRAFT-v0.md`
§6) is built in three layers: **L1** deterministic combat logic (bit-identical replay from inputs, Python ↔
Godot); **L2** physical reaction of the body/capsules, whose raw result is **recorded**; **L3** curation/polish
of that result, **baked** into a canonical manifest that Godot plays back identically.
Still OPEN (not answered): interpretation "every option of Q1–Q8", whether L2 itself must be deterministic,
where L2 physics runs (Blender / Godot / both), what the "manifestación" contains, phasing E0–E8.

**Same message — new scope (owner, verbatim):** "busques modelos de esqueletos meshes reales de difeentes
medidas nuestros personajes, de nuestros animales, y le agregues el Rig, a cada parte, a la cara ETC. que quede
perfecto, asi vamos a poder simular las herdas, Tambien necesitamos un mesh de todos musculosm tendones,
fasias. quiero generar un tratamiento especial de manos, de cabeza y rostro, y uego uno de cuerpo Gral, cada
uno con su IK y los FK los vamos a extraer de las simulaciones como resultados."
Recorded as requirement rows ANATOMY-MESH, RIG-PARTS, MUSCLE-FASCIA-MESH, TREAT-HANDS, TREAT-HEAD-FACE,
TREAT-BODY and FK-FROM-SIM in `docs/product/CE-MASTER-REQUIREMENTS-MATRIX.md` (PARTIAL / PENDING). Consistent
with Decision 4.2: anatomical geometry is **received from cited sources/specialists**, never invented.

**Date**: 2026-10-24 · **Status**: FINAL (layering) · scope rows DRAFT

---

## 45. SIMULATION OFFLINE IN BLENDER, GAMEPLAY RUNTIME IN GODOT (ENGAGEMENT L2/L3)

**Decision** (owner, 2026-10-24 21:19 UTC, verbatim): "Ok simulamos en Blender y Runtime Gameplay Godot." —
confirming the interpretation in `docs/product/ENGAGEMENT-SYSTEM-DRAFT-v0.md` §9:
1. L2 physics (collision, fracture/breaking, particle systems) runs **offline in Blender**; its emergent result
   is the manifestation;
2. manifestations are extracted as **meshes**, retouched or joined in Blender, and reused for cinematics;
3. Godot **does not simulate** them: the deterministic L1 state machine plays a **baked reaction** from a library
   when a state changes or a collision happens at a point;
4. runtime determinism holds although the offline simulation need not be deterministic; each baked manifestation
   records its generation parameters/seed and a SHA-256 ID (WORK-SIGNING).
Runtime physics (Jolt / GodotPhysics3D) is not needed for L2 (PHYSICS-BACKENDS row, kept as a note).
Still OPEN: reaction keying (state, point/region, energy, material) and blending; baked format (Godot 4.7.2
imports glTF, `.blend`, FBX — no Alembic); size/performance on the GT 740M; offline tool inside Blender;
engagement questions 1 and 5 (scope interpretation, phasing).

**Clarification** (owner, 2026-10-24 21:27 UTC, verbatim — refines, does not replace): "En realidad Creo que son
Bibliotecas de sistemas de medidas y de experimentos que nos da esa exprecion representativa, quiebres,
movimientos de acuerdo a la gravedad, el viento, etc."
Claude's interpretation — **to be confirmed by the owner**: behind the baked reactions there are libraries of
(a) **measurement systems** (units, standards, measured material properties) and (b) **experiments**
(reproducible scenarios with controlled conditions: gravity, wind, impact, drop, breaking) whose results give the
"representative expression" (breaks, movements) that is baked. Each experiment definition + parameters + results
carries a SHA-256 ID and provenance (WORK-SIGNING); material parameters need cited sources or ESTIMATE marks.
OPEN: does this replace or enrich the reaction library? Which measurement systems and experiments? How does an
experiment map to a runtime reaction (keying)? Which experiment first?

**Date**: 2026-10-24 · **Status**: FINAL

---

## 46. REFERENCES MUST BE LEGALLY SAFE AND MALWARE-FREE

**Decision** (owner, 2026-10-24 23:53 UTC, verbatim): "tienen que ser referencias que no traigan problemas ni legales
ni de malware, nada mas." Applies to every external reference (images, videos, documents, models, data).
Working rules derived from it (Claude's proposal, consistent with REFERENCE-IMAGES):
* **Legal:** only public domain, CC0, CC BY (with attribution), the owner's own material, or sources whose licence
  has been read and recorded; AI images under the generator's terms; videos such as YouTube are **viewed** for
  research, never downloaded or copied (platform terms and copyright). Share-alike or non-commercial licences are
  flagged before use.
* **Malware:** only passive formats (PNG, JPG, TIFF, PDF, glTF, OBJ); from reputable origins (Wikimedia Commons,
  museum open-access collections, official project repositories); no executables, installers or archives of
  unknown origin; `.blend` files from third parties are opened only with *Auto Run Python Scripts* disabled (Blender
  default) — or not at all; every downloaded file is hashed (SHA-256) and scanned with Windows Defender before it is
  opened, and stored outside the repository. Each download still needs the owner's approval (name, origin, licence,
  size).

**Date**: 2026-10-24 · **Status**: FINAL

---

## 47. MUSIC RULE FOR PRODUCTS

**Decision** (owner, 2026-10-25, applying Decision 46 to music): music in anything published or sold is only
* the owner's **own compositions** (performed and recorded by him) — free;
* **public-domain** pieces, verified one by one (many "traditional" songs have a registered author) — free;
* otherwise **licensed**: master licence for an existing recording **and** licence of the work (composition/lyrics,
  synchronisation) from its authors or publisher — in Argentina via SADAIC or the publisher.
Performing or recording someone else's song oneself (e.g. a version of a Mercedes Sosa or Charly García song) does
**not** free it: it only avoids the master licence; the **work** still needs the authors'/publisher's licence.
Style and inspiration are free as long as no melody or lyrics are copied. Each shot records which song plays and
who owns the work. This is not legal advice.

**Date**: 2026-10-25 · **Status**: FINAL

---

## 48. HAND-GRIP SOCKET AXIS: THROUGH THE FIST

**Decision** (owner approval, 2026-10-25, card "Corregir socket y probar 1.2 m"): `SOCKET-hand_grip.R` keeps its
position (palmar side of METACARPAL_3_R, ASSUMED). Its axis changes from "along the fingers" `(0, 0, -1)` to the
grip channel of the fist, little-finger side → index side: METACARPAL_5_R → METACARPAL_2_R = **`(-1, 0, 0)`** in the
anatomical position, derived from the canonical data. Provenance stays **ASSUMED** (an artistic grip, not a
measurement). Reason: in the D1-2 mock-up the old axis pointed the blade backwards during a thrust.
Tests: `test_hand_grip_axis_runs_through_the_fist_little_finger_to_index`; CINE-GR-001 checks unchanged (28/28).

**Date**: 2026-10-25 · **Status**: FINAL

---

## 49. MATERIAL LAYERS: ONE CATALOGUE, PURE-PYTHON XPBD REFERENCE, CUT ENERGY ON LAYERED CAPSULES

**Decision** (owner approval, 2026-10-25, thread "Diseñar física materialística y colisiones"): materials get one
catalogue per layer (`domain/materials/catalog.py`: skin, fat, muscle, tendon, bone, wool, steel) with a mechanical
face (density, modulus, friction, cut energy per area, XPBD compliances) and an optical face named after OpenPBR
Surface parameters; renderers map the optical face at the boundary. A block-dummy capsule becomes a **layered
capsule** (`domain/materials/layered_capsule.py`): bone core = half the regional bone thickness, soft layers keep
their relative thickness and are scaled to fill the envelope radius, garments / armour are outer shells with air
gaps. The reference solver is a small **pure-Python XPBD** (`domain/physics/xpbd.py`, small-steps scheme); Blender /
Godot solvers are compared against it. Blade depth comes from a **cut-energy model** (`domain/physics/cut.py`); the
wound itself is still produced by the trauma entry points (`blade_contact_to_wound`, `blunt_impact_to_wound`,
`assess_wound` with the fitted profile), so physics never duplicates trauma logic.
Provenance: tissue mechanics **ESTIMATE** (order of magnitude, unsourced); bone chopping energy, steel blade-defeat
energy, XPBD compliances **ASSUMED** tuning; optics **ASSUMED** look-dev. Nothing PROVEN.
Constraint order is a permutation seeded by the sample seed: a structured Gauss-Seidel sweep over the closed sleeve
lattice gained +4 % mechanical energy in 0.5 s (measured); the seeded shuffle does not gain energy.
Tests: `tests/unit/test_materials_xpbd.py`. Evidence: `docs/audit/A09_MATERIAL_SAMPLE_1.md`.

**Date**: 2026-10-25 · **Status**: FINAL (values reversible)

---

## 50. WEAPONS: DOMAIN TABLE, HAND STRIKES ONLY, UNARMED IS THE IDENTITY

**Decision** (owner approval, 2026-10-25, runtime plan step 1 "weapons"): weapons are a pure-Python domain table
(`domain/gameplay/weapons.py`: `unarmed`, `staff`, `short_blade`) exported to the gameplay JSON (schema
**`ce-gameplay/2`**: `weapons`, `default_weapon`, optional `"weapons"` per scenario spec) and ported to Godot
(GDScript) and UPBGE (embedded domain). Contract:
- A weapon applies only to hand strikes (punch moves struck with a METACARPAL/PHALANX bone) on the grip side, or with
  either hand when two-handed; kicks, throws and elbows stay unarmed (rule ASSUMED).
- When it applies: reach = move reach × stature / 1.80 **+ weapon reach** (a held object does not scale with the
  wielder); energy = move energy × multiplier; BLUNT → `blunt_impact_to_wound` with the weapon contact radius,
  BLADE → `blade_contact_to_wound` (INCISION) with a fixed **PLACEHOLDER cut depth** (no cited cutting-energy model
  is committed; a later energy-derived depth must replace it, not stack on it).
- `unarmed` applies to nothing, so the 7 unarmed reference fights are bit-identical (verified against the previous
  JSON). Runtimes take `applies_to_moves` and the pre-computed impacts from the table; they never re-derive them.
- Grip: `METACARPAL_3_R` (parent of `SOCKET-hand_grip.R`); placeholders are plain boxes along the fist's grip
  channel METACARPAL_5 → METACARPAL_2 (Decision 48), Godot `BoneAttachment3D`, UPBGE bone parenting.
Provenance: dimensions / masses **ESTIMATE** (no cited source in the repository), reach bonus, energy multiplier and
cut depth **PLACEHOLDER**, grip fraction and unarmed identity values **ASSUMED**. Nothing PROVEN.
Tests: `tests/unit/test_weapons.py`; Godot runner and UPBGE suite weapon checks.

**Date**: 2026-10-25 · **Status**: FINAL (values reversible)

---

## 51. RIG-GAME-001: TWO-LEVEL SKELETON, CE-GAME-v1 GAME RIG (UE5 MANNEQUIN NAMING)

**Decision** (owner approval, 2026-10-25, decision card on `docs/architecture/RIG-GAME-001_SPEC.md`): the canonical
208-node skeleton stays the anatomical truth (unchanged, invariant 4). Runtimes, animation clips and mocap use a
derived **game skeleton CE-GAME-v1** (`domain/rigging/game_rig.py`): **66 bones** (core 7, arms 12, legs 10, hands 34,
face 3) named in the **UE5 Mannequin** style. Hands: 3 bones per finger (thumb from its metacarpal) plus ring and
pinky metacarpals; grip pose library to follow. Face: `jaw` + `eye_l` / `eye_r`, expressions as **ARKit-52** named
blendshapes; the in-game subset is chosen after a GT 740M hardware test. Contract:
- Positions come from canonical joint points (DERIVED); twist fractions and the orbit-centre eyes are **ASSUMED**.
- `covers` assigns each canonical node to exactly one game bone; runtimes keep canonical ids on hitboxes so trauma
  still receives canonical bones and reference fights stay bit-identical (gate for step 2).
- Export: `scripts/export_gltf.py --skeleton game` → `builds/gltf/human_game_v1.glb` (asset extras carry the full
  canonical → game map). The canonical GLB stays the production / simulation asset.
Step 1 only (definition, mapping, tests, GLB); Godot switch, Blender control rig, hand poses, hardware test and face
are later steps, each with owner approval.
Tests: `tests/unit/test_game_rig.py`; GLB import 66 bones in Blender 3.6.23 and Godot 4.7.2.
Step 2 (2026-10-25, owner "sigamos adelante"): Godot `CECharacter` / `CEArena` default to the game GLB; canonical
names resolve through the GLB asset extras `canonical_to_game` + `canonical_points`; the arena fight on the game
rig equals the canonical one (runner check). Breathing modifier pending on the game rig.
Step 3 (2026-10-25, owner "sigamos adelante con tus recomendaciones"): Blender game rig (`<armature>_GAME`,
IK/FK, hand controls and pose library with weapon grips, domain `hand_poses.py`); the canonical armature is the
driven layer (COPY_TRANSFORMS from `MCH-anat_*` helpers), bones hidden but object evaluated. Hand angle limits
ASSUMED.
Step 4 (2026-10-25): GT 740M benchmark `docs/audit/A12_GODOT_PERF_GT740M.md` — game rig −14 % / −21 % frame
time at 4 / 8 characters; in-game face subset of ≤ 20 ARKit shapes PROPOSED (owner decision pending).
Step 5 (2026-10-25): owner approved the 20 game face shapes (A12 proposal); `domain/rigging/face.py` fixes the
ARKit-52 (Blender) and 20-shape (game) name contracts, jaw and eye look-at; Godot parity with Python.
Owner rule: cinematography is authored and polished in Blender first; only finished, validated assets go to
Godot (game rig, 20 game shapes, baked clips); cinematic-only data (52 shapes, control rigs, canonical driven
layer) never ships to Godot.
Step 6 (2026-10-25): game-rig bone maps (`domain/animation/game_bone_map.py`, Mixamo → UE5 correspondence) and
*Retarget to game rig* in Blender; clips are baked in Blender and only baked results go to Godot. Finding for
the owner: the canonical Mixamo-style maps are one joint off from UE5 practice on fingers 2–5, Head and ToeBase
(27 joints); left unchanged pending a decision.
Canonical bone maps corrected (owner decision 2026-10-25, "corregir al estándar"; recorded here, not as a new
number, because the audio branch also uses 51): Mixamo-style `*Index1..Pinky1` → proximal phalanx (`*3` → distal,
`*4` end joints unmapped), `ToeBase` / Rigify `toe` → TOE_PHALANX_PROXIMAL_3 (ball). `Head` → CERVICAL_1 kept:
it is the skull-base joint, the same pivot as the game `head` (only the carrier differs by rig design).

**Date**: 2026-10-25 · **Status**: FINAL (step 1)

---

## 52. CANONICAL DATA FINGERPRINT: CHANGES TO THE CONTRACT DATA FAIL THE SUITE

**Decision** (owner request, 2026-10-25, thread "Character Engine"): `tests/anatomy/test_contract_fingerprint.py`
pins the SHA-256 of `human_adult_206.json`, the frozen `human_adult_206_backup.json` and every table in
`data/anatomy/references/` (anthropometry, biomechanics, osteometry, source_registry), each with the decision
that approved its current state (12, 15, 16, 33, 35, 36). Bytes are hashed after CRLF → LF normalisation, so the
fingerprint is identical on Windows and Linux checkouts. A new or removed reference table also fails.
The fingerprints were taken from the committed state; **no data file was modified**.
**Rule**: a change to any of these files requires the owner's OK and a new numbered entry here; only then are
the hash and the decision reference in the test updated, in the same commit as the data change.
Invariant recorded in `AGENTS.md`. Provenance unaffected (the test checks bytes, not values).

**Date**: 2026-10-25 · **Status**: FINAL

---

## 53. STYLE-SOULS-001: SOULS-LIKE STYLE RULES (STAMINA, I-FRAMES, POISE, SENTINEL)

**Decision** (owner approval, 2026-10-25, decision card on `docs/architecture/STYLE-SOULS-001_SPEC.md`): the first
genre developed is the Souls-like. Rules per the spec: stamina with costs and delayed regeneration, guard break at 0
stamina, dodge roll with i-frames (frames 4–15 of 26), light chains up to 3 and heavies with hyper-armour per weapon
set (unarmed, staff, short blade) through the existing weapon / trauma path, poise and stagger, one deterministic
enemy **Sentinel with the bo**, keyboard only in v1 (gamepad later). All tuning values **PLACEHOLDER**. Same pattern
as Shenmue: Python domain is the truth → JSON → Godot port → parity on 9 reference scenarios; Shenmue fights must stay
identical. Cinematography / animation stay in Blender (owner rule); Godot plays baked clips by state.
Step 1 done: `domain/gameplay/souls.py`, `tests/unit/test_souls.py` (engage range corrected to 1.3 m, within the
staff reach). Steps 2–5 each need owner approval.
Step 2 (2026-10-25, owner "sigamos adelante"): gameplay table `ce-gameplay/3` with `souls_like_rules`; Godot
`ce_souls_combat.gd` replays the 9 reference scenarios identically to Python; Shenmue fights unchanged.
Step 3 (2026-10-29, owner "me gusta tu idea, sigamos adelante"): playable arena in its own files
(`ce_souls_arena.gd`, `souls_arena.tscn`) so the Shenmue arena and the audio branch are not touched; Sentinel
scenarios played through the arena equal Python.
Step 4 (2026-10-29, owner "sigamos adelante"): placeholder clips authored in the domain, baked in Blender 3.6
(`souls_clips.glb`, game-rig bones only, lengths = Python frame data) and played by state in Godot after a
rest-frame retarget; parity Blender ↔ Python ↔ Godot at every key. Blender-first rule kept.
Visual pass (2026-10-30, owner "mejoralo un poco antes de jugar"): block body on the game rig built and skinned in
Blender (`human_game_v1_body.glb`, 56 capsules, envelope radii ESTIMATE) and only consumed by Godot; arena tidy.

**Date**: 2026-10-25 · **Status**: FINAL (values reversible)

---

## 54. FINDING A13 — FOOT LAYOUT REBUILT FROM SOURCED LENGTH AND ATLAS TOPOLOGY

**Finding**: the 26 bones of each foot were a synthetic ramp (tarsals stepping 0.0133 m in −Y, every bone
vertical, toes at y = 0 under the ankle) and every tarsal except the talus, every metatarsal and every proximal
toe phalanx was parented to `TIBIA_*` (strict xfail in `tests/unit/test_extremity_spine_topology.py`).

**Decision** (owner, 2026-10-25 "ok sigamos adelante con tu recomendacion de A13 del pie y
foot_segment_proportions", option (b) "aplicar y ajustar el dummy", confirmed 2026-10-28/29): rebuild the 26 foot
bones per side with `scripts/rebuild_foot_layout.py`: ankle anchor = TIBIA tail (0.039 H), heel → longest toe tip
= 0.152 H and ray span from the foot breadth 0.055 H (Drillis & Contini, PROVEN → DERIVED); atlas topology
(PROVEN): talus ← tibia; calcaneus, navicular ← talus; cuboid ← calcaneus; cuneiforms ← navicular; MT1/2/3 ←
medial / intermediate / lateral cuneiform; MT4/5 ← cuboid; proximal phalanx ← its metatarsal, then proximal →
(intermediate) → distal, hallux medial with two phalanges; foot forward (−Y), sole on z = 0, exact L/R mirror
(left = +X). The split tarsal : metatarsal : phalanx = 3 : 5 : 3 is the **pre-existing PLACEHOLDER** bone-length
ratio, re-arranged only; ray spacing (breadth / 5, ray 3 under the ankle), ankle one tarsal unit in front of the
heel and a linear medial arch are ESTIMATE conventions. `FOOT_SEGMENT_PROPORTIONS` registered as NOT_ACQUIRED in
`references/source_registry.json`. Block dummy: foot capsules (`on_ground`) are lifted by at most their radius so
they never go below z = 0 (ESTIMATE proxy; bones unchanged). Fingerprints updated (Decision 52).
Only the 52 foot bones change; gameplay table regenerated: unchanged (moves resolve bones by name). Geometry
consumers move with the foot: kick contact (`METATARSAL_3_R`) ~0.15 m forward, game rig `calf`/`foot`/`ball`,
mocap rest pose (clips to be re-baked in Blender). Audit: `docs/audit/A13_FOOT_LAYOUT.md`.

**Date**: 2026-10-29 · **Status**: FINAL (topology); proportions PLACEHOLDER / ESTIMATE, source pending

---

## 55. HOLLOW LAYERED CAPSULES AND A PLATEAU BLUNT MODEL FEEDING THE UNCHANGED WOUND ENTRY

**Decision** (owner approval, 2026-10-28 "me gusta el plan propuesto", thread "Diseñar física materialística y
colisiones"): regions with a cavity use a **hollow** layered capsule (skin, fat, muscle, tendon, rib / skull shell at
full thickness, cavity down to the axis; the wall is scaled only if it would leave no cavity). Blunt impacts use a
**plateau crush** model (`domain/physics/blunt.py`): a layer of thickness `t` costs `σ·A·ε·t`, a rigid shell costs its
fracture energy all-or-nothing, air gaps cost nothing. The affected depth becomes `Wound(BLUNT, depth_m=…)` and goes
through the unchanged `assess_wound`; `blunt_impact_to_wound` and `REFERENCE_BLUNT_ENERGY_J` are **not modified** and
the legacy mapping is reported next to the new result for comparison. Provenance: rib fracture energy, crush
stresses and strains **ASSUMED** (tuning), garment thicknesses **ESTIMATE**; nothing PROVEN. The thorax block is a
sphere, so sample 2 stacks the layers on a cylinder along the T12–T1 span (documented limit).
Evidence: `docs/audit/A09_MATERIAL_SAMPLE_2.md`. Tests: `tests/unit/test_blunt_torso.py`.
Open for the wound thread: whether the single legacy constant should be replaced by this model (its call, not ours).

**Date**: 2026-10-29 · **Status**: FINAL (values reversible)

---

## 56. D1 REACTION LIBRARY SCANS IN SUBFRAMES (SCHEMA 6)

**Decision** (owner approval, 2026-10-29 "me gusta sigamos adelante", thread "Debug visual en vivo"): the live
visual debug showed that the 30 fps scan undersamples the blade. Sword_Attack vs Sword_Block at 0.9 m touches the
body at frame 20.6, peaks at 6.9 cm at frame 21.5 and the integer frames only saw 2.6 / 3.4 cm, so wound depth (and
severity) was underestimated, and a blade passing through a body between two frames could be missed. Schema 6:

* the attack is scanned at `SUBSTEPS` = 4 samples per frame (Blender subframes); `frames` holds the sample times and
  every per-sample array follows it; `substeps` is stored on each entry;
* `first_contact` / `first_parry` gain `time` (the first sample of the event); their `frame` is the integer frame
  that shows it, `ceil(time)`, so reactions and Godot keep starting on whole frames (reaction at `frame + 1`);
* `first_contact.penetration_m` (the wound depth) is the **deepest** penetration sampled from `time` until the
  reaction starts (`frame + 1`), not the penetration at the first sample; the depth at `time` is kept in
  `penetration_at_contact_m`. ASSUMED: the blade meets no resistance, so this is an upper bound until offline
  simulation (Decisions 44-45).

Subframes exposed a retarget defect: the bake could store a quaternion key with the opposite sign of the previous
one (same rotation), so the interpolation between them spun the bone (Sword_Heavy_Combo: 5 flips, a 1.5 m blade jump
at frame 14.5 and two false hits). The retarget bake (`build.retarget_mocap`) now keeps each bone's keys sign-continuous.
Whether Godot playback was affected was not tested (correction 2026-11-05; an earlier wording claimed it was). Result: 7 body hits instead of 3 (four were blades passing
through a thigh or arm between two frames), wound depths up to 2x deeper.

Playback re-measurements after contact stay on whole frames. Experiment 001 keeps its own integer scan (separate
record, not changed). Tests: `tests/unit/test_reaction_library.py`; Godot runner checks schema 6.

**Date**: 2026-10-29 · **Status**: FINAL (sampling rate reversible)

---

## 57. CHILD LONG-BONE LENGTHS FROM ADULT REGRESSIONS ARE ESTIMATE, NOT DERIVED

**Finding** (batch tissue export, 2026-10-30): the bone builder sizes the six long bones of every template with the
Trotter / Trotter & Gleser regressions (`references/osteometry.json`) and tagged them `DERIVED_LENGTH`, children
included. Those regressions were fitted on adult skeletons and the repository has no paediatric source, so for the
5 y and 10 y templates "derived" overstated the evidence.

**Decision** (owner, decision card, 2026-10-30: ESTIMATE): `osteometry.length_provenance_for_age` labels a length from
the adult regressions `DERIVED` for adults and `ESTIMATE` below `ADULT_MIN_AGE_YEARS` = 18 or for an unknown age; the
builder tags those bones `ESTIMATE_LENGTH/ESTIMATE_SHAPE`. **No numeric value changes** (same lengths, same meshes);
adult templates keep `DERIVED_LENGTH`. The 18-year cut-off is **ASSUMED** (age of majority, not an epiphyseal-fusion
criterion). A cited paediatric long-bone source would be needed to raise the child lengths above ESTIMATE.
Tests: `tests/unit/test_osteometry.py`; headless check *batch export: tissues mode*.

**Date**: 2026-10-30 · **Status**: FINAL (label only; reversible with a paediatric source)

---

## 58. TARGET EFFECTIVE MASS: TISSUE GETS THE REDUCED-MASS ENERGY, THE REST IS MOMENTUM (OPT-IN)

**Finding** (A14, 2026-10-29): the layer models (`cut.py`, `blunt.py`) spend the striker's whole `½ m_s v²` on
tissue, which assumes an immovable target. In an inelastic contact with a free segment of effective mass `m_t`, only
`½ μ v²` (`μ = m_s m_t / (m_s + m_t)`) deforms tissue; the rest is motion of striker + segment (knockback, head
acceleration). The literature effective mass of a punch splits by method (≈ 2–7 kg impulse-based vs 15–31 kg
force/acceleration); the impulse family is the one consistent with momentum transfer.

**Decision** (owner, 2026-10-30 "implementa todo lo que creas pertinente"): new `domain/physics/collision.py`
(reduced mass, inelastic split, regional target mass = body mass × segment fraction × bracing). `LayeredBody` takes
an optional `target_mass_kg`; with it, the unchanged layer models receive the deformation energy and
`StrikeResult.collision` reports deformation / momentum / segment speed. **Default off**: every existing result and
hash (samples 1 and 2, A10 tables) is unchanged. `scripts/gameplay_vs_layered.py --reduced-mass` compares the
gameplay table with it. Provenance: physics DERIVED; segment fractions ESTIMATE (de Leva 1996, recalled, not
verified in the repository; verified and SOURCED since the Decision 59 amendment); striker masses in the comparison script ESTIMATE (punch 2.9 kg from secondary
summaries of Walilko et al. 2005; kicks and throw from segment fractions, no sourced kick value). Evidence:
`docs/audit/A14_EFFECTIVE_MASS.md`. Tests: `tests/unit/test_collision.py`.
Open: make it the default (changes every hash), feed `momentum_j` / `target_speed_m_s` to a knockdown or concussion
model, and verify the fractions and the striker masses against full texts.

**Amendment** (2026-10-30, A15): `domain/physics/strike_model.py` adds a force-based fracture criterion on top of
`collision.py`: peak force `F = v·√(k·μ)` against per-region force ranges (with a fracture probability), the skull also
by 22–24 J on the deformation energy, and wound depth capped by the peak deflection `F/k`. It reuses this decision's
reduced mass and target-mass table (no second table), is additive and opt-in, and leaves `blunt.py`, `body_strike.py`
and every earlier hash unchanged. Provenance: thorax stiffness, skull energy and a few force ranges SOURCED (weakly);
the rest ASSUMED. Replacing the 400 J mapping of the gameplay table is **not** decided here; it belongs to the wounds
thread. Evidence: `docs/audit/A15_STRIKE_MODEL.md`. Tests: `tests/unit/test_strike_model.py`.

**Date**: 2026-10-30 · **Status**: FINAL (opt-in; values reversible)

---

## 59. HEAD KINEMATICS, CONCUSSION PROBABILITY AND STAGGER FROM THE KNOCK-BACK (ADDITIVE, OPT-IN)

**Decision** (owner, 2026-10-30 "arranquemos"): new `domain/physics/head_kinematics.py` turns the motion part of a
blow (Decision 58) into head linear acceleration `F_peak / M_head`, rotational acceleration `F_peak · d / I_head`,
concussion probability from the Rowson et al. 2012 rotational-acceleration table (interpolated; football data), and a
stagger level from the impulse `μ·v` against `P_STEP` (25 N·s ASSUMED; 1.3 × for several steps after Batcir 2020;
2 × for a fall, ASSUMED). It replaces nothing: wounds, `strike_model.py`, the gameplay table and every earlier hash
are unchanged. Provenance: Walilko 2005, Rowson 2012, Sturnieks 2013, Batcir 2020 SOURCED (pages read, full texts not
in the repository); lever arms, head inertia, table tails and stagger thresholds ASSUMED. Acceptance against
Walilko's Olympic punches: force +15 %, linear acceleration × 1.33, rotational × 1.11, probability 0.77.
Evidence: `docs/audit/A16_HEAD_KINEMATICS_KNOCKDOWN.md`. Tests: `tests/unit/test_head_kinematics.py`.
Open: hook-type blows saturate at 0.99 (lever arm ASSUMED); rotational velocity; young-adult balance data.

**Amendment** (2026-10-31, source verification `docs/audit/VERIFICACION_FUENTES_A14_A16.es.md`, owner OK): provenance
corrected, **no number changed**. The ten segment fractions of `collision.py` (Decision 58) are SOURCED (de Leva 1996,
Table 4, males; `SEGMENT_MASS_PROVENANCE` = PROVEN); NECK repeating the head+neck 6.94 % is documented as intentional
(sum 106.94 %). `P_STEP` keeps 25 N·s ASSUMED for a young fighter; the older-adult reference is 0.40 s × F ≈ 18–20 N·s
antero-posterior, 28 N·s lateral (Sturnieks 2013). `MULTI_STEP_RATIO` 1.3 is ASSUMED (Batcir 2020 compares platform
levels, not force or impulse). Rowson 2012 logistic α = −12.531, β = 0.002 (rounded) recorded; the table stays the
implementation (a test checks the unrounded β reproduces it). A15 thigh force range ASSUMED (Kennedy 2004 gives
bending moments, 395 N·m at 50 % risk); Delye year 2007 unconfirmed.

**Date**: 2026-10-30 · **Status**: FINAL (opt-in; values reversible)

---

## 60. PER-MOVE STRIKER RECORDS AND HEAD-IMPACT SENSITIVITY (ADDITIVE, OPT-IN)

**Decision** (owner, 2026-10-31 "continua"): new `domain/physics/move_strikers.py` gives every gameplay move an
effective mass, speed and head lever arm as low / nominal / high with per-field provenance (SOURCED / ESTIMATE /
ASSUMED) and flags, without bending numbers, the moves whose nominal ½ m v² is more than 25 % away from the table
`energy_j`: front_kick (+105 %), crescent_kick (+40 %), sweep (+119 %), shoulder_throw (+181 %). `scripts/
head_sensitivity.py` shows concussion probability over lever arm 0.03–0.10 m × striker low / nominal / high: every
head-hitting move spans ≈ 0.05–0.99, so the concussion output is dominated by the unsourced lever arm. It replaces
nothing: `Striker.from_move`, the hook lever arm (0.08 m), the gameplay table and every earlier hash are unchanged.
Evidence: `docs/audit/A17_MOVE_STRIKERS.md`. Tests: `tests/unit/test_move_strikers.py`.

**Date**: 2026-10-31 · **Status**: FINAL (opt-in; values reversible)

---

## 61. ASSET MANIFEST VALIDATOR (F0 IMPLEMENTED; MANIFEST CONTRACT PROPOSED, PENDING OWNER APPROVAL)

**Decision** (owner, 2026-11-04 "sigamos adelante, corrijamos"): phase F0 of
`docs/architecture/ASSET_FITTING_PROPOSAL.md` is implemented in pure domain code:
`domain/assets/manifest.py` (`validate_manifest`, `verify_sha256`). It rejects a manifest whose licence, author or
origin was not read (Decision 46), whose `sha256` is missing or malformed, whose `canonical_bone` is not among
the 208 canonical nodes for the declared side, whose rigid part has fewer than 3 non-collinear anchors, or whose
muscle attachments disagree with `MUSCLES`; it accepts a synthetic example. The **manifest contract itself is
NOT approved** (proposal §8.1): this entry records the implementation only. The §5 tolerances are kept as
constants with provenance ESTIMATE (proposed values) or UNKNOWN (pending); nothing applies them yet. Landmark
names are not checked against a closed list until one exists (§8.4). `assets/anatomy/manifests/` (empty of
assets) stays outside the canonical fingerprint (Decision 52). `assets/anatomy/meshes/README.md` now states that
`_fit_asset` does not mirror the opposite side (fix planned in F2). No canonical data, contract, backend or
addon code changed; no asset was downloaded.
Tests: `tests/unit/test_asset_manifest.py`.

**Date**: 2026-11-04 · **Status**: FINAL: contract in force with adjustments by Decision 90 (owner, 2026-12-03)

---

## 62. BODYPARTS3D 4.0 FOR INTERNAL USE ONLY; PUBLICATION LICENCE PENDING

**Decision** (owner, 2026-11-04, card "Uso interno; decidir antes de publicar"): BodyParts3D 4.0 (PART-OF tree,
99 % polygon reduction; `partof_BP3D_4.0_obj_99.zip`, SHA-256
`9fbc713fffeee924a5a657d9813d84d7eb957bded63adb854931dd5e3eb61c97`) is used **internally only**. The licensor's
page (https://dbarchive.biosciencedbc.jp/en/bodyparts3d/lic.html and README_e.html, updated 2025/02/27) states
CC BY 4.0, but the header of every one of the 1258 OBJ files (2013) states CC BY-SA 2.1 Japan. Until the owner
decides or consults the licensor: (1) no published or sold product includes geometry derived from it; (2) asset
manifests record the **more restrictive** licence (`CC BY-SA 2.1 JP`) with a note about the discrepancy;
(3) the downloaded files stay outside the repo (`C:\DEV\Assets\BodyParts3D_4.0\`, download record with hashes
there) and no OBJ or derived mesh is committed. Attribution to keep:
"BodyParts3D, © The Database Center for Life Science licensed under CC Attribution 4.0 International" (and the
BY-SA 2.1 JP wording while the discrepancy stands). The bone-name mapping (names and FMA/BP3D IDs only, no
geometry) is `docs/audit/A18_BP3D_BONE_MAPPING.md` / `.json`: 199 of 206 canonical bones have a mesh (197 1:1,
sternum = 3 elements, hyoid = 2 identical files); ossicles ×6 and coccyx are missing. No canonical data,
contract, addon or backend changed.

**Date**: 2026-11-04 · **Status**: SUPERSEDED by Decision 76 (2026-11-05)

---

## 63. F1 LANDMARK REGISTRATION IMPLEMENTED; F2 FEMUR FIT MEASURED (TOLERANCES PENDING)

**Decision** (owner, 2026-11-04, card "F2: fémur en Blender 3.6", anchors = femoral head centre + medial and
lateral epicondyles): `domain/assets/registration.py` adds similarity registration by landmarks (Horn 1987
quaternion rotation, always proper; Umeyama 1991 uniform scale; per-anchor residuals and RMS; nearly collinear
anchors rejected; with >= 4 non-coplanar anchors a fit that needs a reflection is rejected; least-squares sphere
fit). `runtime/blender/ce_f2_femur_fit.py` (Blender 3.6.23 headless, driven by `scripts/f2_femur_fit.py`) fits the
BodyParts3D left femur FJ3259 (internal use, Decision 62; no mesh in the repo) onto `FEMUR_L` of the 1.80 m
skeleton. Measured (`docs/audit/A19_F2_FEMUR_FIT.md` / `.json`): (a) canonical joints moved = 0 (fingerprint
unchanged); (b) fitted length 0.4735 m vs Trotter 0.4983 m = −4.97 % (along-axis stretch ×1.052 not applied);
(c) roll defined (anchor spread ratio 0.171); (d) mirror x → −x with reversed winding gives positive volume
(+521.4 cm³) and matches the real right femur FJ3365 with mean 1.91 mm / max 15.1 mm; (e) anchor RMS 2.31 mm left
(1.32 mm right), so the proposed 2 mm (ESTIMATE) is **not** met on the left. Epicondyle targets are derived from
the asset (no measured canonical epicondyles), ESTIMATE. No tolerance is fixed; no canonical data, contract,
manifest, addon or backend changed.
Tests: `tests/unit/test_asset_registration.py`.

**Date**: 2026-11-04 · **Status**: F1 implemented, F2 measured; tolerances PENDING (owner)

---

## 64. F2 EXTENDED TO THE LONG BONES (BODYPARTS3D, L + R): MEASURED, TOLERANCES PENDING

**Decision** (owner, 2026-11-04, card "Extender a huesos largos"): the F2 fit of Decision 63 is generalised to FEMUR,
TIBIA, FIBULA, HUMERUS, RADIUS and ULNA, left and right (12 bone-sides), with no duplicated code: new pure-domain
`domain/assets/long_bone_fit.py` (per-bone anchor rules, ESTIMATE; right side by mirroring the left rule; canonical
targets with head / tail read-only and lateral / roll targets derived from the asset), used by
`runtime/blender/ce_f2_femur_fit.py` (`--bones`) and `scripts/f2_femur_fit.py`. The femur reproduces A19 within
3.5e-4 mm. Measured (`docs/audit/A20_F2_LONG_BONES_FIT.md` / `.json`): canonical joints moved = 0; all 12 fitted,
none failed; anchor RMS 0.05–3.99 mm (median 2.60; 5/12 within the proposed 2 mm ESTIMATE); length along the
canonical axis vs Trotter −8.8 % … +12.6 % (0/12 within the proposed 1 %; not Trotter's measuring definition);
mirror with reversed winding correct for all six (volume sign), mean 1.1–2.0 mm / p95 3.4–5.9 mm vs the real right
bones. Findings recorded, not fixed: canonical FIBULA lies 0.0333 m in front of the tibia on the knee → ankle
segment (anatomically lateral / posterior, head below the knee), fibula roll weakly defined, tibial torsion
(3–4.6° between the two pairs), ulna proximal centroid includes the olecranon. Anchor names are proposals, not
added to the landmark list. No tolerance fixed; no canonical data, contract, manifest, addon or backend changed.
Tests: `tests/unit/test_long_bone_fit.py`.

**Date**: 2026-11-04 · **Status**: measured; tolerances PENDING (owner)

---

## 65. FINDING A21 — FIBULA LATERAL TO THE TIBIA

**Finding** (A20, finding 1): in the anatomical position the fibula is lateral (and slightly posterior) to the tibia;
the canonical data placed `FIBULA_L/R` on the tibia's knee → ankle segment, 0.0333 m in front of it (y −0.0333) at
the same x.

**Decision** (owner, 2026-11-04, card "Sí, A21 del peroné"; canonical data change authorised for this only):
`scripts/fix_fibula_layout.py` (method of A11 / Decision 36) keeps the fibula's z (0.487 / 0.0702), length and parent
and the tibia unchanged, and moves the pre-existing PLACEHOLDER offset 0.0333 m from −Y to lateral X (left +X,
right −X). No posterior component is added (no source). `FIBULA_INTEROSSEOUS_OFFSET` registered as NOT_ACQUIRED
in `source_registry.json`. Only FIBULA_L/R changed; nothing hangs from them. Fingerprints updated
(`human_adult_206.json` → `59b1cce8…dd80`, `source_registry.json` → `5a730948…774d`). No behaviour change: gameplay
table in sync, game rig / block body / sockets / IK unchanged (Blender 40/40, IK rest deviation 11.8 mm; Godot
60/60); the PERONEUS_GROUP tissue proxy moves with the fibula (visual). F2 per-bone metrics are identical to A20
(a per-bone fit cannot see a translation). Against BodyParts3D (evidence, not a source) the tibia → fibula
relationship goes from ≈ 63 mm off to ≈ 28 mm off (the posterior part is pending). Audit:
`docs/audit/A21_FIBULA_LAYOUT.md`. Tests: `tests/unit/test_fibula_layout.py`.

**Date**: 2026-11-04 · **Status**: FINAL (topology); offset PLACEHOLDER, source pending

---

## 66. F2 BY REGIONS: WHOLE SKELETON VS BODYPARTS3D MEASURED (TOLERANCES PENDING)

**Decision** (owner, 2026-11-04, front 1 "caderas y huesos bien definidos"): new pure-domain
`domain/assets/skeleton_regions.py` and `runtime/blender/ce_f2_regions_fit.py` (`scripts/f2_femur_fit.py --regions`,
reusing F1 registration, the A20 rules and the F2 Blender helpers) compare the whole BodyParts3D skeleton (internal
use, Decision 62) with the canonical one: one global similarity on the 8 measured limb joint centres (hip, knee,
shoulder, elbow; RMS 42.4 mm: shoulder 68, elbow 40, hip 26, knee 19 mm), then every bone against its canonical
segment, per region (pelvis, spine, thorax, shoulder girdle, arm, hand, leg, foot, skull), plus the mirror of 83
bilateral pairs (mean 0.38–2.43 mm). 199/206 measured; not fitted: COCCYX (proxy) and the 6 ossicles (absent in
BP3D). Canonical joints moved = 0. Findings recorded, **not corrected**: canonical hip-centre width 133 mm vs
180 mm in BP3D (scaled); spine as straight vertical stubs without curvature; ribs as horizontal stubs; scapula on
the shoulder joint (~10 cm lateral) and shoulders too wide; skull bones as vertical stubs. Measured pelvic landmarks
(ASIS, PSIS, pubic symphysis, acetabular centre) proposed with cited sources (Gray's Anatomy 41st ed.; Wu et al.
2002 ISB; Harrington et al. 2007; Bell et al. 1990) in `docs/architecture/PELVIS_LANDMARKS_PROPOSAL.md`, not applied.
Audit: `docs/audit/A22_SKELETON_REGIONS_FIT.md` / `.json`. Tests: `tests/unit/test_skeleton_regions.py`. No
tolerance fixed; no canonical data, contract, manifest, addon or backend changed.

**Date**: 2026-11-04 · **Status**: measured; tolerances PENDING (owner)

---

## 67. FINDING A23 — HIP JOINT CENTRES 180.2 MM APART (VARIANT A, ESTIMATE)

**Finding** (A22): the canonical hip joint centres (`FEMUR_L/R.head`) were 133.2 mm apart; BodyParts3D (scaled)
gives 180.8 mm, and the canonical 133 mm is 0.50 of the inter-ASIS width against 0.67 in BodyParts3D.

**Decision** (owner, 2026-11-04 16:55, card "Aplicar variante A"; canonical data change authorised for this only):
`scripts/fix_hip_centres.py` moves only `FEMUR_L/R.head` x to ±0.0901 m (spacing 180.2 mm). y / z of the heads,
the knees and every other bone are unchanged, so the femur becomes oblique 3.22° and 0.66 mm longer. Value
ESTIMATE: BodyParts3D ratio 0.674 × inter-ASIS 267.4 mm (one subject, internal use, Decision 62); Wu et al. 2002
ISB pelvic frame as geometric contrast; ANSUR II (public release, US Army) as plausibility control; ±10 mm (1 SD).
`HIP_JOINT_CENTRE_SPACING` registered in `source_registry.json` (sourced regression pending). Fingerprints
updated (`human_adult_206.json` → `c2d6341a…e7ca`, `source_registry.json` → `be8f1f96…1ae1`). Re-generated:
`souls_clips.json` / `.glb` (thigh / calf directions only), `human_game_v1_body.glb`, `skeleton_serialized.json`.
**No gameplay change:** gameplay table in sync and every Godot replay identical (Blender 40/40, Godot 60/60, IK rest
deviation 11.8 mm). Block dummy thigh capsules tilt; pelvis unchanged. Re-measured: A22 hip residual 26.2 → 11.6
mm, global RMS 42.4 → 40.8 mm; A20 femur length vs Trotter −4.97 → −4.82 %. Audit `docs/audit/A23_HIP_CENTRES.md`.
Tests: `tests/unit/test_hip_centres.py`.

**Date**: 2026-11-04 · **Status**: FINAL (owner); value ESTIMATE, sourced regression pending

---

## 68. FINDING A24 — SHOULDER GIRDLE: SHOULDER CENTRES 406.8 MM APART, CLAVICLE SC → AC, SCAPULA AC → AI

**Finding** (A22): the canonical shoulder joint centres (`HUMERUS_L/R.head`) were 466.2 mm apart, i.e. the
biacromial breadth (Drillis & Contini 0.259 H) used as the gleno-humeral spacing; `CLAVICLE_*` and `SCAPULA_*` were
short stubs on the shoulder joint (A22 shoulder residual 68 mm, girdle bones ~10 cm off).

**Decision** (owner, 2026-11-04: "todos los contratos y todo lo que sea necesario", then "elijo A"):
`scripts/fix_shoulder_girdle.py` (variant A) moves `HUMERUS_L/R.head` x to ±0.2034 m (spacing 406.8 mm = ANSUR II
biacromial 421.1 ± 16.8 mm, men 1.75–1.85 m, × BodyParts3D GH / acromion ratio 0.966; ESTIMATE) and places
`CLAVICLE_*` (SC → AC) and `SCAPULA_*` (AC → inferior angle) from BodyParts3D offsets × 1.0358 with the ISB landmarks
of Wu et al. 2005 (ESTIMATE). Elbows, forearms, hands and the hierarchy are unchanged; the humerus tilts 5.37°.
`SHOULDER_JOINT_CENTRE_SPACING` and `SHOULDER_GIRDLE_LANDMARKS` registered in `source_registry.json`. Fingerprints
updated (`human_adult_206.json` → `823c5241…4209`, `source_registry.json` → `96a7b9a6…f5ffa3`).
`domain/anatomy/pose/tpose.py`: the T / A pose now removes the humerus's rest abduction and straightens the elbow
(identical result for a vertical humerus); two tests aligned with the T-pose's 1 µm rounding. The addon is
unchanged (a pole-angle refinement was tried, did not help, and was reverted). No gameplay change: table in sync,
every Godot replay identical (Blender 40/40, IK rest deviation 13.6 mm; Godot 60/60). Re-measured A22: global RMS
40.8 → 29.7 mm, shoulder residual 67 → 40 mm, girdle region 107.8 → 27.9 mm. The clavicle re-parent to `STERNUM` is
a separate topology step. Audit `docs/audit/A24_SHOULDER_GIRDLE.md`. Tests: `tests/unit/test_shoulder_girdle.py`.

**Date**: 2026-11-04 · **Status**: FINAL (owner); values ESTIMATE; topology step pending

---

## 69. A25 — PROXY GEOMETRY FOR ANATOMY MISSING FROM BODYPARTS3D

**Decision** (owner, 2026-11-04: "lo que nos falta, ¿lo podés modelar?", coordinated scope): new pure-domain
`domain/assets/proxies.py` and `scripts/build_anatomy_proxies.py` generate 33 labelled PROXY pieces into
`assets/anatomy/proxies/` (OBJ + asset manifest each, INDEX.json):

* latissimus dorsi, rectus abdominis, tibialis anterior and peroneus group (L/R): spindles from the `MUSCLES`
  catalogue, **ESTIMATE**;
* knee ACL / PCL / MCL / LCL, ankle ATFL / deltoid, and shoulder coracoclavicular / coracoacromial / glenohumeral
  ligaments (L/R): bands on canonical bone points with **PLACEHOLDER** offsets and radii (the knee half-width is
  ESTIMATE from A20);
* coccyx and ear ossicles: ellipsoids on their canonical segments, **PLACEHOLDER**.

All are absent from BodyParts3D (A18, IS-A tree). The manifest layer list gains `ligament` (manifest contract still
PROPOSED, Decision 61). Deterministic and in sync with a test. The canonical data, fingerprints and rig are only read.
Audit `docs/audit/A25_ANATOMY_PROXIES.md`. Tests: `tests/unit/test_anatomy_proxies.py`.

**Date**: 2026-11-04 · **Status**: FINAL (proxies; every value ESTIMATE / PLACEHOLDER, replaceable by sourced meshes)

---

## 70. CLAVICLE HANGS FROM THE STERNUM (STERNOCLAVICULAR JOINT)

**Decision** (owner, 2026-11-04 21:08, card "Ambas, columna con curva BP3D"): `scripts/fix_clavicle_parent.py` changes
the parent of `CLAVICLE_L/R` from `ROOT_SKELETON` to `STERNUM`. The clavicle's only bony joint with the axial
skeleton is the sternoclavicular joint (PROVEN topology), and since A24 the clavicle head is the SC point. Positions
are unchanged; 208 nodes, single root and acyclic hierarchy are kept. Measured before applying
(`docs/architecture/CLAVICLE_REPARENT_PROPOSAL.md`): gameplay table and clips in sync, Blender 40/40, Godot 60/60
with every replay identical. Only the production rig's shoulders now follow the thorax (breathing, spine posing);
CE-GAME-v1 already hung `clavicle_*` from `spine_03`. Fingerprint of `human_adult_206.json` → `83025e87…c5a9`.
Tests: `tests/unit/test_shoulder_girdle.py`.

**Date**: 2026-11-04 · **Status**: FINAL

---

## 71. A26 — SPINE SAGITTAL CURVES FROM BODYPARTS3D (VARIANT A, ESTIMATE)

**Decision** (owner, 2026-11-04 21:08, card "Ambas, columna con curva BP3D"): `scripts/fix_spine_curve.py` keeps x and z
of `CERVICAL_1` … `LUMBAR_5` and gives each vertebra the antero-posterior offset of its BodyParts3D namesake (body
centroid vs the C1 → sacrum line, ×1.0269), heads and tails as neighbour means. Peaks: C6 −8.1 mm, T6 +30.6 mm, L3 −27.8
mm. Shape descriptor: cervical lordosis 24.5°, thoracic kyphosis 42.2°, lumbar lordosis 24.3°, angles between centroid
tangents, **not Cobb angles**. Qualitative pattern cited from Pró, *Anatomía Clínica*, ch. 2, pp. 86–88 (no degrees).
`SPINE_SAGITTAL_CURVE` registered (ESTIMATE, Cobb reference pending). Sacrum, coccyx, ribs, sternum and skull are
unchanged. Finding recorded, not corrected: the canonical cervical spine is only 30 mm tall. Measured before
committing: gameplay table in sync, every Godot replay identical (60/60), Blender 40/40 with IK rest deviation 13.6 mm
and T-pose PASS; clips and game body re-baked (spine-chain directions only). A22 spine median 87.3 → 79.1 mm, axis
angle 34.3° → 24.2°. Fingerprints updated. Audit `docs/audit/A26_SPINE_CURVE.md`. Tests: `tests/unit/test_spine_curve.py`.

**Date**: 2026-11-04 · **Status**: FINAL (owner); values ESTIMATE

---

## 72. A27 — VERTEBRAL HEIGHTS FROM BODYPARTS3D (VARIANT B, ESTIMATE)

**Finding**: with BodyParts3D mapped to the stature, C1 was 73 mm too low and T4–L5 up to 164 mm too high (C7 / T1
agree); ANSUR II iliocristale (1.091 m) agrees with BP3D L4 (1.087 m), not with the canonical L4 (1.22 m).

**Decision** (owner, 2026-11-05 01:38, card "B y luego tórax, con Busscher"): `scripts/fix_spine_heights.py` gives C1–L5
and the sacrum the z of their BodyParts3D namesakes (stature map ×1.0468, hip shift fading to +23.3 mm at the sacrum,
ESTIMATE), and hangs the coccyx from the new sacrum tail (DERIVED). C1–C7 30 → 112 mm, T1–T12 146 → 306 mm. Stature,
hips, shoulders, sternum, ribs and skull are unchanged; x and the Decision 71 curve are kept. `SPINE_VERTEBRAL_HEIGHTS`
registered. Contrast only (licence **CC BY-NC, non-commercial**; not a source of canonical values): Busscher et al.
2010, *Eur Spine J* 19:1104, PMC2900026: C3→L5 569.4 ± 17.7 mm vs 539.6 mm now (362 mm before); end-plate angles 20.1 /
34.5 / 29.2° vs our centroid tangents 24.5 / 42.2 / 24.3° (different definitions), all within 1 SD. Measured before
committing: gameplay table in sync, every Godot replay identical (60/60), Blender 40/40 (IK rest 13.6 mm, T-pose PASS),
clip timings unchanged, `strike_physics.json` unchanged; layered-body thorax energy −0.27 % (opt-in) and a strike at
the neck now lands on the neck. A22 spine median 79.1 → 16.8 mm. Fingerprints updated. Audit
`docs/audit/A27_SPINE_HEIGHTS.md`. Tests: `tests/unit/test_spine_heights.py`.

**Date**: 2026-11-05 · **Status**: FINAL (owner); values ESTIMATE

---

## 73. A28 — THORAX: STERNUM TO THE XIPHOID, RIBS FROM THEIR VERTEBRA (VARIANT A, ESTIMATE)

**Decision** (owner, 2026-11-05 01:38, card "B y luego tórax, con Busscher"): `scripts/fix_thorax.py` keeps the `STERNUM`
head (so the SC joint, clavicle and shoulders of A24 stay) and moves its tail to the xiphoid tip (47 → 183 mm); the 24
ribs run from their costovertebral end to their free / costochondral end, relative to their own thoracic vertebra, from
BodyParts3D ×1.0468 (one subject, ESTIMATE; chords 85–223 mm, descending forward). Rib 12 uses its own tip rule (farthest
vertex from the head, 86 mm), checked within 3 mm against ribs 10 and 11. `THORAX_GEOMETRY` registered. Measured
before committing, with the Decision 72 spine applied: gameplay table in sync, every Godot replay identical (60/60),
Blender 40/40 (IK rest 13.6 mm, T-pose PASS), clips unchanged, proxies regenerated. A22 thorax median 123.2 → 31.8 mm, axis
angle 38.2° → 5.1°, sternum 74.7 → 4.8 mm. Fingerprints updated. Audit `docs/audit/A28_THORAX.md`. Tests:
`tests/unit/test_thorax.py`.

**Date**: 2026-11-05 · **Status**: FINAL (owner); values ESTIMATE

---

## 74. A30 — SKULL BONES AT THEIR BODYPARTS3D POSITIONS (VARIANT A WITHOUT MANDIBLE, ESTIMATE)

**Decision** (owner, 2026-11-05 02:14, card "Cráneo y ratios de cabeza"): `scripts/fix_skull_positions.py` moves 22 skull
bones (with the hyoid) to their BodyParts3D centroids, keeping length and direction (one subject, ESTIMATE; mirror-averaged,
midline x = 0). `FRONTAL` tail stays at the 1.80 m vertex (the bone becomes 98 mm long). `MANDIBLE` is not moved: its head stays at
the chin (0.87 H, PROVEN) and game jaw pivot; moving the pivot to the TMJ is a separate step. Measured before committing:
gameplay table in sync, every Godot replay identical (60/60), Blender 40/40 (IK rest 13.6 mm, T-pose PASS, vertex 1.800 m),
only `head` clip directions change. The Godot joint-height check reads 1.733 m (was 1.767; it measures joint heads, and `FRONTAL`
head is lower) and the game GLB 1.666 m (was 1.650). `eye_*` goes from 1.650 to about 1.667 m (PROVEN 1.685 m). A22 skull median
50.0 → 6.4 mm. `SKULL_BONE_POSITIONS` registered, fingerprints updated. Audit `docs/audit/A30_SKULL.md`.
Tests: `tests/unit/test_skull_positions.py`.

**Date**: 2026-11-05 · **Status**: FINAL (owner); values ESTIMATE

---

## 75. A31 — HEAD WIDTH AND DEPTH RATIOS FROM ANSUR II

**Decision** (owner, 2026-11-05 02:14, card "Cráneo y ratios de cabeza"): `scripts/fix_head_ratios.py` replaces two ASSUMPTION
values in `references/anthropometry.json`: `head_width_ratio` 0.08 → 0.0862 (head breadth 154.6 ± 5.6 mm) and `head_depth_ratio`
0.07 → 0.1121 (head length 201.0 ± 6.6 mm), from ANSUR II men 1.75–1.85 m (n = 1814; ranges p5–p95), provenance DERIVED, source
`ANSUR_II_2012` (registered; US Army population, cleared for unlimited public release). No code or runtime reads these two keys
today, so nothing changes at runtime: gameplay table in sync, every Godot replay identical (60/60), Blender 40/40, clips unchanged.
Fingerprints of `anthropometry.json` and `source_registry.json` updated. Audit `docs/audit/A31_HEAD_RATIOS.md`. Tests:
`tests/unit/test_head_ratios.py`.

**Date**: 2026-11-05 · **Status**: FINAL

---

## 76. BODYPARTS3D PUBLISHED UNDER CC BY 4.0 WITH ATTRIBUTION (CLOSES DECISION 62)

**Decision** (owner, 2026-11-05: repository public on purpose, "para que cualquiera pueda usarlo"; CC BY 4.0 closure
instructed through the project coordinator's brief the same day): Decision 62's internal-use restriction ends. Values
derived from BodyParts3D 4.0 may be published under **CC BY 4.0** with the attribution "BodyParts3D, © The Database Center
for Life Science licensed under CC Attribution 4.0 International", the licence link and a statement of the changes, all in
`NOTICE`. Basis: the licensor's licence page (https://dbarchive.biosciencedbc.jp/en/bodyparts3d/lic.html, last updated
2025/02/27, read again 2026-11-05) states CC BY 4.0.

**Residual risk, disclosed:** the headers of the 2013 OBJ files state CC BY-SA 2.1 Japan, and the licensor's page does not
mention them. The current page is followed and `NOTICE` discloses the discrepancy; the licensor was not consulted and this
is not legal advice. Asset manifests record CC BY 4.0, with a note on the OBJ headers.

**What stays:** OBJ files and derived meshes stay out of the repository (Decision 46). Busscher et al. 2010 (CC BY-NC) stays
a cited contrast, the source of no canonical value. **Not rewritten:** dated audits, proposals, `scripts/fix_*.py` and the pending
notes in `source_registry.json` keep "internal use" as written at the time; this Decision and `NOTICE` take precedence. No
canonical data or fingerprint changed. `LICENSE` and `pyproject.toml` were not changed: their terms are the owner's
decision. Test: `tests/unit/test_notice.py`.

**Date**: 2026-11-05 · **Status**: FINAL

---

## 77. PROJECT CODE UNDER THE MIT LICENSE

**Decision** (owner, 2026-11-05 03:25, card "MIT en inglés"): `LICENSE` becomes the standard MIT text in English, copyright
Mariano Martin Galli, 2026, with no personal identifiers. It replaces the Spanish MIT-like text, which GitHub reported as
"Other". `pyproject.toml` moves from "Proprietary" to MIT, with the matching classifier. MIT covers the project's own code;
it does not relicense third-party material: BodyParts3D-derived values keep CC BY 4.0 with attribution (Decision 76), and ANSUR II
and Busscher et al. 2010 are cited under their own terms (`NOTICE`). Earlier copies keep the terms they were published under.

**Not done, still the owner's decision:** the previous `LICENSE` text with a personal identifier stays in the git history and on
`main` until the merge. No history was rewritten and nothing was force-pushed. Test: `tests/unit/test_notice.py`. No canonical
data, fingerprint, gameplay or runtime change.

**Date**: 2026-11-05 · **Status**: FINAL

---

## 78. A32 — JAW PIVOT AT THE TEMPOROMANDIBULAR JOINT

**Decision** (owner, 2026-11-05 17:50, card "Aplicar A, apertura en 25°"): `scripts/fix_jaw_atm.py` moves `MANDIBLE` head from
the chin to the midline point of the condylar axis (0, −0.0168, 1.6539), ESTIMATE from BodyParts3D `FJ3289` (one subject). Its
tail becomes the chin (0, −0.0914, 1.566): z PROVEN at 0.87 H (Drillis & Contini 1966), y ESTIMATE. 208 nodes and CE-GAME-v1 (66
bones) unchanged; the rig code needs no change, because `jaw` already runs from `MANDIBLE` head to tail. `JAW_OPEN_MAX_DEG` stays at 25°,
ASSUMED; condylar translation is not modelled. Gameplay table in sync, every Godot replay identical (60/60), Blender 40/40, clips
unchanged; A22 mandible 64.7 → 8.3 mm, global RMS unchanged. Fingerprints of `human_adult_206.json` and `source_registry.json`
updated. Audit `docs/audit/A32_JAW_ATM.md`; proposal `docs/architecture/JAW_ATM_PROPOSAL.md`. Tests: `tests/unit/test_jaw_atm.py`.

**Date**: 2026-11-05 · **Status**: FINAL (values ESTIMATE, chin height PROVEN)

---

## 79. PHYSICS RESULTS REGENERATED ON THE CONSOLIDATED ANATOMY

**Finding** (2026-11-05, owner: "hace lo que creas necesario"): the physics commits (Decisions 49, 55, 58–60) were already on
`main`; the anatomy of Decisions 72–78 changed `human_adult_206.json` under them. No physics code needed adapting: 206 bones
with the same names, the same 17 block segments and weight bones, the same tissue profiles and gameplay table. Measured on
`1af5282`: **unchanged** A10 appendix, A14 reduced-mass table, A15 (87 higher, 0 lower, table identical), A16 move table, A17
sensitivity. **Moved**: A10 hashes (sabre `286ab4a0…` → `eb8de081…`, club `60ffb62f…` → `132f8a1f…`): head row +0.1 mm with the
sabre, and the neck rows now land on the neck instead of the thorax block (sabre: 58.2 mm to bone, serious; club: through, 60 mm,
fracture, moderate). Sample 2 hashes (`e75bfcc7…` → `7203602b…`, `acab4965…` → `024f3b42…`): the spine axis and the cloth positions
changed; every reported depth, severity and fracture is the same. **Assumption made false, corrected in the text**: the thorax
block is no longer described as a sphere with T12–T1 at 0.146 m; that span is 0.306 m. A09 and A10 updated. Docs and a docstring
only; no result is computed differently.

**Date**: 2026-11-05 · **Status**: FINAL

---

## 80. A33 — BONE FRAGMENTS OF A FRACTURED BLOW (ADDITIVE, OPT-IN)

**Decision** (owner, 2026-11-05: bone hits should look like glass breaking, in fragments; "sigamos adelante"): new
`domain/physics/fracture_event.py` turns a fractured `StrikeOutcome` into fragments per region pattern (skull `spiderweb`, thorax
`transverse_ribs`, long bones `butterfly`, the rest `small_pieces`): at most 24, with masses that add up to the mobilised patch, and
10 % of the excess energy as kinetic energy. JSON schema `ce-fracture/1` is the contract with the Blender and Godot threads. It
replaces nothing: wounds, `strike_model.py`, the gameplay table and every earlier result are unchanged. Provenance: bone density from the
catalog; every other constant ASSUMED, with its range in the audit. No published fragment data was used (Mott / Grady only frame the
power-law form). Evidence: `docs/audit/A33_FRACTURE_EVENT.md`. Tests: `tests/unit/test_fracture_event.py`.

**Amendment** (2026-11-05, bug reported by the Godot thread): `strike_fracture` raised `StopIteration` on the abdomen, the only one of
the 17 segments with no bone shell. It now returns `fractured: false`, `reason: "no_bone_layer"` and no fragments; no shell is invented.
The schema gains one key, `reason` (`null`, `shell_held` or `no_bone_layer`), still `ce-fracture/1`. `strike_model.py` is unchanged, so it
can still report a fracture there from its lumbar force range (ASSUMED; noted in A15). No number moves.

**Date**: 2026-11-05 · **Status**: FINAL (opt-in; values ASSUMED, reversible)

---

## 81. KICK EFFECTIVE MASS AND FALL MODEL IN THE MOVE STRIKERS

**Finding** (2026-11-05, requested through the physics thread, approved by the owner): "effective mass" names three quantities in
the kick literature. Peak force over foot acceleration gives 20 % of the body for a turning kick and 73 % for a side kick (Góra 2024);
impulse over foot speed at impact gives 5.3–6.1 kg for a roundhouse (DERIVED, Gavagan & Sayers 2017); the leg's energy from its hip,
knee and foot speeds gives 3.9–5.8 kg at the foot's speed (DERIVED, Vagner 2023, de Leva 1996). Only the last two fit ½ m v², and they
agree. The old 15 kg leg at a roundhouse foot speed was neither.

**Decision**: `move_strikers.py` uses those masses for `front_kick`, `crescent_kick` and `sweep`, with force over acceleration kept as
the high bound. `FallLanding` models the throw as a body dropped on its back, and the `shoulder_throw` record is the trunk landing.
Measured seoi-nage head and neck loads are stored beside it (Murayama 2020, Nakanishi 2021, Lockhart 2022). All ESTIMATE or ASSUMED
except the measured values. Flags move: front kick +105 % → +30 %, crescent +40 % → −52 %, sweep +119 % → −24 %, throw +181 % → +7 %;
the last two now pass. The throw's agreement rests on two ASSUMED heights. `gameplay_shenmue.json`, `Striker.from_move`,
`strike_model.py`, `head_kinematics.py` and every hash are unchanged; only the A17 tables move. **Owner** (2026-11-15, "sigamos adelante" after the
recommendation to keep them): the table energies of the front kick (150 J) and the crescent kick (220 J) stay as gameplay values; both
records keep their flag. Audit: `docs/audit/A17_MOVE_STRIKERS.md`.

**Date**: 2026-11-05 · **Status**: ESTIMATE

---

## 83. CONTACT BODY WITHOUT GAPS AT THE JOINTS (COLLISION LAYOUT)

**Decision** (owner request, 2026-11-15 "Necesitamos un mejor cuerpo de coliciones" and "Corregi todo", thread
"Debug visual en vivo", review item 6-7): the visual review found 1-5 cm gaps between the block-dummy capsules at
shoulder (3.1 cm), elbow (4.3), wrist (2.9), knee (4.9) and ankle (1.0) in the 1.80 m adult, and bone-thin hands
(radius 1.8 cm) and feet (3 cm). `COLLISION_SEGMENTS` (`domain/rigging/block_dummy.py`) keeps the trunk and head
segments, adds a shoulder capsule (clavicle sternal end to humeral head, weighted to the clavicle) and centres the
limb capsule ends on the shared joints so neighbours overlap; hands take radius 3.5 cm and feet 4 cm (ESTIMATE, no
source read: about half a palm and half a foot breadth). The Blender addon builds the block dummy and its collision
capsules from it (19 capsules). `BLOCK_SEGMENTS` and `block_placements`' default are unchanged, so the physics
strike models (A09, A10, Decision 79) and their hashes do not move. Contact results (the D1 reaction library) are
regenerated.

**Date**: 2026-11-15 · **Status**: FINAL (radii reversible)

---

## 84. GRAZES PLAY NO REACTION (D1 REACTION LIBRARY SCHEMA 7)

**Decision** (owner request, 2026-11-15 "Corregi todo", review item 1): a 2.2 mm blade contact on the upper arm
threw the defender into a full Hit_Chest clip. A body contact whose wound breaches only skin and fat
(`is_graze`, ASSUMED rule tied to the existing tissue model, no depth threshold invented) becomes the event
`graze`: the wound is kept, no reaction clip plays and the attacker keeps its clip. Schema 7 adds the event;
Godot's library check accepts it. Review item 2 (Death01 from a 7.6 cm cut computed without resistance) needs
the blade-dynamics model of branch `physics/cut-blade-dynamics` (Decision 82) and stays open until that branch is
merged.

**Date**: 2026-11-15 · **Status**: FINAL (rule reversible)

---

## 85. LEG GROUNDING IN THE RETARGET

**Decision** (owner request, 2026-11-15 "que se trabaje la parada, los pasos los pies y las piernas bien ubicados,
como que se retuerce todo"): side-by-side videos of the Quaternius source and our body showed the crouch idle
hovering 23 cm (crouch walk 20 cm), the jump sinking 10-14 cm, idle soles 2.5 cm under the ground and idle knees
turned 17 deg (p90 26 deg) away from the source's. Copied joint rotations on other leg proportions cannot keep
both. `retarget_mocap` now grounds the legs (`domain/animation/leg_ground.py`, addon `leg_ground.py`): per frame
each ankle's wanted height is its rest height plus the source ankle's lift scaled like the root motion; the
source's lower foot sets a vertical shift of the whole body; both legs are re-solved with the two-bone IK of
`foot_lock`, the knee pointing where the source's knee points. Horizontal paths are unchanged (`foot_lock` still
handles sliding). Result on 7 clips: knees within 1-4 deg (median), idle soles at -0.1 cm, crouch at -1.6 cm,
walk -0.9 cm. The jump clips still put the toes about 11 cm under the ground with the ankles at the right height
(pointed feet), and their feet differ 14-17 deg in yaw: open.

**Date**: 2026-11-15 · **Status**: FINAL (opt-out `ground_legs=False`)

---

## 87. A36 — JUDO / JUJUTSU THROWS: GRIP, UNBALANCING, FALL AND BREAKFALL (ADDITIVE, OPT-IN)

**Decision** (owner, 2026-11-15 "Quiero que mi character luche Judo Jujutsu"; 2026-11-16 "sigamos con tus recomendaciones", after
`docs/architecture/JUDO_THROWS_PROPOSAL.md`): five throws (seoi-nage, o-goshi, o-soto-gari, o-uchi-gari, de-ashi-barai) are modelled as
kumikata → kuzushi → throw → fall → ukemi. `domain/physics/judo.py`: balance is the centre of mass against the feet on the ground, with
the impulse turned into travel by the inverted pendulum; a reaped or swept foot leaves the support. The fall is `FallLanding`
(Decision 81); head loads are the measured ones or `null`. Event schema `ce-throw/1`. `domain/animation/judo_clips.py`: seven paired key
poses per throw on CE-GAME-v1, hands and reaping leg placed by IK, schema `ce-judo-clips/1`, **PLACEHOLDER**: written from descriptions,
not traced from a photo sequence (none free and complete was found). Heel offset, release heights, ukemi rule and tori's pull ASSUMED.
Nothing existing changes; not baked, no gameplay moves yet. Audit:
`docs/audit/A36_JUDO_THROWS.md`. Tests: `tests/unit/test_judo.py`.

**Amendment** (2026-11-24, owner "segui adelante"): every frame between keys is solved (slerp, smoothstep, grips held on the
same point re-solved by IK) and baked in Blender 3.6 by `scripts/bake_judo_clips.py` → `runtime/blender/ce_bake_judo_clips.py`:
`CE_TORI` and `CE_UKE` with the block body, one action per throw and fighter, `builds/judo/judo_throws.blend`, frame table schema
`ce-judo-frames/1`. Blender matches the Python solve within 0.02 mm on every frame. Throws retimed to 1.0–1.3 s (ASSUMED) so no point
moves faster than 18 m/s. Rest pose is anatomical, not the T-pose of the Souls clips; not played in Godot yet.

**Amendment 2** (2026-11-25, owner "que las manifestaciones no se atraviesen es muy importante"): the two bodies are kept from
going into each other on the block-body capsules (`domain/animation/body_clearance.py`): grips rest on the surface (1 cm of gi
allowed, ASSUMED) and a clearance search (`judo_clips.clear_key`) moves uke, turns elbows / knees about their grip, tilts free limbs,
hands, feet and head, and after kake may let go of a slipping hold; all weights ASSUMED, accepted under 5 mm. Every key pose is under
5 mm; every frame of o-soto-gari and de-ashi-barai too, o-uchi-gari one frame at 8 mm. Open: seoi-nage and o-goshi still overlap
4–5 cm in 4–5 loading frames, and some frames move a hand or foot at 27–42 m/s. Hip throws gain two breakdown keys. Audit A36 §2c.

**Amendment 3** (2026-11-27, owner: more in-between poses, arms that do not bend the wrong way, jigotai "core mas bajo, piernas mas
abiertas", hands that hold the gi, the finish into osaekomi): `STAND` is jigotai (pelvis 10 cm lower, feet 0.53 m); breakdown keys in
every throw; named grips (`GRIP_POINT_IDS`) exported per frame with a closed fist; elbow and knee range check
(`domain/animation/joint_limits.py`, humerus ±90°, femur ±50°, ASSUMED) inside the search; every clip ends kneeling then in kesa-gatame
(phase `osaekomi`, replacing `end`). Remaining overlaps and joint excess are bounded in the tests and listed in A36 §2d.

**Amendment 4** (2026-11-27, from the Godot arena): uke no longer drifts sideways in in-betweens (drift measured from the
interpolated in-between), the sleeve hold is kept through the fall (holds may be let go only on the mat), clips play 1.5 times slower
and the entry and execution 2.25 times. Single-frame hand jumps remain (up to about 0.5 m in the hip throws); smoothing, smaller fixes
and stronger jump penalties were tried and switched off because each brought the bodies back into each other. Next: solve each throw's
whole trajectory at once. A36 §2e.

**Date**: 2026-11-16 · **Status**: FINAL (opt-in; poses PLACEHOLDER, values reversible)

---

## 88. REVIEW FIXES: CUT DEPTH CAPPED BY ENERGY, TOES ABOVE THE GROUND, WEAPONS OUT OF BODIES IN GODOT

**Decision** (owner request, 2026-11-24 "arregla todo lo que sea necesario", thread "Debug visual en vivo"):

* **Cut depth (review item 2).** The D1 library took the wound depth from the deepest geometric penetration, as if the
  blade met no resistance, so a sweep across the chest went 8.3 cm into the cavity and ended in Death01. Schema 8 caps it
  with the A09 cut model already on main (`cut_through`, layered capsule of the contact segment) and the PLACEHOLDER
  sabre of the A09 forearm sample (0.6 kg, 10 m/s, 30 J) struck square: `first_contact.cut_depth_limit_m`, wound depth =
  the smaller of the two. The chest cut now stops at the ribs (5.1 cm, Hit_Knockback, no death). Still an upper bound:
  no strike angle, no draw cut. The refined sabre of branch `physics/cut-blade-dynamics` (Decision 82) can replace the
  constants when that branch is merged.
* **Toes (Decision 85 follow-up).** Our toes are longer than the source's: copying the toe angle in a push-off buried the
  toe tips 3.5 cm. Leg grounding now bends each proximal toe up at its MTP joint until the tip touches the ground.
* **Weapons in Godot (review items 12-13).** Measured over the fracture demo fight: weapons entered a body up to 9.4 cm
  (the holder's own body included, minus the holding arm). `CEWeaponClearance` turns the weapon about the grip by the
  smallest angle that clears every body capsule, right after each skeleton pose (`skeleton_updated`); measured after it:
  0 cm. Visual only: hits, events and replays still come from `CESoulsCombat`. Capsules: game bones with the block-dummy
  envelope radii (ESTIMATE).

Review item 4 (Sword_Idle holds the sabre backwards) is the Quaternius clip; it stays as a relaxed, unguarded stance.

**Date**: 2026-11-24 · **Status**: FINAL (constants reversible)

---

## 89. QUALITY TOLERANCES: AXES AND FIRST BATCH IN FORCE

**Decision** (owner, 2026-11-25, "me gusta la idea, sigamos adelante con lo del primer lte vigente"; earlier: Character
Engine serves film and games in general, not one title): quality thresholds use two axes, the **profile** (game / cinema)
and the **quality level** Q0 / Q1 / Q2 ("Q", not "L", to avoid the engagement layers of Decision 44); canonical anatomy has one
bar for all. First batch in force, all ESTIMATE: AN-1 anchor RMS ≤ 4 mm per bone (the 2 mm target is not in force); AN-3
mirror mean ≤ 2.5 mm and p95 ≤ 6 mm per pair; MO-2 stance sole height ≤ 1 cm game / ≤ 0.3 cm cinema, jumps and swimming excluded;
MO-3 knee direction median ≤ 5°, p90 ≤ 10° game / 3° and 6° cinema; RG-1 game rig against canonical in rest ≤ 0.1 mm; RG-6 ≤ 20
ARKit shapes in game, 52 in cinema; PF-1 Q0 (GT 740M), 2-character arena, mean ≤ 16.7 ms and p95 ≤ 20 ms; PF-4 Workbench 1920×1080
≤ 30 s. Every other row is a target. Table and definitions: `docs/architecture/QUALITY_TOLERANCES.md`; judges:
`domain/quality/tolerances.py`; MO-2 / MO-3 metrics: `domain/animation/leg_quality.py`, sampled by the batch retarget (4 source
leg joints added; the retarget itself is unchanged); report: `scripts/quality_report.py`; tests: `tests/unit/test_quality_tolerances.py`.
Known failures are strict xfails with their measured value; hardware- or asset-dependent checks skip with the reason. No
limit relaxed, no canonical data changed.

**Measured 2026-11-25:** PASS AN-1 (worst 3.99 mm), RG-1 (0.0553 mm), RG-6 contract (20 / 52), PF-1 (11.08 / 13.71 ms), PF-4 (3.46
s). FAIL AN-3 (INFERIOR_NASAL_CONCHA p95 8.15 mm), MO-2 (7 / 79 clips game, 12 / 79 cinema), MO-3 (33 / 86 game, 61 / 86 cinema;
A_TPose 8.7°, so part of it is the rest-pose knee). Not measurable: RG-6 on a head mesh (none exists).

**Date**: 2026-11-25 · **Status**: FINAL (values ESTIMATE; MO-3 definition by amendment 2)

**Amendment 1** (owner, 2026-11-25 16:14, card: MO-3 relative to the rest pose; a definition change, not a limit change):
MO-3 now compares how far each knee has moved away from its hip-ankle line *since rest*. The rest offset is carried by the
thigh's full rotation (head->tail axis plus a sampled local X axis, new points `thigh_*.x` and `FEMUR_*.x` in the batch
retarget) and subtracted. Same 86 clips, plain → relative: game 53 / 86 → **11 / 84** pass, cinema 25 / 86 → **2 / 84** pass
(A_TPose and the second copy now carry no knee direction). Worst: NinjaJump_Idle_Loop median 25.2°, Crouch_Idle 10.6°; p90
Sprint_Loop 157.6°, Roll 150.1°. Idle 2.8° → 6.4°, Walk 3.9° → 7.3°.

**Finding, for review:** the result is worse because the canonical rest offset (13.5 mm sideways, a straight-leg artefact of the
`FEMUR` tail / `TIBIA` head layout) does not stay with the thigh when the knee bends: subtracting it adds about 11 mm sideways in
Idle. On almost straight source legs the subtraction creates a 14 mm offset where there was 1 mm, so those frames pass the 1 cm
gate and read about 157°. Limits unchanged; the MO-3 xfails carry the new values. A definition that drops the rest offset
without these artefacts (the knee hinge axis from thigh and shin, judged only past a minimum bend) is proposed to the owner
and not applied.

**Amendment 2** (owner, 2026-11-25 17:04, card: MO-3 with the knee hinge axis; supersedes amendment 1; limits unchanged): MO-3
compares the knee's hinge axis, the normal of the thigh-shin plane `(knee - hip) x (ankle - knee)`, in the source and in the
target, judged only on frames where the source knee is bent at least **15 deg**; a target leg that stays straight against a bent
source counts as 90 deg. No rest pose is involved, so the rest-offset artefact of amendment 1 is gone, and the thigh twist
sampling added for it was removed again. Minimum bend chosen from the data: rest bends are 3.5 deg (canonical) and 4.2 deg
(source); the source bend's 10th percentile is 15 deg; pass counts are the same at 10, 15 and 20 deg (80 / 84 in game and
cinema; 5 %, 10 % and 18 % of 8536 leg frames left out); at 25 deg 10 clips lose every frame. With 15 deg, 857 frames (10 %)
are left out. Results, plain → amendment 1 → amendment 2 (clips passing): game 53 / 86 → 11 / 84 → **80 / 84**, cinema 25 / 86 →
2 / 84 → **80 / 84**; Idle 2.8 → 6.4 → 2.1 deg median, Walk 3.9 → 7.3 → 2.1. Still failing, all jumps: Jump_Land p90 78.0, NinjaJump_Land
p90 49.7, NinjaJump_Idle_Loop median 6.8, NinjaJump_Start median 6.7; the MO-3 xfail carries them. A_TPose has no bent frame.

**Amendment 3** (owner, 2026-11-26, via the coordinator: "cerrar los 3 umbrales que fallan", causes first, no limit relaxed):

- **MO-2, stance means support.** A source foot is in stance when its lowest point is within 3 cm of its ground *and* it is still
  (ankle ≤ 0.25 m/s horizontally), flat (within 20° of its rest pitch) and carrying the body (pelvis at most 0.5 m below rest).
  A clip needs at least 10 such frames to be judged; the others are listed in the report, not hidden. Cause found: the failing
  frames were feet sliding on the floor (UAL Slide_*, foot at 4.3–4.5 m/s), a body lying or falling (LayToIdle, Death01,
  Hit_Knockback: pelvis 59–87 cm down) and one-frame contacts (ClimbUp).
- **Retarget (leg grounding, Decision 85), two physical fixes:** (1) the source's own ground error is not copied: a support foot
  within the contact band is put on the ground (UAL Sword_Heavy_Combo floats 1.09 cm in the source, Zombie_Walk sinks 0.95 cm);
  (2) when both source feet are in contact the body goes as low as the foot that needs it most, so both of ours reach the
  ground. Before, a landing set the body from one foot and the other leg went straight while the source's knee was bent
  21–27°, which read 78° in MO-3 (Jump_Land, NinjaJump_Land). The clip QA statuses of the 86 clips did not change.
- **AN-3, documented exception, approved by Mariano on 2026-11-26 (17:42):** INFERIOR_NASAL_CONCHA on BodyParts3D 4.0 only (real asymmetry of
  the single subject: 3.84 mm offset, 20.0 vs 15.4 mm tall; mapping and canonical data not involved). The verdict lists it; a
  test checks the evidence still matches (2.43 / 8.15 mm) and that it does not carry to another reference. Limit unchanged.
- **Before → after** (clips failing, game / cinema): AN-3 1 pair → 0 + 1 exception; MO-2 7 / 12 of 79 → **0 / 0 of 69** judged
  (11 not judged; worst Walk_Formal −0.12 cm; Sword_Heavy +1.79 → 0.0 cm, Crouch_Idle −0.70 → 0.0, Zombie_Walk −0.86 → −0.07);
  MO-3 4 / 4 → **2 / 2** of 84 (Jump_Land p90 78.0 → 2.7°, NinjaJump_Land 49.7 → 3.2°).
- **Still failing, decision open:** MO-3 on NinjaJump_Idle_Loop (median 6.8°) and NinjaJump_Start (6.7°): knees bent about 155°
  in the air, where the copied rotations are not grounded; the axes drift about 7° at that bend (2° in ordinary clips). Not a
  source-data defect, so no exception was made: either a knee-axis calibration in the retarget, or an owner decision.

**Amendment 4** (owner, 2026-11-26 17:39, card "Corregir el retarget"; limits unchanged, no exception): the two tucked jumps are
fixed in the retarget. Cause, measured: with the copied rotations alone (leg grounding off) NinjaJump_Idle_Loop already reads
7.2°: our copied shin direction leaves the ankle about 6° out of the source's leg plane, and with the knee bent about 155° our
hip -> ankle line turns 24-26° from the source's, so the knee plane tilts. A better IK pole alone could not fix it (6.85 → 6.66°).
Fix in leg grounding (Decision 85): the IK pole now keeps the source's hinge axis as far as our leg line allows
(`knee_pole(..., dst_target)`), and for a foot *in the air* (beyond the contact band) the ankle target goes, by the shortest
path, onto the source's leg plane through our hip (`onto_source_leg_plane`). Feet in contact are not moved. Knee flexion limits
and the rig are unchanged. Results on the 86 clips: NinjaJump_Idle_Loop median 6.85 → **0.20°** (p90 7.48 → 0.21), NinjaJump_Start
6.73 → **0.20°** (7.25 → 0.24); no clip worse by more than 0.5°; Sprint 2.22 → 0.37°, Jog 2.15 → 0.45°, ClimbUp 2.49 → 0.27°; MO-2
unchanged on every clip; clip QA statuses, checks and loop seams unchanged. **MO-3: 84 / 84 pass in game and cinema** (worst
Slide_Exit median 2.8°, p90 4.5°). With this, all 8 tolerances in force pass; AN-3 with its approved exception.

**Amendment 5** (owner, 2026-12-05 14:22, card: the recommendation of `docs/architecture/FIT_TOLERANCES_PROPOSAL.md`; no limit in
force changed): AN-1 stays at ≤ 4 mm for game, with a visible risk: RADIUS_R passes at 3.99 mm, 0.01 mm under the limit. New
**targets, not in force** (one BodyParts3D subject only; see QUALITY_TOLERANCES.md):

- **Fitted-asset mirror symmetry:** game mean ≤ 3 mm and p95 ≤ 8 mm; cinema the same as AN-3. Today only the tibia fails in game
  (5.18 / 10.80 mm); tibia, radius and ulna fail in cinema.
- **Shape deviation:** fit scale over the stature ratio (×1.0468), deviation ≤ 10 % game / ≤ 5 % cinema; today tibia (+14 %)
  and humerus (+12 %) fail in game, fibula (+9 %) too in cinema. Roll ≤ 5° / ≤ 2°: only the tibia (4.6°) fails, in cinema.

**AN-2 measured, still a target:** `long_bone_fit.maximum_length` is the osteometric maximum length, the bone's largest
point-to-point distance (an osteometric board turns the bone to the maximum), which is Trotter's definition. The F2 fit records
it for the fitted asset and for the subject's own bone scaled to 1.80 m. Results on the 12 bone sides (2026-12-05):

- **Close to the old measure:** it differs from the along-axis extent by under 0.4 %.
- **Fitted asset against Trotter:** −4.9 % to +13.1 %; within ≤ 5 % (game) 6 / 12, within ≤ 3 % (cinema) 2 / 12.
- **The subject's bone before fitting:** femur −1.8 %, tibia −0.65 %, fibula −0.35 %, all within 3 %. The arms are short:
  humerus −8.9 %, radius −6.6 %, ulna −6.7 %.

So the +13 % of the fitted tibia comes from the canonical tibia segment (Drillis & Contini joint heights), which is longer
than Trotter's tibia for that stature; the subject's tibia agrees with Trotter. Nothing canonical changes (Decision 16):
osteometry sizes meshes, it never moves joints. Trotter's tibia carries a known measuring ambiguity (malleolus), not
resolved here.

---

## 90. ASSET MANIFEST CONTRACT IN FORCE, WITH ADJUSTMENTS (CLOSES DECISION 61)

**Decision** (owner, 2026-12-03 08:21, card "Aprobar, bloquear licencias NC", after reading
`docs/architecture/ASSET_MANIFEST_CONTRACT_REVIEW.md`): the asset manifest contract of Decision 61 is **in force**, with
these adjustments, all in `domain/assets/manifest.py`:

- **Ligaments** name the bones of both ends: `attachments: [{"ligament", "origin_bone", "insertion_bone"}]`, both canonical. The
  same bone is allowed for both ends: the coracoacromial ligament joins coracoid and acromion.
- **Structured licence terms** (`licence_terms`, `domain/assets/licence.py`): a licence id from a closed list (SPDX where one
  exists: CC0-1.0, CC-BY-4.0, CC-BY-SA-4.0, CC-BY-SA-2.1-JP, CC-BY-NC-4.0, CC-BY-NC-SA-4.0, MIT; plus `project-generated` and
  `proprietary-internal`), `commercial_use`, `attribution_required` with the exact `attribution_text`, `share_alike` and
  `internal_only`. The flags are checked against the id, so a CC BY-NC asset cannot claim commercial use.
- **Licence gate** (`licence_gate` / `manifest.gate`), as the owner chose: non-commercial and internal-only assets are
  **blocked** in game and commercial builds, and only produce a **warning** in Blender. Attributions are listed for `NOTICE`.
  - **Where it applies today:** a test runs the game gate over every manifest in the repository, so CI turns red if an NC
    or internal asset is committed.
  - **Not yet wired:** no export loads manifest assets yet, so the gate is not wired into an exporter; it goes into the
    asset import of F2 when the first real mesh enters.
- **Quality level** `quality_level`: Q0 proxy, Q1 game, Q2 work, Q3 cinema (Decision 89 and proposal §6).
- **Provenance per part:** optional; a part without one inherits the file's.
- **Template:** `template: {"id", "stature_m"}`, checked against the character templates. `template_mismatch` warns when an
  adult asset meets a child body or another stature.
- **Tolerances:** read from Decision 89 (`fit_tolerances()`: AN-1, AN-3). The unapproved copies in the manifest module are
  removed.
- **Closed field list:** an unknown field is rejected; `note` and `binding` are optional.
- **Closed landmark list** (`domain/assets/landmarks.py`), owner's rule: it grows as each asset enters. Today it holds the 19
  A20 long-bone anchors and the three proxy construction points (`proxy_origin`, `proxy_insertion`, `proxy_equator`).
- **Skinned binding** for skin, fat and fascia: defined (`binding: "skinned"`; `skin_weight_issues` caps influences at 4 in game
  and 8 in cinema, weights summing to 1 ± 1e-4) but **not in force**. Such a manifest is rejected until the first real weighted
  mesh.

**Proxies regenerated:** the 33 manifests of `assets/anatomy/proxies/` now carry Q0, `project-generated` terms,
`human_male_adult` at 1.80 m, the generic proxy landmarks and, for the 9 ligament proxies, both bones. Only the
`.manifest.json` files changed: every `.obj` mesh, its SHA-256 and `INDEX.json` are unchanged. All 33 validate and pass the game
gate. Tests: `tests/unit/test_asset_manifest.py` (68). No canonical data, fingerprint, rig, gameplay or replay changed.

**Date**: 2026-12-03 · **Status**: FINAL

---

## 91. JUDO FOOTWORK FOR THE Q0 SLICE: TSUGI-ASHI, AYUMI-ASHI, TAI-SABAKI TURNS, HAND-OFF TO THE THROWS

**Decision** (owner, 2026-11-26, "ok locomocion judo", on `docs/architecture/JUDO_LOCOMOTION_Q0_PROPOSAL.md`): two judokas on
CE-GAME-v1 step into grip range in Godot at Q0 and hand over to the throws' first key. Ten clips, all **ASSUMED** (no source
was given): `jigotai_idle`; `tsugi_fwd / back / left / right` (0.20 m, 0.5 s per step, the feet never cross); `turn_l45 / r45 /
l90 / r90` (tai-sabaki, one foot after the other); `ayumi_fwd` (0.40 m steps, 0.80 m per clip, about 0.86 m/s). The approach
walk is built like the steps instead of reusing UAL Walk_Loop (slide 0.31 m/s), as the owner asked: a planted ankle stays on one
world point, a swinging foot rises 5 cm before it travels and comes down vertically, so it is never "in contact" while it
moves; the pelvis follows the feet (middle of the ankles, mean yaw) and sinks only when a wide step is out of reach; the legs
reach with `foot_lock.two_bone_ik`. Root motion is data (JSON); the baked clips only rotate bones.

Built from: `domain/animation/judo_locomotion.py` (pure Python; reads `judo_clips.STAND`, `UKE_Y`, `place`, `pose_rotations` and
`forward_kinematics` at run time and edits nothing of the judo thread); `scripts/bake_judo_locomotion.py` +
`runtime/blender/ce_bake_judo_locomotion.py` (Blender 3.6, every frame keyed, parity with Python); Godot `CEJudoLocomotion`
(playback + planner port, reusing `CESoulsAnimator.retarget_library` unchanged) and `CEJudoArena` (`judo_arena.tscn`, keyboard
for tori optional); `ce_perf_bench.gd` scenario `judo_arena_2_bodies`. The Souls arena and its animator are not touched.

Hand-off (`ce-judo-engage/1`): `position_id = "standing.jigotai"`, each fighter's facing, the pair frame (tori's root) and the
residual to the throws' frame 0 (uke 0.78 m ahead of tori, turned 180 deg). Engaged when, for both, the other is within half a
stride of 0.78 m ahead, within half a stride sideways and within 22.5 deg of forward (ASSUMED); the residual is closed by a
9-frame (0.15 s) root blend on uke, which slides uke's feet (open item). MO-3 is NOT_MEASURED for these clips (no mocap
source); no threshold of Decision 89 is changed.

**Measured 2026-11-26** (Blender 3.6.23, Godot 4.7.2, GT 740M): foot slide 0.000 m/s in all ten clips (batch QA definition,
limit 0.20); MO-2 game sole median 0.00 cm, p95 0.00 cm; IK miss 0.00 mm; Blender vs Python worst 0.005 mm; Godot posed probes
+ root motion vs Python worst 0.01 mm over 454 frames; planted ankles in Godot 0.0001 m/s; the four planner scenarios replay
identically and end engaged with a 2 cm residual; PF-1 Q0 `judo_arena_2_bodies` mean 2.91 ms, p95 4.06 ms (limit 16.7 / 20).
Tori's legs at the idle stance are 9.6 mm from the throws' frame 0 on main: the judo bake there grounds the `root` bone, so its
feet float 9.6 mm (the judo thread's working copy already excludes `root`).

**Date**: 2026-11-26 · **Status**: FINAL (values ASSUMED)

---

## 92. JUDO THROWS IN GODOT: ce-judo-throws-godot/1, ARENA STATES, SEEDED OPPONENT

**Decision** (owner, 2026-11-27, "quiero que debuggiemos todo y que funcione"; coordination: the judo thread owns poses,
grips, kumite and the balance model, this branch owns playback and gameplay): the judo thread's throws are played in Godot
from a table of ours, `ce-judo-throws-godot/1` (`domain/animation/judo_throw_table.py`, written by
`scripts/bake_judo_throws_godot.py`), built read-only from `judo_clips.frame_table` (their solve, on the T-pose game-rig
points) and `physics/judo.resolve_throw` (`ce-throw/1`). Per throw: phases as runs of the per-frame labels (repeats merged,
new labels such as `osaekomi` kept), both fighters' root per frame in the pair frame, the per-frame `grips` map when their
data carries it, probe points for parity, and one `ce-throw/1` outcome per pull level (`TORI_PULL_N_S`) and ukemi (correct /
missed). Bones go to `data/judo_throws.glb` (Blender 3.6, one action per throw and fighter, `<throw>__tori|uke`).

Arena (`CEJudoArena`, `CEJudoThrowPlayer`, `CEJudoOpponent`): approach -> guard (hands close, grip pose from
`judo_clips.GRIP_HAND_POSE` or "fist") -> throw -> down -> restart. In guard W/A/S/D give the kuzushi direction (S pull =
uke forward, W push = back, A / D uke's right / left), F the pull, U uke's ukemi, 1-5 the throw, X lets go. A throw goes
through only when the direction is the throw's and the outcome for that pull is `thrown`; otherwise uke resists (the clip
runs to the end of kuzushi and back). Uke is a seeded opponent (turns to face, closes in, circles, feints, holds, gives way,
waits drawn pauses; parameters ASSUMED, table "opponent"); same seed and input = same fight (Decision 44), the seed is in
the engage event and on the HUD; F1 or `-- --demo` runs AI against AI. One press = one move (turns once per press).

**Date**: 2026-11-27 · **Status**: FINAL for the contract; the real throw data is wired when the judo thread's commit lands

---

## 93. HARMONIC-001 F1 IN FORCE: BREATHING FROM EFFORT, FATIGUE AND TEMPERANCE; THE D1 FIGHTERS KEEP THEIR BLADES OUT OF THEIR OWN BODIES

(91 and 92 are taken on `motion/judo-locomotion-q0`.)

**Decision** (owner, 2026-12-03, "sigamos adelante que quede lo mejor posible", after the weapon clearance commits a77cd4f
and cc8edd3):

1. **Wrist fix in the D1 reaction library.** `ce_reaction_library.py` runs `ce_weapon_clearance.clear_wielder` right after
   every retarget (attacks, stances, reactions): wherever a fighter's own blade enters its body, the wrist turns by the
   smallest angle that clears it (one axis per episode, 4-frame ramps, 1 deg steps up to 45 deg, PLACEHOLDER); the first
   0.10 m of the sabre is grip and may rest on the gripping forearm. The fix is measured with the fighter put back at the
   origin: `bone_points` is world space and the attacker stands turned 180 deg, so measuring in place mirrored its capsules.
   The document gains `wielder_clearance` (records per fighter and clip); the schema stays 8.
   - Regenerated library: Sword_Regular_C 6.9 cm into its own foot (6 deg turn), Sword_Heavy_Combo 5.7 cm (5 deg) and the
     attacker recoil Sword_Regular_A_Rec 5.5 cm (5 deg) now clear; 0 frames left. Three spacing-0.9 m entries change
     because the corrected swings travel differently: Regular_A vs Idle graze -> none; Regular_C vs Idle none -> body hit
     (FEMUR_L, Hit_Knockback); Regular_Combo vs Idle graze -> body hit (RADIUS_L, Hit_Chest). Totals 10 body hits, 1
     graze, 31 none (was 8 / 3 / 31). `--no-wrist-fix` reproduces the old swings.
   - The D1 attacker's clips differ slightly from the same clips on an unturned fighter (`scripts/weapon_clearance.py`
     finds Regular_Combo 2.7 cm and Heavy_Combo 0.5 cm there); the library measures the swings it actually plays.
2. **Harmonic layer F1** (`docs/architecture/HARMONIC-001_SPEC.md`): `domain/animation/harmonic.py` advances effort,
   fatigue, temperance and a smoothed composure at 60 Hz, deterministic from frame, seed and inputs; the breath rate goes
   14 -> 40 breaths/min with `max(effort, fatigue)`, wobbles as composure falls, inhales 40 % of the cycle at rest, deepens
   with fatigue and effort, and moves from belly to chest and shoulders. Output: rest-relative translations of the sternum
   and ribs, and the clavicles; never a leg bone. Every value ESTIMATE / PLACEHOLDER.
   - Godot: `CEHarmonic` (port, numbers from `data/harmonic.json`; 243 reference samples replayed with difference 0)
     replaces the fixed sine in `CECharacter` (`harmonic_breathing = false` restores `CEBreathing`). `CESoulsArena` steps it
     once per combat frame with state and stamina and reports hits. Visual only: every Souls replay is unchanged.
   - Recommended answers taken where F1 needs one (the owner's open questions 1, 2 and 5): visual only; temperance = base
     trait plus hits; belly breathing when composed. F2-F5 follow the spec.

Tests: `tests/unit/test_harmonic.py` (11), weapon clearance (20), reaction library (32), Godot 68/68.

**Date**: 2026-12-03 · **Status**: FINAL (values ESTIMATE / PLACEHOLDER)

---

## 94. Q0 MODELING PROXIES: SKIN ENVELOPE FROM ANSUR II, PATELLAR LIGAMENT, QUADRICEPS TENDON, ILIOTIBIAL BAND

**Decision** (owner, 2026-12-05 14:35, "lo que tengas que modificar con modelado, hacelo", within the rules relayed the same
day: proxies by deterministic script, Decision 90 manifests, nothing canonical, no new download): 19 project-generated Q0
pieces join `assets/anatomy/proxies/` (52 in all).

- **Skin envelope** (`domain/assets/envelope.py`, layer skin, ESTIMATE): torso, neck, cranial vault, and per side thigh, lower
  leg, upper arm, forearm and ear.
  - **Dimensions:** DERIVED from ANSUR II, men 1.75–1.85 m, n = 1814, mean ratio to stature × 1.80 m; `scripts/ansur_envelope_ratios.py --check`
    recomputes them from the CSV kept outside the repo.
  - **Heights:** chin and vertex PROVEN.
  - **PLACEHOLDER**, and stated in each manifest: the torso section centres (midway between sternum and spine where the
    sternum exists, 4 cm in front of the spine below it), the axilla section (chest dimensions), the calf and forearm
    section heights, and the ear's antero-posterior position.
  - **Shape and measurement caveats:** elliptical and round sections are a shape assumption. The biceps and forearm
    circumferences were measured flexed.
- **Ligament, tendon and fascia** (PLACEHOLDER geometry, all absent from BodyParts3D): patellar ligament (PATELLA → TIBIA),
  quadriceps tendon (catalogue COXAL → PATELLA), iliotibial band (layer fascia). Muscle and tendon attachments now always
  come from the `MUSCLES` catalogue.
- **Checks:** all 80 trunk skeleton points in range are inside the torso. The cranial vault holds the skull except the nose,
  the chin and the FRONTAL tail (expected at Q0: the face waits for a face mesh). The ears touch the head at tragion
  height. Every piece is closed and outward. All 52 manifests validate and pass the game licence gate. The 33 earlier
  pieces are byte-identical.
- **Proposals, not modeled** (`docs/architecture/MODELING_INVENTORY.md`): face mesh with the 52 ARKit shapes (the mesh part
  of RG-6), subcutaneous fat (no skinfold source), teeth, thoracolumbar fascia, shoulders, hands and feet in the envelope,
  a `cartilage` layer (contract change), skinned binding in force.
- Tests: `tests/unit/test_skin_envelope.py`, `tests/unit/test_anatomy_proxies.py`. No canonical data, fingerprint, rig,
  gameplay or replay changed.

**Date**: 2026-12-05 · **Status**: FINAL (geometry ESTIMATE / PLACEHOLDER, Q0)

---

## 95. FACE MESH IN TWO STYLES: SHARED TOPOLOGY, NEUTRAL BASE HEADS (Q0), 52 ARKIT SHAPES TO BE SCULPTED

**Decision** (owner, 2026-12-05, "quiero los dos estilos para usar uno y tambien el otro en diferentes producciones",
within the rules relayed the same day: nothing canonical, no download, no invented data): the face mesh comes in a
**realistic** and a **stylized** style that share **one topology** (vertex count, order, triangles and vertex groups), so
a shape sculpted on one style transfers to the other and the rig, the clips and the game never depend on the style.
Proposal and options: `docs/architecture/FACE_MESH_TWO_STYLES_PROPOSAL.md`.

- **Built now** (`domain/assets/face_base.py`, deterministic, Q0, layer skin):
  - two neutral base heads on one latitude / longitude grid (866 vertices, 1728 triangles);
  - nine exclusive vertex groups: eyes, brows, nose, mouth, jaw and cheeks;
  - `assets/anatomy/proxies/FACE_TOPOLOGY.json` with the topology, the groups and the shape names (`ARKIT_52`,
    `GAME_FACE_SHAPES`).
- **Provenance:**
  - realistic: ESTIMATE. Head length and breadth, bizygomatic and interpupillary breadth are DERIVED from ANSUR II
    (men 1.75–1.85 m, n = 1814). Chin, eye height and vertex are PROVEN (Drillis & Contini). Eye depth, nose and chin
    are PLACEHOLDER.
  - stylized: ASSUMED. The style parameters are the owner's to set.
- **Not built, on purpose:**
  - the 52 ARKit shapes, which are sculpted rather than computed; the RG-6 head-mesh test stays explicitly skipped;
  - the production topology with eye and mouth loops. The grid fixes the contract and does not suffice to sculpt; the
    first sculpted head replaces it in both styles.
- **Rule for sculpted heads:** a head enters only with the same topology as its pair in the other style and exactly the
  `ARKIT_52` names. Heads from different sources are retopologised onto one another first.
- **Q tiers:** Q1 game carries the 20 `GAME_FACE_SHAPES` and Q3 cinema all 52, on the same base topology (Q3
  subdivides). Style and tier are chosen independently per production.
- **RG-6 on a mesh (proposed, thresholds not set):** checks the shape count and names per tier, that every shape moves
  something, locality to its vertex group, left/right mirror symmetry, and parity between styles. Thresholds are measured
  on the first sculpted head.
- **Owner decisions pending:** source (own modeling recommended; third-party licences to be read before any download),
  who sculpts, the stylized parameters, and the order (20 game shapes first, or all 52).
- **Checks and scope:** `tests/unit/test_face_base.py`. The 52 earlier proxy pieces are byte-identical (54 in all). No
  canonical data, fingerprint, rig, gameplay or replay changed.

**Date**: 2026-12-05 · **Status**: FINAL for the shared-topology contract and the Q0 heads; the sculpted heads are PROPOSED

---

## 96. FACE HEADS FROM ICT-FACEKIT (MIT) IN TWO STYLES, ARKIT MORPH TARGETS, EXPRESSIONS BY FACE CAPTURE

**Decision** (owner, 2026-12-05, "hacelo vos con ejemplos fiables de internet, acordate que para las expresiones le podemos
usar Mocap Blender"; the coordinator relayed his authorisation to download openly licensed sources after reading their
licence): the production face heads are built from the **ICT Face Model Light** (ICT-FaceKit, USC Institute for Creative
Technologies, **MIT**, commit `da5f95a`). It is a light-stage scan registered to one topology of 26 719 vertices
(head and neck, mouth, teeth, gums and tongue, eyeballs, lashes), with 53 expression scans named after ARKit.

- **Shared topology** (continues Decision 95):
  - the realistic and the stylized head have the same 26 719 vertices, order and 52 220 triangles;
  - the nine vertex groups of Decision 95 are chosen again on this topology (`assets/anatomy/face/FACE_CONTRACT.json`);
  - the 866-vertex grid stays only as the Q0 proxy.
- **Realistic** (DERIVED):
  - the ICT neutral, rotated to the canonical frame and scaled so that menton → top of the head = 0.13 H (Drillis,
    PROVEN). Front-back placement is PLACEHOLDER;
  - against ANSUR II: head length 20.6 cm (ANSUR 20.2) and breadth 16.8 cm (ANSUR 15.5, measured on a surface cut, not
    with calipers).
- **Stylized** (ASSUMED):
  - the realistic head and every expression go through one smooth warp: wider face, taller forehead, larger eyes,
    smaller nose, narrower mouth;
  - the **directions** are the baby-schema parameters of Glocker et al. 2009 (read from secondary sources). The
    **magnitudes** are ASSUMED and the owner's to tune: 1.05, 1.10, 1.25, 0.80 and 0.88;
  - no skin triangle flips.
- **Shapes:** ARKit names; ICT `_L` is the subject's left (+X), checked on the geometry. 51 of 52 are present:
  - `browInnerUp` and `cheekPuff` are the sums of the ICT halves;
  - **`tongueOut` has no source**. It is neither in ICT nor in MediaPipe's capture output, and no shape is invented;
  - ICT's `cheekRaiser_*` and `PupilDilate_*` are not exported.
- **Tiers:** game (Q1) carries the 20 `GAME_FACE_SHAPES`; cinema (Q3) carries 51. The vertex budget on the GT 740M is not
  measured yet: the game head is the full 26 719-vertex mesh.
- **Files:**
  - `scripts/build_face_heads.py` writes four GLBs, with morph targets and `extras.targetNames`, outside the repo
    (`C:/DEV/Assets/ICT-FaceKit/out`, Decision 46);
  - the repo gets only the contract and four Decision 90 manifests (MIT, attribution; they pass the game licence gate);
  - four face landmarks join the closed list (`face_menton`, `face_nasion`, `face_exocanthion_l/r`);
  - NOTICE §6 carries the MIT notice;
  - the download is registered in `C:/DEV/Assets/ICT-FaceKit/REGISTRO_DESCARGA.md` (SHA-256 per file, Defender clean).
- **Expressions by face capture** (`domain/rigging/face_capture.py`):
  - one neutral file, `ce-face-capture-1`: per-frame ARKit weights in [0, 1], with subject-side Left/Right;
  - `from_mediapipe` converts MediaPipe Face Landmarker output (52 categories = `_neutral` + 51 ARKit, read from its
    Apache-2.0 source);
  - `runtime/blender/ce_face_heads_check.py` keys a capture onto the shape keys in Blender 3.6;
  - the capture tool itself (webcam → MediaPipe) is **not installed**: its model's licence must be read first;
  - RG-6 on captured data (`coverage`) reports shapes driven, names the mesh lacks and out-of-range weights.
- **RG-6 on the mesh** (Decision 89):
  - game PASS 20/20; cinema **FAIL** 51/52, an `xfail(strict=True)` with the reason, limit not relaxed;
  - every shape moves (minimum 2.6 mm);
  - left/right mirror error p95 ≤ 0.14 mm in both styles.
- **Checked:**
  - Blender 3.6: four GLBs, 26 719 vertices, 51 / 20 shape keys; a synthetic capture keys 51 shapes; a contact sheet is
    rendered;
  - Godot 4.7: the same counts through `GLTFDocument` (`runtime/godot/tools/ce_face_heads_check.gd`);
  - tests in `tests/unit/test_face_heads.py`.
  - No canonical data, fingerprint, rig, gameplay or replay changed.

**Date**: 2026-12-05 · **Status**: FINAL (realistic DERIVED, stylized ASSUMED, tongueOut missing)

---

## 97. FACE CAPTURE INSTALLED, TONGUEOUT PLACEHOLDER, GAME LOD1, START-UP CREDITS SCREEN

**Decision** (owner, 2026-12-05: "1 ok, 2 ok, 3 ok, 4 ok, y todo lo que usemos que tenga su respectivo creditos durante 5
segundo contados y luego que se pueda continuar, siempre en la primera plana del ingreso"; the coordinator relayed the
items):

1. **Stylize magnitudes** stay as in Decision 96: ASSUMED, the owner's to tune later.
2. **Face capture installed.**
   - The model licence was read before the download. The three model cards (BlazeFace short range, Face Mesh V2,
     Blendshape V2) state Apache License 2.0. They put surveillance and identity recognition out of scope.
   - What was downloaded:
     - `face_landmarker.task` (float16 v1, SHA-256 `64184e22…`);
     - `mediapipe` 1.3.0 with permissive dependencies, in its own venv (`C:/DEV/Tools/face_capture_venv`);
     - Defender found nothing;
     - the register is `C:/DEV/Assets/MediaPipe/REGISTRO_DESCARGA.md`.
   - `scripts/face_capture.py` takes a webcam, a video or still images and writes `ce-face-capture-1`. Frames are not
     stored.
   - Loopback test: MediaPipe read renders of the posed heads (both styles) and recovered the posed shapes. For example,
     `eyeBlink` scored 0.66–0.71 and `mouthPucker` 0.80 (realistic) and 0.99 (stylized).
3. **`tongueOut` hand-modelled, PLACEHOLDER.**
   - The ICT gums-and-tongue vertices inside an ellipsoid around the tongue move forward 3 cm and drop 0.6 cm, with a
     smoothstep fall-off from the root.
   - The parameters and the PLACEHOLDER provenance are in `FACE_CONTRACT.json`. No source is claimed.
   - Cinema RG-6 now reaches **52/52 PASS**. The strict xfail of Decision 96 is gone because the failure is gone; the
     limit was not changed.
4. **Game LOD1 and the GT 740M budget.**
   - Blender 3.6 decimates the realistic game head (collapse 0.3, X symmetry): 8 301 vertices and 15 666 triangles,
     against 26 719 vertices.
   - LOD vertices are bound barycentrically to the full head (offset p95 0.20 mm, max 0.38 mm) and the 20 game shapes are
     carried through that binding.
   - The stylized LOD is the same warp applied to the realistic LOD, so both styles share it. No triangle flips.
   - RG-6 on the LOD: 20/20 in both styles, every shape moves ≥ 3.8 mm, mirror p95 ≈ 0.
   - Frame time measured with `runtime/godot/tools/ce_face_perf.gd` (Godot 4.7 Compatibility, 1280×720, vsync off, all
     shapes animated every frame), against an empty scene of 2.1 ms:

     | Heads | Frame time |
     |---|---|
     | full game head x2 | 6.8–7.2 ms |
     | **LOD1 x2** | **3.5 ms** |
     | cinema x2 | 15.4 ms |

   - Budget: PF-1 (arena 11.1 ms of the 16.7 ms limit) leaves about 5.6 ms. Two full heads fit only just; two LOD1 heads
     fit easily. **In game the arena uses LOD1.** Cinema stays for renders.
   - Six GLBs and six manifests (Q1/Q3, MIT); the contract gains `game_lod1`.
5. **Credits screen, first at start-up.**
   - `runtime/godot/credits/credits_screen.tscn` is the project's `run/main_scene`. It lists every credit, shows
     "Continuar en 5…" counting down, and enables "Continuar" (button, Enter, or a click) only after 5 seconds.
   - It then opens the scene in the project setting `ce/credits/next_scene` (`res://arena_play.tscn`). No gameplay script
     was touched.
   - The data is `runtime/godot/credits/credits.json`, written by `scripts/build_credits.py` from
     `domain/assets/credits.py` and the asset manifests. Every manifest attribution text is inserted verbatim.
   - `tests/unit/test_credits.py` fails if:
     - a numbered NOTICE section has no credit;
     - a required attribution is missing;
     - the JSON is stale;
     - the scene is not the first.
   - The 9 credits: BodyParts3D, ICT-FaceKit, MediaPipe, ANSUR II, Busscher 2010, the published sources (Drillis,
     Trotter, Wu/ISB, Glocker, Posselt/Abushouk), the references used outside the game, Godot and Blender.
   - `NOTICE` §6 gains the MediaPipe model and the LOD; §7 gains the Godot runtime notice.

**Amendment 1** (owner, 2026-12-05: "hace lo de tongue y también en los créditos poné los DAWs que usamos"; then
"abrí mi REAPER y fijate todo lo que uso"):

- **tongueOut remodelled.**
  - The tongue is now found on the ICT mesh. Its dorsum is grown from the front midline over upward-facing
    gums-and-tongue vertices, giving 168 vertices. The first version's ellipsoid had also caught gum tissue.
  - It is sculpted on the jawOpen scan: in that pose the dorsum is laid along a curve from the root that passes 0.9 cm
    above the lower incisor edge and ends 2.2 cm in front of it, 0.6 cm lower, over the lower lip. The delta is that
    target minus the scan.
  - The tongue narrows as it lengthens by sqrt(L0/L1). This is the constant-volume rule of a muscular hydrostat (Kier &
    Smith 1985), the only physical rule used.
  - The floor fold follows over five rings with a linear fall-off.
  - Checked in the contract (`check_with_jawOpen`) and by a test:
    - the dorsum passes 0.90 cm above the incisor edge and the tip ends 2.20 cm in front of it;
    - the half-width goes from 1.94 to 1.84 cm;
    - no triangle flips, and nothing outside the gums-and-tongue part moves.
  - The magnitudes stay **PLACEHOLDER**: no published normative protrusion length was found.
  - MediaPipe cannot capture the tongue, so tongueOut is keyed by hand.
- **Audio tools credited.** At the owner's request Claude inspected his REAPER read-only: the version file, the
  recent-FX list and the FX of the two recent projects. The registration file was not read.
  - REAPER 7.78 with ReaPlugs; the JSFX Liteon/deesser (GPL, credit to its author required) and Stillwell 4x4 EQ;
    AudioRealism ADM1x 1.6.0; iZotope RX 12.
  - These are in NOTICE §8 and in two new credits (11 in all).
  - `scripts/scan_reaper.py --check` fails if REAPER reports an uncredited FX. It runs on the owner's PC only.
  - Flags for the owner:
    - the REAPER discounted licence covers commercial revenue up to USD 20 000 a year;
    - the ADM1x and RX 12 EULAs were not found on this PC.

**Checked:**

- Blender 3.6 and Godot 4.7 load all six GLBs: 52 / 20 / 20 shapes; 26 719 or 8 301 vertices.
- The Godot headless check of the credits screen passes: the button is disabled at start and before 5 s and enabled after.
- The tests pass.
- No canonical data, fingerprint, rig, gameplay or replay changed.

**Date**: 2026-12-05 · **Status**: FINAL (stylize ASSUMED, tongueOut PLACEHOLDER)

---

## 98. HARMONIC-001 AND THE JUDO POSITIONS SPEC APPROVED IN FULL; P1 POSITIONS AND ENTRY DIRECTIONS IN FORCE

**Decision** (owner, 2026-12-05, "Ok todo lo de los dos artefactos", on the Claude docs "Spec — Movimiento armónico" and
"Spec — Lucha Judo/Jujutsu"): both specs are approved with every recommendation in them. Where a question had no
recommendation, the reading taken is: media guardia = jujutsu **hanmi**; seiza for salute and rest (suwari-waza later);
**sitting = seiza** (it serves both specs); rest gestures animated in Blender as blocks (no downloads).

**P1 in force** — `domain/animation/stance.py`, what the throws side consumes per fighter and frame:
- `position_id`: `kneeling.seiza`, `standing.shizentai` (+ `_migi`, `_hidari`), `standing.jigotai`, `standing.hanmi`,
  `in_transition`; same `standing.` namespace as `judo_locomotion.POSITION_ID`. Layouts (spread / shoulder width, lead foot,
  pelvis turn, knee bend, pelvis height, weight on the lead) ESTIMATE from Hamada 2013, hanmi ASSUMED.
- `Facing` (canonical XY, yaw 0 = facing -Y, + to the left), `FootPose` (heel, toe, planted, weight) laid out
  (`feet_for`) or read from a posed body (`feet_from_points`, contact within 3 cm as `clip_qa`).
- `relative_direction`: omote / ura (front / back of the other's frontal plane), uchi / soto (inside / outside the strip
  between his feet), side, bearing, distance; `kuzushi_vector` maps `physics.judo.KUZUSHI_DIRECTIONS` to world;
  `support_polygon`, `free_foot`, `position_of` (names a posed body's position or `in_transition`).
- Tests: `tests/unit/test_stance.py` (15): quadrants at three yaws, left/right symmetry, o-uchi = omote-uchi and o-soto =
  omote-soto, weights, hulls, recognition of every layout.

**F2 in force (amendment 1)** — guard sway, sag and feints (`harmonic.py`, `CEHarmonic`), visual only:
- The trunk rocks (pitch) and shifts its weight (roll) on a sway phase that rides the breath: one sway per breath when
  nervous, one per two when composed, slower and up to 60 % larger when tired. Shown fully in `guard`, 60 % in `idle`,
  50 % in `walk`, not at all while striking or stunned (blend 0.35 s).
- The arms (and the weapon in the hand) sag up to 12 deg with fatigue over 1.5 s and snap back in 0.08 s when the opponent
  winds up (`threat`: his startup, or the Sentinel's telegraph).
- Feints (shoulder twist, tip forward, trunk dip) start at seeded times from an integer hash shared with GDScript: nervous
  = more often, shorter and bigger; tired = fewer; none under threat or outside the guard.
- Angles turn the canonical LUMBAR_3 / THORACIC_12 / THORACIC_6 and HUMERUS_L / R; never a leg bone.
- **F1 fix:** `CEHarmonic` now resolves canonical names through `CECharacter.game_map`, so on CE-GAME-v1 (the arena's
  rig) the breath really moves `spine_03` and the clavicles; before, it found no `STERNUM` there and moved nothing.
- Tests: `test_harmonic.py` 18 (sway only in guard, sag and snap, feint frequency and length, continuity, every bone
  lands on a game bone); Godot replays 6 reference runs (578 samples, difference 1e-14) and the arena turns 11 / moves 3
  game bones; Souls replays unchanged.

**F3 in force (amendment 2)** — strikes come out of the harmonic motion (`harmonic._strike_step`, `CEHarmonic`), visual
only, the Souls frames unchanged:
- The guard sway blends out over 0.35 s as the startup begins, so each strike leaves from the pose the sway had.
- The breath follows the strike: a short inhale in the startup, a sharp exhale on the active frames (impact), then a
  recovery breath that refills more slowly and up to 50 % deeper when tired; back in the guard the breath cycle restarts
  from the fill the strike left (no jump).
- The trunk draws back up to 3 deg in the startup, 50 % more when the sway was going back (charge) and less when tired,
  follows through 2 deg on impact; the arms droop up to 6 deg in a tired recovery; low temperance adds a 7 Hz tension
  tremor (1.5 deg at temperance 0). All PLACEHOLDER, smoothed (0.06 s) so no angle jumps between phases.
- Tests: `test_harmonic.py` 23; Godot replays 7 reference runs (1040 samples, difference 4e-14).

**F4 + P2 in force (amendment 3)** — seiza, posture transitions and rest gestures (`domain/animation/posture_clips.py`,
baked by `scripts/bake_posture_clips.py` into `data/posture_clips.{json,glb}`, played by `gameplay/ce_rest_gestures.gd`):
- Postures: **shizentai** (natural standing) and **seiza** (kneeling on the insteps, sitting on the heels, hands on the
  thighs; pelvis 14 cm, head 0.81 m on the game rig). Transitions stand -> seiza (left knee down first, sa-za) and
  seiza -> stand (right foot forward first, u-ki), 2.4 s each through a half kneel; shizentai <-> jigotai, 0.5 s.
- Gestures as key poses of the upper body, on either posture (10 clips): yawn with the arms up (3.6 s), scratching the
  nape (3.6 s), stretching the neck (2.7 s), straightening the gi (2.3 s), looking around (3.8 s, a head turn). The legs
  never move in a gesture.
- Every frame is set down on its lowest joint (feet standing; knees and insteps in seiza); no probe point moves more than
  5 cm per frame (3 m/s; worst 4.6 cm, the hand reaching the nape).
- Scheduler (seeded, the harmonic hash): about one gesture every 8 s at temperance 0.5, more often when nervous; fatigue
  makes yawns likelier, low temperance scratching and the gi, high temperance the calm ones. On alert a gesture in progress
  plays back to its start at 3x speed (the hand comes down, no pop) and no new one starts.
- Blender bake: 16 clips, Blender vs Python worst 0.012 mm. Godot: the clips load, the game GLB posed every 5 frames equals
  Python (worst 0.02 mm), the scheduler replays Python's reference runs, an alert cuts a gesture and stand -> seiza ends in
  seiza with seiza gestures. Tests: `test_posture_clips.py` 9. Poses and times ASSUMED; the review video (F5) is where the
  owner judges them by eye.

**P3 in force (amendment 4)** — two-handed sword guards, the sword never through the wielder
(`domain/animation/weapon_guards.py`, baked by `scripts/bake_weapon_guards.py` into `data/weapon_guards.{json,glb}`,
played by `gameplay/ce_weapon_guards.gd`):
- Five kamae of a katana-like sword (0.97 m, handle 0.27 m; ASSUMED): **chudan** (in front, tip at throat height),
  **jodan** (above the head, tip back and up), **gedan** (in front, tip at knee height), **hasso** (upright by the right
  shoulder) and **waki** (at the right hip, tip back and down). Right foot leads in chudan / jodan / gedan, left in hasso /
  waki. Transitions chudan <-> each (0.5–0.9 s); to jodan the sword rises in front of the face before it tips back over the
  head (two via points), because the straight path went through the head.
- A guard names the sword (pommel point and blade direction from the pelvis); the arms are solved for it (two-bone IK,
  elbows down and out) and each hand gets the full rotation that lays its grip channel (METACARPAL_5 -> 2, the axis
  `equip_weapon` mounts on) along the blade: right fist under the tsuba, left at the pommel (left grip off the handle 0 mm).
- Clearance on every frame of every clip: the sword capsule against every block-body capsule of the wielder except the two
  hands (the handle also skips the forearms it lies between). Smallest gap 1.6 cm (hasso, right clavicle); jodan 3.6 cm
  (head); others 3.3–5.0 cm.
- Blender bake: 13 clips, worst 0.005 mm. Godot: the clips load, the game GLB with the PLACEHOLDER sword mounted by
  `equip_weapon` equals Python every 5 frames (body 0.01 mm, sword ends 0.31 mm), and chudan -> jodan -> chudan ends holding
  each guard. Tests: `test_weapon_guards.py` 6. All ASSUMED; the review video (F5) is where the owner judges them.

**F5 (amendment 5)** — review take for the owner's eye: `scripts/render_harmonic_review.py` (timeline
`pipeline/harmonic_review.py`, Blender script `runtime/blender/ce_review_harmonic.py`) renders 58 s on the game rig's block
body with the PLACEHOLDER sword, Workbench 1280x720 at 30 fps, H.264 by Blender's bundled FFmpeg, a caption per shot,
into `builds/review/` (git-ignored): standing rest tired and nervous (chest breathing, yawn, scratching the nape, looking
around); seiza, calm (belly breathing, stretching the neck, the gi) and rising; chudan and each guard and back; chudan
tired (the guard sags, snaps up on a threat) and nervous (feints); the breath and trunk of three strikes from chudan (the
cut itself is the Souls clip, not in this take). The harmonic layer is applied as `CEHarmonic` does (translations of
spine_03 and the clavicles, small turns of the spine and upper arms on top of the clip). Test: `test_harmonic_review.py` 3.
Fix found in the review: the guards' neck was bowed 45 deg (a unit vector where an 8 cm offset was meant); jodan's gap to
the head is now 3.6 cm.

**Date**: 2026-12-05 · **Status**: FINAL (values ESTIMATE / ASSUMED)

---

## 99. POLISH: ARTIST MANNEQUIN BODY, CONTACT-GROUNDED SEIZA TRANSITIONS, HANDS AND FEET

**Context**: After the HARMONIC-001 / judo review video the owner asked for more quality (2026-12-06): a better
"ragdoll", meaning the block body ("le digo ragdoll al muñeco, el cuerpo de bloques"), better movement, better hands and
feet, and a coherent crouch with knee, hip and foot movement when sitting down and standing up. Spec doc "Spec — Pulido:
ragdoll, movimientos, manos y pies" (Q0 mannequin, sitting, Q1 hands, Q2 feet, Q3 movement; Q4 physical ragdoll optional).

**Q0, artist mannequin** (`domain/rigging/game_mannequin.py`, pure): a smoother proxy body for the 66-bone game rig,
59 closed pieces, 12.7k triangles: tapered limbs with elbow and knee balls, one trunk loft of rounded sections weighted
pelvis -> spine_03 with 3 cm blend bands, neck, ovoid cranium, jaw, nose; hands with a rounded palm, three tapering
phalanges per finger on the finger bones and a thumb with its thenar pad; feet with heel, instep, ball and a toe piece on
`ball_*`, sole flat on the floor at rest. Sizes DERIVED from ANSUR II (men 1.75–1.85 m, n = 1814, ratio x 1.80 m) where
a measure exists: buttock, waist and chest girths within 1 % (ANSUR's caliper breadth x depth fall short of its tape
girths, so the girth wins, chest about +17 % on both axes), foot length and breadth within 5 %; the rest ASSUMED. The
rig's hand is shorter than ANSUR's (172 vs 198 mm): the pieces follow the rig. Blender skins it in the review script
(`--body mannequin|both`). The Godot body asset is NOT swapped yet: that waits for the owner's look at the video.
Tests: `test_game_mannequin.py` 6.

**Sitting and rising** (`posture_clips`): sa-za and u-ki rebuilt in 11 and 9 keys (2.8 s each): weight onto the right
foot, left foot back on a lifted arc, crouch on the right leg, left knee down, right knee beside it, kiza (toes tucked),
insteps flat left then right (each shin lifts to turn its foot), seiza; rising is the reverse with the right foot first.
The body now rests on the mannequin's surface (kneecaps, insteps, toes, soles), not on joint centres; anchored contacts
(ball of the right foot, left knee) do not slide, planted ankles hold by two-bone leg IK and swinging ankles travel on a
lifted arc; the hips trace the arc the legs make about the anchor. Overlapping action in transitions: spine 2–4 frames,
head 7, arms 8–11 frames late, caught up by the end. Seiza sits where sa-za lands (the seiza clips carry that offset in
their root rows), and u-ki closes back to (0, 0) (residual under 3 mm spread over the clip), so idle <-> transition
joins without a pop and Godot needed no change.

**Q1 hands**: fingers posed in every rest clip (they were never posed): relaxed with palms towards the thighs standing,
flat on the thighs with palms down in seiza (fingertips just behind the knees), stretched open in the yawn, curled to
scratch, closed on the lapels for the gi. Guards: tenouchi, little and ring fingers closing hardest, index light, left
hand firmer than right.

**Q2 feet**: guards stand on the mannequin's soles; lead foot flat, rear heel raised on the ball of the foot with its toes
flat (both soles within 3 mm of the mat; was: rear foot 0.7 cm in the air).

**Checks**: Python 1538 passed; Godot 88/88 (the seiza check now reads the clip length from the table); Blender bakes
vs Python worst 0.013 mm (postures) and 0.006 mm (guards); lint clean. Review: `scripts/render_harmonic_review.py --body
both` (blocks right of frame, mannequin left). All poses and times ASSUMED.

**Date**: 2026-12-06 · **Status**: FINAL for the motion and hands; Q0 body swap in Godot pending the owner's review

---

## 100. A37 — CAVITATION PER MATERIAL (ADDITIVE, OPT-IN)

*Numbering*: written on `physics/layered-strikes` as Decision 81 / A34 and 82 / A35, renumbered there to 88 / A37 and
89 / A38 on 2026-11-16, and merged into main on 2026-12-06 as 100 / A37 and 101 / A38 (main had used 88 and 89 meanwhile).

**Decision** (owner, 2026-11-15: add cavitation effects to every material where it is possible): new
`domain/materials/cavitation.py` gives every catalogue material a cavitation answer (parameters, or the reason it cannot cavitate) and
resolves the single `VISCERA` by region into brain, lung, hollow viscus or solid organ, plus blood and cerebrospinal fluid. New
`domain/physics/cavitation.py` holds three models: the temporary cavity of a projectile through the layered capsule (Poncelet drag,
cavity radius from an energy balance, injured radius from the hoop stretch), the confined cavity of the skull (burst pressure) and
tension cavitation (threshold `p_ambient − p_vapour + 5E/6`, contrecoup check on the linear head acceleration of A16). Soft hydrated
tissues and liquids cavitate; cortical bone, steel, cloth, padding and air do not, each with its reason. Hand weapons stay below the
stretch threshold of the body wall, so cuts and blows keep their models. It replaces nothing: `catalog.py`, wounds, `strike_model.py`,
`head_kinematics.py`, the gameplay table and every earlier result are unchanged. Provenance: formulas DERIVED; material parameters
ASSUMED or ESTIMATE with ranges; no source was read in this pass. Seven corrections to the material system are proposed in the audit
and not applied. Evidence: `docs/audit/A37_CAVITATION.md`. Tests: `tests/unit/test_cavitation.py`.

**Amendment** (owner, 2026-11-15: apply what helps, the aim being to simulate with materials and take the simulation to Blender for
cinematography and to the runtime): new `domain/materials/organs.py` (brain, lung, solid organ, hollow viscus, blood, cerebrospinal
fluid with mechanical ranges and an OpenPBR look; beside the catalogue so that `material_table()` and the recorded sample `sha256` do not
move) and `bulk_density_kg_m3` for garments. New `domain/physics/cavity_event.py`: schema `ce-cavity/1`, the cavity as rings along the
path with arrival time, peak radius and duration (half-sine pulse, Rayleigh collapse time, ASSUMED), plus sampled frames
(`ce-cavity-frames/1`). `scripts/cavity_events_demo.py` writes sample events to `builds/cavity_events/`;
`runtime/blender/ce_cavity_event.py` builds the animated scene (tested headless on Blender 5.3, and on the 3.6.23 reference at the merge, 2026-12-06). Not applied: edits inside
`catalog.py` and organs in `blunt.py` / `cut.py` (they move recorded results and need the full suite on the owner's machine), dynamic
properties, wave propagation, heart and vessels, source registration; reasons in the audit. Tests: `tests/unit/test_cavity_event.py`.

**Date**: 2026-11-15 · **Status**: FINAL (opt-in; values ASSUMED / ESTIMATE, reversible)

---

## 101. A38 — PRESSURE WAVE BEHIND A WALL THAT HOLDS (ADDITIVE, OPT-IN)

**Decision** (owner, 2026-11-15: go on, after A37 listed wave propagation as not applied): new `domain/materials/acoustics.py` gives
every medium a sound speed and an impedance (the catalogue's elastic constants cannot give one: `E / (3 (1 − 2ν))` puts muscle at
28 m/s instead of about 1580 m/s). The lung value is DERIVED with Wood's equation (about 26 m/s); the others are textbook values
recalled. New `domain/physics/pressure_wave.py` takes the numbers of the unchanged `strike_blunt` and answers what a blow does behind
the wall: the wall is a piston (crossed in 34 µs against a blow of about 10 ms), water-like content carries no wave, the lung does.
Wall speed from momentum over a patch spread at 45°, pressure from the piston relation with gas-like steepening, decay with depth by
Boussinesq, grades from blast wall-speed bands (Axelsson & Yelverton 1996, from memory, ASSUMED), viscous criterion reported beside.
Schema `ce-pressure-wave/1` with sampled frames; `scripts/pressure_wave_demo.py` writes samples to `builds/pressure_waves/`;
`runtime/blender/ce_pressure_wave.py` builds the animated scene (tested headless on Blender 5.3, and on the 3.6.23 reference at the merge, 2026-12-06). It replaces nothing:
`catalog.py`, `strike_model.py`, wounds, the gameplay table and every earlier result are unchanged. Not modelled: heart and vessels,
spalling, short pulses (blast, a ball on a plate), reflections, bowel gas. No source was read in this pass. Evidence:
`docs/audit/A38_PRESSURE_WAVE.md`. Tests: `tests/unit/test_pressure_wave.py`.

**Date**: 2026-11-15 · **Status**: FINAL (opt-in; values ASSUMED / ESTIMATE, reversible)

---

## 102. A39 — JUDO FEET PLANTED ON THE MAT (STAGE 1 OF FEET AND ABSORPTION)

**Decision** (owner, 2026-12-06: "me interesa que los pies y la interacción con el plano suelo sean de calidad excelente", then
"ok arranca" on the staged plan): the judo clips get a pass over their solved frames, `domain/animation/judo_feet.py`
(`plant_feet`, on by `judo_clips.FOOT_PLANT`). A standing foot on the mat holds its ball (the pivot point) on one point; a foot that
must reach a new key position slides there in suri-ashi (heel up, ball and toes on the mat, one foot after the other); a stride
over 40 cm skims at most 3 cm; an out-of-reach leg rolls onto the ball. Reaping, sweeping and hooked legs, and bodies that are not
standing, are left as authored; a frame where a planted leg would go into a body is re-planned around. Head, hands and pelvis do
not move. Values ASSUMED, the step height an ESTIMATE from the owner's internal reference study. Stages 2–5 (two stances, absorption
and falls, footwork per throw, migi / hidari) stay PROPOSED in `docs/architecture/JUDO_FEET_GROUND_PROPOSAL.md`. Evidence:
`docs/audit/A39_JUDO_FEET.md`. Tests: `tests/unit/test_judo_feet.py`.

**Date**: 2026-12-06 · **Status**: FINAL (values ASSUMED / ESTIMATE, reversible: `FOOT_PLANT = False` restores the old frames)

---

## 103. A40 — JUDO STANCES, FALLS, FOOTWORK PER THROW, MIGI / HIDARI (STAGES 2–5 OF FEET AND ABSORPTION)

**Decision** (owner, 2026-12-06 / 07: "jigotai es para caminar y shizentai es para estar agarrado", "el sistema amortiguador del
cuerpo también de mucha calidad", "o-uchi gran siega interior y ko-uchi es gancho interior", "migi y hidari"): throws hand off from
locomotion in jigotai and settle into migi-shizentai (`MIGI_SHIZENTAI`) as the grip is taken (0.3 s; every throw is 0.25 s longer);
uke's fall is one motion that accelerates into the mat and brakes in 4 frames (`impact`), the arms 2 frames ahead; a lying body keeps
each bone its own radius off the mat, so the ukemi arm lies on it; inner attacks start with a 40° pivot of the back foot; o-uchi-gari
reaps low on the calf; a new ko-uchi-gari clip hooks the heel; o-goshi loads on the balls with the feet together and drops the heels at
kake; every clip mirrors to hidari (`hidari`, `yotsu`, `throw_clip`) and the side is `CharacterParameters.judo_side`. Kenka-yotsu
entries are specified, not built. Values ASSUMED / ESTIMATE (Kodokan measurements from the owner's internal study). Evidence:
`docs/audit/A40_JUDO_STANCES_FALLS_FOOTWORK.md`. Tests: `tests/unit/test_judo_feet.py`.

**Date**: 2026-12-07 · **Status**: FINAL (values ASSUMED / ESTIMATE, reversible: `IMPACT = False`, the settle and pose constants)

---

## 104. A41 — UKEMI SLAP FIRST, NO SHOVE AT CONTACT, KENKA-YOTSU ENTRIES

**Decision** (owner, 2026-12-07: "segui adelante" on A40's open items): in the last 3 frames before the landing key uke's
slapping arm (the lower one at the landing) bends past its pose toward the mat, by just enough for the hand to touch it
(bracketed search, never under the mat), so the hand lands 1–2 frames before the trunk in every throw; an in-between that
the clearance pass fixes gets no free move off its own path (`HOME_IN_BETWEEN_M = 0`, keys keep 6 cm), which removes the
9 cm sideways shove before contact; de-ashi-barai's bottom arm crosses the body in the air and slaps out to the mat (yoko
ukemi); kenka-yotsu clips live in `KENKA_CLIPS` (`o_uchi_gari_kenka` from the owner's study: load the back leg, reap when
the weight comes back; `kumikata_kenka`, the guard change), reached through `throw_clip(throw_id, side, uke_side)`; other
throws' kenka entries wait for a source. Values ASSUMED. Evidence: `docs/audit/A41_JUDO_UKEMI_SLAP_KENKA_YOTSU.md`. Tests:
`tests/unit/test_judo.py`, `tests/unit/test_judo_feet.py`.

**Date**: 2026-12-07 · **Status**: FINAL (values ASSUMED, reversible: `SLAP = False`, `HOME_IN_BETWEEN_M`, the poses)

---

## 14. SUMMARY

### 14.1 Decision Summary

**Total Decisions**: 102 (numbered to 104; 86 is unused and Decision 82 is on branch `physics/cut-blade-dynamics`)
**Measured, tolerances pending**: 3 (Decision 63, F2 femur fit; Decision 64, long bones; Decision 66, regions)
**Proposed Decisions**: 0
**Final Decisions**: 88 (+4 deferred; Decision 62 superseded by Decision 76; Decision 65 final topology, offset PLACEHOLDER; Decision 67 value ESTIMATE; Decision 68 values ESTIMATE; Decision 69 proxies)
**Open Decisions**: 0 (Decision 17 closed by Decision 33 on 2026-10-24)
**Deferred Decisions**: 4 (Decisions 29–32, numeric policies NP-003…NP-006)
**Reversible Decisions**: 13 (base stature value; tissue/wound estimate values; material values; blunt crush and garment values; effective-mass values; head-kinematics / stagger values; per-move striker values; fracture fragment values; cavitation values; pressure-wave values; judo feet values; judo stances / falls / footwork values; judo ukemi slap / kenka-yotsu values)
**Critical Decisions**: 6 (Source of Truth, Architecture Direction, Backend Priority, Provenance System, Mesh Generation, Data Invention Rule)

### 14.2 Decision Impact

**Architecture**: Complete reorientation from skeleton-first to mesh-first
**Backend**: Complete new implementation required
**Mesh**: Complete new implementation required
**Data**: Real reference data acquisition required
**Security**: Complete new implementation required
**Timeline**: 12-16 weeks estimated

### 14.3 Decision Principles

All decisions are based on:
- Production requirements (Blender → Backend → UPBGE workflow)
- Evidence-grade reconstruction (no invented data)
- Architectural correctness (source of truth is data, not Blender)
- Security (defense-in-depth, no information disclosure)
- Maintainability (consolidation, clear separation of concerns)