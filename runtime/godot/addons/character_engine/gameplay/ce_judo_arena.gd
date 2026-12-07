## Judo footwork arena (Decision 91, Q0 slice): tori and uke on CE-GAME-v1 step into grip range and hand over to the
## throws' first key (judo thread, A36) with a ce-judo-engage/1 event.
##
## Kept apart from the Souls arena. Both fighters run CEJudoLocomotion at 60 Hz in _physics_process (tori decides first
## on a shared frame, as in Python's settle). Uke always settles by the planner; tori too, unless `player_control`:
## W/S tsugi-ashi forward / back, A/D tsugi-ashi left / right, Q/E turn 45, Z/C turn 90, R ayumi-ashi, T back to the start.
## On engagement the residual to the throws' frame 0 (uke at 0.78 m in front of tori, facing it) is closed by moving
## uke's root over SETTLE_FRAMES; that blend slides uke's feet (open item in docs/architecture/JUDO_LOCOMOTION_Q0_PROPOSAL.md).
## States: approach -> guard (hands on the gi; kumite clip when the data has one) -> throw (the judo thread's paired clip,
## CEJudoThrowPlayer) -> down (uke on the mat) -> reset. In guard W/A/S/D choose the kuzushi direction, F the pull, U
## uke's ukemi, 1-5 the throw, X lets go. A throw only goes through when the direction is the throw's own and the
## ce-throw/1 outcome for that pull is "thrown"; otherwise uke resists (the clip plays to the end of kuzushi and back).
## Every decision, engagement and throw is printed (prefix "[judo]") for the run log.
class_name CEJudoArena
extends Node3D

signal engage(event: Dictionary)

const ACTIONS := {
	"ce_judo_fwd": KEY_W, "ce_judo_back": KEY_S, "ce_judo_left": KEY_A, "ce_judo_right": KEY_D,
	"ce_judo_turn_l": KEY_Q, "ce_judo_turn_r": KEY_E, "ce_judo_turn_l90": KEY_Z, "ce_judo_turn_r90": KEY_C,
	"ce_judo_ayumi": KEY_R, "ce_judo_reset": KEY_T, "ce_judo_demo": KEY_F1, "ce_judo_reroll": KEY_N,
	"ce_judo_throw_1": KEY_1, "ce_judo_throw_2": KEY_2, "ce_judo_throw_3": KEY_3, "ce_judo_throw_4": KEY_4,
	"ce_judo_throw_5": KEY_5, "ce_judo_throw_6": KEY_6, "ce_judo_pull": KEY_F, "ce_judo_ukemi": KEY_U, "ce_judo_release": KEY_X,
}
const GUARD_HELP := "EN GUARDIA: W/A/S/D direccion de kuzushi (S tira, W empuja)   F fuerza del tiron   U ukemi de uke   1-6 tecnica   X soltar"
const DOWN_FRAMES := 150                 # uke stays on the mat this long before the pair starts again
const HELP := "TORI (azul): W/S/A/D tsugi-ashi (toque: medio paso, mantener: paso)   Q/E giro (toque 22.5, mantener 45)   Z/C giro 90   R ayumi-ashi\nT reiniciar   N nueva semilla   F1 demo IA contra IA"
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
var arms: Dictionary = {}              # "tori" / "uke" -> CEJudoArms (live arms during the approach, seeded)
@export var live_arms := true
var showcase := -1                     # >= 0: the demo tori throws the techniques in key order (video / review)
var input_log: Array = []              # [frame, clip] of every keyboard choice (replay with the seed)
var state := "approach"                # approach | kumite | guard | throw | down
var guard_on_player := false           # guard pose = the player's held frame (hands stay on the gi after the kumite)
var throws: CEJudoThrowPlayer
var kuzushi_keys := ""                 # "S", "WA", ... held while gripping
var pull_index := 2                    # 60 N s: the hip throws need it with the judo thread's current balance model
var ukemi_mode := "ukemi"
var throw_event: Dictionary = {}       # last attempt: ce-throw/1 outcome + the attempt
var throw_table_override: Dictionary = {}   # tests: a fixture table instead of data/judo_throws.json
var throw_glb_override := ""
var _state_since := 0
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
	if args.has("--showcase"):                      # demo that throws 1..5 in order, right kuzushi, enough pull
		tori_ai = true
		showcase = 0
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
	throws = CEJudoThrowPlayer.make(throw_table_override if not throw_table_override.is_empty() else CEJudoThrowPlayer.load_table(),
			throw_glb_override if throw_glb_override != "" else CEJudoThrowPlayer.TABLE_GLB)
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
			if throws.available():
				throws.attach(fighters[fid])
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
var queued := ""                       # one command key (reset, release, throw_1 ...) for this step
var moves: Array = []                  # move presses remembered while tori is still in a clip (first in, first out)
const MAX_MOVES := 2
var _held: Dictionary = {}             # action -> pressed on the previous step (own edge detection: deterministic in
                                       # tests that step several times in one engine frame)


