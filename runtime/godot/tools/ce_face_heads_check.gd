# Godot 4 check of the face heads (Decision 96): load each GLB at runtime with GLTFDocument and count the blend shapes (game LOD1 since Decision 97).
#   godot --headless --path runtime/godot --script res://tools/ce_face_heads_check.gd -- C:/DEV/Assets/ICT-FaceKit/out
extends SceneTree


func _init() -> void:
	var args := OS.get_cmdline_user_args()
	var dir := args[0] if args.size() > 0 else "C:/DEV/Assets/ICT-FaceKit/out"
	var report := {}
	var ok := true
	for style in ["realistic", "stylized"]:
		for tier in ["game", "game_lod1", "cinema"]:
			var path := "%s/face_head_%s_%s.glb" % [dir, style, tier]
			var doc := GLTFDocument.new()
			var state := GLTFState.new()
			var err := doc.append_from_file(path, state)
			if err != OK:
				report[path.get_file()] = {"error": err}
				ok = false
				continue
			var root := doc.generate_scene(state)
			var mi := _find_mesh(root)
			var mesh: ArrayMesh = mi.mesh
			var names := []
			for i in mesh.get_blend_shape_count():
				names.append(String(mesh.get_blend_shape_name(i)))
			var verts: int = mesh.surface_get_array_len(0)
			report[path.get_file()] = {"vertices": verts, "blend_shapes": names.size(), "first": names.slice(0, 3)}
			root.free()
	print("CE_FACE_HEADS_GODOT ", JSON.stringify(report))
	quit(0 if ok else 1)


func _find_mesh(n: Node) -> MeshInstance3D:
	if n is MeshInstance3D:
		return n
	for c in n.get_children():
		var m := _find_mesh(c)
		if m:
			return m
	return null
