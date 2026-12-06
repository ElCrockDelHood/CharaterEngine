## Harmonic motion layer (HARMONIC-001): F1 breathing driven by effort, fatigue and temperance; F2 guard sway,
## guard sag / snap and feints.
##
## GDScript port of src/character_engine/domain/animation/harmonic.py; the numbers come from
## data/harmonic.json (runtime/godot/tests/make_harmonic_reference.py), and ce_test_runner.gd replays the
## Python reference curves. Replaces the fixed sine of CEBreathing: the breath speeds up and deepens with
## effort and fatigue, wobbles as temperance falls, and moves from the belly (composed) to the chest and
## shoulders (tired or nervous). Visual only: it never changes combat frames, and never touches a leg bone.
##
## Feed it each frame with `state_name` (Souls state: idle, guard, active...) and `stamina_ratio`, and call
## `hit()` when the character takes a hit. One model step per processed frame (frame-locked at 60 Hz, like
## the combat), or by elapsed time when `frame_locked` is false.
## Godot forward for the canonical -Y axis is +Z and up is +Y (Y-up conversion).
@tool
class_name CEHarmonic
extends SkeletonModifier3D

const DATA_PATH := "res://addons/character_engine/data/harmonic.json"
const GOLDEN := 0.6180339887498949
const SILVER := 0.4142135623730951

@export var harmonic_seed: int = 1
@export var temperance_base: float = 0.7
@export var frame_locked: bool = true
## true: someone else calls advance() (the Souls arena, once per combat frame); the modifier only applies the pose.
@export var external_step: bool = false
@export var state_name: String = "idle"
@export var stamina_ratio: float = 1.0
## F2: the opponent is winding up an attack (the guard snaps up, no feints).
@export var threat: bool = false
## canonical bone -> the game bone that carries it (CECharacter.game_map); empty on the canonical skeleton.
var alias: Dictionary = {}

var params: Dictionary = {}
var effort_by_state: Dictionary = {}
var offset_bones: Dictionary = {}
var angle_bones: Dictionary = {}
var guard_by_state: Dictionary = {}
var feints: Array = []
var state: Dictionary = {}
var pose: Dictionary = {}
var last_offset_m: float = 0.0          # sternum forward, metres (same meaning as CEBreathing.last_offset_m)
var _pending_hits := 0
var _time_acc := 0.0
var _bones: Array = []                  # [idx, offset key, gain, direction in parent space]
var _turns: Array = []                  # [idx, angle key, share, axis in parent rest space]
var _resolved := false


func _init() -> void:
	load_data()
	reset()


func load_data(path: String = DATA_PATH) -> bool:
	if not FileAccess.file_exists(path):
		push_error("CEHarmonic: missing " + path)
		return false
	var doc = JSON.parse_string(FileAccess.get_file_as_string(path))
	params = doc["params"]
	effort_by_state = doc["effort_by_state"]
	offset_bones = doc["offset_bones"]
	angle_bones = doc["angle_bones"]
	guard_by_state = doc["guard_by_state"]
	feints = doc["feints"]
	return true


func reset(fatigue: float = 0.0) -> void:
	state = new_state(harmonic_seed, temperance_base, fatigue)
	pose = pose_of(state)


func hit(count: int = 1) -> void:
	_pending_hits += count


static func clamp01(x: float) -> float:
	return clampf(x, 0.0, 1.0)


static func frac(x: float) -> float:
	return x - floor(x)


static func new_state(s: int, temperance: float, fatigue: float) -> Dictionary:
	var t := clamp01(temperance)
	return {"seed": s, "temperance_base": t, "frame": 0, "phase": frac(s * GOLDEN), "effort": 0.05,
			"fatigue": clamp01(fatigue), "temperance": t, "composure": t, "sway_phase": frac(s * SILVER),
			"guard_weight": 0.0, "guard_drop": 0.0, "feint_kind": "", "feint_start": -1, "feint_frames": 0,
			"feint_amp": 0.0, "next_feint": 60 + int(hash01(s, 0) * 2 * 60), "last_state": "idle", "strike_w": 0.0,
			"strike_fill": 0.0, "windup": 0.0, "strike_pitch": 0.0, "strike_arms": 0.0}


