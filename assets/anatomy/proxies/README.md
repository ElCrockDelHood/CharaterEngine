# Anatomy PROXY pieces (A25)

Script-generated placeholder geometry for structures that have **no real mesh** in BodyParts3D (A18, A22, IS-A tree).
It is regenerated, never edited by hand:

```bash
python scripts/build_anatomy_proxies.py            # write
python scripts/build_anatomy_proxies.py --check    # verify (also a pytest test)
```

| Pieces | Layer | Provenance | Built from |
|--------|-------|------------|------------|
| latissimus dorsi, rectus abdominis, tibialis anterior, peroneus group (L/R) | muscle | ESTIMATE | `MUSCLES` catalogue origin / insertion / radius / tendon fraction; spindle |
| knee ACL, PCL, MCL, LCL; ankle ATFL, deltoid; shoulder coracoclavicular, coracoacromial, glenohumeral (L/R) | ligament | PLACEHOLDER | canonical bone points + offsets (knee half-width ESTIMATE from A20, everything else PLACEHOLDER); band |
| coccyx; malleus, incus, stapes (L/R) | bone | PLACEHOLDER | ellipsoid on the canonical segment |
| patellar ligament (L/R) | ligament | PLACEHOLDER | patella apex -> tibial tuberosity, offsets PLACEHOLDER (Decision 94) |
| quadriceps tendon (L/R) | tendon | PLACEHOLDER | `MUSCLES` catalogue COXAL -> PATELLA; distal femur -> patella base (Decision 94) |
| iliotibial band (L/R) | fascia | PLACEHOLDER | iliac crest -> Gerdy's tubercle (Decision 94) |
| skin envelope: torso, neck, cranial vault; thigh, lower leg, upper arm, forearm, ear (L/R) | skin | ESTIMATE | ANSUR II dimensions (DERIVED), placement PLACEHOLDER where no source fixes it (`domain/assets/envelope.py`, Decision 94) |
| neutral base head, realistic / stylized (midline) | skin | ESTIMATE / ASSUMED | one shared topology for both styles, listed in `FACE_TOPOLOGY.json` with its vertex groups and the 52 ARKit names; no blend shapes (`domain/assets/face_base.py`, Decision 95) |

Each `*.obj` (metres, canonical frame: Z-up, −Y forward, left = +X) has a `*.manifest.json` that passes
`domain/assets/manifest.validate_manifest` (contract in force, Decisions 61 and 90). `INDEX.json` lists all 54 pieces. The
licence is project-generated: no third-party geometry. Replace a piece with a sourced mesh, plus its own manifest,
when one exists. The canonical skeleton and the rig are only read, never changed.
