# Asset manifests (contract IN FORCE, Decisions 61 and 90)

One JSON manifest per mesh asset file (bone, muscle, tendon, ligament, fascia, fat, skin). The contract is in
`docs/architecture/ASSET_MANIFEST_CONTRACT_REVIEW.md` (in force, Decision 90) and the validator is
`src/character_engine/domain/assets/manifest.py` (`validate_manifest`). It rejects a manifest:

- with an unknown field, or with licence, author or origin not read;
- with `licence_terms` that disagree with the licence id;
- without a quality level (Q0–Q3) or a template and stature;
- with a missing or malformed hash;
- with a `canonical_bone` outside the 208 canonical nodes, or an anchor landmark outside the closed list
  (`domain/assets/landmarks.py`, which grows with each asset);
- with a rigid part that has fewer than 3 non-collinear anchors;
- with a muscle that disagrees with the `MUSCLES` catalogue, or a ligament without the bones of both ends.

The licence gate blocks non-commercial or internal-only assets from game and commercial builds, and only warns in
Blender. Skinned binding (vertex weights for skin, fat and fascia) is defined but not in force.

This folder holds **no assets yet**. Every download needs the owner's OK, file by file (Decision 46).

Not part of the canonical fingerprint: `tests/anatomy/test_contract_fingerprint.py` covers only
`src/character_engine/data/anatomy/` (Decision 52). A manifest records the SHA-256 of its own asset file
instead.
