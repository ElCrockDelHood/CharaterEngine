## Judo footwork on a CECharacter (Decision 90): plays the Blender-baked clips of data/judo_locomotion.glb and moves
## the character by the root motion of data/judo_locomotion.json, frame by frame.
##
## Port of domain/animation/judo_locomotion.py (planner + settle order); the Godot runner replays its reference
## scenarios. The clips only rotate bones (rotation tracks, re-expressed for the target rest by
## CESoulsAnimator.retarget_library); where the body stands comes from the table: per clip frame, the object transform
## (location, rotation) in the clip's start frame, composed with the fighter's base (x, y, yaw) where the clip began.
## Canonical frame (Z-up, -Y forward) in all state; converted to Godot (x, z, -y) only when the node is posed.
class_name CEJudoLocomotion
extends Node

const CLIPS_GLB := "res://addons/character_engine/data/judo_locomotion.glb"
const CLIPS_JSON := "res://addons/character_engine/data/judo_locomotion.json"
const LIBRARY := "judo_loco"
const IDLE := "jigotai_idle"

var fighter_id := ""
var character: CECharacter
var player: AnimationPlayer
var table: Dictionary = {}
var x := 0.0                 # base: where the current clip started (canonical metres, yaw in degrees)
var y := 0.0
var yaw := 0.0
var clip := IDLE
var start_frame := 0
var speed := 1.0             # playback rate of the current clip (seeded step-timing variation; 1 = as baked)
var history: Array = []      # [frame, clip] of every clip that was not idle (same as Python)
var load_error := ""


static func load_table() -> Dictionary:
	if not FileAccess.file_exists(CLIPS_JSON):
		return {}
	var parsed = JSON.parse_string(FileAccess.get_file_as_string(CLIPS_JSON))
	return parsed if typeof(parsed) == TYPE_DICTIONARY else {}


## [scene root, Skeleton3D, AnimationPlayer] of the baked GLB (empty on failure). Caller frees the root.
static func load_source() -> Array:
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	if doc.append_from_file(CLIPS_GLB, state) != OK:
		return []
	var root := doc.generate_scene(state, 60.0)
	if root == null:
		return []
	var skel := CECharacter.find_skeleton(root)
	var ap: AnimationPlayer = null
	for n in root.find_children("*", "AnimationPlayer", true, false):
		ap = n
		break
	if skel == null or ap == null:
		root.free()
		return []
	return [root, skel, ap]


## Pure state (no character): planner replays and tests.
static func make(p_id: String, p_table: Dictionary, px: float, py: float, pyaw: float) -> CEJudoLocomotion:
	var m := CEJudoLocomotion.new()
	m.fighter_id = p_id
	m.table = p_table
	m.x = px
	m.y = py
	m.yaw = pyaw
	return m


## Clip playback on `p_character` (an AnimationPlayer child of the character, like CESoulsAnimator).
func setup(p_character: CECharacter) -> Error:
	character = p_character
	if table.is_empty():
		table = load_table()
	var src := load_source()
	if table.is_empty() or src.is_empty() or character.skeleton == null:
		load_error = "judo_locomotion.json / .glb missing (run scripts/bake_judo_locomotion.py)"
		push_error("CEJudoLocomotion: " + load_error)
		return ERR_FILE_NOT_FOUND
	player = AnimationPlayer.new()
	player.name = "JudoLocoClips"
	# manual: the arena seeks every frame (seek(t, true) applies the pose); the player never advances on its own, so
	# the arm overlay (CEJudoArms) applied after the seek stays until the next frame
	player.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	character.add_child(player)
	var prefix := String(character.get_path_to(character.skeleton))
	var clips := {}
	for cid in table["clips"]:
		clips[cid] = {"loop": false}           # the arena seeks every frame: no engine looping
	player.add_animation_library(LIBRARY, CESoulsAnimator.retarget_library(src[2], src[1], character.skeleton, prefix, clips))
	(src[0] as Node).free()
	return OK


# ---- planner (port of judo_locomotion.plan / engaged / settle) -------------------------------------------------

static func rot2(px: float, py: float, deg: float) -> Vector2:
	var c := cos(deg_to_rad(deg))
	var s := sin(deg_to_rad(deg))
	return Vector2(c * px - s * py, s * px + c * py)


static func compose(base: Vector3, d: Array) -> Vector3:
	var r := rot2(float(d[0]), float(d[1]), base.z)
	return Vector3(base.x + r.x, base.y + r.y, base.z + float(d[2]))


