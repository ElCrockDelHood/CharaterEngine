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
	"ce_judo_ayumi": KEY_R, "ce_judo_reset": KEY_T, "ce_judo_demo": KEY_F1, "ce_judo_reroll": KEY_N,
}
const HELP := "TORI (azul): W/S tsugi-ashi adelante/atras   A/D tsugi-ashi izq/der   Q/E giro 45   Z/C giro 90   R ayumi-ashi\nT reiniciar   N nueva semilla   F1 demo IA contra IA"
const TORI_COLOR := Color(0.25, 0.45, 0.9)
const UKE_COLOR := Color(0.9, 0.35, 0.28)

@export_file("*.glb") var glb_path: String = "res://assets/human_game_v1_tpose.glb"
@export var tori_start := Vector3(0.0, 0.0, 0.0)        # canonical (x, y, yaw deg)
@export var uke_start := Vector3(0.0, -3.0, 180.0)
@export var player_control := false
## Uke fights with CEJudoOpponent (seeded); false: the settle planner (Python reference scenarios).
@export var uke_ai := true
## Tori also fights with CEJudoOpponent (demo, key F1).
@export var tori_ai := false
@export var ai_seed := 1
## Demo: frames in guard before both fighters break off and start again (no throws in Godot yet).
@export var demo_hold_frames := 120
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
var opponents: Dictionary = {}         # "tori" / "uke" -> CEJudoOpponent (seeded)
var input_log: Array = []              # [frame, clip] of every keyboard choice (replay with the seed)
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
	var args := OS.get_cmdline_user_args()          # godot ... res://judo_arena.tscn -- --demo --seed 3
	if args.has("--demo"):
		tori_ai = true
	var si := args.find("--seed")
	if si >= 0 and si + 1 < args.size():
		ai_seed = int(args[si + 1])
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
	_make_opponents()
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


## Key -> clip. Steps repeat while held (one step per press when tapped); turns and ayumi-ashi fire once per press
## (owner 2026-11-27: one tap of a turn key gave two turns, because a held key was read again at the clip's end).
const STEP_KEYS := {"ce_judo_fwd": "tsugi_fwd", "ce_judo_back": "tsugi_back", "ce_judo_left": "tsugi_left",
		"ce_judo_right": "tsugi_right"}
const ONCE_KEYS := {"ce_judo_turn_l90": "turn_l90", "ce_judo_turn_r90": "turn_r90", "ce_judo_turn_l": "turn_l45",
		"ce_judo_turn_r": "turn_r45", "ce_judo_ayumi": "ayumi_fwd"}
var queued := ""                       # one press remembered while tori is still in a clip
var _held: Dictionary = {}             # action -> pressed on the previous step (own edge detection: deterministic in
                                       # tests that step several times in one engine frame)


func _make_opponents() -> void:
	var params: Dictionary = table.get("opponent", {})
	opponents = {"uke": CEJudoOpponent.make(ai_seed, params), "tori": CEJudoOpponent.make(ai_seed * 7919 + 1, params)}
	for o in opponents.values():
		(o as CEJudoOpponent)._rest(frame)              # each starts after its own drawn pause: no mirrored start


## Read the keyboard once per step: edges queue a once-key clip, held step keys repeat.
func read_keys() -> String:
	var held_step := ""
	for action in ONCE_KEYS:
		var down := Input.is_action_pressed(action)
		if down and not _held.get(action, false):
			queued = ONCE_KEYS[action]
		_held[action] = down
	for action in STEP_KEYS:
		var down := Input.is_action_pressed(action)
		if down and not _held.get(action, false):
			queued = STEP_KEYS[action]
		elif down and held_step == "":
			held_step = STEP_KEYS[action]
		_held[action] = down
	for action in ["ce_judo_reset", "ce_judo_demo", "ce_judo_reroll"]:
		var down := Input.is_action_pressed(action)
		if down and not _held.get(action, false):
			queued = {"ce_judo_reset": "reset", "ce_judo_demo": "demo", "ce_judo_reroll": "reroll"}[action]
		_held[action] = down
	return held_step


## Tori's clip for this step when it is free: the queued press first, then a held step key, else idle.
func player_clip(held_step: String) -> String:
	if queued != "" and not ["reset", "demo", "reroll"].has(queued):
		var c := queued
		queued = ""
		return c
	return held_step if held_step != "" else CEJudoLocomotion.IDLE


func _physics_process(_delta: float) -> void:
	if autostep and not table.is_empty():
		step_once()


