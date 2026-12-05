# Headless check of the start-up credits screen (Decision 97):
#   godot --headless --path runtime/godot --script res://tools/ce_credits_check.gd
extends SceneTree


func _init() -> void:
	_run.call_deferred()


func _run() -> void:
	var main := String(ProjectSettings.get_setting("application/run/main_scene", ""))
	var scene: Control = load("res://credits/credits_screen.tscn").instantiate()
	root.add_child(scene)
	await process_frame
	if scene.get_script() == null or not ("data" in scene):
		print("CE_CREDITS {\"error\": \"credits_screen.gd did not load\"}")
		quit(1)
		return
	var titles := []
	for c in scene.data["credits"]:
		titles.append(scene.find_child("credit_" + String(c["id"]), true, false) != null)
	var button: Button = scene.find_child("Continue", true, false)
	var countdown: Label = scene.find_child("Countdown", true, false)
	var r := {"main_scene": main, "credits": titles.size(), "all_shown": not titles.has(false),
		"disabled_at_start": button.disabled, "countdown_at_start": countdown.text,
		"can_continue_at_start": scene.can_continue(), "next_scene": scene.next_scene(),
		"next_exists": ResourceLoader.exists(scene.next_scene())}
	await create_timer(scene.seconds - 1.0).timeout
	r["disabled_before_end"] = button.disabled
	await create_timer(1.3).timeout
	await process_frame
	r["disabled_after_end"] = button.disabled
	r["can_continue_after_end"] = scene.can_continue()
	print("CE_CREDITS ", JSON.stringify(r))
	var ok: bool = r["all_shown"] and r["disabled_at_start"] and r["disabled_before_end"] and not r["disabled_after_end"] \
		and main == "res://credits/credits_screen.tscn" and r["next_exists"]
	quit(0 if ok else 1)
