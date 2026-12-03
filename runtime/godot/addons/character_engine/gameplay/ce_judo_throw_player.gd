## Plays the judo thread's throws on the two fighters (Decision 92): data/judo_throws.{json,glb}.
##
## Data-driven: the table (ce-judo-throws-godot/1, written by scripts/bake_judo_throws_godot.py from the judo thread's
## solve, read-only) gives per throw its phases (runs of frames; repeated labels already merged), the root of both
## fighters per frame in the pair frame (tori at the origin facing -Y at frame 0), the grips of each frame and the
## ce-throw/1 outcomes per pull level and ukemi. The GLB carries one rotation-only action per throw and fighter (the
## judo thread's bones, fists included), retargeted onto each character like the footwork clips.
## A failed attempt plays the throw up to the end of kuzushi and back to the guard.
class_name CEJudoThrowPlayer
extends RefCounted

const TABLE_JSON := "res://addons/character_engine/data/judo_throws.json"
const TABLE_GLB := "res://addons/character_engine/data/judo_throws.glb"
const LIBRARY := "judo_throws"

var table: Dictionary = {}
var glb_path := TABLE_GLB
var throw_id := ""
var entry: Dictionary = {}
var pair := Vector3.ZERO          # canonical x, y, yaw (deg) of tori's root at the start of the throw
var start_frame := 0
var success := true
var turn_frame := -1              # failed attempt: last frame before playing back
var outcome: Dictionary = {}
var load_error := ""


static func load_table(path := TABLE_JSON) -> Dictionary:
	if not FileAccess.file_exists(path):
		return {}
	var parsed = JSON.parse_string(FileAccess.get_file_as_string(path))
	return parsed if typeof(parsed) == TYPE_DICTIONARY else {}


static func make(p_table: Dictionary, p_glb := TABLE_GLB) -> CEJudoThrowPlayer:
	var p := CEJudoThrowPlayer.new()
	p.table = p_table
	p.glb_path = p_glb
	return p


func available() -> bool:
	return not table.is_empty() and not (table.get("throws", {}) as Dictionary).is_empty()


## Grip fight ids (kumikata_fight from the judo thread, or this branch's provisional ones), sorted.
func fight_ids() -> Array:
	var ids: Array = (table.get("fights", {}) as Dictionary).keys()
	ids.sort()
	return ids


## Add the throw actions to a fighter's AnimationPlayer (the footwork one): one library per GLB.
func attach(loco: CEJudoLocomotion) -> Error:
	if loco.player == null or loco.character == null:
		return ERR_UNCONFIGURED
	if loco.player.has_animation_library(LIBRARY):
		return OK
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	if doc.append_from_file(glb_path, state) != OK:
		load_error = "cannot read " + glb_path
		return ERR_FILE_NOT_FOUND
	var root := doc.generate_scene(state, 60.0)
	var skel := CECharacter.find_skeleton(root)
	var ap: AnimationPlayer = null
	for n in root.find_children("*", "AnimationPlayer", true, false):
		ap = n
		break
	if skel == null or ap == null:
		root.free()
		load_error = "no skeleton / animations in " + glb_path
		return ERR_INVALID_DATA
	var prefix := String(loco.character.get_path_to(loco.character.skeleton))
	loco.player.add_animation_library(LIBRARY, CESoulsAnimator.retarget_library(ap, skel, loco.character.skeleton, prefix, {}))
	root.free()
	return OK


## Phase name at clip frame `f` (runs from the table).
func phase_at(f: int) -> String:
	for run in entry.get("phases", []):
		if f >= int(run["start"]) and f <= int(run["end"]):
			return str(run["name"])
	return ""


func last_frame() -> int:
	return int(entry.get("frames", 0))


## Last frame of kumikata / kuzushi: where a failed attempt turns back.
func kuzushi_end() -> int:
	var end := 0
	for run in entry.get("phases", []):
		if ["kumikata", "kuzushi"].has(str(run["name"])):
			end = maxi(end, int(run["end"]))
		else:
			break
	return end