func _make_opponents() -> void:
	var params: Dictionary = table.get("opponent", {})
	opponents = {"uke": CEJudoOpponent.make(ai_seed, params), "tori": CEJudoOpponent.make(ai_seed * 7919 + 1, params)}
	for o in opponents.values():
		(o as CEJudoOpponent)._rest(frame)              # each starts after its own drawn pause: no mirrored start
	arms = {"tori": CEJudoArms.make(ai_seed * 31 + 7), "uke": CEJudoArms.make(ai_seed * 31 + 11)}


## Finer control (owner 2026-11-27, "muy cuadrado"): a tap is half a step or a 22.5 deg turn, holding the key
## past HOLD_FRAMES is a full step (repeating while held) or a 45 deg turn (once).
const TAP_KEYS := {"ce_judo_fwd": "tsugi_fwd_half", "ce_judo_back": "tsugi_back_half", "ce_judo_left": "tsugi_left_half",
		"ce_judo_right": "tsugi_right_half", "ce_judo_turn_l": "turn_l22", "ce_judo_turn_r": "turn_r22"}
const HOLD_FRAMES := 12                 # 0.2 s (ASSUMED)
var _pressed_at: Dictionary = {}       # action -> frames_stepped when pressed (tap / hold not decided yet)
var _confirmed: Dictionary = {}        # action -> held past HOLD_FRAMES


## Read the keyboard once per step: edges queue a once-key clip, taps and holds of step / turn keys resolve to
## half / full moves, a confirmed held step key repeats.
func read_keys() -> String:
	var held_step := ""
	for action in ONCE_KEYS:
		var down := Input.is_action_pressed(action)
		if TAP_KEYS.has(action):
			_resolve_tap(action, down, ONCE_KEYS[action])
		elif down and not _held.get(action, false):
			_push_move(ONCE_KEYS[action])
		_held[action] = down
	for action in STEP_KEYS:
		var down := Input.is_action_pressed(action)
		_resolve_tap(action, down, STEP_KEYS[action])
		if down and _confirmed.get(action, false) and held_step == "":
			held_step = STEP_KEYS[action]
		_held[action] = down
	for action in ["ce_judo_reset", "ce_judo_demo", "ce_judo_reroll", "ce_judo_release", "ce_judo_pull", "ce_judo_ukemi",
			"ce_judo_throw_1", "ce_judo_throw_2", "ce_judo_throw_3", "ce_judo_throw_4", "ce_judo_throw_5", "ce_judo_throw_6"]:
		var down := Input.is_action_pressed(action)
		if down and not _held.get(action, false):
			queued = action.trim_prefix("ce_judo_")
		_held[action] = down
	return held_step


func _push_move(c: String) -> void:
	if moves.size() < MAX_MOVES:
		moves.append(c)


func _resolve_tap(action: String, down: bool, full: String) -> void:
	if down and not _held.get(action, false):
		_pressed_at[action] = frames_stepped
		_confirmed[action] = false
	elif not down and _held.get(action, false) and not _confirmed.get(action, false):
		_push_move(TAP_KEYS[action])                     # released early: the fine move
		_pressed_at.erase(action)
	elif down and not _confirmed.get(action, false) and frames_stepped - int(_pressed_at.get(action, frames_stepped)) >= HOLD_FRAMES:
		_confirmed[action] = true
		if not STEP_KEYS.has(action):
			_push_move(full)                             # a held turn key: one 45 deg turn
	if not down:
		_confirmed[action] = false


