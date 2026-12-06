"""Render the harmonic / posture / sword-guard review take (HARMONIC-001 F5; Decision 98) in Blender.

    blender -b --factory-startup --python runtime/blender/ce_review_harmonic.py -- --rows <rows.json> --out <take.mp4> \
        [--blend <take.blend>] [--step 2] [--width 1280] [--height 720] [--frames N] \
        [--body blocks|mannequin|both] [--still <frame.png> --still-frame N]

Builds the bare 66-bone CE-GAME-v1 armature at the T-pose points, a block body (one capsule per game bone, the
``game_body`` envelope) and the PLACEHOLDER sword on hand_r (grip METACARPAL_3_R, along the grip channel, as
``CECharacter.equip_weapon`` mounts it). Keys every frame of ``pipeline.harmonic_review.rows`` (bone rotations, the
harmonic translations, the grounding, the sword shown only in the guard shots) and renders Workbench to an H.264 MP4 with
Blender's bundled FFmpeg, a caption per shot. ``--body mannequin`` skins the artist mannequin (``game_mannequin``, pulido
Q0) instead of the capsules; ``both`` puts the two side by side (capsules on the right of the frame, the mannequin on the
left). ``--still`` renders one frame to a PNG instead of the video. Prints CE_REVIEW lines; exits 1 on failure.
"""

import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Matrix, Quaternion, Vector  # noqa: E402

from character_engine.domain.animation.weapon_guards import KATANA  # noqa: E402
from character_engine.domain.rigging.game_body import game_body_placements  # noqa: E402
from character_engine.domain.rigging.game_mannequin import mannequin  # noqa: E402
from character_engine.export.gltf_game import _game_inputs  # noqa: E402
from character_engine.infrastructure.blender.addon import game_rig  # noqa: E402


def _mat(name, rgba):
    m = bpy.data.materials.new(name)
    m.diffuse_color = rgba
    return m


def _capsule_mesh(name, a, b, r, mat):
    bm = bmesh.new()
    a, b = Vector(a), Vector(b)
    d = b - a
    length = d.length
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=r)
    for v in bm.verts:
        v.co.z += length / 2 if v.co.z > 0 else -length / 2
    rot = Vector((0, 0, 1)).rotation_difference(d.normalized()) if length > 1e-9 else Quaternion()
    bmesh.ops.transform(bm, matrix=Matrix.Translation((a + b) / 2) @ rot.to_matrix().to_4x4(), verts=bm.verts)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _box_mesh(name, size, mat):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def _parent_to_bone(ob, arm, bone_name):
    bone = arm.data.bones[bone_name]
    ob.parent = arm
    ob.parent_type = "BONE"
    ob.parent_bone = bone_name
    ob.matrix_parent_inverse = (arm.matrix_world @ bone.matrix_local @ Matrix.Translation((0, bone.length, 0))).inverted()


def build_body(arm, points):
    skin = _mat("CE_Review_Body", (0.62, 0.66, 0.72, 1.0))
    for p in game_body_placements(points):
        _parent_to_bone(_capsule_mesh(f"CE_Block_{p.name}", p.a, p.b, p.radius_m, skin), arm, p.weight_bone)


def build_mannequin(arm, points):
    """One skinned mesh: every mannequin piece, a vertex group per game bone, an Armature modifier."""
    verts, faces, groups = [], [], {}
    for p in mannequin(points):
        base = len(verts)
        verts += [Vector(v) for v in p.verts]
        faces += [tuple(base + i for i in f) for f in p.faces]
        for i, w in enumerate(p.weights):
            for bone, x in w:
                groups.setdefault(bone, []).append((base + i, x))
    me = bpy.data.meshes.new("CE_Mannequin")
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    for poly in me.polygons:
        poly.use_smooth = True
    me.materials.append(_mat("CE_Mannequin_Wood", (0.80, 0.64, 0.46, 1.0)))
    ob = bpy.data.objects.new("CE_Mannequin", me)
    bpy.context.scene.collection.objects.link(ob)
    for bone, items in groups.items():
        vg = ob.vertex_groups.new(name=bone)
        for i, x in items:
            vg.add([i], x, "REPLACE")
    ob.parent = arm
    mod = ob.modifiers.new("CE_Armature", "ARMATURE")
    mod.object = arm
    return ob


