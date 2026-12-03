## Judo opponent for the footwork arena (Decision 91): seeks grip range like a fighter, not a mirror.
##
## Owner 2026-11-27: "se acercan los dos por igual ... no se buscan activamente, es todo muy basico y cuadrado". At each
## free moment the opponent turns to face the other, then chooses by range: close in (ayumi / tsugi), circle sideways
## towards its preferred side, feint (in and straight back out), back off when the other steps in, hold its guard, and
## waits a drawn number of frames between decisions (rhythm). Parameters come from the table ("opponent", ASSUMED).
## Every draw uses one seeded RandomNumberGenerator and is taken only when the fighter is free, so the same seed and the
## same player input give the same fight (Decision 44); the seed goes into the engage event and onto the HUD.
class_name CEJudoOpponent
extends RefCounted

var seed_value := 0
var params: Dictionary = {}
var rng := RandomNumberGenerator.new()
var wait_until := -1          # arena frame before which the opponent stays idle (rhythm)
var pending := ""             # second half of a feint
var last_choice := ""
var last_speed := 1.0            # playback rate drawn for the last chosen clip (rhythm, seeded)
var choices := 0

const HOLD_MIN_FRAMES := 30      # ASSUMED: once in guard a fighter stays at least 0.5 s
const TURN_ABOVE_DEG := 35.0     # ASSUMED: out of grip range, turn 45 only past this (no turn ping-pong)


static func make(p_seed: int, p_params: Dictionary) -> CEJudoOpponent:
	var o := CEJudoOpponent.new()
	o.seed_value = p_seed
	o.params = p_params
	o.rng.seed = p_seed
	return o


func _p(key: String) -> float:
	return float(params.get(key, 0.0))


func _rest(frame: int) -> void:
	var pf: Array = params.get("pause_frames", [0, 0])
	var hi := int(round(float(pf[1]) * (1.5 - _p("aggression"))))  # bolder fighters wait less
	wait_until = frame + rng.randi_range(int(pf[0]), maxi(int(pf[0]), hi))


## Clip for `me` (free this frame) against `other`. `other_stepping_in`: the other's current clip closes the gap;
## `other_busy`: the other is in a clip (a patient fighter waits to see where it ends instead of chasing it).
func choose(frame: int, me: CEJudoLocomotion, other_destination: Vector3, other_stepping_in: bool, other_busy := false) -> String:
	if frame < wait_until:
		return CEJudoLocomotion.IDLE
	var eng: Dictionary = me.table["engage"]
	var rel := CEJudoLocomotion.relative(me.destination(), other_destination)   # where I stand once my last clip ended
	var tol := float(eng["tol_m"])
	var gap := rel.x - float(eng["distance_m"])
	var c := CEJudoLocomotion.IDLE
	var bearing := float(eng["bearing_deg"])
	if pending != "":
		c = pending
		pending = ""
	elif absf(rel.z) > float(eng["turn90_above_deg"]):
		c = "turn_l90" if rel.z > 0 else "turn_r90"
	elif absf(rel.z) > TURN_ABOVE_DEG:                    # hysteresis: a 45 deg turn must land closer than it starts
		c = "turn_l45" if rel.z > 0 else "turn_r45"
	elif gap > 2 * float(eng["ayumi_stride_m"]) + tol:      # far: always come in; aggression only shortens the pauses
		c = "ayumi_fwd"
	elif gap < -2 * tol:
		c = "tsugi_back"                                   # bodies about to meet: always restore the distance
	elif gap < -tol:                                       # close: hold the ground or give way (owner 2026-11-27: uke
		c = "tsugi_back" if rng.randf() < _p("back_off") else CEJudoLocomotion.IDLE   # must not just retreat with tori)
	elif other_busy and gap <= 2 * float(eng["ayumi_stride_m"]) + tol and gap >= -tol and not other_stepping_in:
		c = CEJudoLocomotion.IDLE                          # watch the other finish its step before answering
	elif gap > tol:                                        # middle range: feint, circle, square up or close in
		var r := rng.randf()
		if r < _p("feint"):
			c = "tsugi_fwd"
			pending = "tsugi_back"
		elif r < _p("feint") + _p("circle") and gap < 0.5 and absf(rel.y) <= tol:
			c = _circle()
		elif absf(rel.y) > 2 * tol:                       # far off the line: square up first
			c = "tsugi_left" if rel.y > 0 else "tsugi_right"
		elif r < _p("feint") + _p("circle") + _p("aggression"):
			c = "tsugi_fwd" if gap > float(eng["tol_m"]) * 2 or rng.randf() < 0.5 else "tsugi_fwd_half"
		else:
			c = CEJudoLocomotion.IDLE
	else:                                                  # in grip range
		if other_stepping_in and rng.randf() < _p("back_off"):
			c = "tsugi_back"
		elif absf(rel.y) > tol:
			c = "tsugi_left" if rel.y > 0 else "tsugi_right"
		elif absf(rel.y) > tol / 2:                           # fine: half a step sideways, a small turn
			c = "tsugi_left_half" if rel.y > 0 else "tsugi_right_half"
		elif absf(rel.z) > bearing:
			c = "turn_l45" if rel.z > 0 else "turn_r45"
		elif absf(rel.z) > bearing / 2 and rng.randf() < 0.5:
			c = "turn_l22" if rel.z > 0 else "turn_r22"
		elif absf(gap) > tol / 2 and rng.randf() < 0.5:
			c = "tsugi_fwd_half" if gap > 0 else "tsugi_back_half"
		elif rng.randf() < _p("hold"):
			c = CEJudoLocomotion.IDLE                          # hold the guard: a long, steady pause
			_rest(frame)
			wait_until += HOLD_MIN_FRAMES
			last_speed = 1.0
			last_choice = c
			choices += 1
			return c
		else:
			c = _circle()
	if pending == "":
		_rest(frame)
	var j := _p("step_jitter")
	last_speed = 1.0 + rng.randf_range(-j, j) if c != CEJudoLocomotion.IDLE else 1.0
	last_choice = c
	choices += 1
	return c


## A sideways step around the other, mostly towards the preferred side (migi: own left).
func _circle() -> String:
	var left_first := str(params.get("preferred_side", "migi")) == "migi"
	if rng.randf() < 0.75:
		return "tsugi_left" if left_first else "tsugi_right"
	return "tsugi_right" if left_first else "tsugi_left"
