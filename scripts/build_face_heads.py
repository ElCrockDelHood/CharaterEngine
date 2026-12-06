"""Build the production face heads (realistic and stylized, one topology) from ICT-FaceKit Light (Decision 96).

    python scripts/build_face_heads.py                 # write the GLBs and the repo contract
    python scripts/build_face_heads.py --check         # exit 1 if the committed contract is stale

Reads the ICT download kept outside the repo (Decision 46; ``REGISTRO_DESCARGA.md`` there), never the network.
Writes, outside the repo, ``<ict>/out/face_head_{realistic,stylized}_{game,cinema}.glb`` (morph targets named after
ARKit: 20 in game, 51 in cinema), and in the repo ``assets/anatomy/face/``: ``FACE_CONTRACT.json`` (topology, vertex
groups, shape mapping, frame, measurements, RG-6 on the mesh, output hashes) and one Decision 90 manifest per GLB.
Deterministic. Canonical data is read, never written.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from character_engine.domain.assets import face_heads as fh  # noqa: E402
from character_engine.domain.rigging.face import ARKIT_52, GAME_FACE_SHAPES  # noqa: E402
from character_engine.export.morph_glb import write_glb  # noqa: E402
from character_engine.infrastructure.paths import asset  # noqa: E402

CANONICAL = ROOT / "src" / "character_engine" / "data" / "anatomy" / "human_adult_206.json"
ICT_DEFAULT = asset("ICT-FaceKit")
OUT_REPO = ROOT / "assets" / "anatomy" / "face"
TIERS = {"game": ("Q1", GAME_FACE_SHAPES), "cinema": ("Q3", tuple(n for n in ARKIT_52 if n not in fh.MISSING))}


def read_obj(path: Path):
    verts, faces = [], []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("v "):
            verts.append(tuple(float(c) for c in line.split()[1:4]))
        elif line.startswith("f "):
            faces.append([int(t.split("/")[0]) - 1 for t in line.split()[1:]])
    return verts, faces


def y_head() -> float:
    bones = {b["canonical_name"]: b for b in json.loads(CANONICAL.read_text(encoding="utf-8"))["bones"]}
    return (bones["FRONTAL"]["head"]["y"] + bones["OCCIPITAL"]["head"]["y"]) / 2


def build(ict: Path) -> tuple:
    src = ict / "download" / "FaceXModel"
    sha = {}

    def load(name):
        p = src / f"{name}.obj"
        sha[p.name] = hashlib.sha256(p.read_bytes()).hexdigest()
        return read_obj(p)

    neutral_ict, faces = load("generic_neutral_mesh")
    if len(neutral_ict) != fh.ICT_VERTICES:
        raise SystemExit(f"unexpected ICT neutral: {len(neutral_ict)} vertices, expected {fh.ICT_VERTICES}")
    vidx = json.loads((src / "vertex_indices.json").read_text(encoding="utf-8"))
    sha["vertex_indices.json"] = hashlib.sha256((src / "vertex_indices.json").read_bytes()).hexdigest()
    lm_list = vidx["idx_to_landmark_verts"]
    ict_shapes = {n: load(n)[0] for n in fh.ICT_EXPRESSIONS}
    tris = fh.triangles(faces)
    ict_shapes["tongueOut"] = fh.tongue_out(neutral_ict, ict_shapes["jawOpen"], tris)   # hand-modelled, PLACEHOLDER
    lo_g, hi_g = fh.ICT_PARTS["gums_and_tongue"]
    tongue_check = dict(fh.tongue_clearance(neutral_ict, ict_shapes["jawOpen"], ict_shapes["tongueOut"], tris),
                        moved_vertices=sum(a != b for a, b in zip(neutral_ict, ict_shapes["tongueOut"])),
                        moved_outside_gums_and_tongue=sum(a != b for i, (a, b) in enumerate(zip(neutral_ict,
                                                          ict_shapes["tongueOut"])) if not lo_g <= i <= hi_g))

    k, offset = fh.realistic_frame(neutral_ict, lm_list, y_head())
    real = fh.transform(neutral_ict, k, offset)
    lm = fh.landmarks(real, lm_list)
    frame = fh.warp_frame(real, lm)
    styl = [fh.stylize_point(p, frame) for p in real]
    ict_real = {n: fh.transform(v, k, offset) for n, v in ict_shapes.items()}
    shapes = {"realistic": fh.arkit_shapes(real, ict_real)}
    shapes["stylized"] = {n: [fh.stylize_point(p, frame) for p in v] for n, v in shapes["realistic"].items()}
    neutral = {"realistic": real, "stylized": styl}
    styl_lm = fh.landmarks(styl, lm_list)

    regions = fh.regions(real, lm, frame)
    mirror = fh.mirror_map(real, *fh.SKIN)
    outputs, manifests, rg6 = {}, {}, {}
    for style in ("realistic", "stylized"):
        rg6[style] = fh.rg6_mesh(neutral[style], shapes[style], mirror, ARKIT_52)
        for tier, (level, names) in TIERS.items():
            fname = f"face_head_{style}_{tier}.glb"
            targets = {n: shapes[style][n] for n in names}
            glb = write_glb(f"face_head_{style}", neutral[style], tris, targets,
                            {"style": style, "tier": tier, "source": fh.SOURCE["url"] + "@" + fh.SOURCE["commit"],
                             "decisions": [96, 97]})
            outputs[fname] = glb
            pts = styl_lm if style == "stylized" else lm
            manifests[f"face_head_{style}_{tier}.manifest.json"] = manifest(style, tier, level, fname, glb, pts, len(names))
    lod = build_lod(ict, real, tris, shapes, frame, regions, manifests, outputs, lm, styl_lm, sha)
    contract = {
        "decisions": [96, 97],
        "status": "production face topology shared by both styles; shapes are ICT light-stage scans (realistic) and the "
                  "same scans through the stylize warp (stylized); tongueOut is hand-modelled (PLACEHOLDER, no scan)",
        "source": {**fh.SOURCE, "files_sha256": dict(sorted(sha.items()))},
        "topology": {"vertices": fh.ICT_VERTICES, "triangles": len(tris),
                     "triangles_sha256": hashlib.sha256(json.dumps(tris).encode()).hexdigest(),
                     "parts": {n: list(r) for n, r in fh.ICT_PARTS.items()},
                     "landmark_vertices": {n: lm_list[s] for n, s in fh.LANDMARK_SLOTS.items()}},
        "regions": {n: fh.runs(v) for n, v in regions.items()},
        "region_sizes": {n: len(v) for n, v in regions.items()},
        "shapes": {"arkit_from_ict": {n: list(v) for n, v in fh.ARKIT_FROM_ICT.items()},
                   "missing": list(fh.MISSING), "hand_modelled": {"tongueOut": {
                       "provenance": "PLACEHOLDER",
                       "provenance_note": "magnitudes PLACEHOLDER (no normative protrusion length found); the dorsum "
                                          "is found on the ICT mesh; narrowing from constant volume (Kier & Smith "
                                          "1985)",
                       "sculpted_on": "jawOpen", "parameters_ict_cm": fh.TONGUE, "check_with_jawOpen": tongue_check}},
                   "ict_extras_not_exported": list(fh.ICT_EXTRAS),
                   "game": list(GAME_FACE_SHAPES), "cinema": list(TIERS["cinema"][1])},
        "frame": {"metres_per_ict_cm": round(k, 9), "offset_m": [round(c, 6) for c in offset],
                  "rule": "menton->top of skin = (1 - 0.870) x 1.80 m (Drillis, PROVEN); menton at 0.870 x 1.80 m; "
                          "front-back centre of the skin between FRONTAL and OCCIPITAL (PLACEHOLDER)"},
        "measures": {s: {n: round(v, 4) for n, v in fh.head_measures(neutral[s], lm["face_nasion"][2] + 0.02).items()}
                     for s in ("realistic", "stylized")},
        "stylize": {"parameters": fh.STYLIZED.__dict__, **fh.STYLIZED_PROVENANCE,
                    "flipped_skin_triangles": fh.flipped_triangles(real, styl, tris, *fh.SKIN)},
        "rg6_on_mesh": rg6,
        "game_lod1": lod,
        "outputs": {n: {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()} for n, b in sorted(outputs.items())},
    }
    files = {"FACE_CONTRACT.json": (json.dumps(contract, indent=1, sort_keys=True) + "\n").encode("utf-8")}
    files.update({n: (json.dumps(m, indent=1) + "\n").encode("utf-8") for n, m in manifests.items()})
    return files, outputs


def build_lod(ict, real, tris, shapes, frame, regions, manifests, outputs, lm, styl_lm, sha):
    """Game LOD1 (Decision 97): Blender's symmetric collapse of the realistic head (runtime/blender/ce_face_lod.py ->
    <ict>/out/lod1_topology.json); shapes bound barycentrically to the full mesh; stylized = the same warp, so both
    styles share the LOD topology too. Skipped (None) when the topology file is absent."""
    topo_path = ict / "out" / "lod1_topology.json"
    if not topo_path.exists():
        return None
    raw = topo_path.read_bytes()
    sha["lod1_topology.json"] = hashlib.sha256(raw).hexdigest()
    topo = json.loads(raw)
    lod_tris = [tuple(t) for t in topo["tris"]]
    binding = fh.bind([tuple(p) for p in topo["verts"]], real, tris)
    offsets = sorted(abs(b[4]) for b in binding)
    neutral = {"realistic": fh.apply_binding(binding, real, tris)}
    neutral["stylized"] = [fh.stylize_point(p, frame) for p in neutral["realistic"]]
    lod_shapes = {"realistic": {n: fh.apply_binding(binding, shapes["realistic"][n], tris) for n in GAME_FACE_SHAPES}}
    lod_shapes["stylized"] = {n: [fh.stylize_point(p, frame) for p in v] for n, v in lod_shapes["realistic"].items()}
    mirror = fh.mirror_map(neutral["realistic"], 0, len(binding) - 1)
    rg6 = {}
    for style in ("realistic", "stylized"):
        fname = f"face_head_{style}_game_lod1.glb"
        glb = write_glb(f"face_head_{style}_lod1", neutral[style], lod_tris, lod_shapes[style],
                        {"style": style, "tier": "game_lod1", "source": fh.SOURCE["url"] + "@" + fh.SOURCE["commit"],
                         "decisions": [97]})
        outputs[fname] = glb
        m = manifest(style, "game_lod1", "Q1", fname, glb, styl_lm if style == "stylized" else lm, len(GAME_FACE_SHAPES))
        m["note"] += (f" LOD1: Blender collapse decimation ratio {topo['ratio']} with X symmetry, "
                      f"{len(binding)} vertices; shapes transferred by barycentric binding to the full head.")
        manifests[f"face_head_{style}_game_lod1.manifest.json"] = m
        rg6[style] = fh.rg6_mesh(neutral[style], lod_shapes[style], mirror, GAME_FACE_SHAPES)
    lregions = fh.lod_regions(binding, tris, regions)
    return {"vertices": len(binding), "triangles": len(lod_tris), "ratio": topo["ratio"], "blender": topo["blender"],
            "binding_offset_mm": {"p95": round(offsets[int(0.95 * len(offsets))] * 1000, 3),
                                  "max": round(offsets[-1] * 1000, 3)},
            "mirror_pairs": len(mirror), "region_sizes": {n: len(v) for n, v in lregions.items()},
            "regions": {n: fh.runs(v) for n, v in lregions.items()}, "rg6_on_mesh": rg6,
            "flipped_triangles_stylized": fh.flipped_triangles(neutral["realistic"], neutral["stylized"], lod_tris,
                                                               0, len(binding) - 1)}


def manifest(style, tier, level, fname, glb, lm, n_shapes) -> dict:
    real = style == "realistic"
    return {
        "asset_id": f"face_head_{style}_{tier}", "file": fname, "sha256": hashlib.sha256(glb).hexdigest(),
        "layer": "skin",
        "parts": [{"mesh": f"face_head_{style}", "canonical_bone": "CRANIUM", "side": "midline",
                   "anchors": [{"landmark": n, "vertex_or_point": [round(c, 6) for c in lm[n]]}
                               for n in ("face_menton", "face_nasion", "face_exocanthion_l", "face_exocanthion_r")]}],
        "source_units": "m", "up": "+Y", "forward": "+Z",
        "licence": "MIT (ICT-FaceKit: Copyright (c) 2020 USC Institute for Creative Technologies)",
        "licence_terms": {"id": "MIT", "commercial_use": True, "attribution_required": True, "share_alike": False,
                          "internal_only": False,
                          "attribution_text": "ICT-FaceKit (ICT Face Model Light), Copyright (c) 2020 USC Institute "
                                              "for Creative Technologies, MIT License"},
        "author": "USC Institute for Creative Technologies (ICT Face Model Light); adapted by Character Engine, "
                  "scripts/build_face_heads.py",
        "origin_url": f"{fh.SOURCE['url']}/tree/{fh.SOURCE['commit']}",
        "provenance": "DERIVED" if real else "ASSUMED", "quality_level": level,
        "template": {"id": "human_male_adult", "stature_m": 1.8},
        "note": (f"{style} face head, {tier} tier, {n_shapes} ARKit morph targets (tongueOut hand-modelled, PLACEHOLDER); shared "
                 "topology with the other style (Decision 96). "
                 + ("ICT neutral and light-stage expression scans, scaled to the Drillis head height (PROVEN); "
                    "front-back placement PLACEHOLDER" if real else
                    "realistic head and shapes through the baby-schema warp: directions from Glocker et al. 2009, "
                    "magnitudes ASSUMED")
                 + ". The GLB lives outside the repo (C:/DEV/Assets/ICT-FaceKit/out)."),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ict", type=Path, default=ICT_DEFAULT)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    files, outputs = build(a.ict)
    if a.check:
        stale = [n for n, b in files.items() if not (OUT_REPO / n).exists() or (OUT_REPO / n).read_bytes() != b]
        stale += [n for n, b in outputs.items() if not (a.ict / "out" / n).exists()
                  or (a.ict / "out" / n).read_bytes() != b]
        print("STALE: " + ", ".join(stale) if stale else f"OK: {len(files)} contract files and {len(outputs)} GLBs in sync")
        return 1 if stale else 0
    OUT_REPO.mkdir(parents=True, exist_ok=True)
    (a.ict / "out").mkdir(parents=True, exist_ok=True)
    for n, b in files.items():
        (OUT_REPO / n).write_bytes(b)
    for n, b in outputs.items():
        (a.ict / "out" / n).write_bytes(b)
    c = json.loads(files["FACE_CONTRACT.json"])
    print(f"wrote {len(files)} files to {OUT_REPO} and {len(outputs)} GLBs to {a.ict / 'out'}")
    print(json.dumps({"measures": c["measures"], "region_sizes": c["region_sizes"],
                      "flipped": c["stylize"]["flipped_skin_triangles"],
                      "rg6": {s: {k: v for k, v in r.items() if k in ("present", "missing")} for s, r in c["rg6_on_mesh"].items()},
                      "outputs": c["outputs"]}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