## Same integer hash as harmonic.hash01 (products stay below 2**48, so int64 never overflows).
static func hash01(s: int, n: int) -> float:
	var h := (s * 1013 + n * 7919 + 12345) & 0xFFFFFFFF
	h ^= h >> 15
	h = (h * 40503) & 0xFFFFFFFF
	h ^= h >> 13
	h = (h * 40503) & 0xFFFFFFFF
	h ^= h >> 16
	return float(h) / 4294967296.0


static func noise(s: int, t: float, base_hz: float) -> float:
	var total := 0.0
	var ks := [1.0, 1.0 + GOLDEN, 2.0 + SILVER]
	for i in range(3):
		var p := TAU * frac(s * GOLDEN + (i + 1) * SILVER)
		total += sin(TAU * base_hz * ks[i] * t + p)
	return total / 3.0


static func breath_fill(phase: float, inhale: float) -> float:
	if phase < inhale:
		return 0.5 - 0.5 * cos(PI * phase / inhale)
	return 0.5 + 0.5 * cos(PI * (phase - inhale) / (1.0 - inhale))


## One 60 Hz step of the Python model; returns the new state (the input is not modified).
func step(s: Dictionary, st_name: String, stamina: float, hits: int, threatened: bool = false) -> Dictionary:
	var p := params
	var dt := 1.0 / float(p["fps"])
	var target := maxf(float(effort_by_state.get(st_name, effort_by_state["idle"])),
			(1.0 - clamp01(stamina)) * float(p["stamina_weight"]))
	var effort: float = s["effort"] + (target - s["effort"]) * (1.0 - exp(-dt / float(p["effort_tau_s"])))
	var work := maxf(0.0, effort - float(p["work_threshold"])) / (1.0 - float(p["work_threshold"]))
	var fatigue := clamp01(s["fatigue"] + dt * (float(p["fatigue_rise_per_s"]) * work * (1.0 - s["fatigue"])
			- float(p["fatigue_fall_per_s"]) * (1.0 - work) * s["fatigue"]))
	var temperance := clamp01(s["temperance"] - float(p["temperance_hit_drop"]) * maxi(0, hits))
	temperance += (s["temperance_base"] - temperance) * (1.0 - exp(-dt / float(p["temperance_tau_s"])))
	var composure: float = s["composure"] + (temperance - s["composure"]) * (1.0 - exp(-dt / float(p["composure_tau_s"])))
	var frame: int = s["frame"] + 1
	var drive := maxf(effort, fatigue)
	var bpm := float(p["rest_bpm"]) + (float(p["effort_bpm"]) - float(p["rest_bpm"])) * drive
	var wobble := float(p["irregularity"]) * (1.0 - composure) * noise(s["seed"], frame * dt, float(p["noise_hz"]))
	var phase := frac(s["phase"] + bpm / 60.0 * (1.0 + wobble) * dt)
	var n := s.duplicate()
	n.merge({"frame": frame, "phase": phase, "effort": effort, "fatigue": fatigue, "temperance": temperance,
			"composure": composure}, true)
	return _strike_step(_guard_step(n, st_name, threatened, bpm), st_name)


func _ease(x: float, target: float, tau_s: float) -> float:
	return x + (target - x) * (1.0 - exp(-(1.0 / float(params["fps"])) / tau_s))


func _inhale_of(s: Dictionary) -> float:
	var p := params
	return float(p["inhale_rest"]) + (float(p["inhale_effort"]) - float(p["inhale_rest"])) * maxf(s["effort"], s["fatigue"])