## Tori's clip for this step when it is free: the queued press first, then a held step key, else idle.
func player_clip(held_step: String) -> String:
	if not moves.is_empty():
		return str(moves.pop_front())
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
		elif queued == "pull":
			queued = ""
			pull_index = (pull_index + 1) % (throws.table.get("pulls_n_s", [20, 40, 60]) as Array).size()
		elif queued == "ukemi":
			queued = ""
			ukemi_mode = "no_ukemi" if ukemi_mode == "ukemi" else "ukemi"
		if not tori_ai and state == "guard":
			kuzushi_keys = _kuzushi_combo()
			moves.clear()                                   # step keys are kuzushi while gripping
			if queued == "release":
				queued = ""
				release()
			elif queued.begins_with("throw_"):
				var tk := queued.trim_prefix("throw_")
				queued = ""
				try_throw(str((throws.table.get("throw_keys", {}) as Dictionary).get(tk, "")), kuzushi_keys)
		elif not tori_ai and state == "approach":
			key = player_clip(held_step) if not t.busy(frame) else ""
			if key != "" and key != CEJudoLocomotion.IDLE:
				input_log.append([frame, key])
	if state == "guard" and tori_ai and frame_in_guard() >= demo_hold_frames:
		_ai_throw()                                     # demo: tori's AI attempts a throw (or the pair starts again)
	if state == "kumite" and throws.done(frame):
		_set_state("guard")
		_guard_since = frames_stepped
	if state == "throw" and throws.done(frame):
		if throws.success:
			_set_state("down")
		else:
			_set_state("guard")
			_guard_since = frames_stepped
			guard_on_player = true                       # back to the throw's first frame: hands on the gi
	if state == "down" and frame - _state_since >= DOWN_FRAMES:
		reset()
	if not engaged:
		var nt := t.history.size()
		var nu := u.history.size()
		var tspeed := 1.0
		if tori_ai and not t.busy(frame):
			key = (opponents["tori"] as CEJudoOpponent).choose(frame, t, u.destination(), stepping_in(u, frame), u.busy(frame))
			tspeed = (opponents["tori"] as CEJudoOpponent).last_speed
		t.decide(frame, u.destination(), key, tspeed)
		var ukey := ""
		var uspeed := 1.0
		if uke_ai and not u.busy(frame):
			ukey = (opponents["uke"] as CEJudoOpponent).choose(frame, u, t.destination(), stepping_in(t, frame), t.busy(frame))
			uspeed = (opponents["uke"] as CEJudoOpponent).last_speed
		u.decide(frame, t.destination(), ukey, uspeed)
		if log_events:
			if t.history.size() > nt:
				print("[judo] frame %d tori -> %s" % [frame, t.clip])
			if u.history.size() > nu:
				print("[judo] frame %d uke -> %s" % [frame, u.clip])
		if t.clip == CEJudoLocomotion.IDLE and u.clip == CEJudoLocomotion.IDLE and frame >= _no_engage_until \
				and CEJudoLocomotion.engaged(t.base(), u.base(), table["engage"]):
			engaged = true
			_set_state("guard")
			engagements += 1
			engage_event = handoff(t, u, frame)
			engage_event["ai_seed"] = ai_seed
			engage_event["frames_in_guard"] = 0
			_guard_since = frames_stepped
			for m in [t, u]:                           # hands close on the gi (open hands: owner 2026-11-27)
				m.clip = "grip_close"
				m.start_frame = frame
			var fights := throws.fight_ids()
			if not fights.is_empty() and animate:      # grip fight first (seeded choice), then the guard
				var fid := str(fights[(opponents["uke"] as CEJudoOpponent).rng.randi_range(0, fights.size() - 1)])
				throws.start(fid, t.base(), frame, true, {})
				if animate:
					throws.refine(fighters)
				_set_state("kumite")
				guard_on_player = true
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
var _no_engage_until := 0
const REENGAGE_FRAMES := 45            # after letting go, 0.75 s before the pair can take hold again (ASSUMED)


