"""Harmonic motion layer, F1: breathing driven by effort, fatigue and temperance (pure Python, HARMONIC-001).

The character is never a still mannequin: one pulse, the breath, runs under every clip, and its rhythm and shape
depend on three internal variables advanced once per frame at 60 Hz:

* **effort** E (0..1): what the body is doing now, from the combat state (``EFFORT_BY_STATE``) and the stamina
  deficit, smoothed so a state change never jumps;
* **fatigue** C (0..1): the long-term shadow of effort; rises while working hard (above ``work_threshold``),
  falls slowly otherwise;
* **temperance** T (0..1): the character's composure; a base trait, knocked down by hits taken, back to base with
  calm. The body shows it through **composure**, temperance smoothed over a fraction of a second.

Breathing: phase integrates a rate between rest and effort (``max(E, C)`` drives it), shaken by seeded smooth noise
whose size grows as temperance falls; each breath inhales faster than it exhales at rest and evens out under effort;
depth grows with fatigue and effort. High temperance breathes with the belly, fatigue or low temperance with the chest
and shoulders.

Output per frame (``HarmonicPose``) is a handful of rest-relative translations in metres (sternum and ribs forward,
belly forward, clavicles up), never a leg bone, plus the phase that the strike planner (F3) will read. Visual only:
nothing here changes combat frames or replays.

Deterministic: no clock and no system randomness, only the frame count, the seed and the inputs, so Godot
(``ce_harmonic.gd``) replays the same curves (``runtime/godot/tests/make_harmonic_reference.py``). Every number in
``HarmonicParams`` is ESTIMATE or PLACEHOLDER until a source is cited.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import Dict, Iterable, List, Mapping, Optional

FPS = 60
DT = 1.0 / FPS
GOLDEN = 0.6180339887498949
SILVER = 0.4142135623730951

# Effort of each Souls state (ESTIMATE); unknown states count as idle.
EFFORT_BY_STATE: Mapping[str, float] = {
    "idle": 0.05, "walk": 0.25, "guard": 0.35, "startup": 0.8, "active": 1.0, "recovery": 0.7,
    "dodge": 0.9, "hitstun": 0.6, "stagger": 0.7, "ko": 0.4,
}
LEG_BONE_PREFIXES = ("FEMUR", "PATELLA", "TIBIA", "FIBULA", "TALUS", "CALCANEUS", "NAVICULAR", "CUBOID",
                     "CUNEIFORM", "METATARSAL", "PHALANX_FOOT", "TOE", "PELVIS", "SACRUM", "COCCYX")


@dataclass(frozen=True)
class HarmonicParams:
    rest_bpm: float = 14.0            # ESTIMATE: adult at rest, inside the usual 12-20 breaths/min
    effort_bpm: float = 40.0          # ESTIMATE: hard effort
    inhale_rest: float = 0.40         # ESTIMATE: fraction of the cycle spent inhaling at rest (1:1.5)
    inhale_effort: float = 0.50       # ESTIMATE: even under effort
    depth_rest: float = 1.0           # amplitude scale at rest
    depth_fatigue: float = 0.8        # PLACEHOLDER: extra depth at full fatigue
    depth_effort: float = 0.5         # PLACEHOLDER: extra depth at full effort
    irregularity: float = 0.25        # PLACEHOLDER: rate wobble at temperance 0 (fraction of the rate)
    effort_tau_s: float = 0.6         # PLACEHOLDER: effort smoothing time constant
    stamina_weight: float = 0.8       # PLACEHOLDER: stamina deficit counted as effort
    work_threshold: float = 0.3      # PLACEHOLDER: effort below this (idle, walk, guard) does not tire
    fatigue_rise_per_s: float = 0.02  # PLACEHOLDER: ~1 min of full effort to get tired
    fatigue_fall_per_s: float = 0.004  # PLACEHOLDER: minutes of rest to recover
    temperance_hit_drop: float = 0.15  # PLACEHOLDER: lost per hit taken
    temperance_tau_s: float = 8.0     # PLACEHOLDER: back to the base trait with calm
    composure_tau_s: float = 0.4      # PLACEHOLDER: how fast a hit shows in the breath (no jump on the hit frame)
    chest_min: float = 0.30           # PLACEHOLDER: chest share with full composure and no fatigue (belly breathing)
    chest_gain: float = 0.60          # PLACEHOLDER: added chest share as fatigue or nerves grow
    sternum_travel_m: float = 0.012   # same peak as the old CEBreathing
    belly_travel_m: float = 0.010     # PLACEHOLDER
    shoulder_lift_m: float = 0.008    # PLACEHOLDER: clavicles at full chest breathing
    noise_hz: float = 0.13            # PLACEHOLDER: base frequency of the seeded wobble
    # ---- F2: guard sway, guard drop, feints (all PLACEHOLDER) ----
    sway_pitch_deg: float = 1.6       # trunk rocking forward / back at full guard
    sway_roll_deg: float = 1.2        # weight shift shown as a side lean of the trunk
    sway_fatigue_gain: float = 0.6    # heavier sway when tired
    sway_fatigue_slow: float = 0.4    # and slower
    guard_tau_s: float = 0.35         # blend in / out of the guard sway
    drop_max_deg: float = 12.0        # arms and weapon tip lowered at full fatigue
    drop_tau_s: float = 1.5           # the guard sags slowly
    snap_tau_s: float = 0.08          # and snaps back up on a threat
    feint_every_s: float = 2.5        # mean time between feints at temperance 0.5, no fatigue
    feint_dur_s: float = 0.35         # length of a feint at temperance 0.5
    feint_shoulder_deg: float = 6.0   # shoulder fake: trunk twist
    feint_tip_deg: float = 10.0       # tip forward: arms reach
    feint_lean_deg: float = 5.0       # dip of the trunk towards the opponent
    # ---- F3: strikes coupled to the breath (all PLACEHOLDER) ----
    strike_tau_s: float = 0.10        # blend in / out of the strike breath
    strike_inhale_tau_s: float = 0.12  # short inhale during the startup
    strike_exhale_tau_s: float = 0.05  # sharp exhale on the active frames (impact)
    recovery_gasp: float = 0.8        # lungs refill to this during the recovery...
    recovery_tau_s: float = 0.30      # ...this fast, slower when tired
    recovery_depth_gain: float = 0.5  # deeper recovery breath at full fatigue
    windup_deg: float = 3.0           # trunk drawn back in the startup (more when the sway was going back)
    follow_deg: float = 2.0           # trunk follows through on the active frames
    droop_deg: float = 6.0            # arms sag in the recovery at full fatigue
    strike_pose_tau_s: float = 0.06   # the strike angles change smoothly between phases
    tremor_deg: float = 1.5           # tension tremor of the trunk at temperance 0 while striking
    tremor_hz: float = 7.0


@dataclass(frozen=True)
class HarmonicInputs:
    state: str = "idle"
    stamina_ratio: float = 1.0        # current / max stamina
    hits_taken: int = 0               # hits received this frame
    threat: bool = False              # the opponent is winding up an attack: the guard snaps up, no feints


@dataclass(frozen=True)
class HarmonicState:
    seed: int = 0
    temperance_base: float = 0.7
    frame: int = 0
    phase: float = 0.0
    effort: float = 0.05
    fatigue: float = 0.0
    temperance: float = 0.7
    composure: float = 0.7            # temperance as the body shows it: smoothed, drives shape and wobble
    sway_phase: float = 0.0
    guard_weight: float = 0.0         # 0 = no guard sway (strikes, stun), 1 = full guard
    guard_drop: float = 0.0           # 0..1 of drop_max_deg
    feint_kind: str = ""
    feint_start: int = -1
    feint_frames: int = 0
    feint_amp: float = 0.0
    next_feint: int = 0               # frame at which the next feint may start
    last_state: str = "idle"
    strike_w: float = 0.0             # 0 = breathing on its own, 1 = the breath follows the strike
    strike_fill: float = 0.0
    windup: float = 0.0               # how far this strike draws back (sway charge, fatigue)
    strike_pitch: float = 0.0         # smoothed strike angles, degrees
    strike_arms: float = 0.0


@dataclass(frozen=True)
class HarmonicPose:
    frame: int
    phase: float
    fill: float                       # lungs 0 (exhaled) .. 1 (inhaled)
    rate_bpm: float
    depth: float
    effort: float
    fatigue: float
    temperance: float
    chest_share: float
    offsets_m: Dict[str, float] = field(default_factory=dict)   # sternum_forward, belly_forward, shoulder_lift
    angles_deg: Dict[str, float] = field(default_factory=dict)  # F2: trunk_pitch / roll / twist, arms_pitch
    feint: str = ""                                              # feint playing this frame ("" = none)


def new_state(seed: int = 0, temperance: float = 0.7, fatigue: float = 0.0) -> HarmonicState:
    t = _clamp(temperance)
    return HarmonicState(seed=seed, temperance_base=t, temperance=t, composure=t, fatigue=_clamp(fatigue),
                         phase=_frac(seed * GOLDEN), sway_phase=_frac(seed * SILVER),
                         next_feint=FPS + int(hash01(seed, 0) * 2 * FPS))


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if x < lo else hi if x > hi else x


def _frac(x: float) -> float:
    return x - math.floor(x)


def noise(seed: int, t: float, base_hz: float) -> float:
    """Smooth seeded wobble in [-1, 1]: three sines at incommensurable frequencies, phases from the seed."""
    total = 0.0
    for i, k in enumerate((1.0, 1.0 + GOLDEN, 2.0 + SILVER)):
        p = 2.0 * math.pi * _frac(seed * GOLDEN + (i + 1) * SILVER)
        total += math.sin(2.0 * math.pi * base_hz * k * t + p)
    return total / 3.0


def hash01(seed: int, n: int) -> float:
    """Integer hash of (seed, n) in [0, 1): the same in GDScript (products stay below 2**48)."""
    h = (seed * 1013 + n * 7919 + 12345) & 0xFFFFFFFF
    h ^= h >> 15
    h = (h * 40503) & 0xFFFFFFFF
    h ^= h >> 13
    h = (h * 40503) & 0xFFFFFFFF
    h ^= h >> 16
    return h / 4294967296.0


FEINTS = ("shoulder", "tip", "lean")
STRIKE_STATES = ("startup", "active", "recovery")
# How much of the guard sway each state shows (the strike owns the body in startup / active / recovery).
GUARD_BY_STATE: Mapping[str, float] = {"guard": 1.0, "idle": 0.6, "walk": 0.5}


def breath_fill(phase: float, inhale: float) -> float:
    """Lung fill over one cycle: cosine rise during ``inhale`` of the cycle, cosine fall after; C1 at the joins."""
    if phase < inhale:
        return 0.5 - 0.5 * math.cos(math.pi * phase / inhale)
    return 0.5 + 0.5 * math.cos(math.pi * (phase - inhale) / (1.0 - inhale))


def step(state: HarmonicState, inputs: HarmonicInputs, p: HarmonicParams = HarmonicParams()):
    """Advance one frame; returns (new state, pose of the new frame)."""
    target = max(EFFORT_BY_STATE.get(inputs.state, EFFORT_BY_STATE["idle"]),
                 (1.0 - _clamp(inputs.stamina_ratio)) * p.stamina_weight)
    effort = state.effort + (target - state.effort) * (1.0 - math.exp(-DT / p.effort_tau_s))
    work = max(0.0, effort - p.work_threshold) / (1.0 - p.work_threshold)
    fatigue = _clamp(state.fatigue + DT * (p.fatigue_rise_per_s * work * (1.0 - state.fatigue)
                                           - p.fatigue_fall_per_s * (1.0 - work) * state.fatigue))
    temperance = _clamp(state.temperance - p.temperance_hit_drop * max(0, inputs.hits_taken))
    temperance += (state.temperance_base - temperance) * (1.0 - math.exp(-DT / p.temperance_tau_s))
    composure = state.composure + (temperance - state.composure) * (1.0 - math.exp(-DT / p.composure_tau_s))
    frame = state.frame + 1
    drive = max(effort, fatigue)
    bpm = p.rest_bpm + (p.effort_bpm - p.rest_bpm) * drive
    wobble = p.irregularity * (1.0 - composure) * noise(state.seed, frame * DT, p.noise_hz)
    phase = _frac(state.phase + bpm / 60.0 * (1.0 + wobble) * DT)
    new = replace(state, frame=frame, phase=phase, effort=effort, fatigue=fatigue, temperance=temperance,
                  composure=composure)
    new = _guard_step(new, inputs, bpm, p)
    new = _strike_step(new, inputs, p)
    return new, pose_of(new, p)


def _ease(x: float, target: float, tau_s: float) -> float:
    return x + (target - x) * (1.0 - math.exp(-DT / tau_s))


def _inhale_of(s: HarmonicState, p: HarmonicParams) -> float:
    return p.inhale_rest + (p.inhale_effort - p.inhale_rest) * max(s.effort, s.fatigue)


def _strike_step(s: HarmonicState, inputs: HarmonicInputs, p: HarmonicParams) -> HarmonicState:
    """F3: the strike comes out of the live pose (the guard sway blends out as the startup begins) and the breath
    follows it: a short inhale in the startup, a sharp exhale on impact, a recovery breath deeper when tired. The
    windup is larger when the sway was going back (charge), smaller when tired; the recovery droops with fatigue;
    low temperance adds a tension tremor. Back in the guard the breath takes over from where the strike left it."""
    st, last = inputs.state, s.last_state
    striking = st in STRIKE_STATES
    w = _ease(s.strike_w, 1.0 if striking else 0.0, p.strike_tau_s)
    windup = s.windup
    if st == "startup" and last != "startup":
        charge = -math.cos(2.0 * math.pi * s.sway_phase)       # sway pitch going back -> +1
        windup = (1.0 - 0.5 * s.fatigue) * (1.0 + 0.5 * charge)
    inhale = _inhale_of(s, p)
    phase_fill = breath_fill(s.phase, inhale)
    if st == "startup":
        fill = _ease(s.strike_fill, 1.0, p.strike_inhale_tau_s)
    elif st == "active":
        fill = _ease(s.strike_fill, 0.0, p.strike_exhale_tau_s)
    elif st == "recovery":
        fill = _ease(s.strike_fill, p.recovery_gasp, p.recovery_tau_s * (1.0 + s.fatigue))
    else:
        fill = _ease(s.strike_fill, phase_fill, p.strike_tau_s)
    phase = s.phase
    if last == "recovery" and not striking:
        # the breath goes on from the strike's fill, on the rising side of a new cycle
        phase = inhale * math.acos(1.0 - 2.0 * _clamp(fill)) / math.pi
    target_pitch = {"startup": -p.windup_deg * windup, "active": p.follow_deg}.get(st, 0.0)
    target_arms = p.droop_deg * s.fatigue if st == "recovery" else 0.0
    return replace(s, last_state=st, strike_w=w, strike_fill=fill, windup=windup, phase=phase,
                   strike_pitch=_ease(s.strike_pitch, target_pitch, p.strike_pose_tau_s),
                   strike_arms=_ease(s.strike_arms, target_arms, p.strike_pose_tau_s))


def _guard_step(s: HarmonicState, inputs: HarmonicInputs, bpm: float, p: HarmonicParams) -> HarmonicState:
    """F2: the sway rides the breath (one sway per breath when nervous, one per two when composed), slower with
    fatigue; the guard sags with fatigue and snaps up on a threat; feints come at seeded, irregular times."""
    target_w = GUARD_BY_STATE.get(inputs.state, 0.0)
    weight = s.guard_weight + (target_w - s.guard_weight) * (1.0 - math.exp(-DT / p.guard_tau_s))
    ratio = 1.0 - 0.5 * s.composure
    sway_phase = _frac(s.sway_phase + bpm / 60.0 * ratio * (1.0 - p.sway_fatigue_slow * s.fatigue) * DT)
    drop_target = 0.0 if inputs.threat else s.fatigue
    tau = p.snap_tau_s if drop_target < s.guard_drop else p.drop_tau_s
    drop = s.guard_drop + (drop_target - s.guard_drop) * (1.0 - math.exp(-DT / tau))
    kind, start, frames, amp, nxt = s.feint_kind, s.feint_start, s.feint_frames, s.feint_amp, s.next_feint
    if kind and s.frame - start >= frames:
        kind = ""
    if inputs.threat or target_w < 1.0:
        if kind and inputs.threat:
            kind = ""                                   # a threat cuts the feint short
        nxt = max(nxt, s.frame + FPS // 2)
    elif not kind and s.frame >= nxt:
        u1, u2, u3 = hash01(s.seed, 3 * s.frame), hash01(s.seed, 3 * s.frame + 1), hash01(s.seed, 3 * s.frame + 2)
        kind = FEINTS[min(2, int(u1 * 3))]
        start = s.frame
        frames = max(6, int(round(p.feint_dur_s * (0.5 + s.composure) * (1.0 + 0.5 * s.fatigue) * FPS)))
        amp = (1.2 - 0.4 * s.composure) * (1.0 - 0.5 * s.fatigue) * (0.7 + 0.6 * u2)
        gap = p.feint_every_s * (0.5 + s.composure) * (1.0 + 2.0 * s.fatigue) * (0.6 + 0.8 * u3)
        nxt = start + frames + int(gap * FPS)
    return replace(s, sway_phase=sway_phase, guard_weight=weight, guard_drop=drop, feint_kind=kind,
                   feint_start=start, feint_frames=frames, feint_amp=amp, next_feint=nxt)


def pose_of(s: HarmonicState, p: HarmonicParams = HarmonicParams()) -> HarmonicPose:
    drive = max(s.effort, s.fatigue)
    inhale = p.inhale_rest + (p.inhale_effort - p.inhale_rest) * drive
    fill = breath_fill(s.phase, inhale)
    fill += (s.strike_fill - fill) * s.strike_w
    depth = p.depth_rest * (1.0 + p.depth_fatigue * s.fatigue + p.depth_effort * s.effort) *         (1.0 + p.recovery_depth_gain * s.fatigue * s.strike_w)
    chest = _clamp(p.chest_min + p.chest_gain * max(s.fatigue, 1.0 - s.composure))
    breath = depth * fill
    offsets = {
        "sternum_forward": p.sternum_travel_m * breath * (chest + 0.3 * (1.0 - chest)),
        "belly_forward": p.belly_travel_m * breath * (1.0 - chest),
        "shoulder_lift": p.shoulder_lift_m * breath * max(0.0, chest - 0.5) * 2.0,
    }
    bpm = p.rest_bpm + (p.effort_bpm - p.rest_bpm) * drive
    return HarmonicPose(frame=s.frame, phase=s.phase, fill=fill, rate_bpm=bpm, depth=depth, effort=s.effort,
                        fatigue=s.fatigue, temperance=s.temperance, chest_share=chest, offsets_m=offsets,
                        angles_deg=guard_angles(s, p), feint=s.feint_kind)


def feint_envelope(s: HarmonicState) -> float:
    """0..1 bump over the feint (sine half-wave): sharp and short when nervous comes from its length."""
    if not s.feint_kind or s.feint_frames <= 0:
        return 0.0
    t = (s.frame - s.feint_start) / s.feint_frames
    return math.sin(math.pi * t) if 0.0 <= t <= 1.0 else 0.0


def guard_angles(s: HarmonicState, p: HarmonicParams = HarmonicParams()) -> Dict[str, float]:
    """Additive angles in degrees: trunk pitch (+ forward), roll (+ to the left), twist (+ to the left) and arms pitch
    (+ = arms and weapon tip lowered)."""
    heavy = 1.0 + p.sway_fatigue_gain * s.fatigue
    w = s.guard_weight
    a = 2.0 * math.pi * s.sway_phase
    env = feint_envelope(s) * s.feint_amp
    pitch = w * heavy * p.sway_pitch_deg * math.sin(a)
    roll = w * heavy * p.sway_roll_deg * math.cos(a)
    twist = 0.0
    arms = w * p.drop_max_deg * s.guard_drop
    if s.feint_kind == "shoulder":
        twist += p.feint_shoulder_deg * env
    elif s.feint_kind == "tip":
        arms -= p.feint_tip_deg * env
    elif s.feint_kind == "lean":
        pitch += p.feint_lean_deg * env
    pitch += s.strike_pitch
    arms += s.strike_arms
    tremor_phase = 2.0 * math.pi * (p.tremor_hz * s.frame * DT + hash01(s.seed, 1))
    twist += p.tremor_deg * (1.0 - s.composure) * s.strike_w * math.sin(tremor_phase)
    return {"trunk_pitch": pitch, "trunk_roll": roll, "trunk_twist": twist, "arms_pitch": arms}


def run(inputs: Iterable[HarmonicInputs], state: Optional[HarmonicState] = None,
        p: HarmonicParams = HarmonicParams()) -> List[HarmonicPose]:
    s = state or new_state()
    out = []
    for inp in inputs:
        s, pose = step(s, inp, p)
        out.append(pose)
    return out


# Which canonical bones each offset moves (Godot / Blender apply them rest-relative, as translations).
OFFSET_BONES: Mapping[str, Mapping[str, float]] = {
    "sternum_forward": {"STERNUM": 1.0, "RIB_*": 0.6},
    "belly_forward": {},      # no soft abdomen bone: moving a lumbar vertebra would carry the whole trunk; for a
                              # future belly shape key / Blender driver
    "shoulder_lift": {"CLAVICLE_L": 1.0, "CLAVICLE_R": 1.0},
}


# Which canonical bones each F2 angle turns, and the share of the angle each takes (applied about the skeleton's
# lateral / vertical axes; a game rig turns the game bone that carries each one).
ANGLE_BONES: Mapping[str, Mapping[str, float]] = {
    "trunk_pitch": {"LUMBAR_3": 0.3, "THORACIC_12": 0.4, "THORACIC_6": 0.3},
    "trunk_roll": {"LUMBAR_3": 0.4, "THORACIC_12": 0.4, "THORACIC_6": 0.2},
    "trunk_twist": {"LUMBAR_3": 0.2, "THORACIC_12": 0.4, "THORACIC_6": 0.4},
    "arms_pitch": {"HUMERUS_L": 1.0, "HUMERUS_R": 1.0},
}


def touches_legs() -> bool:
    return any(b.startswith(LEG_BONE_PREFIXES) for table in (OFFSET_BONES, ANGLE_BONES)
               for bones in table.values() for b in bones)
