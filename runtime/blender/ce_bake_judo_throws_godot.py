"""Bake the judo thread's throws for Godot (Decision 91): one game-rig armature, one action per throw and fighter.

    blender -b --factory-startup --python runtime/blender/ce_bake_judo_throws_godot.py -- --rows <rows.json> \
        --out <judo_throws.glb> --spec-sha256 <sha of judo_throws.json>

``rows.json`` (written by ``scripts/bake_judo_throws_godot.py``): ``{"actions": {"<throw>.<fighter>": [{frame, location,
rotation_wxyz, bones_wxyz, probes}]}}`` with rest-frame rotations on the T-pose game-rig points (the judo thread's
solve, read-only). Keys every frame (bones + object root, linear), checks Blender's posed probes against Python's and
exports a glTF with one animation per action. Godot keeps the bone rotations; the root comes from the JSON table.
Prints CE_THROWS lines; exits 1 on failure.
"""

import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

import bpy  # noqa: E402
from mathutils import Quaternion, Vector  # noqa: E402

from character_engine.export.gltf_game import game_skeleton_points  # noqa: E402
from character_engine.infrastructure.blender.addon import game_rig  # noqa: E402

PARITY_M = 0.002


def bake(arm, name, rows):
    frame_rest = {b.name: b.matrix_local.to_3x3().to_quaternion() for b in arm.data.bones}
    old = bpy.data.actions.get(name)
    if old is not None:
        bpy.data.actions.remove(old)
    action = bpy.data.actions.new(name)
    action.use_fake_user = True
    action["ce_provenance"] = "PLACEHOLDER"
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
        for bone, want in row["probes"].items():
            got = arm.matrix_world @ arm.pose.bones[bone].head
            err = math.dist(tuple(got), want)
            if err > worst:
                worst, where = err, f"{bone}@{row['frame']}"
    return worst, where


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--spec-sha256", default="")
    a = ap.parse_args(argv)
    data = json.loads(a.rows.read_text(encoding="utf-8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ctx = bpy.context
    ctx.scene.render.fps = 60
    arm = game_rig.build_game_armature_from_points(ctx, game_skeleton_points(pose="tpose"), "CE_JUDO_THROWS")
    arm.rotation_mode = "QUATERNION"
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
    if arm.animation_data is None:
        arm.animation_data_create()
    ok, worst_all = True, 0.0
    for name, rows in data["actions"].items():
        bake(arm, name, rows)
        worst, where = parity(ctx, arm, rows)
        worst_all = max(worst_all, worst)
        ok &= worst < PARITY_M
        print(f"CE_THROWS {name}: {len(rows)} frames keyed; Blender vs Python worst {worst * 1000:.3f} mm ({where})")
    arm.animation_data.action = None
    arm.location, arm.rotation_quaternion = Vector(), Quaternion()
    for pb in arm.pose.bones:
        pb.rotation_quaternion = Quaternion()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    game_rig.export_souls_clips(ctx, arm, a.out, a.spec_sha256)
    ok &= a.out.exists()
    print(f"CE_THROWS {'OK' if ok else 'FAIL'}: {a.out} ({a.out.stat().st_size if a.out.exists() else 0} bytes), "
          f"{len(data['actions'])} actions, worst {worst_all * 1000:.3f} mm, Blender {bpy.app.version_string}")
    return 0 if ok else 1


if __name__ == "__main__":
    code = main()
    if code:
        sys.exit(code)
