## Harmonic motion layer, F1 (HARMONIC-001): breathing driven by effort, fatigue and temperance.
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

var params: Dictionary = {}
var effort_by_state: Dictionary = {}
var offset_bones: Dictionary = {}
var state: Dictionary = {}
var pose: Dictionary = {}
var last_offset_m: float = 0.0          # sternum forward, metres (same meaning as CEBreathing.last_offset_m)
var _pending_hits := 0
var _time_acc := 0.0
var _bones: Array = []                  # [idx, offset key, gain, direction in parent space]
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
			"fatigue": clamp01(fatigue), "temperance": t, "composure": t}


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
func step(s: Dictionary, st_name: String, stamina: float, hits: int) -> Dictionary:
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
	return {"seed": s["seed"], "temperance_base": s["temperance_base"], "frame": frame, "phase": phase,
			"effort": effort, "fatigue": fatigue, "temperance": temperance, "composure": composure}


func pose_of(s: Dictionary) -> Dictionary:
	var p := params
	var drive := maxf(s["effort"], s["fatigue"])
	var inhale := float(p["inhale_rest"]) + (float(p["inhale_effort"]) - float(p["inhale_rest"])) * drive
	var fill := breath_fill(s["phase"], inhale)
	var depth: float = float(p["depth_rest"]) * (1.0 + float(p["depth_fatigue"]) * s["fatigue"]
			+ float(p["depth_effort"]) * s["effort"])
	var chest := clamp01(float(p["chest_min"]) + float(p["chest_gain"]) * maxf(s["fatigue"], 1.0 - s["composure"]))
	var breath: float = depth * fill
	return {"frame": s["frame"], "phase": s["phase"], "fill": fill,
			"rate_bpm": float(p["rest_bpm"]) + (float(p["effort_bpm"]) - float(p["rest_bpm"])) * drive,
			"depth": depth, "effort": s["effort"], "fatigue": s["fatigue"], "temperance": s["temperance"],
			"chest_share": chest,
			"sternum_forward": float(p["sternum_travel_m"]) * breath * (chest + 0.3 * (1.0 - chest)),
			"belly_forward": float(p["belly_travel_m"]) * breath * (1.0 - chest),
			"shoulder_lift": float(p["shoulder_lift_m"]) * breath * maxf(0.0, chest - 0.5) * 2.0}


func advance() -> void:
	state = step(state, state_name, stamina_ratio, _pending_hits)
	_pending_hits = 0
	pose = pose_of(state)
	last_offset_m = pose["sternum_forward"]


func _resolve() -> void:
	_bones.clear()
	var sk := get_skeleton()
	if sk == null:
		return
	var dirs := {"sternum_forward": Vector3(0, 0, 1), "belly_forward": Vector3(0, 0, 1),
			"shoulder_lift": Vector3(0, 1, 0)}
	for i in range(sk.get_bone_count()):
		var n := sk.get_bone_name(i)
		for key in offset_bones:
			var gain := 0.0
			for pattern in offset_bones[key]:
				var g := float(offset_bones[key][pattern])
				if (pattern.ends_with("*") and n.begins_with(pattern.trim_suffix("*"))) or n == pattern:
					gain = g
			if gain > 0.0:
				var parent := sk.get_bone_parent(i)
				var pbasis := sk.get_bone_global_rest(parent).basis if parent >= 0 else Basis.IDENTITY
				_bones.append([i, key, gain, pbasis.inverse() * dirs[key]])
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
