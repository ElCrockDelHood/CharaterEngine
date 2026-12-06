## Rest postures, posture transitions and rest gestures on a CECharacter (HARMONIC-001 F4, judo spec P2; Decision 98).
##
## Plays the Blender-baked clips of data/posture_clips.glb (shizentai / seiza idle, stand <-> seiza, shizentai <->
## jigotai, five gestures on each posture) and sets the body down by the per-frame grounding of data/posture_clips.json.
## The gesture scheduler is a port of posture_clips.gesture_schedule (seeded, irregular): fatigue makes yawns likelier,
## low temperance the nervous gestures (scratching the nape, straightening the gi) and shortens the gaps. On `alert` a
## gesture in progress is cut: it plays back to its first frame at CUT_RATE times speed (the hand comes down, no pop),
## and no new gesture starts while alert. Stepped once per frame with `step()`; no clock.
class_name CERestGestures
extends Node

const CLIPS_GLB := "res://addons/character_engine/data/posture_clips.glb"
const CLIPS_JSON := "res://addons/character_engine/data/posture_clips.json"
const LIBRARY := "posture"
const CUT_RATE := 3.0

var character: CECharacter
var player: AnimationPlayer
var table: Dictionary = {}
var seed_value := 1
var posture := "shizentai"   # "shizentai" or "seiza"
var base := Vector3.ZERO     # canonical x, y, yaw (degrees) of the spot the character stands on
var clip := ""               # current clip id
var clip_frame := 0.0        # frame inside the current clip
var cutting := false
var gesture_count := 0       # n of the scheduler (pick and gap hashes)
var next_gesture := -1       # frame counter at which the next gesture starts
var frame := 0
var history: Array = []      # [frame, clip] of every gesture started (same shape as Python's gesture_schedule)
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


# ---- scheduler (port of posture_clips.gesture_weights / pick_gesture / gesture_gap_frames / gesture_schedule) ----

static func gesture_weights(t: Dictionary, fatigue: float, temperance: float) -> Dictionary:
	var w := {}
	for g in t["gestures"]:
		if g == "yawn":
			w[g] = 0.1 + 1.5 * fatigue
		elif (t["nervous"] as Array).has(g):
			w[g] = 0.1 + (1.0 - temperance)
		else:
			w[g] = 0.1 + temperance
	return w


static func pick_gesture(t: Dictionary, s: int, n: int, fatigue: float, temperance: float) -> String:
	var w := gesture_weights(t, fatigue, temperance)
	var total := 0.0
	for g in t["gestures"]:
		total += float(w[g])
	var u := CEHarmonic.hash01(s, 7919 + 2 * n) * total
	for g in t["gestures"]:
		u -= float(w[g])
		if u < 0.0:
			return g
	return (t["gestures"] as Array)[-1]


static func gap_frames(t: Dictionary, s: int, n: int, temperance: float) -> int:
	return int(float(t["gesture_gap_s"]) * (0.5 + temperance) * (0.5 + CEHarmonic.hash01(s, 7920 + 2 * n)) * 60.0)


static func prefix_of(p_posture: String) -> String:
	return "" if p_posture == "shizentai" else p_posture + "_"


## [[start frame, clip id], ...] over `frames` frames of undisturbed rest: equals Python's gesture_schedule.
static func schedule(t: Dictionary, s: int, frames: int, fatigue: float, temperance: float, p_posture := "shizentai") -> Array:
	var out := []
	var n := 0
	var f := gap_frames(t, s, 0, temperance)
	while f < frames:
		var cid := prefix_of(p_posture) + pick_gesture(t, s, n, fatigue, temperance)
		out.append([f, cid])
		n += 1
		f += int(t["clips"][cid]["frames"]) + gap_frames(t, s, n, temperance)
	return out


## Two schedules are the same (JSON numbers come back as floats).
static func same_schedule(a: Array, b: Array) -> bool:
	if a.size() != b.size():
		return false
	for i in range(a.size()):
		if int(a[i][0]) != int(b[i][0]) or String(a[i][1]) != String(b[i][1]):
			return false
	return true


# ---- playback ----------------------------------------------------------------------------------------------------

