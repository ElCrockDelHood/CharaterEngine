"""Asset manifest contract and validator (Decision 61, IN FORCE with the adjustments of Decision 90).

Every mesh asset (bone, muscle, tendon, ligament, fascia, fat, skin) that is fitted onto the canonical rig enters with a
JSON manifest. This module validates that manifest in pure Python, **before** Blender opens the file:

* schema, value types and the closed list of fields (an unknown field, such as a misspelt one, is rejected);
* licence, author and origin are present and actually read (placeholders such as ``"…"`` are rejected, Decision 46);
* ``licence_terms``: licence id and the flags that decide shipping, checked against the id (``licence.py``); the
  licence gate blocks non-commercial or internal-only assets from game and commercial builds;
* ``quality_level`` Q0-Q3 (Decision 89, proposal §6) and ``template`` with the reference stature;
* ``sha256`` is a 64-digit hex digest (``verify_sha256`` compares it with the file bytes the caller read);
* every ``canonical_bone`` exists among the 208 canonical nodes, with the side semantics of the skeleton
  (``midline`` = the name itself; ``L`` / ``R`` / ``mirror`` = ``<BONE>_L`` and ``<BONE>_R``);
* provenance per file, and optionally per part (a part without one inherits the file's);
* anchor landmarks belong to the closed list of ``landmarks.py`` (it grows as each asset enters);
* a rigid part (layer ``bone``) carries at least 3 non-collinear anchors, so position, rotation **and roll** are fixed;
* muscle / tendon attachments agree with the ``MUSCLES`` catalogue (topology PROVEN); a ligament names the bones
  of its two ends, both canonical (they may be the same bone: the coracoacromial ligament joins coracoid and acromion).

Skin, fat and fascia bound by vertex weights (``binding: "skinned"``) are **defined but not in force**: such a manifest
is rejected until the first real weighted mesh; :func:`skin_weight_issues` already states the rule (RG-5 of Decision
89: at most 4 influences in game, 8 in cinema, weights summing to 1 ± 1e-4).

Fitting tolerances are not kept here: :func:`fit_tolerances` reads AN-1 and AN-3 from ``domain/quality`` (Decision 89),
the single source. No I/O here: the caller reads the JSON and the canonical node names.
"""

from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, Mapping, Optional, Sequence, Tuple

from ..anatomy.reference.source import ProvenanceState
from ..character.templates import TEMPLATES
from ..quality import tolerances as quality
from ..tissue.muscles import MUSCLES, MuscleSpec
from . import licence as lic
from .landmarks import LANDMARKS
from .normalize import AXES

Vec = Tuple[float, float, float]

STATUS = "IN_FORCE"     # Decision 61, in force with the adjustments of Decision 90 (owner, 2026-12-03)
LAYERS: Tuple[str, ...] = ("bone", "muscle", "tendon", "ligament", "fascia", "fat", "skin")   # ligament: A25
RIGID_LAYERS: Tuple[str, ...] = ("bone",)
ATTACHMENT_LAYERS: Tuple[str, ...] = ("muscle", "tendon")
BONE_TO_BONE_LAYERS: Tuple[str, ...] = ("ligament",)
SKINNED_LAYERS: Tuple[str, ...] = ("skin", "fat", "fascia")
BINDINGS: Tuple[str, ...] = ("rigid", "skinned")
SKINNED_IN_FORCE = False          # defined, not in force until the first real weighted mesh (owner, 2026-12-03)
MAX_INFLUENCES: Mapping[str, int] = {"game": 4, "cinema": 8}   # RG-5 of Decision 89 (target, not in force)
WEIGHT_SUM_TOLERANCE = 1e-4
SIDES: Tuple[str, ...] = ("L", "R", "mirror", "midline")
QUALITY_LEVELS: Tuple[str, ...] = ("Q0", "Q1", "Q2", "Q3")     # proxy, game, work, cinema (proposal §6)
STATURE_RANGE_M: Tuple[float, float] = (0.5, 2.5)
SOURCE_UNITS: Mapping[str, float] = {"m": 1.0, "cm": 0.01, "mm": 0.001}
FILE_EXTENSIONS: Tuple[str, ...] = (".glb", ".gltf", ".obj", ".ply")   # what the Blender 3.6 addon imports
MIN_RIGID_ANCHORS = 3   # geometry: 3 non-collinear points fix a rigid frame including roll

