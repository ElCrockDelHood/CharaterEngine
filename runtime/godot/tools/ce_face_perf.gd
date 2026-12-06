# Face-head frame cost on this PC (Decision 97), windowed (needs the GPU):
#   godot --path runtime/godot --resolution 1280x720 --script res://tools/ce_face_perf.gd -- <glb_dir> <absolute report.json>
# Scenarios: empty scene, then N heads of each file with every blend shape animated every frame. Vsync off.
extends SceneTree

const WARMUP := 60
const FRAMES := 300
var results := []
var cam_node: Node
var sun_node: Node


func _init() -> void:
	_run.call_deferred()


func _frame_stats(n: int) -> Dictionary:
	var times := []
	var last := Time.get_ticks_usec()
	for i in n:
		await process_frame
		var now := Time.get_ticks_usec()
		times.append((now - last) / 1000.0)
		last = now
	times.sort()
	var s := 0.0
	for t in times:
		s += t
	return {"avg_ms": snappedf(s / times.size(), 0.001), "p95_ms": snappedf(times[int(ceil(0.95 * times.size())) - 1], 0.001)}


func _load(path: String) -> Node3D:
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	if doc.append_from_file(path, state) != OK:
		return null
	return doc.generate_scene(state)


func _find_mesh(n: Node) -> MeshInstance3D:
	if n is MeshInstance3D:
		return n
	for c in n.get_children():
		var m := _find_mesh(c)
		if m:
			return m
	return null


func _scenario(sid: String, path: String, count: int, world: Node3D) -> void:
	var heads := []
	for k in count:
		if path != "":
			var h := _load(path)
			h.position = Vector3((k - (count - 1) * 0.5) * 0.3, -1.65, 0.0)
			world.add_child(h)
			heads.append(_find_mesh(h))
	var shapes: int = heads[0].mesh.get_blend_shape_count() if heads.size() > 0 else 0
	var verts: int = heads[0].mesh.surface_get_array_len(0) if heads.size() > 0 else 0
	var phase := [0.0]
	var anim := func() -> void:
		phase[0] += 0.016
		for mi in heads:
			for s in shapes:
				mi.set_blend_shape_value(s, 0.5 + 0.5 * sin(TAU * 0.7 * phase[0] + s * 0.37))
	process_frame.connect(anim)
	await _frame_stats(WARMUP)
	var st := await _frame_stats(FRAMES)
	process_frame.disconnect(anim)
	var r := {"scenario": sid, "heads": heads.size(), "vertices_per_head": verts, "blend_shapes": shapes,
		"frames": FRAMES, "avg_ms": st["avg_ms"], "p95_ms": st["p95_ms"]}
	results.append(r)
	print("CE_FACE_PERF ", JSON.stringify(r))
	for c in world.get_children():
		if c != cam_node and c != sun_node:
			c.queue_free()
	await process_frame
	await process_frame


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var dir := args[0] if args.size() > 0 else _ce_assets_dir().path_join("ICT-FaceKit/out")
	var report := args[1] if args.size() > 1 else ""
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	var world := Node3D.new()
	root.add_child(world)
	var cam := Camera3D.new()
	cam.position = Vector3(0, 0.05, 0.9)
	world.add_child(cam)
	cam.make_current()
	cam_node = cam
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-30, 20, 0)
	world.add_child(sun)
	sun_node = sun
	await _scenario("empty", "", 0, world)
	for f in ["face_head_realistic_game", "face_head_stylized_game", "face_head_realistic_cinema"]:
		for n in [1, 2]:
			await _scenario("%s_x%d" % [f, n], "%s/%s.glb" % [dir, f], n, world)
	for f in ["face_head_realistic_game_lod1", "face_head_stylized_game_lod1"]:
		if FileAccess.file_exists("%s/%s.glb" % [dir, f]):
			for n in [1, 2]:
				await _scenario("%s_x%d" % [f, n], "%s/%s.glb" % [dir, f], n, world)
	var out := {"adapter": RenderingServer.get_video_adapter_name(), "api": RenderingServer.get_video_adapter_api_version(),
		"godot_version": Engine.get_version_info()["string"], "rendering_method": ProjectSettings.get_setting("rendering/renderer/rendering_method"),
		"window": str(DisplayServer.window_get_size()), "results": results}
	if report != "":
		var fa := FileAccess.open(report, FileAccess.WRITE)
		if fa == null:
			push_error("cannot write %s (give an absolute path)" % report)
			quit(1)
			return
		fa.store_string(JSON.stringify(out, " "))
		fa.close()
	print("== face perf done ==")
	quit(0)


# Character Engine assets folder (same order as src/character_engine/infrastructure/paths.py):
# $CE_ASSETS, then assets/ next to the repo (or next to ramas/), then the pre-2026-12-06 C:/DEV/Assets.
func _ce_assets_dir() -> String:
	var env := OS.get_environment("CE_ASSETS")
	if env != "":
		return env
	var repo := ProjectSettings.globalize_path("res://").path_join("../..").simplify_path()
	for c in [repo.path_join("../assets"), repo.path_join("../../assets")]:
		var p: String = c.simplify_path()
		if DirAccess.dir_exists_absolute(p):
			return p
	return "C:/DEV/Assets"
