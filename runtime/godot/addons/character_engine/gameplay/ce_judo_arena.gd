## Judo footwork arena (Decision 90, Q0 slice): tori and uke on CE-GAME-v1 step into grip range and hand over to the
## throws' first key (judo thread, A36) with a ce-judo-engage/1 event.
##
## Kept apart from the Souls arena. Both fighters run CEJudoLocomotion at 60 Hz in _physics_process (tori decides first
## on a shared frame, as in Python's settle). Uke always settles by the planner; tori too, unless `player_control`:
## W/S tsugi-ashi forward / back, A/D tsugi-ashi left / right, Q/E turn 45, Z/C turn 90, R ayumi-ashi, T back to the start.
## On engagement the residual to the throws' frame 0 (uke at 0.78 m in front of tori, facing it) is closed by moving
## uke's root over SETTLE_FRAMES; that blend slides uke's feet (open item in docs/architecture/JUDO_LOCOMOTION_Q0_PROPOSAL.md).
## Throws are not played in Godot yet (judo thread): with `player_control` any step key breaks the engagement again, so the
## footwork stays playable. Every decision and engagement is printed (prefix "[judo]") for the run log.
class_name CEJudoArena
extends Node3D

signal engage(event: Dictionary)

const ACTIONS := {
	"ce_judo_fwd": KEY_W, "ce_judo_back": KEY_S, "ce_judo_left": KEY_A, "ce_judo_right": KEY_D,
	"ce_judo_turn_l": KEY_Q, "ce_judo_turn_r": KEY_E, "ce_judo_turn_l90": KEY_Z, "ce_judo_turn_r90": KEY_C,
	"ce_judo_ayumi": KEY_R, "ce_judo_reset": KEY_T,
}
const HELP := "TORI (azul): W/S tsugi-ashi adelante/atras   A/D tsugi-ashi izq/der   Q/E giro 45   Z/C giro 90   R ayumi-ashi   T reiniciar"
const TORI_COLOR := Color(0.25, 0.45, 0.9)
const UKE_COLOR := Color(0.9, 0.35, 0.28)

@export_file("*.glb") var glb_path: String = "res://assets/human_game_v1_tpose.glb"
@export var tori_start := Vector3(0.0, 0.0, 0.0)        # canonical (x, y, yaw deg)
@export var uke_start := Vector3(0.0, -3.0, 180.0)
@export var player_control := false
@export var autostep := true
@export var show_hud := true
## false: no characters (planner replays only).
@export var animate := true

var table: Dictionary = {}
var fighters: Dictionary = {}          # "tori" / "uke" -> CEJudoLocomotion
var characters: Dictionary = {}        # -> CECharacter
var frame := 0
var frames_stepped := 0
var engaged := false
var engage_event: Dictionary = {}
var engagements := 0
var log_events := true                 # print "[judo] ..." lines (decisions, engage, release) for the run log
var settle_k := 0
var hud: Label
var camera: Camera3D
var _built := false


static func ensure_input_map() -> void:
	for action in ACTIONS:
		if not InputMap.has_action(action):
			InputMap.add_action(action)
			var ev := InputEventKey.new()
			ev.physical_keycode = ACTIONS[action]
			InputMap.action_add_event(action, ev)


static func build(p_glb := "res://assets/human_game_v1_tpose.glb") -> CEJudoArena:
	var arena := CEJudoArena.new()
	arena.name = "CEJudoArena"
	arena.glb_path = p_glb
	return arena


func _ready() -> void:
	if not _built:
		_build_scene()