REQUIRED_FIELDS: Tuple[str, ...] = (
    "asset_id", "file", "sha256", "layer", "parts", "source_units", "up", "forward",
    "licence", "licence_terms", "author", "origin_url", "provenance", "quality_level", "template",
)
OPTIONAL_FIELDS: Tuple[str, ...] = ("attachments", "note", "binding")
PART_FIELDS: Tuple[str, ...] = ("mesh", "canonical_bone", "side", "anchors", "provenance")
# Values that mean "nobody read it yet" — a manifest carrying them is rejected (Decision 46).
PLACEHOLDER_TEXT = frozenset({"", "…", "...", "?", "tbd", "todo", "unknown", "pending", "n/a", "na", "none"})

_ASSET_ID = re.compile(r"^[a-z0-9][a-z0-9_\-]*$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")


def fit_tolerances() -> Dict[str, quality.Tolerance]:
    """The fitting tolerances in force, read from Decision 89 (single source): AN-1 anchor RMS, AN-3 mirror."""
    return {"anchor_rms": quality.tolerance("AN-1"), "mirror_symmetry": quality.tolerance("AN-3")}


@dataclass(frozen=True)
class Anchor:
    landmark: str
    point: Vec            # asset space, source units, before normalisation


@dataclass(frozen=True)
class Part:
    mesh: str
    canonical_bone: str   # base name, no _L/_R
    side: str
    anchors: Tuple[Anchor, ...]
    provenance: Optional[ProvenanceState] = None   # None = the file's provenance

    def target_nodes(self) -> Tuple[str, ...]:
        """Canonical node names this part is fitted to."""
        if self.side == "midline":
            return (self.canonical_bone,)
        if self.side == "mirror":
            return (f"{self.canonical_bone}_L", f"{self.canonical_bone}_R")
        return (f"{self.canonical_bone}_{self.side}",)


@dataclass(frozen=True)
class Attachment:
    structure: str        # muscle or ligament base name, no _L/_R
    origin_bone: str
    insertion_bone: str

    @property
    def muscle(self) -> str:      # kept for callers of the first contract
        return self.structure


@dataclass(frozen=True)
class AssetManifest:
    asset_id: str
    file: str
    sha256: str
    layer: str
    parts: Tuple[Part, ...]
    attachments: Tuple[Attachment, ...]
    source_units: str
    up: str
    forward: str
    licence: str
    licence_terms: lic.LicenceTerms
    author: str
    origin_url: str
    provenance: ProvenanceState
    quality_level: str
    template: str
    stature_m: float
    binding: str = "rigid"

    @property
    def unit_scale(self) -> float:
        return SOURCE_UNITS[self.source_units]

    def part_provenance(self, part: Part) -> ProvenanceState:
        return part.provenance or self.provenance


@dataclass(frozen=True)
class ManifestIssue:
    code: str
    path: str
    message: str


@dataclass(frozen=True)
class ManifestReport:
    issues: Tuple[ManifestIssue, ...]
    manifest: Optional[AssetManifest] = None
    status: str = field(default=STATUS)

    @property
    def ok(self) -> bool:
        return not self.issues

    def codes(self) -> Tuple[str, ...]:
        return tuple(i.code for i in self.issues)


def _base(name: str) -> str:
    return name[:-2] if name.endswith(("_L", "_R")) else name


def _is_read_text(value: Any) -> bool:
    return isinstance(value, str) and value.strip().lower() not in PLACEHOLDER_TEXT


def _point(value: Any) -> Optional[Vec]:
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        return None
    if not all(isinstance(c, (int, float)) and not isinstance(c, bool) and math.isfinite(c) for c in value):
        return None
    return (float(value[0]), float(value[1]), float(value[2]))


def _provenance(value: Any) -> Optional[ProvenanceState]:
    try:
        return ProvenanceState[value] if isinstance(value, str) else None
    except KeyError:
        return None


def _non_collinear(points: Sequence[Vec]) -> bool:
    """True if some triple of points spans a triangle (relative test, scale-free)."""
    span = max((math.dist(a, b) for a in points for b in points), default=0.0)
    if span == 0.0:
        return False
    for i in range(len(points)):
        for j in range(i + 1, len(points)):
            for k in range(j + 1, len(points)):
                a, b, c = points[i], points[j], points[k]
                u = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
                v = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
                cross = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
                if math.sqrt(sum(x * x for x in cross)) > 1e-9 * span * span:   # numerical degeneracy guard
                    return True
    return False


