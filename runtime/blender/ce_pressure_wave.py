"""Pressure-wave event (schema ce-pressure-wave/1) → animated Blender scene (A38).

    blender -b --factory-startup --python runtime/blender/ce_pressure_wave.py -- \
        --input builds/pressure_waves/thorax_mace.json --out builds/pressure_waves/thorax_mace.blend \
        [--fps 24] [--slow 200] [--segments 32] [--preview builds/pressure_waves/thorax_mace.png]

Written by ``scripts/pressure_wave_demo.py``. Blender computes nothing physical here: it reads the samples of the
event (depth, arrival time) and the zones (grade, depth, radius). It builds, in canonical coordinates (metres, Z-up):

* ``ce_wall_patch``: the disc of wall that moves, on the outer surface (static);
* ``ce_wave_front``: a disc that travels through the content with the arrival times of the samples;
* ``ce_zone_<grade>``: one half-ellipsoid per injury grade (trace / contusion / severe) under the inner face of the
  wall, growing as the front passes (its scale along the path is keyframed); the event gives every
  zone the patch radius, and each deeper grade is drawn 10 % narrower so the shells can be told apart;
* ``ce_pressure_wave``: an empty at the contact point, parent of the rest, with the event summary as custom properties.

``--slow`` is the slow-motion factor: the wave crosses a lung in about 5 ms and the blow lasts about 10 ms; 200× shows
it in two to three seconds. Colours are presentation only. Works with Blender 3.6 and 4.x / 5.x.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

try:
    import bpy  # type: ignore
    from mathutils import Matrix, Vector  # type: ignore
except ImportError as exc:  # pragma: no cover
    raise SystemExit("run inside Blender: blender -b --python ...") from exc

SCHEMA = "ce-pressure-wave/1"
MIN_SCALE = 1.0e-4
NESTING = 0.9                    # presentation: each deeper grade is drawn 10 % narrower so the shells do not coincide
COLOURS = {"trace": (0.85, 0.55, 0.20), "contusion": (0.45, 0.05, 0.35), "severe": (0.25, 0.0, 0.05),
           "front": (0.2, 0.5, 0.9), "patch": (0.6, 0.6, 0.6)}


def front_depth(event: dict, t: float):
    """Same interpolation as ``pressure_wave.front_depth_m``."""
    s = event["samples"]
    if not s or t < s[0]["arrival_s"]:
        return None
    for s0, s1 in zip(s, s[1:]):
        if t <= s1["arrival_s"]:
            span = s1["arrival_s"] - s0["arrival_s"]
            return s0["z_m"] + (s1["z_m"] - s0["z_m"]) * ((t - s0["arrival_s"]) / span if span > 0.0 else 1.0)
    return s[-1]["z_m"]


def material(name: str, colour, alpha: float = 1.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (colour[0], colour[1], colour[2], 1.0)
        bsdf.inputs["Roughness"].default_value = 0.5
        if "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = alpha
    mat.diffuse_color = (colour[0], colour[1], colour[2], alpha)
    if alpha < 1.0 and hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND"
    return mat


def add(name: str, verts, faces, parent, local: Matrix, mat):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.parent = parent
    obj.matrix_local = local
    obj.data.materials.append(mat)
    return obj


def disc(radius: float, segments: int):
    verts = [(0.0, 0.0, 0.0)] + [(radius * math.cos(2.0 * math.pi * k / segments),
                                  radius * math.sin(2.0 * math.pi * k / segments), 0.0) for k in range(segments)]
    return verts, [(0, 1 + k, 1 + (k + 1) % segments) for k in range(segments)]


def half_ellipsoid(radius: float, depth: float, segments: int, rings: int = 12):
    """Flat face at z = 0, pole at z = depth (local frame of the event, z inward)."""
    verts, faces = [], []
    for i in range(rings):
        lat = 0.5 * math.pi * i / rings
        for k in range(segments):
            lon = 2.0 * math.pi * k / segments
            verts.append((radius * math.cos(lat) * math.cos(lon), radius * math.cos(lat) * math.sin(lon),
                          depth * math.sin(lat)))
    verts.append((0.0, 0.0, depth))
    for i in range(rings - 1):
        for k in range(segments):
            a, b = i * segments + k, i * segments + (k + 1) % segments
            faces.append((a, b, b + segments, a + segments))
    top = (rings - 1) * segments
    faces.extend((top + k, top + (k + 1) % segments, len(verts) - 1) for k in range(segments))
    return verts, faces


def build(event: dict, fps: float, slow: float, segments: int) -> dict:
    scene = bpy.context.scene
    dt = 1.0 / (fps * slow)
    n = int(math.ceil(event["duration_s"] / dt)) + 3
    scene.render.fps = int(round(fps))
    scene.frame_start, scene.frame_end = 1, n
    x, y, z = (Vector(event["frame"][k]) for k in "xyz")
    basis = Matrix((x, y, z)).transposed().to_4x4()          # columns = frame axes

    def at(depth: float) -> Matrix:
        return Matrix.Translation(z * depth) @ basis

    root = bpy.data.objects.new("ce_pressure_wave", None)
    root.empty_display_size = 0.05
    root.location = Vector(event["entry_point_m"])
    scene.collection.objects.link(root)
    root["ce_schema"] = event["schema"]
    root["ce_segment"] = event["segment"]
    root["ce_bone"] = event["bone"]
    root["ce_slow_motion"] = slow
    root["ce_summary"] = json.dumps(event["summary"])
    root["ce_provenance"] = event["provenance"]

    start, radius = event["content_start_m"], event["patch_radius_m"]
    v, f = disc(radius, segments)
    patch = add("ce_wall_patch", v, f, root, at(0.0), material("ce_wall_patch", COLOURS["patch"], 0.4))
    patch.display_type = "WIRE"
    front = add("ce_wave_front", v, f, root, at(start), material("ce_wave_front", COLOURS["front"], 0.5))
    zones = []
    for index, zone in enumerate(event["zones"]):
        v, f = half_ellipsoid(zone["radius_m"] * NESTING ** index, zone["depth_m"], segments)
        obj = add(f"ce_zone_{zone['grade']}", v, f, root, at(start),
                  material(f"ce_{zone['grade']}", COLOURS[zone["grade"]], 0.25))
        obj["ce_threshold_pa"] = zone["threshold_pa"]
        obj["ce_volume_m3"] = zone["volume_m3"]
        zones.append((obj, zone["depth_m"]))

    shown = None
    for i in range(n):
        depth = front_depth(event, i * dt)
        visible = depth is not None and i * dt <= event["samples"][-1]["arrival_s"] + dt
        if visible != shown:
            front.hide_render = front.hide_viewport = not visible
            front.keyframe_insert("hide_render", frame=i + 1)
            front.keyframe_insert("hide_viewport", frame=i + 1)
            shown = visible
        if depth is not None:
            front.location = z * (start + depth)
            front.keyframe_insert("location", frame=i + 1)
        for obj, zone_depth in zones:
            reached = 0.0 if depth is None else min(depth, zone_depth) / zone_depth
            obj.scale = (1.0, 1.0, max(reached, MIN_SCALE))
            obj.keyframe_insert("scale", frame=i + 1)
    scene.frame_set(1)
    return {"frames": n, "samples": len(event["samples"]), "zones": [o.name for o, _ in zones], "slow_motion": slow,
            "fps": fps}


def preview(event: dict, path: Path, at_frame: int) -> None:
    """One Cycles still from the side (+X of the event frame), presentation only."""
    scene = bpy.context.scene
    o = Vector(event["entry_point_m"])
    x, y, z = (Vector(event["frame"][k]) for k in "xyz")
    span = event["content_start_m"] + event["samples"][-1]["z_m"]
    mid = o + z * (0.5 * span)
    cam_data = bpy.data.cameras.new("ce_preview_cam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = max(span, 2.0 * event["patch_radius_m"] * 16.0 / 9.0) * 1.3
    cam = bpy.data.objects.new("ce_preview_cam", cam_data)
    scene.collection.objects.link(cam)
    cam.location = mid + x * 1.0 + y * 0.25
    cam.rotation_euler = (mid - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    sun = bpy.data.objects.new("ce_preview_sun", bpy.data.lights.new("ce_preview_sun", "SUN"))
    sun.data.energy = 4.0
    sun.rotation_euler = cam.rotation_euler
    scene.collection.objects.link(sun)
    if scene.world is None:
        scene.world = bpy.data.worlds.new("ce_world")
    scene.world.color = (0.8, 0.8, 0.8)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 16
    scene.cycles.device = "CPU"
    scene.render.resolution_x, scene.render.resolution_y = 960, 540
    scene.render.filepath = str(path)
    scene.frame_set(at_frame)
    bpy.ops.render.render(write_still=True)


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--input", required=True, type=Path)
    ap.add_argument("--out", type=Path, default=None, help=".blend to save")
    ap.add_argument("--fps", type=float, default=24.0)
    ap.add_argument("--slow", type=float, default=200.0)
    ap.add_argument("--segments", type=int, default=32)
    ap.add_argument("--preview", type=Path, default=None, help="PNG still when the front is halfway through")
    args = ap.parse_args(argv)
    event = json.loads(args.input.read_text(encoding="utf-8"))
    if event.get("schema") != SCHEMA:
        raise SystemExit(f"unknown schema {event.get('schema')!r}, expected {SCHEMA}")
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    report = build(event, args.fps, args.slow, args.segments)
    report["input"] = args.input.as_posix()
    if args.preview is not None:
        half = event["samples"][len(event["samples"]) // 2]["arrival_s"]
        at_frame = int(round(half * args.fps * args.slow)) + 1
        args.preview.parent.mkdir(parents=True, exist_ok=True)
        preview(event, args.preview.resolve(), at_frame)
        report["preview"] = args.preview.as_posix()
        report["preview_frame"] = at_frame
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(args.out.resolve()))
        report["blend"] = args.out.as_posix()
    print("CE_PRESSURE_WAVE " + json.dumps(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