## The other in my frame: (ahead, to my left, angle from my forward in degrees, left positive).
static func relative(me: Vector3, other: Vector3) -> Vector3:
	var r := rot2(other.x - me.x, other.y - me.y, -me.z)
	return Vector3(-r.y, r.x, rad_to_deg(atan2(r.x, -r.y)))


static func plan(me: Vector3, other: Vector3, eng: Dictionary) -> String:
	var rel := relative(me, other)
	var tol := float(eng["tol_m"])
	if absf(rel.z) > float(eng["turn90_above_deg"]):
		return "turn_l90" if rel.z > 0 else "turn_r90"
	if absf(rel.z) > float(eng["bearing_deg"]):
		return "turn_l45" if rel.z > 0 else "turn_r45"
	var gap := rel.x - float(eng["distance_m"])
	if gap > 2 * float(eng["ayumi_stride_m"]) + tol:
		return "ayumi_fwd"
	if absf(rel.y) > tol:
		return "tsugi_left" if rel.y > 0 else "tsugi_right"
	if gap > tol:
		return "tsugi_fwd"
	if gap < -tol:
		return "tsugi_back"
	return IDLE


static func engaged(a: Vector3, b: Vector3, eng: Dictionary) -> bool:
	for pair in [[a, b], [b, a]]:
		var rel := relative(pair[0], pair[1])
		if absf(rel.x - float(eng["distance_m"])) > float(eng["tol_m"]) or absf(rel.y) > float(eng["tol_m"]) \
				or absf(rel.z) > float(eng["bearing_deg"]):
			return false
	return true


func base() -> Vector3:
	return Vector3(x, y, yaw)


func clip_frames(cid: String = "") -> int:
	if cid == "" and speed != 1.0 and clip != IDLE:
		return int(ceil(float(table["clips"][clip]["frames"]) / speed))
	return int(table["clips"][clip if cid == "" else cid]["frames"])


func destination() -> Vector3:
	return compose(base(), table["clips"][clip]["delta"])


func busy(frame: int) -> bool:
	return clip != IDLE and frame - start_frame < clip_frames()


## One fighter's decision at `frame` (the body of Python's settle loop). `chosen` overrides the planner (keyboard).
func decide(frame: int, other_destination: Vector3, chosen := "", p_speed := 1.0) -> void:
	if busy(frame):
		return
	if clip != IDLE:
		var d := destination()
		x = d.x
		y = d.y
		yaw = d.z
	var nxt := chosen if chosen != "" else plan(base(), other_destination, table["engage"])
	if nxt != IDLE or clip != IDLE:
		clip = nxt
		start_frame = frame
		speed = p_speed if nxt != IDLE else 1.0
		if nxt != IDLE:
			history.append([frame, nxt])


# ---- posing ---------------------------------------------------------------------------------------------------

## Root motion row of the current clip at `frame`, composed with the base: [location (canonical), rotation wxyz].
func root_at(frame: int, offset := Vector3.ZERO) -> Array:
	var c: Dictionary = table["clips"][clip]
	var n := int(c["frames"])
	var f := frame - start_frame
	f = f % n if clip == IDLE else clampi(int(round(float(f) * speed)), 0, n)
	var row: Array = (c["root"] as Array)[f]
	var b := base() + offset
	var r := rot2(float(row[0]), float(row[1]), b.z)
	var loc := Vector3(b.x + r.x, b.y + r.y, float(row[2]))
	var qb := Quaternion(Vector3(0, 0, 1), deg_to_rad(b.z))
	var q := qb * Quaternion(float(row[4]), float(row[5]), float(row[6]), float(row[3]))
	return [loc, q, f]


static func to_godot_position(c: Vector3) -> Vector3:
	return Vector3(c.x, c.z, -c.y)


static func to_godot_rotation(q: Quaternion) -> Quaternion:
	return Quaternion(q.x, q.z, -q.y, q.w)


## Pose the character for `frame`: clip pose by seeking, node transform from the root motion. `offset` (canonical
## x, y, yaw) shifts the base, for the settle blend at the hand-off.
func pose(frame: int, offset := Vector3.ZERO) -> void:
	var rt := root_at(frame, offset)
	if character == null:
		return
	character.position = to_godot_position(rt[0])
	character.quaternion = to_godot_rotation(rt[1])
	if player != null:
		var anim := LIBRARY + "/" + clip
		if player.current_animation != anim:
			character.skeleton.reset_bone_poses()   # bones a clip does not key go back to rest, not to the last clip's pose
		player.play(anim, 0.0)
		player.seek(float(rt[2]) / 60.0, true)