## F3, as harmonic._strike_step: short inhale in the startup, sharp exhale on impact, recovery breath; windup from
## the sway's charge, droop with fatigue.
func _strike_step(s: Dictionary, st: String) -> Dictionary:
	var p := params
	var last: String = s["last_state"]
	var striking := st == "startup" or st == "active" or st == "recovery"
	var w := _ease(s["strike_w"], 1.0 if striking else 0.0, float(p["strike_tau_s"]))
	var windup: float = s["windup"]
	if st == "startup" and last != "startup":
		var charge := -cos(TAU * float(s["sway_phase"]))
		windup = (1.0 - 0.5 * s["fatigue"]) * (1.0 + 0.5 * charge)
	var inhale := _inhale_of(s)
	var phase_fill := breath_fill(s["phase"], inhale)
	var fill: float
	match st:
		"startup":
			fill = _ease(s["strike_fill"], 1.0, float(p["strike_inhale_tau_s"]))
		"active":
			fill = _ease(s["strike_fill"], 0.0, float(p["strike_exhale_tau_s"]))
		"recovery":
			fill = _ease(s["strike_fill"], float(p["recovery_gasp"]), float(p["recovery_tau_s"]) * (1.0 + s["fatigue"]))
		_:
			fill = _ease(s["strike_fill"], phase_fill, float(p["strike_tau_s"]))
	var phase: float = s["phase"]
	if last == "recovery" and not striking:
		phase = inhale * acos(1.0 - 2.0 * clamp01(fill)) / PI
	var target_pitch := 0.0
	if st == "startup":
		target_pitch = -float(p["windup_deg"]) * windup
	elif st == "active":
		target_pitch = float(p["follow_deg"])
	var target_arms: float = float(p["droop_deg"]) * s["fatigue"] if st == "recovery" else 0.0
	s.merge({"last_state": st, "strike_w": w, "strike_fill": fill, "windup": windup, "phase": phase,
			"strike_pitch": _ease(s["strike_pitch"], target_pitch, float(p["strike_pose_tau_s"])),
			"strike_arms": _ease(s["strike_arms"], target_arms, float(p["strike_pose_tau_s"]))}, true)
	return s


## F2, as harmonic._guard_step: sway on the breath, guard sag / snap, seeded feints.
func _guard_step(s: Dictionary, st_name: String, threatened: bool, bpm: float) -> Dictionary:
	var p := params
	var dt := 1.0 / float(p["fps"])
	var fps := int(p["fps"])
	var target_w := float(guard_by_state.get(st_name, 0.0))
	var weight: float = s["guard_weight"] + (target_w - s["guard_weight"]) * (1.0 - exp(-dt / float(p["guard_tau_s"])))
	var ratio: float = 1.0 - 0.5 * s["composure"]
	var sway_phase := frac(s["sway_phase"] + bpm / 60.0 * ratio * (1.0 - float(p["sway_fatigue_slow"]) * s["fatigue"]) * dt)
	var drop_target: float = 0.0 if threatened else s["fatigue"]
	var tau := float(p["snap_tau_s"]) if drop_target < s["guard_drop"] else float(p["drop_tau_s"])
	var drop: float = s["guard_drop"] + (drop_target - s["guard_drop"]) * (1.0 - exp(-dt / tau))
	var kind: String = s["feint_kind"]
	var start: int = s["feint_start"]
	var frames: int = s["feint_frames"]
	var amp: float = s["feint_amp"]
	var nxt: int = s["next_feint"]
	var f: int = s["frame"]
	if kind != "" and f - start >= frames:
		kind = ""
	if threatened or target_w < 1.0:
		if kind != "" and threatened:
			kind = ""
		nxt = maxi(nxt, f + fps / 2)
	elif kind == "" and f >= nxt:
		var u1 := hash01(s["seed"], 3 * f)
		var u2 := hash01(s["seed"], 3 * f + 1)
		var u3 := hash01(s["seed"], 3 * f + 2)
		kind = feints[mini(2, int(u1 * 3))]
		start = f
		frames = maxi(6, int(round(float(p["feint_dur_s"]) * (0.5 + s["composure"]) * (1.0 + 0.5 * s["fatigue"]) * fps)))
		amp = (1.2 - 0.4 * s["composure"]) * (1.0 - 0.5 * s["fatigue"]) * (0.7 + 0.6 * u2)
		var gap: float = float(p["feint_every_s"]) * (0.5 + s["composure"]) * (1.0 + 2.0 * s["fatigue"]) * (0.6 + 0.8 * u3)
		nxt = start + frames + int(gap * fps)
	s.merge({"sway_phase": sway_phase, "guard_weight": weight, "guard_drop": drop, "feint_kind": kind,
			"feint_start": start, "feint_frames": frames, "feint_amp": amp, "next_feint": nxt}, true)
	return s