## Visual guard against hand jumps in the data (judo thread, A36 2e: hip throws up to ~0.5 m in one frame, fixed later
## with grip fighting): a data step where a hand moves more than HAND_STEP_MAX_M is shown over several display frames
## (time stretched, the pose interpolated between the two data frames). The data is never changed; every masked step is
## counted (masked_jumps, worst_jump_m) for the HUD and the log.
const HAND_STEP_MAX_M := 0.05
var timeline: Array = []          # display frame -> clip time (float data frames)
var masked_jumps := 0
var worst_jump_m := 0.0
var turn_index := -1              # failed attempt: display index where kuzushi ends
var step_n: Array = []            # per data step (f-1 -> f): displayed frames
var step_m: Array = []            # per data step: the hand step in metres (data probes)
var unmaskable := 0               # jumps whose in-between turns a bone the long way (shown as they are)


func _build_timeline() -> void:
	step_n = [1]
	step_m = [0.0]
	unmaskable = 0
	var pf: Array = entry.get("per_frame", [])
	for f in range(1, pf.size()):
		var step := 0.0
		for who in ["tori", "uke"]:
			var a: Dictionary = ((pf[f - 1] as Dictionary).get(who, {}) as Dictionary).get("probes", {})
			var b: Dictionary = ((pf[f] as Dictionary).get(who, {}) as Dictionary).get("probes", {})
			for h in ["hand_l", "hand_r"]:
				if a.has(h) and b.has(h):
					var pa: Array = a[h]
					var pb: Array = b[h]
					step = maxf(step, Vector3(float(pa[0]), float(pa[1]), float(pa[2])).distance_to(Vector3(float(pb[0]), float(pb[1]), float(pb[2]))))
		step_n.append(maxi(1, int(ceil(step / HAND_STEP_MAX_M))))
		step_m.append(step)
	_timeline_from_steps()


func _timeline_from_steps() -> void:
	timeline = [0.0]
	masked_jumps = 0
	worst_jump_m = 0.0
	for f in range(1, step_n.size()):
		var n: int = step_n[f]
		if float(step_m[f]) > HAND_STEP_MAX_M:
			worst_jump_m = maxf(worst_jump_m, float(step_m[f]))
			if n > 1:
				masked_jumps += 1
		for k in range(1, n + 1):
			timeline.append(float(f - 1) + float(k) / float(n))


## Check each slowed jump on the real characters: where the half-way pose puts a hand farther from both ends than the
## whole step (a bone turning the long way, e.g. a flipped forearm in the data), slowing would draw a swing that is
## not in the data, so that step is shown as it is and counted in `unmaskable`. Call after start() when characters
## exist (the arena does; tests too).
func refine(locos: Dictionary) -> void:
	for f in range(1, step_n.size()):
		if int(step_n[f]) <= 1:
			continue
		var bad := false
		for who in locos:
			var loco: CEJudoLocomotion = locos[who]
			if loco.character == null:
				continue
			var pts := []
			for t in [float(f - 1), float(f) - 0.5, float(f)]:
				pose_at_time(loco, who, t)
				var sk := loco.character.skeleton
				pts.append([sk.get_bone_global_pose(sk.find_bone("hand_l")).origin, sk.get_bone_global_pose(sk.find_bone("hand_r")).origin])
			for h in range(2):
				var a: Vector3 = pts[0][h]
				var m: Vector3 = pts[1][h]
				var b: Vector3 = pts[2][h]
				if maxf(m.distance_to(a), m.distance_to(b)) > a.distance_to(b) + HAND_STEP_MAX_M:
					bad = true
		if bad:
			step_n[f] = 1
			unmaskable += 1
	_timeline_from_steps()
	turn_index = -1
	if not success:
		for i in range(timeline.size()):
			if float(timeline[i]) <= float(turn_frame) + 1e-6:
				turn_index = i


## Begin `p_throw` at arena frame `frame` from tori's root `p_pair`. `p_outcome`: the ce-throw/1 event chosen by the
## arena; the attempt succeeds when `p_success` (direction right and balance broken).
func start(p_throw: String, p_pair: Vector3, frame: int, p_success: bool, p_outcome: Dictionary) -> void:
	throw_id = p_throw
	entry = table["throws"][p_throw] if (table.get("throws", {}) as Dictionary).has(p_throw) else table["fights"][p_throw]
	pair = p_pair
	start_frame = frame
	success = p_success
	outcome = p_outcome
	_build_timeline()
	turn_frame = kuzushi_end() if not p_success else -1
	turn_index = -1
	if not p_success:
		for i in range(timeline.size()):
			if float(timeline[i]) <= float(turn_frame) + 1e-6:
				turn_index = i