def build_sword(arm, canonical):
    """Box along the grip channel of the right fist at rest, parented to hand_r (``equip_weapon``'s mount)."""
    c = {b["canonical_name"]: b for b in canonical}

    def pt(name, end):
        q = c[name][end]
        return Vector((q["x"], q["y"], q["z"]))

    grip = (pt("METACARPAL_3_R", "head") + pt("METACARPAL_3_R", "tail")) / 2
    axis = (pt("METACARPAL_2_R", "head") - pt("METACARPAL_5_R", "head")).normalized()
    length, gf = KATANA.length_m, KATANA.grip_fraction
    blade = _box_mesh("CE_Sword_Blade", (0.006, 0.03, KATANA.length_m - KATANA.handle_m), _mat("CE_Steel", (0.82, 0.84, 0.88, 1)))
    handle = _box_mesh("CE_Sword_Handle", (0.03, 0.035, KATANA.handle_m), _mat("CE_Tsuka", (0.16, 0.10, 0.07, 1)))
    guard = _box_mesh("CE_Sword_Tsuba", (0.075, 0.075, 0.008), _mat("CE_Tsuba", (0.25, 0.22, 0.18, 1)))
    pommel = grip - axis * gf * length
    rot = Vector((0, 0, 1)).rotation_difference(axis).to_matrix().to_4x4()
    handle.matrix_world = Matrix.Translation(pommel + axis * KATANA.handle_m / 2) @ rot
    guard.matrix_world = Matrix.Translation(pommel + axis * KATANA.handle_m) @ rot
    blade.matrix_world = Matrix.Translation(pommel + axis * (KATANA.handle_m + (length - KATANA.handle_m) / 2)) @ rot
    parts = [blade, handle, guard]
    bpy.context.view_layer.update()
    for ob in parts:
        mw = ob.matrix_world.copy()
        _parent_to_bone(ob, arm, "hand_r")
        ob.matrix_world = mw
    return parts


def key_take(arm, rows, offset=(0.0, 0.0, 0.0)):
    frame_rest = {b.name: b.matrix_local.to_3x3().to_quaternion() for b in arm.data.bones}
    action = bpy.data.actions.new("CE_Review")
    arm.animation_data_create()
    arm.animation_data.action = action
    prev = {}
    for row in rows:
        f = row["frame"] + 1
        arm.location = Vector(row["location"]) + Vector(offset)
        arm.keyframe_insert("location", frame=f, group="root")
        for pb in arm.pose.bones:
            r = frame_rest[pb.name]
            bq = r.inverted() @ Quaternion(row["bones_wxyz"].get(pb.name, (1.0, 0.0, 0.0, 0.0))) @ r
            if pb.name in prev and bq.dot(prev[pb.name]) < 0:
                bq.negate()
            prev[pb.name] = bq
            pb.rotation_quaternion = bq
            pb.keyframe_insert("rotation_quaternion", frame=f, group=pb.name)
            off = row["offsets_m"].get(pb.name)
            pb.location = (r.inverted() @ Vector(off)) if off else Vector()
            if off or row["frame"] == 0:
                pb.keyframe_insert("location", frame=f, group=pb.name)
    for fc in game_rig.action_fcurves(action):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


def key_visibility(objs, rows):
    last = None
    for row in rows:
        if row["sword"] != last:
            for ob in objs:
                ob.hide_render = ob.hide_viewport = not row["sword"]
                ob.keyframe_insert("hide_render", frame=row["frame"] + 1)
                ob.keyframe_insert("hide_viewport", frame=row["frame"] + 1)
            last = row["sword"]


