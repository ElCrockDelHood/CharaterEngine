"""Closed list of anchor landmarks an asset manifest may use (Decision 90).

Owner's rule (2026-12-03): the list is closed and grows as each asset enters. An asset that needs a new landmark adds
it here, with what it is and where it comes from, in the same commit as the asset; the validator rejects any name
that is not listed.

* the 19 long-bone anchors of the A20 fit (``long_bone_fit.RULES``), extracted from the mesh by fixed rules;
* the three geometric anchors of the project-generated proxies (A25), which are construction points, not anatomy.
"""

from __future__ import annotations

from typing import Mapping

from .long_bone_fit import RULES

PROXY_LANDMARKS: Mapping[str, str] = {
    "proxy_origin": "proxy construction point: the origin end of the piece (A25; PLACEHOLDER or ESTIMATE)",
    "proxy_insertion": "proxy construction point: the insertion end of the piece (A25)",
    "proxy_equator": "proxy construction point: on the surface halfway between the ends (A25)",
}

FACE_LANDMARKS: Mapping[str, str] = {   # Decision 96: ICT-FaceKit landmark vertices (Multi-PIE 68 scheme)
    "face_menton": "lowest point of the chin on the skin (Multi-PIE 68 point 8, ICT landmark vertex)",
    "face_nasion": "skin nasion, top of the nose bridge (Multi-PIE 68 point 27)",
    "face_exocanthion_l": "outer corner of the left eye, subject's left (Multi-PIE 68 point 45)",
    "face_exocanthion_r": "outer corner of the right eye, subject's right (Multi-PIE 68 point 36)",
}

LANDMARKS: Mapping[str, str] = {
    **{name: f"long-bone anchor of {bone} (A20 rule: {rule.note})"
       for bone, rule in RULES.items() for name in rule.anchor_names()},
    **PROXY_LANDMARKS,
    **FACE_LANDMARKS,
}
