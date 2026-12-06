"""Cavity event (schema ce-cavity/1) → animated Blender scene (A37).

    blender -b --factory-startup --python runtime/blender/ce_cavity_event.py -- \
        --input builds/cavity_events/thorax_musket_400.json --out builds/cavity_events/thorax_musket_400.blend \
        [--fps 24] [--slow 200] [--segments 32] [--preview builds/cavity_events/thorax_musket_400.png]

Written by ``scripts/cavity_events_demo.py``. Blender computes nothing physical here: it reads the rings of the event
(path position, arrival time, peak radius, duration) and evaluates the schema's half-sine pulse, the same formula as
``domain/physics/cavity_event.radius_at``. It builds, in canonical coordinates (metres, Z-up):

* ``ce_cavity``: the cavity wall, a tube along the path with one shape key per frame (the temporary cavity opening
  behind the projectile and closing down to the permanent channel);
* ``ce_injury_zone``: the static injured zone beyond the channel, one material per outcome (contusion / rupture);
  sheet layers (thinner than the projectile) are left out;
* ``ce_projectile``: a sphere keyframed along the path, hidden once it has left the body;
* ``ce_cavity_event``: an empty at the entry point, parent of the three, with the event summary as custom properties.

``--slow`` is the slow-motion factor: at 24 fps a real cavity lasts a fraction of one frame, 200× shows it in about a
second. Colours are presentation only. Works with Blender 3.6 and 4.x / 5.x.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

try:
    import bpy  # type: ignore
    from mathutils import Vector  # type: ignore
except ImportError as exc:  # pragma: no cover
    raise SystemExit("run inside Blender: blender -b --python ...") from exc

SCHEMA = "ce-cavity/1"
MIN_RADIUS_M = 1.0e-4            # a ring the projectile has not reached yet is drawn closed
COLOURS = {"cavity": (0.35, 0.02, 0.02), "contusion": (0.25, 0.05, 0.35), "rupture": (0.60, 0.02, 0.02),
           "projectile": (0.25, 0.25, 0.27)}


def radius_at(ring: dict, t: float) -> float:
    """Same pulse as ``cavity_event.radius_at``."""
    tau = t - ring["arrival_s"]
    if tau < 0.0:
        return 0.0
    r_p, peak, dur = ring["permanent_radius_m"], ring["cavity_radius_m"], ring["duration_s"]
    if dur <= 0.0 or tau >= dur or peak <= r_p:
        return r_p
    return r_p + (peak - r_p) * math.sin(math.pi * tau / dur)


def projectile_position(event: dict, t: float):
    rings = event["rings"]
    if t <= 0.0:
        return 0.0
    for r0, r1 in zip(rings, rings[1:]):
        if t <= r1["arrival_s"]:
            span = r1["arrival_s"] - r0["arrival_s"]
            return r0["s_m"] + (r1["s_m"] - r0["s_m"]) * ((t - r0["arrival_s"]) / span if span > 0.0 else 1.0)
    return None if event["summary"]["exited"] else event["path_length_m"]


def material(name: str, colour, roughness: float = 0.25, alpha: float = 1.0, metallic: float = 0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = (colour[0], colour[1], colour[2], 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = alpha
    mat.diffuse_color = (colour[0], colour[1], colour[2], alpha)
    if alpha < 1.0 and hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND"
    return mat


class Frame:
    """Local frame of the event: origin at the entry point, z inward along the path."""

    def __init__(self, event: dict):
        self.o = Vector(event["entry_point_m"])
        self.x, self.y, self.z = (Vector(event["frame"][k]) for k in "xyz")

    def ring(self, s: float, radius: float, segments: int):
        c = self.z * s
        return [c + (self.x * math.cos(a) + self.y * math.sin(a)) * radius
                for a in (2.0 * math.pi * k / segments for k in range(segments))]


def tube(name: str, frame: Frame, stations, segments: int):
    """Open tube through ``stations`` = [(s, radius)], local to the event empty. Returns (object, faces per span)."""
    verts, faces = [], []
    for s, r in stations:
        verts.extend(frame.ring(s, max(r, MIN_RADIUS_M), segments))
    for i in range(len(stations) - 1):
        for k in range(segments):
            a, b = i * segments + k, i * segments + (k + 1) % segments
            faces.append((a, b, b + segments, a + segments))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    mesh.update()
    for poly in mesh.polygons:
        poly.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build(event: dict, fps: float, slow: float, segments: int) -> dict:
    scene = bpy.context.scene
    frame = Frame(event)
    rings = event["rings"]
    dt = 1.0 / (fps * slow)
    n = int(math.ceil(event["duration_s"] / dt)) + 3
    scene.render.fps = int(round(fps))
    scene.frame_start, scene.frame_end = 1, n

    root = bpy.data.objects.new("ce_cavity_event", None)
    root.empty_display_size = 0.05
    root.location = frame.o
    scene.collection.objects.link(root)
    root["ce_schema"] = event["schema"]
    root["ce_segment"] = event["segment"]
    root["ce_bone"] = event["bone"]
    root["ce_slow_motion"] = slow
    root["ce_summary"] = json.dumps(event["summary"])
    root["ce_provenance"] = event["provenance"]

    # cavity wall: basis = final state (permanent channel), one relative shape key per frame
    cavity = tube("ce_cavity", frame, [(r["s_m"], r["permanent_radius_m"]) for r in rings], segments)
    cavity.parent = root
    cavity.data.materials.append(material("ce_cavity_wall", COLOURS["cavity"], roughness=0.15))
    cavity.shape_key_add(name="Basis", from_mix=False)
    for f in range(n):
        t = f * dt
        key = cavity.shape_key_add(name=f"f{f + 1:04d}", from_mix=False)
        for i, r in enumerate(rings):
            pts = frame.ring(r["s_m"], max(radius_at(r, t), MIN_RADIUS_M), segments)
            for k, p in enumerate(pts):
                key.data[i * segments + k].co = p
        for value, at in ((0.0, f), (1.0, f + 1), (0.0, f + 2)):
            if 1 <= at <= n or value == 0.0:
                key.value = value
                key.keyframe_insert("value", frame=at)
    if cavity.data.shape_keys.animation_data and cavity.data.shape_keys.animation_data.action:
        _linear(cavity.data.shape_keys.animation_data.action)

    # injured zone beyond the channel (static), contiguous runs of the same outcome
    zones = 0
    run, run_outcome = [], None
    mats = {k: material(f"ce_{k}", COLOURS[k], roughness=0.6, alpha=0.35) for k in ("contusion", "rupture")}
    for r in rings + [None]:
        outcome = None if r is None or r["sheet"] or r["stretch_radius_m"] <= 0.0 else r["outcome"]
        if outcome != run_outcome:
            if run_outcome is not None and len(run) > 1:
                zone = tube(f"ce_injury_zone_{zones:02d}_{run_outcome}", frame, run, segments)
                zone.parent = root
                zone.data.materials.append(mats[run_outcome])
                zone.display_type = "WIRE"
                zones += 1
            run, run_outcome = [], outcome
        if outcome is not None:
            run.append((r["s_m"], r["stretch_radius_m"]))

    # projectile
    radius = 0.5 * event["projectile"]["diameter_m"]
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, segments=24, ring_count=12, location=(0.0, 0.0, 0.0))
    ball = bpy.context.active_object
    ball.name = "ce_projectile"
    ball.parent = root
    ball.data.materials.append(material("ce_projectile", COLOURS["projectile"], roughness=0.4, metallic=1.0))
    gone = False
    for f in range(n):
        pos = projectile_position(event, f * dt)
        if pos is None:
            if not gone:
                ball.hide_render = ball.hide_viewport = True
                ball.keyframe_insert("hide_render", frame=f + 1)
                ball.keyframe_insert("hide_viewport", frame=f + 1)
                gone = True
            continue
        ball.location = frame.z * pos
        ball.keyframe_insert("location", frame=f + 1)
        if f == 0:
            ball.hide_render = ball.hide_viewport = False
            ball.keyframe_insert("hide_render", frame=1)
            ball.keyframe_insert("hide_viewport", frame=1)
    scene.frame_set(1)
    return {"frames": n, "rings": len(rings), "segments": segments, "shape_keys": n, "injury_zones": zones,
            "vertices": len(cavity.data.vertices), "slow_motion": slow, "fps": fps}


def _linear(action) -> None:
    """Linear interpolation on every curve (classic ``fcurves`` or the layered actions of Blender 4.4+)."""
    curves = []
    if getattr(action, "fcurves", None) is not None and len(action.fcurves):
        curves = list(action.fcurves)
    else:
        for layer in getattr(action, "layers", []):
            for strip in layer.strips:
                for bag in getattr(strip, "channelbags", []):
                    curves.extend(bag.fcurves)
    for fc in curves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


def preview(event: dict, path: Path, at_frame: int) -> None:
    """One Cycles still from the side (+X of the path frame), presentation only."""
    scene = bpy.context.scene
    frame = Frame(event)
    mid = frame.o + frame.z * (0.5 * event["path_length_m"])
    span = max(event["path_length_m"], 4.0 * event["summary"]["max_temporary_radius_m"], 0.1)
    cam_data = bpy.data.cameras.new("ce_preview_cam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = span * 1.3
    cam = bpy.data.objects.new("ce_preview_cam", cam_data)
    scene.collection.objects.link(cam)
    cam.location = mid + frame.x * 1.0 + frame.y * 0.25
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
    ap.add_argument("--preview", type=Path, default=None, help="PNG still at the frame of the widest cavity")
    args = ap.parse_args(argv)
    event = json.loads(args.input.read_text(encoding="utf-8"))
    if event.get("schema") != SCHEMA:
        raise SystemExit(f"unknown schema {event.get('schema')!r}, expected {SCHEMA}")
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    report = build(event, args.fps, args.slow, args.segments)
    report["input"] = args.input.as_posix()
    if args.preview is not None:
        widest = max(event["rings"], key=lambda r: r["cavity_radius_m"])
        t_peak = widest["arrival_s"] + 0.5 * widest["duration_s"]
        at = int(round(t_peak * args.fps * args.slow)) + 1
        args.preview.parent.mkdir(parents=True, exist_ok=True)
        preview(event, args.preview.resolve(), at)
        report["preview"] = args.preview.as_posix()
        report["preview_frame"] = at
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(args.out.resolve()))
        report["blend"] = args.out.as_posix()
    print("CE_CAVITY_EVENT " + json.dumps(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
