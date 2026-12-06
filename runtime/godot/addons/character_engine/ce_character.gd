## A Character Engine character in Godot: loads a canonical skeleton GLB (anatomical or
## T-pose, exported by `scripts/export_gltf.py`), exposes the Skeleton3D, scales to the
## requested stature and hosts runtime layers (breathing modifier, wound markers).
##
## Godot consumes the exported asset only; it never touches the Python domain.
## Two skeletons load (RIG-GAME-001): the canonical 208-node GLB and the CE-GAME-v1 game GLB (66 bones,
## the default). With the game GLB, canonical bone names still work everywhere (`has_bone`, positions,
## wound markers, weapon grip): the GLB's asset extras map each canonical bone to the game bone that
## carries it and give its canonical head / tail, so anatomical points ride rigidly on that game bone.
## Coordinate note: the GLB is Y-up. Canonical (x, y, z) -> Godot (x, z, -y), so canonical
## forward (-Y) is Godot +Z.
@tool
class_name CECharacter
extends Node3D

const EXPECTED_BONES := 208
const BASE_STATURE_M := 1.80
const SEVERITY_COLORS := [Color.GRAY, Color(0.2, 0.8, 0.2), Color(0.9, 0.9, 0.1), Color(1.0, 0.6, 0.0),
		Color(1.0, 0.2, 0.0), Color(0.7, 0.0, 0.1), Color(0.1, 0.0, 0.0)]

@export_file("*.glb", "*.gltf") var glb_path: String = "res://assets/human_game_v1_tpose.glb"
@export var stature_m: float = 1.80:
	set(v):
		stature_m = v
		_apply_stature()
@export var breathing_enabled: bool = true
@export var breathing_amplitude: float = 1.0
@export var breathing_rate_hz: float = 0.25
## HARMONIC-001 F1: breathing that follows effort, fatigue and temperance (CEHarmonic). false = old fixed sine.
@export var harmonic_breathing: bool = true
@export var temperance: float = 0.7

var skeleton: Skeleton3D
var breathing: SkeletonModifier3D        # CEHarmonic (default) or CEBreathing; both expose last_offset_m
var wound_markers: Array[Node3D] = []
var weapon_attachment: BoneAttachment3D = null
var game_map: Dictionary = {}           # canonical bone -> game bone (empty for the canonical GLB)
var _canon_points: Dictionary = {}      # canonical bone -> [head, tail] in skeleton space (game GLB only)
var face: Dictionary = {}               # face contract from the game GLB (ARKit names, limits, axes)
var _face_axes: Array = []              # [lateral, forward, up] in skeleton space (Y-up)
var load_error: String = ""
var _scene_root: Node


func _ready() -> void:
	if skeleton == null and glb_path != "":
		load_glb(glb_path)


## Load a GLB at runtime with GLTFDocument (no import step required).
func load_glb(path: String) -> Error:
	load_error = ""
	if _scene_root != null:
		_scene_root.queue_free()
		_scene_root = null
		skeleton = null
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	var err := doc.append_from_file(path, state)
	if err != OK:
		load_error = "append_from_file(%s): %s" % [path, error_string(err)]
		push_error("CECharacter: " + load_error)
		return err
	var root := doc.generate_scene(state)
	if root == null:
		load_error = "generate_scene returned null"
		return ERR_CANT_CREATE
	_read_rig_extras(state)
	add_child(root)
	_scene_root = root
	skeleton = find_skeleton(root)
	if skeleton == null:
		load_error = "no Skeleton3D in %s" % path
		return ERR_INVALID_DATA
	_apply_stature()
	if breathing_enabled:
		_install_breathing()
	return OK


func _read_rig_extras(state: GLTFState) -> void:
	game_map.clear()
	_canon_points.clear()
	face.clear()
	_face_axes.clear()
	var extras: Dictionary = (state.json.get("asset", {}) as Dictionary).get("extras", {})
	game_map = (extras.get("canonical_to_game", {}) as Dictionary).duplicate()
	var pts: Dictionary = extras.get("canonical_points", {})
	for bone in pts:
		var h: Array = pts[bone][0]
		var t: Array = pts[bone][1]
		# canonical Z-up (x, y, z) -> glTF / Godot Y-up (x, z, -y)
		_canon_points[bone] = [Vector3(h[0], h[2], -h[1]), Vector3(t[0], t[2], -t[1])]
	face = (extras.get("face", {}) as Dictionary).duplicate(true)
	if face.has("axes"):
		for k in ["lateral", "forward", "up"]:
			var a: Array = face["axes"][k]
			_face_axes.append(Vector3(a[0], a[2], -a[1]).normalized())


