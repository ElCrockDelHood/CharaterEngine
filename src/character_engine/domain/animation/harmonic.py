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


@dataclass(frozen=True)
class HarmonicInputs:
    state: str = "idle"
    stamina_ratio: float = 1.0        # current / max stamina
    hits_taken: int = 0               # hits received this frame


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


def new_state(seed: int = 0, temperance: float = 0.7, fatigue: float = 0.0) -> HarmonicState:
    t = _clamp(temperance)
    return HarmonicState(seed=seed, temperance_base=t, temperance=t, composure=t, fatigue=_clamp(fatigue),
                         phase=_frac(seed * GOLDEN))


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
    return new, pose_of(new, p)


def pose_of(s: HarmonicState, p: HarmonicParams = HarmonicParams()) -> HarmonicPose:
    drive = max(s.effort, s.fatigue)
    inhale = p.inhale_rest + (p.inhale_effort - p.inhale_rest) * drive
    fill = breath_fill(s.phase, inhale)
    depth = p.depth_rest * (1.0 + p.depth_fatigue * s.fatigue + p.depth_effort * s.effort)
    chest = _clamp(p.chest_min + p.chest_gain * max(s.fatigue, 1.0 - s.composure))
    breath = depth * fill
    offsets = {
        "sternum_forward": p.sternum_travel_m * breath * (chest + 0.3 * (1.0 - chest)),
        "belly_forward": p.belly_travel_m * breath * (1.0 - chest),
        "shoulder_lift": p.shoulder_lift_m * breath * max(0.0, chest - 0.5) * 2.0,
    }
    bpm = p.rest_bpm + (p.effort_bpm - p.rest_bpm) * drive
    return HarmonicPose(frame=s.frame, phase=s.phase, fill=fill, rate_bpm=bpm, depth=depth, effort=s.effort,
                        fatigue=s.fatigue, temperance=s.temperance, chest_share=chest, offsets_m=offsets)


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


def touches_legs() -> bool:
    return any(b.startswith(LEG_BONE_PREFIXES) for bones in OFFSET_BONES.values() for b in bones)