func guard_angles(s: Dictionary) -> Dictionary:
	var p := params
	var heavy: float = 1.0 + float(p["sway_fatigue_gain"]) * s["fatigue"]
	var w: float = s["guard_weight"]
	var a: float = TAU * s["sway_phase"]
	var env := 0.0
	if s["feint_kind"] != "" and int(s["feint_frames"]) > 0:
		var t := float(int(s["frame"]) - int(s["feint_start"])) / float(s["feint_frames"])
		env = sin(PI * t) if t >= 0.0 and t <= 1.0 else 0.0
	env *= float(s["feint_amp"])
	var pitch := w * heavy * float(p["sway_pitch_deg"]) * sin(a)
	var roll := w * heavy * float(p["sway_roll_deg"]) * cos(a)
	var twist := 0.0
	var arms := w * float(p["drop_max_deg"]) * float(s["guard_drop"])
	match s["feint_kind"]:
		"shoulder":
			twist += float(p["feint_shoulder_deg"]) * env
		"tip":
			arms -= float(p["feint_tip_deg"]) * env
		"lean":
			pitch += float(p["feint_lean_deg"]) * env
	pitch += float(s["strike_pitch"])
	arms += float(s["strike_arms"])
	var tremor_phase := TAU * (float(p["tremor_hz"]) * int(s["frame"]) / float(p["fps"]) + hash01(s["seed"], 1))
	twist += float(p["tremor_deg"]) * (1.0 - s["composure"]) * float(s["strike_w"]) * sin(tremor_phase)
	return {"trunk_pitch": pitch, "trunk_roll": roll, "trunk_twist": twist, "arms_pitch": arms}


func pose_of(s: Dictionary) -> Dictionary:
	var p := params
	var drive := maxf(s["effort"], s["fatigue"])
	var inhale := float(p["inhale_rest"]) + (float(p["inhale_effort"]) - float(p["inhale_rest"])) * drive
	var fill := breath_fill(s["phase"], inhale)
	fill += (float(s["strike_fill"]) - fill) * float(s["strike_w"])
	var depth: float = float(p["depth_rest"]) * (1.0 + float(p["depth_fatigue"]) * s["fatigue"]
			+ float(p["depth_effort"]) * s["effort"]) * (1.0 + float(p["recovery_depth_gain"]) * s["fatigue"] * s["strike_w"])
	var chest := clamp01(float(p["chest_min"]) + float(p["chest_gain"]) * maxf(s["fatigue"], 1.0 - s["composure"]))
	var breath: float = depth * fill
	return {"frame": s["frame"], "phase": s["phase"], "fill": fill,
			"rate_bpm": float(p["rest_bpm"]) + (float(p["effort_bpm"]) - float(p["rest_bpm"])) * drive,
			"depth": depth, "effort": s["effort"], "fatigue": s["fatigue"], "temperance": s["temperance"],
			"chest_share": chest,
			"sternum_forward": float(p["sternum_travel_m"]) * breath * (chest + 0.3 * (1.0 - chest)),
			"belly_forward": float(p["belly_travel_m"]) * breath * (1.0 - chest),
			"shoulder_lift": float(p["shoulder_lift_m"]) * breath * maxf(0.0, chest - 0.5) * 2.0,
			"angles": guard_angles(s), "feint": s["feint_kind"]}


func advance() -> void:
	state = step(state, state_name, stamina_ratio, _pending_hits, threat)
	_pending_hits = 0
	pose = pose_of(state)
	last_offset_m = pose["sternum_forward"]