func is_game_rig() -> bool:
	return not game_map.is_empty()


## Skeleton bone that carries `bone`: itself, or (game GLB) the game bone covering a canonical bone.
func carrier_bone(bone: String) -> String:
	if skeleton == null:
		return ""
	if skeleton.find_bone(bone) >= 0:
		return bone
	var g := str(game_map.get(bone, ""))
	return g if skeleton.find_bone(g) >= 0 else ""


## Rest position of a canonical bone's head or tail in skeleton space (works on both GLBs).
func canonical_rest_point(bone: String, end := "head") -> Vector3:
	if _canon_points.has(bone):
		return _canon_points[bone][0 if end == "head" else 1]
	var idx := skeleton.find_bone(bone)
	if idx < 0:
		return Vector3.ZERO
	if end == "head":
		return skeleton.get_bone_global_rest(idx).origin
	var kids := skeleton.get_bone_children(idx)
	return skeleton.get_bone_global_rest(kids[0]).origin if not kids.is_empty() else skeleton.get_bone_global_rest(idx).origin


## `point` (skeleton space, rest) expressed in the rest frame of the bone carrying `bone`.
func _local_on_carrier(bone: String, point: Vector3) -> Vector3:
	var idx := skeleton.find_bone(carrier_bone(bone))
	return skeleton.get_bone_global_rest(idx).affine_inverse() * point if idx >= 0 else point


static func find_skeleton(node: Node) -> Skeleton3D:
	if node is Skeleton3D:
		return node
	for child in node.get_children():
		var found := find_skeleton(child)
		if found != null:
			return found
	return null


func _apply_stature() -> void:
	if _scene_root != null:
		var k := stature_m / BASE_STATURE_M
		_scene_root.scale = Vector3(k, k, k)


func _install_breathing() -> void:
	if skeleton == null:
		return
	if harmonic_breathing:
		var h := CEHarmonic.new()
		h.name = "CEHarmonic"
		h.temperance_base = temperance
		h.alias = game_map                  # canonical names land on the game bones that carry them
		h.reset()
		breathing = h
	else:
		var b := CEBreathing.new()
		b.name = "CEBreathing"
		b.amplitude = breathing_amplitude
		b.rate_hz = breathing_rate_hz
		breathing = b
	skeleton.add_child(breathing)


func bone_count() -> int:
	return skeleton.get_bone_count() if skeleton else 0


func has_bone(bone: String) -> bool:
	return carrier_bone(bone) != ""


## Global position of a bone head (canonical or game name; current pose).
func bone_global_position(bone: String) -> Vector3:
	var idx := skeleton.find_bone(carrier_bone(bone))
	if idx < 0:
		return global_position
	var local := _local_on_carrier(bone, canonical_rest_point(bone))
	return skeleton.global_transform * (skeleton.get_bone_global_pose(idx) * local)


## Global rest position of a bone head (canonical or game name).
func bone_rest_position(bone: String) -> Vector3:
	if carrier_bone(bone) == "":
		return global_position
	return skeleton.global_transform * canonical_rest_point(bone)


## Height of the rest skeleton along Godot +Y in metres (after stature scaling).
func height_m() -> float:
	if skeleton == null:
		return 0.0
	var lo := INF
	var hi := -INF
	for i in range(skeleton.get_bone_count()):
		var y := (skeleton.global_transform * skeleton.get_bone_global_rest(i).origin).y
		lo = minf(lo, y)
		hi = maxf(hi, y)
	return hi - lo


## Attach a severity-coloured marker at `bone` (impact = entry of the gameplay table).
func add_wound_marker(bone: String, impact: Dictionary) -> Node3D:
	if skeleton == null or not has_bone(bone):
		return null
	var att := BoneAttachment3D.new()
	att.bone_name = carrier_bone(bone)
	att.name = "Wound_%s_%d" % [bone, wound_markers.size()]
	skeleton.add_child(att)
	var mesh := MeshInstance3D.new()
	mesh.position = _local_on_carrier(bone, canonical_rest_point(bone))   # zero on the canonical GLB
	var sphere := SphereMesh.new()
	var sev := clampi(int(impact.get("severity", 1)), 0, 6)
	sphere.radius = 0.02 + 0.008 * sev
	sphere.height = sphere.radius * 2.0
	mesh.mesh = sphere
	var mat := StandardMaterial3D.new()
	mat.albedo_color = SEVERITY_COLORS[sev]
	mat.no_depth_test = true          # stays visible on top of the block body
	mat.render_priority = 1
	mesh.material_override = mat
	att.add_child(mesh)
	att.set_meta("ce_impact", impact)
	wound_markers.append(att)
	return att