func _build_scene() -> void:
	_built = true
	ensure_input_map()
	table = CEJudoLocomotion.load_table()
	if table.is_empty():
		push_error("CEJudoArena: data/judo_locomotion.json missing (run scripts/bake_judo_locomotion.py)")
		return
	for fid in ["tori", "uke"]:
		var s: Vector3 = tori_start if fid == "tori" else uke_start
		var m := CEJudoLocomotion.make(fid, table, s.x, s.y, s.z)
		m.name = "Footwork_" + fid
		add_child(m)
		fighters[fid] = m
	if animate:
		_build_floor()
		for fid in fighters:
			var ch := CECharacter.new()
			ch.name = "Character_" + fid
			ch.glb_path = glb_path
			ch.breathing_enabled = false
			add_child(ch)
			ch.attach_body(TORI_COLOR if fid == "tori" else UKE_COLOR)
			characters[fid] = ch
			(fighters[fid] as CEJudoLocomotion).setup(ch)
		camera = Camera3D.new()
		camera.name = "Camera"
		add_child(camera)
		var light := DirectionalLight3D.new()
		light.rotation_degrees = Vector3(-50, 30, 0)
		add_child(light)
		if show_hud:
			var layer := CanvasLayer.new()
			add_child(layer)
			var panel := PanelContainer.new()
			var sb := StyleBoxFlat.new()
			sb.bg_color = Color(0, 0, 0, 0.6)
			sb.set_content_margin_all(10)
			panel.add_theme_stylebox_override("panel", sb)
			panel.position = Vector2(12, 12)
			layer.add_child(panel)
			hud = Label.new()
			hud.add_theme_font_size_override("font_size", 16)
			hud.add_theme_color_override("font_color", Color(1, 1, 1))
			panel.add_child(hud)
	if log_events:
		print("[judo] arena ready: player_control=%s, tori %s, uke %s" % [player_control, tori_start, uke_start])
	_pose_all()


## Keyboard -> clip for tori at a clip boundary (idle when no key).
func player_clip() -> String:
	if Input.is_action_pressed("ce_judo_fwd"):
		return "tsugi_fwd"
	if Input.is_action_pressed("ce_judo_back"):
		return "tsugi_back"
	if Input.is_action_pressed("ce_judo_left"):
		return "tsugi_left"
	if Input.is_action_pressed("ce_judo_right"):
		return "tsugi_right"
	if Input.is_action_pressed("ce_judo_turn_l90"):
		return "turn_l90"
	if Input.is_action_pressed("ce_judo_turn_r90"):
		return "turn_r90"
	if Input.is_action_pressed("ce_judo_turn_l"):
		return "turn_l45"
	if Input.is_action_pressed("ce_judo_turn_r"):
		return "turn_r45"
	if Input.is_action_pressed("ce_judo_ayumi"):
		return "ayumi_fwd"
	return CEJudoLocomotion.IDLE


func _physics_process(_delta: float) -> void:
	if autostep and not table.is_empty():
		step_once()


## One 60 Hz frame: decisions (tori, then uke against tori's new destination), engagement check, pose.
func step_once() -> void:
	var t: CEJudoLocomotion = fighters["tori"]
	var u: CEJudoLocomotion = fighters["uke"]
	var key := player_clip() if player_control else ""
	if player_control and Input.is_action_just_pressed("ce_judo_reset"):
		reset()
	if engaged and player_control and key != CEJudoLocomotion.IDLE:
		release()
	if not engaged:
		var nt := t.history.size()
		var nu := u.history.size()
		t.decide(frame, u.destination(), key)
		u.decide(frame, t.destination())
		if log_events:
			if t.history.size() > nt:
				print("[judo] frame %d tori -> %s" % [frame, t.clip])
			if u.history.size() > nu:
				print("[judo] frame %d uke -> %s" % [frame, u.clip])
		if t.clip == CEJudoLocomotion.IDLE and u.clip == CEJudoLocomotion.IDLE \
				and CEJudoLocomotion.engaged(t.base(), u.base(), table["engage"]):
			engaged = true
			engagements += 1
			engage_event = handoff(t, u, frame)
			if log_events:
				print("[judo] frame %d ENGAGED %s residual %s" % [frame, engage_event["position_id"], engage_event["residual"]])
			engage.emit(engage_event)
	elif settle_k < int(table["engage"]["settle_frames"]):
		settle_k += 1
	_pose_all()
	if not engaged:
		frame += 1
	frames_stepped += 1


## Leave the engagement (tori stepped away): uke keeps where the settle blend put it; both replan from there.
func release() -> void:
	var u: CEJudoLocomotion = fighters["uke"]
	var off := settle_offset()
	u.x += off.x
	u.y += off.y
	u.yaw += off.z
	engaged = false
	settle_k = 0
	engage_event = {}
	if log_events:
		print("[judo] frame %d engagement released by tori" % frame)


## Both fighters back to their start positions, idle.
func reset() -> void:
	for fid in fighters:
		var m: CEJudoLocomotion = fighters[fid]
		var s: Vector3 = tori_start if fid == "tori" else uke_start
		m.x = s.x
		m.y = s.y
		m.yaw = s.z
		m.clip = CEJudoLocomotion.IDLE
		m.start_frame = frame
	engaged = false
	settle_k = 0
	engage_event = {}
	if log_events:
		print("[judo] frame %d reset" % frame)


