"""Blender 3.6 check of the face heads (Decision 96): import each GLB, read its shape keys, optionally key a face
capture onto them, and render a contact sheet.

    blender -b --factory-startup --python runtime/blender/ce_face_heads_check.py -- \
        --glb-dir C:/DEV/Proyectos/CharacterEngine/assets/ICT-FaceKit/out --out builds/reports/face_heads [--capture file.json] [--no-render]

Writes ``face_heads_report.json`` (vertex counts, shape-key names per file, capture keying result) and, unless
``--no-render``, ``face_heads_sheet.png`` (workbench: rows = styles, columns = poses).
"""

import json
import math
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from character_engine.domain.rigging import face_capture as fc  # noqa: E402
from character_engine.infrastructure.paths import asset  # noqa: E402

POSES = {
    "neutral": {},
    "jawOpen + smile": {"jawOpen": 0.6, "mouthSmileLeft": 0.8, "mouthSmileRight": 0.8},
    "blink + browInnerUp": {"eyeBlinkLeft": 1.0, "eyeBlinkRight": 1.0, "browInnerUp": 1.0},
    "pucker + browDown": {"mouthPucker": 1.0, "browDownLeft": 1.0, "browDownRight": 1.0},
    "sneer L + squint L": {"noseSneerLeft": 1.0, "eyeSquintLeft": 1.0, "cheekSquintLeft": 1.0},
    "jawOpen + tongueOut": {"jawOpen": 0.5, "tongueOut": 1.0},
}


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = {"glb_dir": str(asset("ICT-FaceKit", "out")), "out": str(ROOT / "builds" / "reports" / "face_heads"),
           "capture": None, "render": True, "frames": None}
    i = 0
    while i < len(argv):
        if argv[i] == "--no-render":
            out["render"] = False
            i += 1
        else:
            out[argv[i][2:].replace("-", "_")] = argv[i + 1]
            i += 2
    return out


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_glb(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    meshes = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    return meshes[0]


def shape_names(obj):
    keys = obj.data.shape_keys
    return [k.name for k in keys.key_blocks[1:]] if keys else []


def set_pose(obj, pose):
    for kb in obj.data.shape_keys.key_blocks[1:]:
        kb.value = pose.get(kb.name, 0.0)


def main():
    a = args()
    out = Path(a["out"])
    out.mkdir(parents=True, exist_ok=True)
    report = {"blender": bpy.app.version_string, "files": {}, "capture": None, "render": None}
    glbs = sorted(Path(a["glb_dir"]).glob("face_head_*.glb"))
    for g in glbs:
        clear()
        o = import_glb(g)
        report["files"][g.name] = {"vertices": len(o.data.vertices), "polygons": len(o.data.polygons),
                                   "shape_keys": shape_names(o)}
    if a["capture"]:
        clear()
        o = import_glb(Path(a["glb_dir"]) / "face_head_realistic_cinema.glb")
        cap = json.loads(Path(a["capture"]).read_text(encoding="utf-8"))
        keys = fc.keyframes(cap, shape_names(o))
        fps = cap["fps"]
        bpy.context.scene.render.fps = int(round(fps))
        n = 0
        for name, track in keys.items():
            kb = o.data.shape_keys.key_blocks[name]
            for t, w in track:
                kb.value = w
                kb.keyframe_insert("value", frame=1 + t * fps)
                n += 1
        action = o.data.shape_keys.animation_data.action if o.data.shape_keys.animation_data else None
        report["capture"] = {"file": Path(a["capture"]).name, "keys_inserted": n,
                             "fcurves": len(action.fcurves) if action else 0,
                             "coverage": fc.coverage(cap, shape_names(o))}
    if a["render"]:
        report["render"] = render_sheet(Path(a["glb_dir"]), out / "face_heads_sheet.png")
    if a["frames"]:
        report["frames"] = render_frames(Path(a["glb_dir"]), Path(a["frames"]))
    (out / "face_heads_report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print("CE_FACE_HEADS", json.dumps({k: {"v": v["vertices"], "keys": len(v["shape_keys"])}
                                       for k, v in report["files"].items()}))


def _setup(cell):
    """Workbench scene and front ortho camera; applied after each import (settings made before the glTF import
    rendered the heads unlit on Blender 3.6 here)."""
    scene = bpy.context.scene
    scene.world.color = (0.18, 0.18, 0.2)
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "SINGLE"
    scene.display.shading.single_color = (0.80, 0.72, 0.66)
    scene.view_settings.view_transform = "Standard"
    scene.render.resolution_x = scene.render.resolution_y = cell
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(cam)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 0.34
    cam.location = (0.0, -2.0, 1.66)
    cam.rotation_euler = (math.radians(90), 0.0, 0.0)
    scene.camera = cam
    return scene


def render_frames(glb_dir, out_dir, cell=512):
    """One PNG per style and pose (front, studio light): test input for the face tracker (scripts/face_capture.py)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    files = []
    for style in ("realistic", "stylized"):
        bpy.ops.wm.read_factory_settings(use_empty=False)
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o)
        o = import_glb(glb_dir / f"face_head_{style}_cinema.glb")
        scene = _setup(cell)
        scene.camera.data.ortho_scale = 0.26
        scene.camera.location = (0.0, -2.0, 1.68)
        for k, pose in enumerate(POSES):
            set_pose(o, POSES[pose])
            name = f"{style}_{k}_{pose.replace(' + ', '_').replace(' ', '_')}.png"
            scene.render.filepath = str(out_dir / name)
            bpy.ops.render.render(write_still=True)
            files.append(name)
    return files


def render_sheet(glb_dir, path):
    """One render per cell (ten heavy meshes at once are too much for a 2 GB GPU), stitched with numpy."""
    import numpy as np
    cell, styles = 300, ("realistic", "stylized")
    sheet = np.zeros((cell * len(styles), cell * len(POSES), 4), dtype=np.float32)
    tmp = path.with_name("_cell.png")
    for row, style in enumerate(styles):
        bpy.ops.wm.read_factory_settings(use_empty=False)
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o)
        o = import_glb(glb_dir / f"face_head_{style}_cinema.glb")
        scene = _setup(cell)
        for col, pose in enumerate(POSES):
            set_pose(o, POSES[pose])
            scene.render.filepath = str(tmp)
            bpy.ops.render.render(write_still=True)
            img = bpy.data.images.load(str(tmp), check_existing=False)
            img.colorspace_settings.name = "Non-Color"         # copy the stored bytes, no colour transform
            px = np.array(img.pixels[:], dtype=np.float32).reshape(cell, cell, 4)
            bpy.data.images.remove(img)
            r0 = (len(styles) - 1 - row) * cell                # image rows run bottom-up
            sheet[r0:r0 + cell, col * cell:(col + 1) * cell] = px
    out = bpy.data.images.new("sheet", cell * len(POSES), cell * len(styles), alpha=True)
    out.colorspace_settings.name = "Non-Color"
    out.pixels = sheet.ravel().tolist()
    out.filepath_raw = str(path)
    out.file_format = "PNG"
    out.save()
    tmp.unlink()
    return {"file": path.name, "rows": list(styles), "columns": list(POSES)}


main()