def scene_setup(scene, width, height, wide=False):
    scene.render.engine = "BLENDER_WORKBENCH"
    sh = scene.display.shading
    sh.light, sh.color_type = "STUDIO", "MATERIAL"
    sh.show_shadows = True
    sh.show_cavity = True
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = width, height, 100
    world = bpy.data.worlds.new("CE_ReviewWorld")
    world.color = (0.42, 0.44, 0.47)
    scene.world = world
    floor = _box_mesh("CE_Floor", (6.0, 6.0, 0.01), _mat("CE_Floor", (0.24, 0.25, 0.27, 1)))
    floor.location = (0, 0, -0.005)
    cam_data = bpy.data.cameras.new("CE_ReviewCam")
    cam_data.lens = 35
    cam = bpy.data.objects.new("CE_ReviewCam", cam_data)
    scene.collection.objects.link(cam)
    target = Vector((0.0, -0.15, 0.9))
    cam.location = Vector((-2.6, -3.6, 1.35))                     # front-right (the sword side), a little above
    if wide:
        cam.location = Vector((-3.1, -4.4, 1.4))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    txt = bpy.data.curves.new("CE_Caption", "FONT")
    txt.size = 0.014
    txt.align_x = "CENTER"
    cap = bpy.data.objects.new("CE_Caption", txt)
    cap.data.materials.append(_mat("CE_CaptionInk", (1.0, 0.92, 0.55, 1)))
    scene.collection.objects.link(cap)
    cap.parent = cam
    cap.location = (0.0, -0.125, -0.5)
    return cap


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--blend", type=Path, default=None)
    ap.add_argument("--step", type=int, default=2)
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=720)
    ap.add_argument("--frames", type=int, default=0, help="render only the first N frames (0 = all)")
    ap.add_argument("--body", choices=("blocks", "mannequin", "both"), default="blocks")
    ap.add_argument("--still", type=Path, default=None, help="render one frame to this PNG instead of the video")
    ap.add_argument("--still-frame", type=int, default=0)
    a = ap.parse_args(argv)
    rows = json.loads(a.rows.read_text(encoding="utf-8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ctx = bpy.context
    scene = ctx.scene
    scene.render.fps = 60
    points, canonical = _game_inputs(None, "tpose", None, None)
    kinds = {"blocks": [("blocks", 0.0)], "mannequin": [("mannequin", 0.0)],
             "both": [("blocks", 0.6), ("mannequin", -0.6)]}[a.body]
    sword = []
    for kind, dx in kinds:
        arm = game_rig.build_game_armature_from_points(ctx, points, f"CE_REVIEW_{kind}")
        arm.show_in_front = False
        arm.hide_render = True
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
        if kind == "blocks":
            build_body(arm, points)
        else:
            build_mannequin(arm, points)
        sword += build_sword(arm, canonical)
        key_take(arm, rows, (dx, 0.0, 0.0))
    key_visibility(sword, rows)
    cap = scene_setup(scene, a.width, a.height, wide=a.body == "both")
    # Blender's built-in font has no macron or arrow glyphs: spell them out
    captions = [r["caption"].replace("ū", "u").replace("→", "->") for r in rows]

    def on_frame(sc, *_):
        i = min(max(sc.frame_current - 1, 0), len(captions) - 1)
        cap.data.body = captions[i]

    bpy.app.handlers.frame_change_pre.append(on_frame)
    if a.still is not None:
        scene.frame_set(a.still_frame + 1)
        scene.render.image_settings.file_format = "PNG"
        a.still.parent.mkdir(parents=True, exist_ok=True)
        scene.render.filepath = str(a.still)
        bpy.ops.render.render(write_still=True)
        ok = a.still.exists()
        print(f"CE_REVIEW {'OK' if ok else 'FAIL'}: still {a.still} (frame {a.still_frame})")
        return 0 if ok else 1
    n = len(rows) if a.frames <= 0 else min(a.frames, len(rows))
    scene.frame_start, scene.frame_end, scene.frame_step = 1, n, a.step
    scene.render.fps = round(60 / a.step)
    scene.render.fps_base = 1.0
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format, scene.render.ffmpeg.codec = "MPEG4", "H264"
    scene.render.ffmpeg.constant_rate_factor = "HIGH"
    a.out.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(a.out)
    scene.render.use_file_extension = False
    if a.blend is not None:
        a.blend.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(a.blend))
        print(f"CE_REVIEW blend: {a.blend}")
    print(f"CE_REVIEW rendering {n} frames every {a.step} at {a.width}x{a.height}, {scene.render.fps} fps", flush=True)
    bpy.ops.render.render(animation=True)
    ok = a.out.exists() and a.out.stat().st_size > 0
    secs = math.ceil(n / 60)
    print(f"CE_REVIEW {'OK' if ok else 'FAIL'}: {a.out} ({a.out.stat().st_size if ok else 0} bytes, ~{secs} s), "
          f"Blender {bpy.app.version_string}")
    return 0 if ok else 1


if __name__ == "__main__":
    code = main()
    if code:
        sys.exit(code)