## Skeleton bones a canonical name (or a "PREFIX*" pattern) lands on: itself, or the game bone carrying it.
func _targets(sk: Skeleton3D, pattern: String) -> Array:
	var names := []
	if pattern.ends_with("*"):
		var prefix := pattern.trim_suffix("*")
		for i in range(sk.get_bone_count()):
			if sk.get_bone_name(i).begins_with(prefix):
				names.append(sk.get_bone_name(i))
		for canon in alias:
			if str(canon).begins_with(prefix):
				names.append(str(alias[canon]))
	else:
		names.append(pattern if sk.find_bone(pattern) >= 0 else str(alias.get(pattern, "")))
	var out := []
	for n in names:
		var idx := sk.find_bone(n)
		if idx >= 0 and not out.has(idx):
			out.append(idx)
	return out


func _parent_rest_basis(sk: Skeleton3D, idx: int) -> Basis:
	var parent := sk.get_bone_parent(idx)
	return sk.get_bone_global_rest(parent).basis.orthonormalized() if parent >= 0 else Basis.IDENTITY


## Bones moved (offsets) and turned (angles) on this skeleton; resolves them first if needed.
func resolved_counts() -> Array:
	if not _resolved:
		_resolve()
	return [_bones.size(), _turns.size()]


func _resolve() -> void:
	_bones.clear()
	_turns.clear()
	var sk := get_skeleton()
	if sk == null:
		return
	# Godot skeleton space: +Z forward, +Y up, +X the body's left.
	var dirs := {"sternum_forward": Vector3(0, 0, 1), "belly_forward": Vector3(0, 0, 1),
			"shoulder_lift": Vector3(0, 1, 0)}
	var axes := {"trunk_pitch": Vector3(1, 0, 0), "trunk_roll": Vector3(0, 0, -1), "trunk_twist": Vector3(0, 1, 0),
			"arms_pitch": Vector3(1, 0, 0)}
	for key in offset_bones:
		var gains := {}                       # several canonical bones on one game bone: the largest gain
		for pattern in offset_bones[key]:
			for idx in _targets(sk, pattern):
				gains[idx] = maxf(gains.get(idx, 0.0), float(offset_bones[key][pattern]))
		for idx in gains:
			_bones.append([idx, key, gains[idx], _parent_rest_basis(sk, idx).inverse() * dirs[key]])
	for key in angle_bones:
		var shares := {}                      # several canonical bones on one game bone: their shares add
		for canon in angle_bones[key]:
			for idx in _targets(sk, canon):
				shares[idx] = shares.get(idx, 0.0) + float(angle_bones[key][canon])
		for idx in shares:
			_turns.append([idx, key, shares[idx], (_parent_rest_basis(sk, idx).inverse() * axes[key]).normalized()])
	_resolved = true


func _process_modification() -> void:
	var sk := get_skeleton()
	if sk == null or params.is_empty():
		return
	if not _resolved:
		_resolve()
	if external_step:
		pass
	elif frame_locked:
		advance()
	else:
		_time_acc += get_process_delta_time()
		var dt := 1.0 / float(params["fps"])
		var n := 0
		while _time_acc >= dt and n < 8:
			_time_acc -= dt
			advance()
			n += 1
	# Rest-relative positions (rotations from animation / mocap are kept), so nothing ever drifts.
	var total := {}
	for entry in _bones:
		var idx: int = entry[0]
		total[idx] = total.get(idx, Vector3.ZERO) + entry[3] * float(pose[entry[1]]) * float(entry[2])
	for idx in total:
		sk.set_bone_pose_position(idx, sk.get_bone_rest(idx).origin + total[idx])
	# F2 angles: small turns on top of the animated rotation, about the skeleton's own axes.
	var angles: Dictionary = pose.get("angles", {})
	for entry in _turns:
		var rad := deg_to_rad(float(angles.get(entry[1], 0.0)) * float(entry[2]))
		if absf(rad) > 1e-7:
			var idx: int = entry[0]
			sk.set_bone_pose_rotation(idx, Quaternion(entry[3], rad) * sk.get_bone_pose_rotation(idx))