func frame_in_guard() -> int:
	return frames_stepped - _guard_since if engaged else 0


## Is `m` stepping towards the other right now (its clip closes the gap)?
static func stepping_in(m: CEJudoLocomotion, at_frame: int) -> bool:
	return m.busy(at_frame) and (m.clip == "tsugi_fwd" or m.clip == "ayumi_fwd" or m.clip == "tsugi_fwd_half")


func _set_state(s: String) -> void:
	state = s
	_state_since = frame
	if log_events:
		print("[judo] frame %d state %s" % [frame, s])


## Held W/A/S/D as a kuzushi key ("S", "WA", ...): push / pull first, then sideways.
func _kuzushi_combo() -> String:
	var c := ""
	if Input.is_action_pressed("ce_judo_back"):
		c += "S"
	elif Input.is_action_pressed("ce_judo_fwd"):
		c += "W"
	if Input.is_action_pressed("ce_judo_left"):
		c += "A"
	elif Input.is_action_pressed("ce_judo_right"):
		c += "D"
	return c


## Attempt `throw_id` with the kuzushi key combination `combo` (empty: no kuzushi). Uses the table's ce-throw/1 outcome
## for the current pull and ukemi; succeeds when the direction is the throw's and the outcome says "thrown".
func try_throw(throw_id: String, combo: String) -> bool:
	if state != "guard" or not throws.available() or not (throws.table["throws"] as Dictionary).has(throw_id):
		if log_events:
			print("[judo] frame %d throw %s not available (bake scripts/bake_judo_throws_godot.py)" % [frame, throw_id])
		return false
	var t: CEJudoLocomotion = fighters["tori"]
	var entry: Dictionary = throws.table["throws"][throw_id]
	var direction := str((throws.table.get("kuzushi_keys", {}) as Dictionary).get(combo, ""))
	var pulls: Array = throws.table.get("pulls_n_s", [20, 40, 60])
	var pull := int(pulls[clampi(pull_index, 0, pulls.size() - 1)])
	var out: Dictionary = ((entry["outcomes"] as Dictionary).get(str(pull), {}) as Dictionary).get(ukemi_mode, {})
	var success: bool = direction == str(entry["kuzushi"]) and bool(out.get("thrown", false))
	throw_event = out.duplicate(true)
	throw_event["attempt"] = {"throw": throw_id, "kuzushi_wanted": entry["kuzushi"], "kuzushi_given": direction,
			"pull_n_s": pull, "ukemi": ukemi_mode, "success": success, "ai_seed": ai_seed, "frame": frame}
	throws.start(throw_id, t.base(), frame, success, out)
	if animate:
		throws.refine(fighters)
	_set_state("throw")
	if log_events:
		if throws.masked_jumps > 0:
			print("[judo] frame %d %s: %d hand jumps in the data shown slowed, %d shown as they are (worst %.3f m per data frame)" % [
					frame, throw_id, throws.masked_jumps, throws.unmaskable, throws.worst_jump_m])
		print("[judo] frame %d THROW %s kuzushi %s (needs %s) pull %d -> %s" % [frame, throw_id, direction if direction != "" else "-",
				entry["kuzushi"], pull, "THROWN" if success else "uke resists"])
	return success