func clear_wounds() -> void:
	for m in wound_markers:
		m.queue_free()
	wound_markers.clear()


## Mount a PLACEHOLDER weapon (plain box, flat colour; no textures or shaders) on its grip bone
## (on the game GLB: on the game bone carrying it, e.g. METACARPAL_3_R -> hand_r).
## `weapon` is an entry of CEGameplayData.weapons(). The box is centred on the grip point (middle of
## the grip bone; the socket's 2 cm palmar offset is not applied) and runs along the grip channel of
## the fist, little-finger side -> index side (Decision 48), taken from the rest positions of
## METACARPAL_5 -> METACARPAL_2 on the grip side. Returns null for "unarmed" (nothing to show).
func equip_weapon(weapon: Dictionary) -> BoneAttachment3D:
	unequip_weapon()
	var grip: String = weapon.get("grip_bone", "")
	if skeleton == null or not has_bone(grip) or float(weapon.get("length_m", 0.0)) <= 0.0:
		return null
	var side := grip.substr(grip.length() - 1)
	var carrier := carrier_bone(grip)
	var idx := skeleton.find_bone(carrier)
	var rest := skeleton.global_transform * skeleton.get_bone_global_rest(idx)
	var grip_point := skeleton.global_transform * ((canonical_rest_point(grip) + canonical_rest_point(grip, "tail")) * 0.5)
	var axis := (bone_rest_position("METACARPAL_2_" + side) - bone_rest_position("METACARPAL_5_" + side)).normalized()
	var length := float(weapon["length_m"])   # world metres: rest.affine_inverse() below cancels the stature scale
	var centre := grip_point + axis * (0.5 - float(weapon.get("grip_fraction", 0.5))) * length
	var att := BoneAttachment3D.new()
	att.bone_name = carrier
	att.name = "Weapon_%s" % weapon.get("weapon_id", "weapon")
	skeleton.add_child(att)
	var mesh := MeshInstance3D.new()
	mesh.name = "PLACEHOLDER"
	var w := maxf(float(weapon.get("width_m", 0.02)), 0.005)
	var blunt: bool = weapon.get("category", "") == "blunt"
	if blunt:                          # round shaft (bo), long axis +Y like the box
		var cyl := CylinderMesh.new()
		cyl.top_radius = w * 0.5
		cyl.bottom_radius = w * 0.5
		cyl.height = length
		cyl.radial_segments = 12
		mesh.mesh = cyl
	else:
		var box := BoxMesh.new()
		box.size = Vector3(w, length, w * (0.25 if weapon.get("category", "") == "blade" else 1.0))
		mesh.mesh = box
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.55, 0.4, 0.25) if blunt else Color(0.75, 0.78, 0.8)
	mesh.material_override = mat
	# Handle: a darker band where the hand holds it (grip_fraction along the length), PLACEHOLDER size.
	var handle := MeshInstance3D.new()
	handle.name = "Handle"
	var hcyl := CylinderMesh.new()
	hcyl.top_radius = w * 0.62
	hcyl.bottom_radius = w * 0.62
	hcyl.height = 0.30 if blunt else 0.11
	hcyl.radial_segments = 12
	handle.mesh = hcyl
	var hmat := StandardMaterial3D.new()
	hmat.albedo_color = Color(0.18, 0.12, 0.08)
	handle.material_override = hmat
	handle.position = Vector3(0, -(0.5 - float(weapon.get("grip_fraction", 0.5))) * length, 0)
	mesh.add_child(handle)
	# Local transform relative to the grip bone's rest frame: box +Y along the grip axis.
	var y := axis
	var x := y.cross(Vector3.UP if absf(y.dot(Vector3.UP)) < 0.9 else Vector3.FORWARD).normalized()
	var world := Transform3D(Basis(x, y, x.cross(y)), centre)
	mesh.transform = rest.affine_inverse() * world
	att.add_child(mesh)
	att.set_meta("ce_weapon", weapon)
	weapon_attachment = att
	return att


func unequip_weapon() -> void:
	if weapon_attachment != null:
		weapon_attachment.queue_free()
		weapon_attachment = null


## True when the loaded GLB carries the face contract (game rig): jaw + eyes + ARKit shape names.
func has_face() -> bool:
	return not _face_axes.is_empty() and skeleton != null and skeleton.find_bone("jaw") >= 0


