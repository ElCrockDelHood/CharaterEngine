## Plays the judo thread's throws on the two fighters (Decision 91): data/judo_throws.{json,glb}.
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


## Begin `p_throw` at arena frame `frame` from tori's root `p_pair`. `p_outcome`: the ce-throw/1 event chosen by the
## arena; the attempt succeeds when `p_success` (direction right and balance broken).
func start(p_throw: String, p_pair: Vector3, frame: int, p_success: bool, p_outcome: Dictionary) -> void:
	throw_id = p_throw
	entry = table["throws"][p_throw] if (table.get("throws", {}) as Dictionary).has(p_throw) else table["fights"][p_throw]
	pair = p_pair
	start_frame = frame
	success = p_success
	outcome = p_outcome
	turn_frame = kuzushi_end() if not p_success else -1


## Clip frame for arena frame `frame` (a failed attempt runs to kuzushi's end and back to 0).
func clip_frame(frame: int) -> int:
	var f := frame - start_frame
	if success:
		return clampi(f, 0, last_frame())
	if f <= turn_frame:
		return f
	return maxi(0, 2 * turn_frame - f)


func done(frame: int) -> bool:
	var f := frame - start_frame
	return f >= last_frame() if success else f >= 2 * turn_frame


func grips_at(f: int) -> Dictionary:
	var pf: Array = entry.get("per_frame", [])
	return (pf[clampi(f, 0, pf.size() - 1)] as Dictionary).get("grips", {}) if not pf.is_empty() else {}


## Pose one fighter ("tori" / "uke") at arena frame `frame`.
func pose(loco: CEJudoLocomotion, who: String, frame: int) -> void:
	var f := clip_frame(frame)
	var row: Array = ((entry["per_frame"] as Array)[f] as Dictionary)[who]["root"]
	var r := CEJudoLocomotion.rot2(float(row[0]), float(row[1]), pair.z)
	var loc := Vector3(pair.x + r.x, pair.y + r.y, float(row[2]))
	var q := Quaternion(Vector3(0, 0, 1), deg_to_rad(pair.z)) * Quaternion(float(row[4]), float(row[5]), float(row[6]), float(row[3]))
	if loco.character == null:
		return
	loco.character.position = CEJudoLocomotion.to_godot_position(loc)
	loco.character.quaternion = CEJudoLocomotion.to_godot_rotation(q)
	var anim := LIBRARY + "/" + str(entry["actions"][who])
	if loco.player.current_animation != anim:
		loco.character.skeleton.reset_bone_poses()   # bones the clip does not key: rest, not the previous clip's pose
		loco.player.play(anim, 0.0)
	loco.player.seek(float(f) / 60.0, true)


## Where a fighter stands after the throw (canonical x, y, yaw), from its last root row.
func end_base(who: String) -> Vector3:
	var row: Array = ((entry["per_frame"] as Array)[clip_frame(start_frame + last_frame())] as Dictionary)[who]["root"]
	var r := CEJudoLocomotion.rot2(float(row[0]), float(row[1]), pair.z)
	var q := Quaternion(float(row[4]), float(row[5]), float(row[6]), float(row[3]))
	var fwd := q * Vector3(0, -1, 0)
	return Vector3(pair.x + r.x, pair.y + r.y, pair.z + rad_to_deg(atan2(fwd.x, -fwd.y)))   # Rz(yaw) * (0,-1) = fwd