## Display index for arena frame `frame` (a failed attempt runs to kuzushi's end and back to 0).
func _index(frame: int) -> int:
	var f := frame - start_frame
	var last := timeline.size() - 1
	if success:
		return clampi(f, 0, last)
	if f <= turn_index:
		return maxi(0, f)
	return maxi(0, 2 * turn_index - f)


## Clip time (data frames, fractional inside a masked jump) for arena frame `frame`.
func clip_time(frame: int) -> float:
	return float(timeline[_index(frame)]) if not timeline.is_empty() else 0.0


## Data frame shown at arena frame `frame` (phase and grips).
func clip_frame(frame: int) -> int:
	return int(floor(clip_time(frame) + 1e-6))


func done(frame: int) -> bool:
	var f := frame - start_frame
	return f >= timeline.size() - 1 if success else f >= 2 * turn_index


func grips_at(f: int) -> Dictionary:
	var pf: Array = entry.get("per_frame", [])
	return (pf[clampi(f, 0, pf.size() - 1)] as Dictionary).get("grips", {}) if not pf.is_empty() else {}


func _root(who: String, t: float) -> Array:
	var pf: Array = entry["per_frame"]
	var f0 := clampi(int(floor(t)), 0, pf.size() - 1)
	var f1 := mini(f0 + 1, pf.size() - 1)
	var w := clampf(t - float(f0), 0.0, 1.0)
	var a: Array = ((pf[f0] as Dictionary)[who] as Dictionary)["root"]
	var b: Array = ((pf[f1] as Dictionary)[who] as Dictionary)["root"]
	var loc := Vector3(float(a[0]), float(a[1]), float(a[2])).lerp(Vector3(float(b[0]), float(b[1]), float(b[2])), w)
	var qa := Quaternion(float(a[4]), float(a[5]), float(a[6]), float(a[3]))
	var qb := Quaternion(float(b[4]), float(b[5]), float(b[6]), float(b[3]))
	return [loc, qa.slerp(qb, w)]


## Pose one fighter ("tori" / "uke") at arena frame `frame`.
func pose(loco: CEJudoLocomotion, who: String, frame: int) -> void:
	pose_at_time(loco, who, clip_time(frame))


## Pose one fighter at clip time `t` (data frames; exact data at whole numbers).
func pose_at_time(loco: CEJudoLocomotion, who: String, t: float) -> void:
	var rt := _root(who, t)
	var rr: Vector3 = rt[0]
	var r := CEJudoLocomotion.rot2(rr.x, rr.y, pair.z)
	var loc := Vector3(pair.x + r.x, pair.y + r.y, rr.z)
	var q: Quaternion = Quaternion(Vector3(0, 0, 1), deg_to_rad(pair.z)) * (rt[1] as Quaternion)
	if loco.character == null:
		return
	loco.character.position = CEJudoLocomotion.to_godot_position(loc)
	loco.character.quaternion = CEJudoLocomotion.to_godot_rotation(q)
	var anim := LIBRARY + "/" + str(entry["actions"][who])
	if loco.player.current_animation != anim:
		loco.character.skeleton.reset_bone_poses()   # bones the clip does not key: rest, not the previous clip's pose
		loco.player.play(anim, 0.0)
	loco.player.seek(t / 60.0, true)


## Where a fighter stands after the throw (canonical x, y, yaw), from its last root row.
func end_base(who: String) -> Vector3:
	var row: Array = ((entry["per_frame"] as Array)[last_frame()] as Dictionary)[who]["root"]
	var r := CEJudoLocomotion.rot2(float(row[0]), float(row[1]), pair.z)
	var q := Quaternion(float(row[4]), float(row[5]), float(row[6]), float(row[3]))
	var fwd := q * Vector3(0, -1, 0)
	return Vector3(pair.x + r.x, pair.y + r.y, pair.z + rad_to_deg(atan2(fwd.x, -fwd.y)))   # Rz(yaw) * (0,-1) = fwd
