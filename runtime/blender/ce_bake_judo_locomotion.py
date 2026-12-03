"""Bake the judo footwork clips (Decision 91) in Blender: one action per clip, every frame keyed.

    blender -b --factory-startup --python runtime/blender/ce_bake_judo_locomotion.py -- --out <judo_locomotion.glb> \
        --spec-sha256 <sha of judo_locomotion.json> [--blend builds/judo_locomotion/judo_locomotion.blend]

Builds the bare 66-bone CE-GAME-v1 armature at the T-pose points of the Python game GLB (as the Souls bake does), solves
every frame of ``domain/animation/judo_locomotion.py`` and keys the object transform (root motion, for looking at the
.blend) and the rest-frame bone rotations. Checks Blender's posed probe points against Python's, exports a glTF with one
animation per clip (Godot keeps the bone rotations; the root motion comes from the JSON table) and saves the .blend.
Prints CE_LOCO lines; exits 1 on failure.
"""

import argparse
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import bpy  # noqa: E402
from mathutils import Quaternion, Vector  # noqa: E402

from character_engine.domain.animation.judo_locomotion import LOCO_CLIPS, frame_rows  # noqa: E402
from character_engine.export.gltf_game import game_skeleton_points  # noqa: E402
from character_engine.infrastructure.blender.addon import game_rig  # noqa: E402

PARITY_M = 0.002


def bake(arm, clip_id, rows):
    frame_rest = {b.name: b.matrix_local.to_3x3().to_quaternion() for b in arm.data.bones}
    old = bpy.data.actions.get(clip_id)
    if old is not None:
        bpy.data.actions.remove(old)
    action = bpy.data.actions.new(clip_id)
    action.use_fake_user = True
    action["ce_provenance"] = "ASSUMED"
    action["ce_clip_frames"] = LOCO_CLIPS[clip_id].frames
    arm.animation_data.action = action
    prev_obj, prev = None, {}
    for row in rows:
        f = row["frame"]
        q = Quaternion(row["rotation_wxyz"])
        if prev_obj is not None and q.dot(prev_obj) < 0:
            q.negate()
        prev_obj = q
        arm.rotation_quaternion, arm.location = q, Vector(row["location"])
        arm.keyframe_insert("rotation_quaternion", frame=f, group="root")
        arm.keyframe_insert("location", frame=f, group="root")
        for pb in arm.pose.bones:
            r = frame_rest[pb.name]
            bq = r.inverted() @ Quaternion(row["bones_wxyz"].get(pb.name, (1.0, 0.0, 0.0, 0.0))) @ r
            if pb.name in prev and bq.dot(prev[pb.name]) < 0:
                bq.negate()
            prev[pb.name] = bq
            pb.rotation_quaternion = bq
            pb.keyframe_insert("rotation_quaternion", frame=f, group=pb.name)
    for fc in game_rig.action_fcurves(action):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


def parity(ctx, arm, rows):
    worst, where = 0.0, ""
    for row in rows:
        ctx.scene.frame_set(row["frame"])
        ctx.view_layer.update()
        for name, want in row["probes"].items():
            bone, _, end = name.partition(".")
            pb = arm.pose.bones[bone]
            got = arm.matrix_world @ (pb.tail if end == "tail" else pb.head)
            err = math.dist(tuple(got), want)
            if err > worst:
                worst, where = err, f"{name}@{row['frame']}"
    return worst, where


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--spec-sha256", default="")
    ap.add_argument("--blend", type=Path, default=None)
    a = ap.parse_args(argv)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ctx = bpy.context
    ctx.scene.render.fps = 60
    points = game_skeleton_points(pose="tpose")
    arm = game_rig.build_game_armature_from_points(ctx, points, "CE_JUDO_LOCO")
    arm.rotation_mode = "QUATERNION"
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
    if arm.animation_data is None:
        arm.animation_data_create()
    ok, worst_all = True, 0.0
    for clip_id in LOCO_CLIPS:
        rows = frame_rows(points, clip_id)
        bake(arm, clip_id, rows)
        ctx.scene.frame_start, ctx.scene.frame_end = rows[0]["frame"], rows[-1]["frame"]
        worst, where = parity(ctx, arm, rows)
        worst_all = max(worst_all, worst)
        ok &= worst < PARITY_M
        print(f"CE_LOCO {clip_id}: {len(rows)} frames keyed; Blender vs Python worst {worst * 1000:.3f} mm ({where})")
    arm.animation_data.action = None
    arm.location, arm.rotation_quaternion = Vector(), Quaternion()
    for pb in arm.pose.bones:
        pb.rotation_quaternion = Quaternion()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    game_rig.export_souls_clips(ctx, arm, a.out, a.spec_sha256)     # generic: game bones + one animation per action
    if a.blend is not None:
        a.blend.parent.mkdir(parents=True, exist_ok=True)
        arm.animation_data.action = bpy.data.actions["tsugi_fwd"]
        bpy.ops.wm.save_as_mainfile(filepath=str(a.blend))
        print(f"CE_LOCO blend: {a.blend}")
    ok &= a.out.exists()
    print(f"CE_LOCO {'OK' if ok else 'FAIL'}: {a.out} ({a.out.stat().st_size if a.out.exists() else 0} bytes), "
          f"{len(LOCO_CLIPS)} clips, worst {worst_all * 1000:.3f} mm, Blender {bpy.app.version_string}")
    return 0 if ok else 1


if __name__ == "__main__":
    code = main()
    if code:
        sys.exit(code)