## Open the jaw: `amount` 0..1 of the contract's jaw_open_max_deg about the head's lateral axis (chin down).
## Game GLB rests are translation-only, so the rotation is expressed in the head's (parent) frame directly.
func set_jaw_open(amount: float) -> Quaternion:
	if not has_face():
		return Quaternion.IDENTITY
	var q := Quaternion(_face_axes[0], deg_to_rad(clampf(amount, 0.0, 1.0) * float(face["jaw_open_max_deg"])))
	skeleton.set_bone_pose_rotation(skeleton.find_bone("jaw"), q)
	return q


## Aim both eyes at `target` (global position) with the contract's clamped yaw / pitch. The target is first
## brought into the head's rest frame, so the eyes keep aiming while the head and neck are posed.
## Returns {eye bone: Quaternion} (local rotation set on the bone).
func look_at_point(target: Vector3) -> Dictionary:
	var out := {}
	if not has_face():
		return out
	var lateral: Vector3 = _face_axes[0]
	var forward: Vector3 = _face_axes[1]
	var up: Vector3 = _face_axes[2]
	var yaw_max := deg_to_rad(float(face["eye_yaw_max_deg"]))
	var pitch_max := deg_to_rad(float(face["eye_pitch_max_deg"]))
	var head_idx := skeleton.find_bone("head")
	var head_delta := skeleton.get_bone_global_pose(head_idx) * skeleton.get_bone_global_rest(head_idx).affine_inverse()
	var local_target := head_delta.affine_inverse() * (skeleton.global_transform.affine_inverse() * target)
	for eye in face.get("eye_bones", []):
		var idx := skeleton.find_bone(eye)
		var d := (local_target - skeleton.get_bone_global_rest(idx).origin).normalized()
		var yaw := clampf(atan2(d.dot(lateral), d.dot(forward)), -yaw_max, yaw_max)
		var pitch := clampf(atan2(d.dot(up), Vector2(d.dot(lateral), d.dot(forward)).length()), -pitch_max, pitch_max)
		var q := Quaternion(up, yaw) * Quaternion(forward.cross(up).normalized(), pitch)
		skeleton.set_bone_pose_rotation(idx, q)
		out[eye] = q
	return out


## Block body (Souls arena visuals): the Blender-built, skinned capsule mesh of CE-GAME-v1
## (data/human_game_v1_body.glb, scripts/bake_game_body.py). The mesh is moved onto this character's skeleton and
## its skin is rebuilt against this skeleton's rests (same joints, so it deforms identically); the skeleton display
## mesh is hidden. Flat colour, no textures. Returns the body MeshInstance3D (null if missing).
const BODY_GLB := "res://addons/character_engine/data/human_game_v1_body.glb"
var body_mesh: MeshInstance3D = null


func attach_body(color := Color(0.62, 0.62, 0.66), path := BODY_GLB) -> MeshInstance3D:
	if skeleton == null or not FileAccess.file_exists(path):
		return null
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	if doc.append_from_file(path, state) != OK:
		return null
	var root := doc.generate_scene(state)
	var src_skel := find_skeleton(root)
	var src_mesh: MeshInstance3D = _find_skinned_mesh(root)
	if src_skel == null or src_mesh == null or src_mesh.skin == null:
		root.free()
		return null
	var skin := Skin.new()
	var src_skin: Skin = src_mesh.skin
	for i in range(src_skin.get_bind_count()):
		var bname := String(src_skin.get_bind_name(i))
		if bname == "":
			bname = src_skel.get_bone_name(src_skin.get_bind_bone(i))
		var idx := skeleton.find_bone(bname)
		if idx >= 0:
			skin.add_named_bind(bname, skeleton.get_bone_global_rest(idx).affine_inverse())
	var mesh := MeshInstance3D.new()
	mesh.name = "BlockBody"
	mesh.mesh = src_mesh.mesh
	root.free()
	skeleton.add_child(mesh)
	mesh.skin = skin
	mesh.skeleton = mesh.get_path_to(skeleton)
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	mesh.material_override = mat
	for n in _scene_root.find_children("*", "MeshInstance3D", true, false):
		var mi := n as MeshInstance3D
		if mi != mesh and mi.skin != null:                 # the octahedral skeleton display (weapons / markers are unskinned)
			mi.visible = false
	if body_mesh != null:
		body_mesh.queue_free()
	body_mesh = mesh
	return mesh


static func _find_skinned_mesh(node: Node) -> MeshInstance3D:
	if node is MeshInstance3D and (node as MeshInstance3D).skin != null:
		return node
	for c in node.get_children():
		var f := _find_skinned_mesh(c)
		if f != null:
			return f
	return null
