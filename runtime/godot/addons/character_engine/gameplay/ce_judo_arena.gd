## Judo footwork arena (Decision 90, Q0 slice): tori and uke on CE-GAME-v1 step into grip range and hand over to the
## throws' first key (judo thread, A36) with a ce-judo-engage/1 event.
##
## Kept apart from the Souls arena. Both fighters run CEJudoLocomotion at 60 Hz in _physics_process (tori decides first
## on a shared frame, as in Python's settle). Uke always settles by the planner; tori too, unless `player_control`:
## W/S tsugi-ashi forward / back, A/D tsugi-ashi left / right, Q/E turn 45 (Shift: 90), R ayumi-ashi.
## On engagement the residual to the throws' frame 0 (uke at 0.78 m in front of tori, facing it) is closed by moving
## uke's root over SETTLE_FRAMES; that blend slides uke's feet (open item in docs/architecture/JUDO_LOCOMOTION_Q0_PROPOSAL.md).
class_name CEJudoArena
extends Node3D

signal engage(event: Dictionary)

const ACTIONS := {
	"ce_judo_fwd": KEY_W, "ce_judo_back": KEY_S, "ce_judo_left": KEY_A, "ce_judo_right": KEY_D,
	"ce_judo_turn_l": KEY_Q, "ce_judo_turn_r": KEY_E, "ce_judo_ayumi": KEY_R, "ce_judo_wide": KEY_SHIFT,
}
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
			hud = Label.new()
			hud.position = Vector2(16, 16)
			layer.add_child(hud)
	_pose_all()


## Keyboard -> clip for tori at a clip boundary ("" = let the planner decide is not used: idle when no key).
func player_clip() -> String:
	var wide := Input.is_action_pressed("ce_judo_wide")
	if Input.is_action_pressed("ce_judo_fwd"):
		return "tsugi_fwd"
	if Input.is_action_pressed("ce_judo_back"):
		return "tsugi_back"
	if Input.is_action_pressed("ce_judo_left"):
		return "tsugi_left"
	if Input.is_action_pressed("ce_judo_right"):
		return "tsugi_right"
	if Input.is_action_pressed("ce_judo_turn_l"):
		return "turn_l90" if wide else "turn_l45"
	if Input.is_action_pressed("ce_judo_turn_r"):
		return "turn_r90" if wide else "turn_r45"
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
	if not engaged:
		t.decide(frame, u.destination(), player_clip() if player_control else "")
		u.decide(frame, t.destination())
		if t.clip == CEJudoLocomotion.IDLE and u.clip == CEJudoLocomotion.IDLE \
				and CEJudoLocomotion.engaged(t.base(), u.base(), table["engage"]):
			engaged = true
			engage_event = handoff(t, u, frame)
			engage.emit(engage_event)
	elif settle_k < int(table["engage"]["settle_frames"]):
		settle_k += 1
	_pose_all()
	if not engaged:
		frame += 1
	frames_stepped += 1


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
		var t: CEJudoLocomotion = fighters["tori"]
		var u: CEJudoLocomotion = fighters["uke"]
		hud.text = "frame %d   tori %s   uke %s   %s\nW/S/A/D tsugi-ashi  Q/E turn 45 (Shift 90)  R ayumi-ashi  (player_control %s)" % [
				frame, t.clip, u.clip, "ENGAGED -> %s" % engage_event.get("position_id", "") if engaged else "", player_control]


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
