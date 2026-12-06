# Audit index (A07 – A38)

One line per audit: what it decided or measured, and the decision that recorded it. Older audits (A01 – A06,
C1 – C6) are listed in `docs/reorientation/DECISION_LOG.md`. Spanish copies (`.es.md`) exist where noted.

| Audit | Topic | Decision | Status |
|-------|-------|----------|--------|
| A07 | Stature retarget to 1.80 m, Drillis & Contini joint heights | 15 | FINAL |
| A08 | Osteometry drives mesh extents, tissues, T-pose | 16 | FINAL |
| A09 | Mirror X (left = +X); material samples 1 and 2 (`.es.md`) | 33 | FINAL |
| A10 | Hand layout; body strike (`.es.md`) | 35 | FINAL (layout PLACEHOLDER proportions) |
| A11 | Radius lateral to ulna; hand re-anchor | 36 | FINAL (separation PLACEHOLDER) |
| A12 | Godot performance on the GT 740M | — | measured |
| A13 | Foot layout from sourced length and atlas topology | 54 | FINAL |
| A14 | Effective mass of a strike (`.es.md`) | 58 | opt-in, values reversible |
| A15 | Strike model, force-based fracture (`.es.md`) | 58 amendment | opt-in |
| A16 | Head kinematics, concussion, knockdown (`.es.md`) | 59 | opt-in |
| A17 | Per-move striker records (`.es.md`) | 60 | opt-in |
| — | Source verification of A14–A16 (`VERIFICACION_FUENTES_A14_A16.es.md`, 2026-10-31) | — | report |
| A18 | BodyParts3D bone mapping to the 206 canonical bones (199 / 206) | 62, 76 | CC BY 4.0 (`NOTICE`) |
| A19 | F2 femur fit in Blender 3.6 | 63 | measured, tolerances PENDING |
| A20 | F2 long bones L + R | 64 | measured, tolerances PENDING |
| A21 | Fibula lateral to the tibia | 65 | FINAL (offset PLACEHOLDER) |
| A22 | Whole skeleton vs BodyParts3D by regions | 66 | measured, tolerances PENDING |
| A23 | Hip joint centres 180.2 mm apart | 67 | FINAL (value ESTIMATE) |
| A24 | Shoulder girdle: shoulder centres 406.8 mm, clavicle SC → AC, scapula AC → AI | 68 | FINAL (values ESTIMATE; clavicle re-parent pending) |
| A25 | PROXY pieces for anatomy missing from BodyParts3D (muscles, ligaments, coccyx, ossicles); Q0 skin envelope from ANSUR II and three more pieces (`docs/architecture/MODELING_INVENTORY.md`); neutral base heads in two styles with a shared topology (`docs/architecture/FACE_MESH_TWO_STYLES_PROPOSAL.md`); production face heads from ICT-FaceKit with game LOD1 (`assets/anatomy/face/`) | 69, 94, 95, 96, 97 | FINAL (ESTIMATE / PLACEHOLDER) |
| A26 | Spine sagittal curves from BodyParts3D (vertebra by vertebra) | 71 | FINAL (values ESTIMATE; cervical spacing finding pending) |
| A26a | Clavicle re-parented to STERNUM (`docs/architecture/CLAVICLE_REPARENT_PROPOSAL.md`) | 70 | FINAL |
| A27 | Vertebral heights from BodyParts3D, contrast Busscher 2010 (CC BY-NC) | 72 | FINAL (values ESTIMATE) |
| A28 | Thorax: sternum to the xiphoid, ribs from their vertebra | 73 | FINAL (values ESTIMATE) |
| A29 | Limb chains, hands, feet: diagnosis, recommendation NOT to move joints (`docs/architecture/LIMB_CHAINS_PROPOSAL.md`) | — | proposal; variant F of the foot left to the animation thread |
| A30 | Skull bones at BodyParts3D positions, mandible excluded | 74 | FINAL (values ESTIMATE) |
| A31 | Head width and depth ratios from ANSUR II | 75 | FINAL (DERIVED) |
| A32 | Jaw pivot at the TMJ, chin kept at 0.87 H | 78 | FINAL (values ESTIMATE, chin height PROVEN) |
| A33 | Bone fragments of a fractured blow, schema `ce-fracture/1` (additive, opt-in; `.es.md`) | 80 | FINAL (values ASSUMED) |
| A36 | Judo / jujutsu throws: grip, unbalancing, fall, breakfall; schemas `ce-throw/1`, `ce-judo-clips/1` (`.es.md`) | 87 | FINAL (opt-in; poses PLACEHOLDER) |
| A37 | Cavitation per material: temporary cavity of a projectile, confined skull, contrecoup tension; organ-level materials; event schema `ce-cavity/1` and Blender importer (additive, opt-in; `.es.md`) | 100 | opt-in (values ASSUMED / ESTIMATE) |
| A38 | Pressure wave behind a wall that holds: lung contusion without a broken rib; sound speed and impedance per medium; event schema `ce-pressure-wave/1` and Blender importer (additive, opt-in; `.es.md`) | 101 | opt-in (values ASSUMED / ESTIMATE) |

Open items: `docs/reorientation/HANDOFF.md` §4.

Quality tolerances (no audit): first batch in force, Decision 89 (`docs/architecture/QUALITY_TOLERANCES.md`, `python scripts/quality_report.py`).

Asset manifest contract (no audit): in force with adjustments, Decisions 61 and 90 (`docs/architecture/ASSET_MANIFEST_CONTRACT_REVIEW.md`).

Licensing (no audit): BodyParts3D publication under CC BY 4.0, Decision 76 (`NOTICE`); project code under MIT, Decision 77 (`LICENSE`).

Related proposals (`docs/architecture/`): `ASSET_FITTING_PROPOSAL.md` (F0 – F6), `FEMUR_ANCHOR_LANDMARKS_PROPOSAL.md`,
`PELVIS_LANDMARKS_PROPOSAL.md`, `PELVIS_HIP_CENTERS_PROPOSAL.md` (applied as A23), `SHOULDER_GIRDLE_PROPOSAL.md`
(applied as A24).
