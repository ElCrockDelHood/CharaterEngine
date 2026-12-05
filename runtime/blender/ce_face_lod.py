"""Decimate the realistic face head into the game LOD topology (Decision 97), Blender 3.6 headless:

    blender -b --factory-startup --python runtime/blender/ce_face_lod.py -- <in.glb> <out.json> <ratio>

Collapse decimation with X symmetry (left/right pairs stay mirror images), then triangulate. Writes the LOD vertices
(canonical frame: Blender's Z-up, -Y forward, metres) and triangles as JSON. Shapes are not decimated here:
``scripts/build_face_heads.py`` transfers them from the full mesh by barycentric binding, and builds the stylized LOD
with the same warp, so both styles keep one LOD topology.
"""

import json
import sys

import bpy

args = sys.argv[sys.argv.index("--") + 1:]
src, out, ratio = args[0], args[1], float(args[2])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
obj = [o for o in bpy.data.objects if o.type == "MESH"][0]
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
if obj.data.shape_keys:
    obj.shape_key_clear()
m = obj.modifiers.new("dec", "DECIMATE")
m.decimate_type = "COLLAPSE"
m.ratio = ratio
m.use_symmetry = True
m.symmetry_axis = "X"
bpy.ops.object.modifier_apply(modifier=m.name)
t = obj.modifiers.new("tri", "TRIANGULATE")
bpy.ops.object.modifier_apply(modifier=t.name)
mw = obj.matrix_world
verts = [list(mw @ v.co) for v in obj.data.vertices]
tris = [list(p.vertices) for p in obj.data.polygons]
with open(out, "w", encoding="utf-8") as f:
    json.dump({"ratio": ratio, "blender": bpy.app.version_string, "verts": verts, "tris": tris}, f)
print("CE_FACE_LOD", len(verts), len(tris))