## Same fields as Python's judo_locomotion.handoff (ce-judo-engage/1).
static func handoff(t: CEJudoLocomotion, u: CEJudoLocomotion, at_frame: int) -> Dictionary:
	var r := CEJudoLocomotion.rot2(u.x - t.x, u.y - t.y, -t.yaw)
	var dist := float(t.table["engage"]["distance_m"])
	var dyaw := fposmod((u.yaw - t.yaw) - 180.0 + 180.0, 360.0) - 180.0
	return {"schema": "ce-judo-engage/1", "position_id": str(t.table["position_id"]), "frame": at_frame,
			"pair_frame": {"x": t.x, "y": t.y, "yaw": t.yaw}, "facing": {"tori": t.yaw, "uke": u.yaw},
			"uke_in_pair_frame": [r.x, r.y, u.yaw - t.yaw],
			"residual": {"dx": 0.0 - r.x, "dy": -dist - r.y, "dyaw": -dyaw},
			"settle_frames": int(t.table["engage"]["settle_frames"])}


## Uke's base shift (canonical x, y, yaw) of the settle blend at this point.
func settle_offset() -> Vector3:
	if not engaged:
		return Vector3.ZERO
	var res: Dictionary = engage_event["residual"]
	var t: CEJudoLocomotion = fighters["tori"]
	var w := float(settle_k) / float(int(table["engage"]["settle_frames"]))
	var r := CEJudoLocomotion.rot2(float(res["dx"]), float(res["dy"]), t.yaw)
	return Vector3(r.x, r.y, float(res["dyaw"])) * w


func _pose_all() -> void:
	if characters.is_empty():
		return
	(fighters["tori"] as CEJudoLocomotion).pose(frame)
	(fighters["uke"] as CEJudoLocomotion).pose(frame, settle_offset())
	var a: Vector3 = characters["tori"].position
	var b: Vector3 = characters["uke"].position
	var mid := (a + b) * 0.5
	var along := (b - a).normalized() if a.distance_to(b) > 1e-6 else Vector3(0, 0, 1)
	var side := along.cross(Vector3.UP).normalized()
	camera.position = mid + side * (2.6 + 0.4 * a.distance_to(b)) + Vector3(0, 1.4, 0)
	camera.look_at(mid + Vector3(0, 0.9, 0), Vector3.UP)
	if hud != null:
		hud.text = hud_text()


func hud_text() -> String:
	var t: CEJudoLocomotion = fighters["tori"]
	var u: CEJudoLocomotion = fighters["uke"]
	var rel := CEJudoLocomotion.relative(t.base(), u.base())
	var state := "uke (rojo) se acerca solo hasta la distancia de agarre (%.2f m)" % float(table["engage"]["distance_m"])
	if engaged:
		state = "EN GUARDIA: %s = frame 0 de los throws. Los throws todavia no se juegan en Godot (hilo de judo). Muevase para soltar." % engage_event.get("position_id", "")
	var help := HELP if player_control else "DEMO: los dos se acercan solos (player_control desactivado)"
	return "%s\n%s\ntori %s   uke %s   distancia %.2f m   lateral %+.2f m   angulo %+.0f   enganches %d   frame %d" % [
			help, state, t.clip, u.clip, rel.x, rel.y, rel.z, engagements, frame]


func _build_floor() -> void:
	var floor := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(10, 10)
	floor.mesh = plane
	floor.name = "Tatami"
	var fm := StandardMaterial3D.new()
	fm.albedo_color = Color(0.62, 0.66, 0.48)
	floor.material_override = fm
	add_child(floor)
	var lm := StandardMaterial3D.new()
	lm.albedo_color = Color(0.45, 0.48, 0.34)
	for i in range(-5, 6):                     # tatami seams every metre
		for along_x in [true, false]:
			var line := MeshInstance3D.new()
			var b := BoxMesh.new()
			b.size = Vector3(10.0, 0.004, 0.015) if along_x else Vector3(0.015, 0.004, 10.0)
			line.mesh = b
			line.material_override = lm
			line.position = Vector3(0, 0.002, i) if along_x else Vector3(i, 0.002, 0)
			floor.add_child(line)