def _bone_exists(base: str, nodes: frozenset) -> bool:
    return base in nodes or (f"{base}_L" in nodes and f"{base}_R" in nodes)


def skin_weight_issues(weights: Sequence[Mapping[str, float]], profile: str) -> Tuple[str, ...]:
    """Rule for vertex weights of a skinned mesh (defined, not in force): one message per offending vertex."""
    limit = MAX_INFLUENCES[profile]
    out = []
    for i, w in enumerate(weights):
        used = {k: v for k, v in w.items() if v > 0.0}
        if len(used) > limit:
            out.append(f"vertex {i}: {len(used)} influences > {limit} ({profile})")
        if abs(sum(used.values()) - 1.0) > WEIGHT_SUM_TOLERANCE:
            out.append(f"vertex {i}: weights sum to {sum(used.values()):.6f}")
    return tuple(out)


def validate_manifest(raw: Any, canonical_nodes: Iterable[str],
                      muscles: Optional[Mapping[str, MuscleSpec]] = None,
                      known_landmarks: Optional[Iterable[str]] = None) -> ManifestReport:
    """Validate a decoded manifest (dict) against the canonical node names; never raises on bad input.

    ``known_landmarks`` defaults to the closed list of ``landmarks.py``."""
    nodes = frozenset(canonical_nodes)
    catalogue = MUSCLES if muscles is None else muscles
    landmarks = frozenset(LANDMARKS if known_landmarks is None else known_landmarks)
    issues = []

    def bad(code: str, path: str, message: str) -> None:
        issues.append(ManifestIssue(code, path, message))

    if not isinstance(raw, Mapping):
        bad("not_an_object", "$", "manifest must be a JSON object")
        return ManifestReport(tuple(issues))

    for key in REQUIRED_FIELDS:
        if key not in raw:
            bad("missing_field", key, f"required field '{key}' is missing")
    for key in sorted(set(raw) - set(REQUIRED_FIELDS) - set(OPTIONAL_FIELDS)):
        bad("unknown_field", key, f"'{key}' is not a manifest field (allowed: {sorted(REQUIRED_FIELDS + OPTIONAL_FIELDS)})")

    asset_id = raw.get("asset_id")
    if "asset_id" in raw and not (isinstance(asset_id, str) and _ASSET_ID.match(asset_id)):
        bad("bad_asset_id", "asset_id", "lowercase letters, digits, '_' or '-'")

    file_name = raw.get("file")
    if "file" in raw:
        if not isinstance(file_name, str) or not file_name or any(s in file_name for s in ("/", "\\", "..")):
            bad("bad_file", "file", "plain file name, no directories")
        elif not file_name.lower().endswith(FILE_EXTENSIONS):
            bad("bad_file", "file", f"extension must be one of {FILE_EXTENSIONS}")

    sha = raw.get("sha256")
    if "sha256" in raw and not (isinstance(sha, str) and _SHA256.match(sha)):
        bad("bad_sha256", "sha256", "64 lowercase hex digits of the file bytes")

    layer = raw.get("layer")
    if "layer" in raw and layer not in LAYERS:
        bad("bad_layer", "layer", f"one of {LAYERS}")

    binding = raw.get("binding", "rigid")
    if binding not in BINDINGS:
        bad("bad_binding", "binding", f"one of {BINDINGS}")
    elif binding == "skinned":
        if layer not in SKINNED_LAYERS:
            bad("bad_binding", "binding", f"'skinned' is for {SKINNED_LAYERS}")
        elif not SKINNED_IN_FORCE:
            bad("binding_not_in_force", "binding",
                "skinned binding is defined but not in force until the first real weighted mesh (Decision 90)")

    units = raw.get("source_units")
    if "source_units" in raw and units not in SOURCE_UNITS:
        bad("bad_units", "source_units", f"one of {tuple(SOURCE_UNITS)}")

    up, forward = raw.get("up"), raw.get("forward")
    for key, axis in (("up", up), ("forward", forward)):
        if key in raw and axis not in AXES:
            bad("bad_axis", key, f"one of {sorted(AXES)}")
    if up in AXES and forward in AXES and sum(a * b for a, b in zip(AXES[up], AXES[forward])) != 0:
        bad("bad_axis", "forward", "up and forward must be perpendicular")

    for key, code in (("licence", "licence_not_read"), ("author", "author_not_read"),
                      ("origin_url", "origin_not_read")):
        if key in raw and not _is_read_text(raw.get(key)):
            bad(code, key, f"'{key}' must be the value actually read from the source (Decision 46)")

    if "licence_terms" in raw:
        for code, path, message in lic.terms_issues(raw.get("licence_terms")):
            bad(code, path, message)

    quality_level = raw.get("quality_level")
    if "quality_level" in raw and quality_level not in QUALITY_LEVELS:
        bad("bad_quality_level", "quality_level", f"one of {QUALITY_LEVELS}")

    template = raw.get("template")
    template_id, stature = None, None
    if "template" in raw:
        if not isinstance(template, Mapping) or set(template) != {"id", "stature_m"}:
            bad("bad_template", "template", "object with 'id' and 'stature_m'")
        else:
            template_id, stature = template.get("id"), template.get("stature_m")
            if template_id not in TEMPLATES:
                bad("unknown_template", "template.id", f"one of {sorted(TEMPLATES)}")
            if not (isinstance(stature, (int, float)) and not isinstance(stature, bool)
                    and STATURE_RANGE_M[0] <= stature <= STATURE_RANGE_M[1]):
                bad("bad_template", "template.stature_m", f"metres, {STATURE_RANGE_M[0]} to {STATURE_RANGE_M[1]}")

    provenance = None
    if "provenance" in raw:
        provenance = _provenance(raw.get("provenance"))
        if provenance is None:
            bad("bad_provenance", "provenance", f"one of {[p.name for p in ProvenanceState]}")

    parts = []
    raw_parts = raw.get("parts")
    if "parts" in raw and (not isinstance(raw_parts, list) or not raw_parts):
        bad("no_parts", "parts", "at least one part")
        raw_parts = []
    for i, rp in enumerate(raw_parts or []):
        p = f"parts[{i}]"
        if not isinstance(rp, Mapping):
            bad("bad_part", p, "part must be an object")
            continue
        for key in sorted(set(rp) - set(PART_FIELDS)):
            bad("unknown_field", f"{p}.{key}", f"not a part field (allowed: {list(PART_FIELDS)})")
        mesh, bone, side = rp.get("mesh"), rp.get("canonical_bone"), rp.get("side")
        part_prov = None
        if "provenance" in rp:
            part_prov = _provenance(rp.get("provenance"))
            if part_prov is None:
                bad("bad_provenance", f"{p}.provenance", f"one of {[x.name for x in ProvenanceState]}")
        if not isinstance(mesh, str) or not mesh:
            bad("bad_part", f"{p}.mesh", "mesh name inside the file")
        if side not in SIDES:
            bad("bad_side", f"{p}.side", f"one of {SIDES}")
        if not isinstance(bone, str) or not bone:
            bad("unknown_bone", f"{p}.canonical_bone", "canonical bone base name required")
        elif bone.endswith(("_L", "_R")):
            bad("bone_has_side", f"{p}.canonical_bone", "use the base name; the side goes in 'side'")
        elif side in SIDES:
            wanted = Part("", bone, side, ()).target_nodes()
            missing = [n for n in wanted if n not in nodes]
            if missing:
                bad("unknown_bone", f"{p}.canonical_bone",
                    f"not among the {len(nodes)} canonical nodes for side '{side}': {missing}")
        anchors = []
        raw_anchors = rp.get("anchors", [])
        if not isinstance(raw_anchors, list):
            bad("bad_anchor", f"{p}.anchors", "list of anchors")
            raw_anchors = []
        for j, ra in enumerate(raw_anchors):
            a = f"{p}.anchors[{j}]"
            name = ra.get("landmark") if isinstance(ra, Mapping) else None
            point = _point(ra.get("vertex_or_point")) if isinstance(ra, Mapping) else None
            if not isinstance(name, str) or not name:
                bad("bad_anchor", f"{a}.landmark", "landmark name required")
                continue
            if name not in landmarks:
                bad("unknown_landmark", f"{a}.landmark",
                    f"'{name}' is not in the closed landmark list (add it to domain/assets/landmarks.py with the asset)")
            if point is None:
                bad("bad_anchor", f"{a}.vertex_or_point", "three finite numbers")
                continue
            anchors.append(Anchor(name, point))
        names = [a.landmark for a in anchors]
        if len(set(names)) != len(names):
            bad("duplicate_anchor", f"{p}.anchors", "each landmark once per part")
        if layer in RIGID_LAYERS:
            if len(anchors) < MIN_RIGID_ANCHORS:
                bad("too_few_anchors", f"{p}.anchors",
                    f"rigid part needs >= {MIN_RIGID_ANCHORS} anchors (position, rotation and roll), got {len(anchors)}")
            elif not _non_collinear([a.point for a in anchors]):
                bad("collinear_anchors", f"{p}.anchors", "anchors are collinear: roll is undefined")
        if isinstance(mesh, str) and isinstance(bone, str) and side in SIDES:
            parts.append(Part(mesh, bone, side, tuple(anchors), part_prov))

    attachments = []
    raw_att = raw.get("attachments", [])
    if not isinstance(raw_att, list):
        bad("bad_attachment", "attachments", "list of attachments")
        raw_att = []
    if layer in ATTACHMENT_LAYERS + BONE_TO_BONE_LAYERS and not raw_att:
        what = "origin / insertion per muscle" if layer in ATTACHMENT_LAYERS else "the two bones the ligament joins"
        bad("missing_attachments", "attachments", f"layer '{layer}' needs {what}")
    for k, rt in enumerate(raw_att):
        t = f"attachments[{k}]"
        if not isinstance(rt, Mapping):
            bad("bad_attachment", t, "attachment must be an object")
            continue
        key = "ligament" if layer in BONE_TO_BONE_LAYERS else "muscle"
        name, origin, insertion = rt.get(key), rt.get("origin_bone"), rt.get("insertion_bone")
        for extra in sorted(set(rt) - {key, "origin_bone", "insertion_bone"}):
            bad("unknown_field", f"{t}.{extra}", f"an attachment of layer '{layer}' has {key}, origin_bone, insertion_bone")
        if not all(isinstance(x, str) and x for x in (name, origin, insertion)):
            bad("bad_attachment", t, f"{key}, origin_bone and insertion_bone are required")
            continue
        if layer in BONE_TO_BONE_LAYERS:
            for path, b in ((f"{t}.origin_bone", origin), (f"{t}.insertion_bone", insertion)):
                if not _bone_exists(_base(b), nodes):
                    bad("unknown_bone", path, f"'{b}' is not a canonical bone")
        else:
            spec = catalogue.get(name) or catalogue.get(f"{name}_L")
            if spec is None:
                bad("unknown_muscle", f"{t}.muscle", f"'{name}' is not in the MUSCLES catalogue")
            elif (_base(spec.origin_bone), _base(spec.insertion_bone)) != (_base(origin), _base(insertion)):
                bad("attachment_mismatch", t,
                    f"catalogue says {_base(spec.origin_bone)} -> {_base(spec.insertion_bone)}, "
                    f"manifest says {_base(origin)} -> {_base(insertion)}")
        attachments.append(Attachment(name, origin, insertion))

    if issues:
        return ManifestReport(tuple(issues))
    return ManifestReport((), AssetManifest(
        asset_id=asset_id, file=file_name, sha256=sha, layer=layer, parts=tuple(parts),
        attachments=tuple(attachments), source_units=units, up=up, forward=forward,
        licence=raw["licence"], licence_terms=lic.parse_terms(raw["licence_terms"]), author=raw["author"],
        origin_url=raw["origin_url"], provenance=provenance, quality_level=quality_level,
        template=template_id, stature_m=float(stature), binding=binding,
    ))


def verify_sha256(manifest: AssetManifest, file_bytes: bytes) -> bool:
    """True if the SHA-256 of the file bytes (read by the caller) matches the manifest."""
    return hashlib.sha256(file_bytes).hexdigest() == manifest.sha256


def template_mismatch(manifest: AssetManifest, template_id: str, stature_m: float, tolerance_m: float = 0.02):
    """A warning (or None) when an asset made for one body is fitted to another: different template or stature."""
    if manifest.template != template_id:
        return f"{manifest.asset_id} was made for {manifest.template}, fitted to {template_id}"
    if abs(manifest.stature_m - stature_m) > tolerance_m:
        return f"{manifest.asset_id} was made at {manifest.stature_m} m, fitted at {stature_m} m (scaled)"
    return None


def gate(manifests: Iterable[AssetManifest], target: str) -> lic.GateResult:
    """Licence gate over validated manifests: blocks non-commercial / internal assets in game and commercial
    builds, only warns in Blender (owner, 2026-12-03)."""
    return lic.licence_gate(((m.asset_id, m.licence_terms) for m in manifests), target)