static func make(p_table: Dictionary, p_seed: int, p_posture := "shizentai") -> CERestGestures:
	var g := CERestGestures.new()
	g.table = p_table
	g.seed_value = p_seed
	g.posture = p_posture
	g.clip = p_posture + "_idle"
	return g


func setup(p_character: CECharacter) -> Error:
	character = p_character
	if table.is_empty():
		table = load_table()
	if clip == "":
		clip = posture + "_idle"
	var src := load_source()
	if table.is_empty() or src.is_empty() or character.skeleton == null:
		load_error = "posture_clips.json / .glb missing (run scripts/bake_posture_clips.py)"
		push_error("CERestGestures: " + load_error)
		return ERR_FILE_NOT_FOUND
	player = AnimationPlayer.new()
	player.name = "PostureClips"
	player.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	character.add_child(player)
	var prefix := String(character.get_path_to(character.skeleton))
	var clips := {}
	for cid in table["clips"]:
		clips[cid] = {"loop": false}
	player.add_animation_library(LIBRARY, CESoulsAnimator.retarget_library(src[2], src[1], character.skeleton, prefix, clips))
	(src[0] as Node).free()
	return OK


func clip_frames(cid := "") -> int:
	return int(table["clips"][cid if cid != "" else clip]["frames"])


func kind() -> String:
	return String(table["clips"][clip]["kind"])


func busy() -> bool:
	return kind() != "posture"


## Start a posture transition ("stand_to_seiza", "seiza_to_stand", ...); the posture becomes the clip's end posture.
func transition(cid: String) -> void:
	clip = cid
	clip_frame = 0.0
	cutting = false
	next_gesture = -1


## One frame of rest. `fatigue` and `temperance` as in CEHarmonic; `alert` cuts a gesture and holds new ones.
func step(fatigue: float, temperance: float, alert := false) -> void:
	var k := kind()
	if k == "gesture":
		if alert and not cutting:
			cutting = true
		clip_frame += -CUT_RATE if cutting else 1.0
		if clip_frame <= 0.0 or clip_frame >= float(clip_frames()):
			clip = posture + "_idle"
			clip_frame = 0.0
			cutting = false
			next_gesture = frame + gap_frames(table, seed_value, gesture_count, temperance)
	elif k == "transition":
		clip_frame = minf(clip_frame + 1.0, float(clip_frames()))
		var to := clip.get_slice("_to_", 1)
		to = "shizentai" if to == "stand" else to
		if clip_frame >= float(clip_frames()) and table["clips"].has(to + "_idle"):
			posture = to
			clip = to + "_idle"
			clip_frame = 0.0
			next_gesture = frame + gap_frames(table, seed_value, gesture_count, temperance)
		# no idle for the end posture (jigotai): hold the last frame; the combat layer takes over from there
	else:
		clip_frame = fmod(clip_frame + 1.0, float(clip_frames()))
		if next_gesture < 0:
			next_gesture = frame + gap_frames(table, seed_value, gesture_count, temperance)
		if alert:
			next_gesture = maxi(next_gesture, frame + 1)
		elif frame >= next_gesture:
			clip = prefix_of(posture) + pick_gesture(table, seed_value, gesture_count, fatigue, temperance)
			clip_frame = 0.0
			history.append([frame, clip])
			gesture_count += 1
	frame += 1
	pose()


## Pose the character for the current clip frame: the clip pose by seeking, the grounding from the table.
func pose() -> void:
	if character == null:
		return
	var f := clampi(int(round(clip_frame)), 0, clip_frames())
	var row: Array = (table["clips"][clip]["root"] as Array)[f]
	var r := CEJudoLocomotion.rot2(float(row[0]), float(row[1]), base.z)
	character.position = CEJudoLocomotion.to_godot_position(Vector3(base.x + r.x, base.y + r.y, float(row[2])))
	character.quaternion = CEJudoLocomotion.to_godot_rotation(Quaternion(Vector3(0, 0, 1), deg_to_rad(base.z)))
	if player != null:
		var anim := LIBRARY + "/" + clip
		if player.current_animation != anim:
			character.skeleton.reset_bone_poses()
		player.play(anim, 0.0)
		player.seek(float(f) / 60.0, true)
