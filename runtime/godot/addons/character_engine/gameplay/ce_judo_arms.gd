## Live arms during the approach (owner 2026-11-27: "los brazos y manos estan muy quietas ... tienen que luchar el
## agarre"). Provisional, until the judo thread's kumite data covers the approach: on top of the footwork clip each arm
## of a fighter probes towards the opponent's grip point (left hand: sode, the opponent's right forearm; right hand: eri,
## the front of the chest), swipes at the opponent's reaching hand, and pulls back when its fighter retreats or the
## opponent is far. Two-bone IK in skeleton space on upperarm / lowerarm; the clavicle and the hand keep the clip.
## Seeded (Decision 44): one RandomNumberGenerator per fighter, drawn only when an arm action ends, so the same seed and
## input give the same arms. Targets stop CLEAR_M short of the opponent's body (no hand inside the other block body).
## Faded out over FADE_FRAMES when the grip fight clip takes over.
class_name CEJudoArms
extends RefCounted

const REACH_START_M := 1.7        # pelvis gap under which the arms start to work (ASSUMED)
const CLEAR_M := 0.12             # a target stays this far in front of the opponent's body axis (block body ~0.1 m)
const FADE_FRAMES := 8
const TARGETS := {"l": "lowerarm_r", "r": "spine_03"}    # sode, eri (judo_clips SLEEVE / LAPEL)

var rng := RandomNumberGenerator.new()
var arms := {"l": {}, "r": {}}    # side -> {mode, start, dur, peak}
var weight := 1.0                 # global fade (grip fight / throws take over)
var last_amp := {"l": 0.0, "r": 0.0}
var trace: Array = []             # [frame, side, mode] of every new arm action (determinism tests)


static func make(p_seed: int) -> CEJudoArms:
	var a := CEJudoArms.new()
	a.rng.seed = p_seed
	for s in ["l", "r"]:
		a.arms[s] = {"mode": "guard", "start": 0, "dur": 1, "peak": 0.0}
	return a


func _next(side: String, frame: int, gap: float, retreating: bool, other: CEJudoArms) -> void:
	var m := "guard"
	var dur := rng.randi_range(8, 20)
	var peak := 0.0
	if gap < REACH_START_M and not retreating:
		var r := rng.randf()
		var other_reaching: bool = other != null and maxf(float(other.last_amp["l"]), float(other.last_amp["r"])) > 0.3
		if other_reaching and r < 0.35:
			m = "swipe"
			dur = rng.randi_range(6, 10)                  # quick
			peak = rng.randf_range(0.6, 0.9)
		elif r < (0.75 if side == "l" else 0.45):          # the sleeve hand works more
			m = "probe"
			dur = rng.randi_range(14, 30)
			peak = rng.randf_range(0.35, 0.8)
	elif retreating:
		m = "withdraw"
		dur = rng.randi_range(6, 12)
	arms[side] = {"mode": m, "start": frame, "dur": dur, "peak": peak}
	trace.append([frame, side, m])


## Amplitude of an arm at `frame`: 0 = the clip's arm, 1 = the hand on its target point.
func amplitude(side: String, frame: int) -> float:
	var a: Dictionary = arms[side]
	var u := clampf(float(frame - int(a["start"])) / float(maxi(1, int(a["dur"]))), 0.0, 1.0)
	return float(a["peak"]) * sin(PI * u)


## Pose the arms of `me` for this frame (after the clip was applied). `gap`: pelvis to pelvis, metres.
func update(frame: int, me: CECharacter, other: CECharacter, gap: float, retreating: bool, other_arms: CEJudoArms) -> void:
	for side in ["l", "r"]:
		var a: Dictionary = arms[side]
		if frame - int(a["start"]) >= int(a["dur"]):
			_next(side, frame, gap, retreating, other_arms)
		var w := amplitude(side, frame) * weight
		last_amp[side] = w
		if w > 1e-3 and me != null and other != null and me.skeleton != null and other.skeleton != null:
			_reach(me, other, side, w, other_arms)


func _bone_world(ch: CECharacter, bone: String) -> Vector3:
	var i := ch.skeleton.find_bone(bone)
	return ch.skeleton.global_transform * ch.skeleton.get_bone_global_pose(i).origin


func _reach(me: CECharacter, other: CECharacter, side: String, w: float, other_arms: CEJudoArms) -> void:
	var sk := me.skeleton
	var iu := sk.find_bone("upperarm_" + side)
	var il := sk.find_bone("lowerarm_" + side)
	var ih := sk.find_bone("hand_" + side)
	var inv := sk.global_transform.affine_inverse()
	var mode := str(arms[side]["mode"])
	var goal_w: Vector3
	if mode == "swipe":                                     # at the opponent's most extended hand
		var best := "hand_l"
		if other_arms != null and float(other_arms.last_amp["r"]) > float(other_arms.last_amp["l"]):
			best = "hand_r"
		goal_w = _bone_world(other, best)
	else:
		goal_w = _bone_world(other, TARGETS[side])
	# keep the target in front of the opponent's body axis (pelvis -> neck), CLEAR_M towards me
	var p0 := _bone_world(other, "pelvis")
	var p1 := _bone_world(other, "neck_01")
	var axis := (p1 - p0).normalized()
	var on_axis := p0 + axis * clampf((goal_w - p0).dot(axis), 0.0, (p1 - p0).length())
	var out := goal_w - on_axis
	var toward_me := _bone_world(me, "pelvis") - on_axis
	toward_me.y = 0.0
	if out.length() < CLEAR_M or out.dot(toward_me) < 0.0:
		goal_w = on_axis + toward_me.normalized() * CLEAR_M + Vector3(0, out.y, 0)
	var s := sk.get_bone_global_pose(iu).origin
	var e := sk.get_bone_global_pose(il).origin
	var h := sk.get_bone_global_pose(ih).origin
	var goal := h.lerp(inv * goal_w, w)
	var la := s.distance_to(e)
	var lb := e.distance_to(h)
	var to := goal - s
	var d := clampf(to.length(), absf(la - lb) + 1e-3, la + lb - 1e-3)
	var u := to.normalized()
	var side_v := (e - s) - u * (e - s).dot(u)                 # keep the elbow on its side (pole = current elbow)
	if side_v.length() < 1e-6:
		side_v = Vector3.DOWN
	side_v = side_v.normalized()
	var cos_a := clampf((la * la + d * d - lb * lb) / (2.0 * la * d), -1.0, 1.0)
	var new_e := s + u * (la * cos_a) + side_v * (la * sqrt(1.0 - cos_a * cos_a))
	var new_h := s + u * d
	_turn_bone(sk, iu, e - s, new_e - s)
	var e2 := sk.get_bone_global_pose(il).origin
	var h2 := sk.get_bone_global_pose(ih).origin
	_turn_bone(sk, il, h2 - e2, new_h - new_e)


static func _turn_bone(sk: Skeleton3D, bone: int, from: Vector3, to: Vector3) -> void:
	if from.length() < 1e-6 or to.length() < 1e-6:
		return
	var q := Quaternion(from.normalized(), to.normalized())
	var g := sk.get_bone_global_pose(bone)
	g.basis = Basis(q) * g.basis
	sk.set_bone_global_pose(bone, g)