## Demo tori: a seeded throw choice; right direction most of the time.
func _ai_throw() -> void:
	if not throws.available():
		reset()
		return
	var o: CEJudoOpponent = opponents["tori"]
	var ids: Array = (throws.table["throws"] as Dictionary).keys()
	ids.sort()
	var tid := str(ids[o.rng.randi_range(0, ids.size() - 1)])
	if showcase >= 0:
		var keys_t: Dictionary = throws.table.get("throw_keys", {})
		tid = str(keys_t.get(str(showcase % keys_t.size() + 1), tid))
		showcase += 1
	var want := str(throws.table["throws"][tid]["kuzushi"])
	var combo := ""
	var keys: Dictionary = throws.table.get("kuzushi_keys", {})
	for k in keys:
		if str(keys[k]) == want:
			combo = str(k)
	if o.rng.randf() > 0.75 and showcase < 0:
		var all: Array = keys.keys()
		combo = str(all[o.rng.randi_range(0, all.size() - 1)])
	var pulls: Array = throws.table.get("pulls_n_s", [20, 40, 60])
	var need = throws.table["throws"][tid].get("min_pull_n_s")
	pull_index = o.rng.randi_range(0, pulls.size() - 1)
	if need != null and (o.rng.randf() < 0.8 or showcase >= 0):   # mostly a pull that is enough for this throw
		for i in range(pulls.size()):                  # JSON numbers are floats: compare as ints
			if int(pulls[i]) == int(need):
				pull_index = maxi(pull_index, i)
	try_throw(tid, combo)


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
	guard_on_player = false
	_no_engage_until = frame + REENGAGE_FRAMES
	_set_state("approach")
	if log_events:
		print("[judo] frame %d engagement released by tori" % frame)


## Both fighters back to their start positions, idle.
func reset() -> void:
	moves.clear()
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
	guard_on_player = false
	_set_state("approach")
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
	if state == "throw" or state == "down" or state == "kumite" or (state == "guard" and guard_on_player):
		throws.pose(fighters["tori"], "tori", frame)
		throws.pose(fighters["uke"], "uke", frame)
	else:
		(fighters["tori"] as CEJudoLocomotion).pose(frame)
		(fighters["uke"] as CEJudoLocomotion).pose(frame, settle_offset())
	_update_arms()                                       # after the clip of either branch (fades during the kumite)
	var a: Vector3 = characters["tori"].position
	var b: Vector3 = characters["uke"].position
	var mid := (a + b) * 0.5
	var along := (b - a).normalized() if a.distance_to(b) > 1e-6 else Vector3(0, 0, 1)
	var side := along.cross(Vector3.UP).normalized()
	camera.position = mid + side * (2.6 + 0.4 * a.distance_to(b)) + Vector3(0, 1.4, 0)
	camera.look_at(mid + Vector3(0, 0.9, 0), Vector3.UP)
	if hud != null:
		hud.text = hud_text()


## Live arms on top of the clip: full during the approach, fading out at the start of the grip fight, off after.
func _update_arms() -> void:
	if not live_arms or arms.is_empty():
		return
	var w := 0.0
	if state == "approach":
		w = 1.0
	elif state == "kumite":
		w = 1.0 - clampf(float(frame - _state_since) / float(CEJudoArms.FADE_FRAMES), 0.0, 1.0)
	if w <= 0.0:
		return
	var t: CEJudoLocomotion = fighters["tori"]
	var u: CEJudoLocomotion = fighters["uke"]
	var gap := Vector2(t.x - u.x, t.y - u.y).length()
	for fid in ["tori", "uke"]:
		var other := "uke" if fid == "tori" else "tori"
		var m: CEJudoLocomotion = fighters[fid]
		var a: CEJudoArms = arms[fid]
		a.weight = w
		a.update(frame, characters[fid], characters[other], gap, m.busy(frame) and str(m.clip).begins_with("tsugi_back"), arms[other])