## One 60 Hz frame: decisions (tori, then uke against tori's new destination), engagement check, pose.
func step_once() -> void:
	var t: CEJudoLocomotion = fighters["tori"]
	var u: CEJudoLocomotion = fighters["uke"]
	var key := ""
	if player_control:
		var held_step := read_keys()
		if queued == "demo":
			queued = ""
			tori_ai = not tori_ai
			reset()
		elif queued == "reroll":
			queued = ""
			ai_seed += 1
			_make_opponents()
			reset()
		elif queued == "reset":
			queued = ""
			reset()
		if not tori_ai:
			if engaged and (queued != "" or held_step != ""):
				release()
			key = player_clip(held_step) if not t.busy(frame) else ""
			if key != "" and key != CEJudoLocomotion.IDLE:
				input_log.append([frame, key])
	if engaged and tori_ai and frame_in_guard() >= demo_hold_frames:
		reset()                                         # demo: no throws in Godot yet, break off and go again
	if not engaged:
		var nt := t.history.size()
		var nu := u.history.size()
		if tori_ai and not t.busy(frame):
			key = (opponents["tori"] as CEJudoOpponent).choose(frame, t, u.destination(), stepping_in(u, frame), u.busy(frame))
		t.decide(frame, u.destination(), key)
		var ukey := ""
		if uke_ai and not u.busy(frame):
			ukey = (opponents["uke"] as CEJudoOpponent).choose(frame, u, t.destination(), stepping_in(t, frame), t.busy(frame))
		u.decide(frame, t.destination(), ukey)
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
			engage_event["ai_seed"] = ai_seed
			engage_event["frames_in_guard"] = 0
			_guard_since = frames_stepped
			for m in [t, u]:                           # hands close on the gi (open hands: owner 2026-11-27)
				m.clip = "grip_close"
				m.start_frame = frame
			if log_events:
				print("[judo] frame %d ENGAGED %s residual %s" % [frame, engage_event["position_id"], engage_event["residual"]])
			engage.emit(engage_event)
	else:
		if settle_k < int(table["engage"]["settle_frames"]):
			settle_k += 1
		for m in [t, u]:
			if m.clip == "grip_close" and frame - m.start_frame >= m.clip_frames():
				m.clip = "grip_hold"
				m.start_frame = frame
	_pose_all()
	frame += 1
	frames_stepped += 1


var _guard_since := 0


func frame_in_guard() -> int:
	return frames_stepped - _guard_since if engaged else 0


## Is `m` stepping towards the other right now (its clip closes the gap)?
static func stepping_in(m: CEJudoLocomotion, at_frame: int) -> bool:
	return m.busy(at_frame) and (m.clip == "tsugi_fwd" or m.clip == "ayumi_fwd")


## Leave the engagement (tori stepped away): uke keeps where the settle blend put it; both replan from there.
func release() -> void:
	var u: CEJudoLocomotion = fighters["uke"]
	var off := settle_offset()
	u.x += off.x
	u.y += off.y
	u.yaw += off.z
	for m in fighters.values():                         # let go of the gi, then step
		(m as CEJudoLocomotion).clip = "grip_open"
		(m as CEJudoLocomotion).start_frame = frame
	engaged = false
	settle_k = 0
	engage_event = {}
	if log_events:
		print("[judo] frame %d engagement released by tori" % frame)


## Both fighters back to their start positions, idle.
func reset() -> void:
	for o in opponents.values():
		(o as CEJudoOpponent).pending = ""
		(o as CEJudoOpponent)._rest(frame)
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
	var mode := "DEMO IA contra IA (F1 vuelve a jugar)" if tori_ai else ("tori: teclado" if player_control else "tori: planificador")
	var state := "buscando distancia de agarre (%.2f m)" % float(table["engage"]["distance_m"])
	if engaged:
		state = "EN GUARDIA: %s = frame 0 de los throws. Los throws todavia no se juegan en Godot (hilo de judo). Muevase para soltar." % engage_event.get("position_id", "")
	var uo: CEJudoOpponent = opponents.get("uke")
	var help := HELP if player_control else "DEMO (player_control desactivado)"
	return "%s\n%s   |   %s   |   uke IA semilla %d, ultima decision %s\ntori %s   uke %s   distancia %.2f m   lateral %+.2f m   angulo %+.0f   enganches %d   frame %d" % [
			help, mode, state, ai_seed, uo.last_choice if uo else "-", t.clip, u.clip, rel.x, rel.y, rel.z, engagements, frame]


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
