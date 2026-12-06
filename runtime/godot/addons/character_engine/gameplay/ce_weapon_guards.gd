## Two-handed sword guards (kamae) on a CECharacter (judo spec P3; Decision 98): chudan, jodan, gedan, hasso, waki and the
## transitions chudan <-> each, Blender-baked in data/weapon_guards.glb, grounded by data/weapon_guards.json.
##
## Port of domain/animation/weapon_guards.py playback. The sword is the PLACEHOLDER box of CECharacter.equip_weapon with
## the table's `sword` entry (grip METACARPAL_3_R, grip channel along the blade): the clips turn each hand so that its
## grip channel lies along the blade, so the mounted box is the sword Python checked against the body (it never enters
## the wielder: smallest gap per clip in the table, `min_gap_m`).
class_name CEWeaponGuards
extends Node

const CLIPS_GLB := "res://addons/character_engine/data/weapon_guards.glb"
const CLIPS_JSON := "res://addons/character_engine/data/weapon_guards.json"
const LIBRARY := "guards"

var character: CECharacter
var player: AnimationPlayer
var table: Dictionary = {}
var base := Vector3.ZERO     # canonical x, y, yaw (degrees)
var guard := "chudan"
var clip := "chudan_hold"
var clip_frame := 0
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


## Retarget the clips onto `p_character` and mount the sword.
func setup(p_character: CECharacter) -> Error:
	character = p_character
	if table.is_empty():
		table = load_table()
	var src := load_source()
	if table.is_empty() or src.is_empty() or character.skeleton == null:
		load_error = "weapon_guards.json / .glb missing (run scripts/bake_weapon_guards.py)"
		push_error("CEWeaponGuards: " + load_error)
		return ERR_FILE_NOT_FOUND
	player = AnimationPlayer.new()
	player.name = "GuardClips"
	player.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	character.add_child(player)
	var prefix := String(character.get_path_to(character.skeleton))
	var clips := {}
	for cid in table["clips"]:
		clips[cid] = {"loop": false}
	player.add_animation_library(LIBRARY, CESoulsAnimator.retarget_library(src[2], src[1], character.skeleton, prefix, clips))
	(src[0] as Node).free()
	character.skeleton.reset_bone_poses()      # mount the sword on the rest pose (equip_weapon reads rest transforms)
	character.equip_weapon(table["sword"])
	return OK


## Change guard: plays "<from>_to_<to>" (through chudan when neither end is chudan, as two clips: call twice).
func change_to(p_guard: String) -> bool:
	var cid := "%s_to_%s" % [guard, p_guard]
	if not table["clips"].has(cid):
		return false
	clip = cid
	clip_frame = 0
	return true


## One frame: a transition runs to its end and then holds the new guard; a hold loops.
func step() -> void:
	var c: Dictionary = table["clips"][clip]
	clip_frame += 1
	if clip_frame > int(c["frames"]):
		if String(c["kind"]) == "transition":
			guard = String(c["to"])
			clip = guard + "_hold"
		clip_frame = 0
	pose()


func pose() -> void:
	if character == null:
		return
	var f := clampi(clip_frame, 0, int(table["clips"][clip]["frames"]))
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


## World ends of the mounted sword as posed now: [pommel, tip] (computed from the bone pose, so no frame has to pass
## for the BoneAttachment3D to follow).
func sword_ends() -> Array:
	var att := character.weapon_attachment
	if att == null:
		return []
	var mesh: MeshInstance3D = att.get_child(0)
	var idx := character.skeleton.find_bone(att.bone_name)
	var gt := character.skeleton.global_transform * character.skeleton.get_bone_global_pose(idx) * mesh.transform
	var axis := gt.basis.y.normalized()
	var length := float(table["sword"]["length_m"])
	return [gt.origin - axis * 0.5 * length, gt.origin + axis * 0.5 * length]
