"""Minimal glTF 2.0 binary writer for one mesh with named morph targets (Decision 96; stdlib only).

Input is in the canonical frame (Z-up, -Y forward, metres); output is glTF Y-up (+Z forward) via
:func:`.gltf.canonical_to_gltf`. Morph targets are stored as POSITION offsets; their names go in
``mesh.extras.targetNames``, which Blender's glTF importer turns into shape keys and Godot into blend shapes.
"""

from __future__ import annotations

import json
import math
import struct
from typing import Dict, List, Mapping, Sequence, Tuple

from .gltf import canonical_to_gltf

Vec = Tuple[float, float, float]
FLOAT, UINT32 = 5126, 5125
ARRAY_BUFFER, ELEMENT_ARRAY_BUFFER = 34962, 34963


def vertex_normals(verts: Sequence[Vec], tris: Sequence[Tuple[int, int, int]]) -> List[Vec]:
    acc = [[0.0, 0.0, 0.0] for _ in verts]
    for a, b, c in tris:
        p, q, r = verts[a], verts[b], verts[c]
        u = (q[0] - p[0], q[1] - p[1], q[2] - p[2])
        w = (r[0] - p[0], r[1] - p[1], r[2] - p[2])
        n = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
        for i in (a, b, c):
            acc[i][0] += n[0]
            acc[i][1] += n[1]
            acc[i][2] += n[2]
    out = []
    for n in acc:
        length = math.sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2])
        out.append((n[0] / length, n[1] / length, n[2] / length) if length > 0 else (0.0, 0.0, 1.0))
    return out


def write_glb(name: str, verts: Sequence[Vec], tris: Sequence[Tuple[int, int, int]],
              targets: Mapping[str, Sequence[Vec]], extras: Mapping[str, object] = None) -> bytes:
    """GLB bytes: one node, one mesh, one triangle primitive, ``targets`` as named POSITION morph targets
    (absolute positions in, offsets out). Deterministic for the same input."""
    names = list(targets)
    base = [canonical_to_gltf(v) for v in verts]
    normals = [canonical_to_gltf(n) for n in vertex_normals(verts, tris)]
    blob = bytearray()
    views: List[Dict[str, object]] = []
    accessors: List[Dict[str, object]] = []

    def add(data: bytes, target: int, count: int, ctype: int, kind: str, mins=None, maxs=None) -> int:
        while len(blob) % 4:
            blob.append(0)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data), "target": target})
        blob.extend(data)
        acc: Dict[str, object] = {"bufferView": len(views) - 1, "componentType": ctype, "count": count, "type": kind}
        if mins is not None:
            acc["min"], acc["max"] = mins, maxs
        accessors.append(acc)
        return len(accessors) - 1

    def vec3(values: Sequence[Vec]) -> int:
        packed = struct.pack(f"<{3 * len(values)}f", *[c for v in values for c in v])
        f32 = [struct.unpack_from("<3f", packed, 12 * i) for i in range(len(values))]
        mins = [min(v[a] for v in f32) for a in range(3)]
        maxs = [max(v[a] for v in f32) for a in range(3)]
        return add(packed, ARRAY_BUFFER, len(values), FLOAT, "VEC3", mins, maxs)

    pos = vec3(base)
    nrm = add(struct.pack(f"<{3 * len(normals)}f", *[c for v in normals for c in v]), ARRAY_BUFFER, len(normals),
              FLOAT, "VEC3")
    idx = add(struct.pack(f"<{3 * len(tris)}I", *[i for t in tris for i in t]), ELEMENT_ARRAY_BUFFER, 3 * len(tris),
              UINT32, "SCALAR")
    target_acc = []
    for n in names:
        moved = [canonical_to_gltf(v) for v in targets[n]]
        target_acc.append({"POSITION": vec3([(m[0] - b[0], m[1] - b[1], m[2] - b[2]) for m, b in zip(moved, base)])})
    while len(blob) % 4:
        blob.append(0)
    mesh_extras = {"targetNames": names, **(dict(extras) if extras else {})}
    gltf = {
        "asset": {"version": "2.0", "generator": "Character Engine export/morph_glb.py"},
        "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": name, "mesh": 0}],
        "meshes": [{"name": name, "primitives": [{"attributes": {"POSITION": pos, "NORMAL": nrm}, "indices": idx,
                                                  "mode": 4, **({"targets": target_acc} if target_acc else {})}],
                    **({"weights": [0.0] * len(names)} if names else {}), "extras": mesh_extras}],
        "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(blob)}],
    }
    js = json.dumps(gltf, separators=(",", ":"), sort_keys=True).encode("utf-8")
    js += b" " * (-len(js) % 4)
    total = 12 + 8 + len(js) + 8 + len(blob)
    return (struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js
            + struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))


def read_glb(data: bytes) -> Tuple[dict, bytes]:
    """(json, bin chunk) of a GLB; for tests and checks."""
    magic, version, _ = struct.unpack_from("<III", data, 0)
    if magic != 0x46546C67 or version != 2:
        raise ValueError("not a glTF 2.0 binary")
    jlen, _ = struct.unpack_from("<II", data, 12)
    gltf = json.loads(data[20:20 + jlen])
    blen, _ = struct.unpack_from("<II", data, 20 + jlen)
    return gltf, data[28 + jlen:28 + jlen + blen]