func hud_text() -> String:
	var t: CEJudoLocomotion = fighters["tori"]
	var u: CEJudoLocomotion = fighters["uke"]
	var rel := CEJudoLocomotion.relative(t.base(), u.base())
	var mode := "DEMO IA contra IA (F1 vuelve a jugar)" if tori_ai else ("tori: teclado" if player_control else "tori: planificador")
	var st := "buscando distancia de agarre (%.2f m)" % float(table["engage"]["distance_m"])
	var pulls: Array = throws.table.get("pulls_n_s", [20, 40, 60]) if throws else [20, 40, 60]
	var setup := "kuzushi %s (%s)   tiron %d N s   uke %s" % [kuzushi_keys if kuzushi_keys != "" else "-",
			(throws.table.get("kuzushi_keys", {}) as Dictionary).get(kuzushi_keys, "sin direccion") if throws else "-",
			int(pulls[clampi(pull_index, 0, pulls.size() - 1)]), "con ukemi" if ukemi_mode == "ukemi" else "SIN ukemi"]
	if state == "guard":
		st = "%s\n%s" % [GUARD_HELP, setup]
		if throws == null or not throws.available():
			st += "\nThrows no bakeados todavia (scripts/bake_judo_throws_godot.py, datos del hilo de judo)."
	elif state == "kumite":
		var kf := throws.clip_frame(frame)
		st = "KUMIKATA (lucha de agarre, %s)  fase %s  frame %d/%d  agarres %s%s" % [throws.throw_id, throws.phase_at(kf), kf,
				throws.last_frame(), throws.grips_at(kf), _jump_text()]
	elif state == "throw" or state == "down":
		var f := throws.clip_frame(frame)
		st = "%s  fase %s  frame %d/%d  agarres %s%s\n%s" % [throws.entry.get("name", throws.throw_id), throws.phase_at(f), f,
				throws.last_frame(), throws.grips_at(f), _jump_text(), _outcome_text()]
	var uo: CEJudoOpponent = opponents.get("uke")
	var help := HELP if player_control else "DEMO (player_control desactivado)"
	return "%s\n%s   |   estado %s   |   uke IA semilla %d, ultima decision %s\n%s\ntori %s   uke %s   distancia %.2f m   lateral %+.2f m   angulo %+.0f   enganches %d   frame %d" % [
			help, mode, state, ai_seed, uo.last_choice if uo else "-", st, _shown_clip(t, "tori"), _shown_clip(u, "uke"),
			rel.x, rel.y, rel.z, engagements, frame]


## The clip a fighter is really showing: the throw player's action while it drives the pose, else the footwork clip.
func _shown_clip(m: CEJudoLocomotion, who: String) -> String:
	if state == "throw" or state == "down" or state == "kumite" or (state == "guard" and guard_on_player):
		return str((throws.entry.get("actions", {}) as Dictionary).get(who, throws.throw_id))
	return m.clip


## Hand jumps of the data shown slowed down (visual guard, CEJudoThrowPlayer), so they are not hidden from review.
func _jump_text() -> String:
	if throws == null or throws.masked_jumps == 0:
		return ""
	return "   [saltos de mano en los datos: %d suavizados, %d sin suavizar (giro largo), peor %.2f m]" % [throws.masked_jumps,
			throws.unmaskable, throws.worst_jump_m]


## The last attempt's ce-throw/1 outcome in one line (null fields shown as "null").
func _outcome_text() -> String:
	var a: Dictionary = throw_event.get("attempt", {})
	if not a.get("success", false):
		var need = (throws.table.get("throws", {}) as Dictionary).get(str(a.get("throw", "")), {}).get("min_pull_n_s")
		return "uke resiste: kuzushi %s, la tecnica pide %s; tiron %s N s (alcanza desde %s)" % [a.get("kuzushi_given", "-") if str(a.get("kuzushi_given", "")) != "" else "ninguno",
				a.get("kuzushi_wanted", "?"), a.get("pull_n_s", "?"), str(need) if need != null else "ninguno"]
	var fall = throw_event.get("fall")
	var uk = throw_event.get("ukemi")
	var head: Dictionary = throw_event.get("head", {})
	var m = head.get("measured")
	return "caida %s  %.2f m/s  %.0f J   ukemi %s   cabeza toca %s   carga %s" % [
			fall["type"] if fall else "null", float(fall["impact_speed_m_s"]) if fall else 0.0, float(fall["energy_j"]) if fall else 0.0,
			("%s %s" % [uk["type"], "correcta" if uk["correct"] else "fallida"]) if uk else "null",
			"null" if head.get("hits_ground") == null else str(head.get("hits_ground")),
			("%.0f rad/s2, %s g (%s)" % [float(m["angular_rad_s2"]), "null" if m["linear_g"] == null else str(m["linear_g"]), m["source"]]) if m else "null"]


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
