"""Pressure wave into the cavity content when the wall holds: lung contusion without a broken rib (A38).

Additive, opt-in: nothing here feeds back into ``strike_model.py``, ``blunt.py`` or any earlier result. It takes the
numbers ``strike_blunt`` already computes (peak force, reduced mass, region stiffness, fracture flag) and answers
what the blow does *behind* a wall that did not break.

Which regime (the first thing the model decides, with the sound speeds of ``materials/acoustics.py``):

* The wall is thin and fast: 6 cm of skin, fat, muscle and rib are crossed in about 40 µs, while a blow loads the
  chest for about 10 ms (half period of the strike spring, ``π √(μ / k)``). The wall therefore moves as one piece,
  a *piston*. ``lumped_valid`` is False when the wall transit is not short against the loading (blast, a ball
  stopped by a plate): the piston numbers are then not to be trusted and only the interface coefficients apply.
* Water-like content (brain, liver, bowel full of liquid) is crossed in about 0.1 ms, far less than the loading:
  it never carries a wave, it is squeezed and accelerated as a whole (``regime = "quasi_static"``, no wave
  pressure reported; the head has ``cavitation.contrecoup`` for that).
* Lung is the exception. It is a gas-filled foam with a sound speed near 30 m/s, so the wave needs about 5 ms to
  cross it, comparable to the blow: the near side is compressed before the far side knows (``regime = "wave"``).

Piston model (ESTIMATE; every step is a closed formula):

1. The load spreads through the wall at 45° (``LOAD_SPREAD``, ASSUMED), so a patch of radius
   ``a = r_contact + wall thickness`` moves; a steel plate is rigid and moves over at least ``PLATE_RADIUS_M``.
   Patch mass ``m_w = π a² Σ ρ_i t_i``.
2. The striker and the patch move together after contact (plastic, momentum): ``u = m v / (m + m_w)``. Upper bound:
   a fist or a padded glove is softer than the wall and delivers its momentum more slowly.
3. A piston at speed ``u`` drives a front of speed ``U`` and pressure ``p = ρ U u`` into the content. For small
   ``u`` this is the acoustic ``ρ c u``. A gas-filled foam stiffens as it is compressed, so the front steepens:
   ``U = c (g + √(1 + g²))`` with ``g = (γ + 1) u / (4 c)``, the piston-shock relation of a perfect gas
   (``SHOCK_GAMMA``, ASSUMED to carry over to the foam). ``p`` is capped by what the blow can deliver, ``F / π a²``.
4. Under the patch the pressure falls with depth as the on-axis stress under a uniformly loaded disc on an elastic
   half-space, ``p(z) = p₀ (1 − (z / √(a² + z²))³)`` (Boussinesq; static limit, sensible because the pulse is as
   long as the lung is deep). No material damping is added: none is known to this project.
5. Injury bands. The only criterion recalled for lung is the chest-wall speed of blast research (Axelsson &
   Yelverton 1996: about 3.6, 7.5 and 12.8 m/s for the onset of trace, moderate and extensive injury; quoted from
   memory, NOT read, hence ASSUMED). The bands are turned into pressures with step 3 and compared with ``p(z)``:
   ``contused`` uses the middle band and a probability is reported next to it, as ``strike_model`` does for
   fracture. Blast moves the whole chest wall and a blow only a patch, which is what step 4 accounts for.
6. Also reported, not used for the flag: the viscous criterion ``VC = u · x / D`` (wall speed times chest
   compression; limit about 1 m/s, Viano & Lau 1988, from memory, ASSUMED) and the pressure coefficients of the
   wall-to-content interface. From muscle or bone into lung about 1 % of a short pulse is transmitted and 99 %
   comes back as tension: that is the spalling mechanism of blast injury, and the reason a short pulse spares the
   lung while a slow push does not. Spalling itself is not modelled.

Event ``ce-pressure-wave/1`` (``PressureWaveEvent``): the same result as data to play back, in the frame convention
of ``ce-fracture/1`` and ``ce-cavity/1`` (origin at the contact point on the outermost surface, ``z`` inward). Each
sample has its arrival time and peak pressure, and the pressure there is a half-sine as long as the blow
(``pressure_at``). Zones are half-ellipsoids under the patch.

Not modelled: rib fracture driving bone into the lung (``blunt_through`` covers the broken-shell case), the heart
and great vessels (commotio cordis), reflections inside the lung, the mediastinum, air in the bowel, breathing
phase, and any wave in the wall itself.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Mapping, Optional, Tuple

from ..anatomy.reference.source import ProvenanceState
from ..materials.acoustics import GAMMA_AIR, acoustics, impedance, pressure_reflection, pressure_transmission
from ..materials.catalog import MaterialKind, material
from ..materials.cavitation import CavitationMedium, cavitation, medium_for
from ..materials.layered_capsule import LayeredCapsule
from ..materials.organs import bulk_density_kg_m3
from ..tissue import TissueLayer
from .body_strike import LayeredBody
from .strike_model import REGION_RESPONSE, StrikeOutcome, Striker, fracture_probability, strike_blunt

Vec = Tuple[float, float, float]
SCHEMA = "ce-pressure-wave/1"
PULSE = "half_sine"

LOAD_SPREAD = 1.0                         # ASSUMED (0.5–1.0): tangent of the spread angle through the wall (45°)
PLATE_RADIUS_M = 0.10                     # ASSUMED (0.05–0.15): a rigid plate moves over at least this radius
SHOCK_GAMMA = GAMMA_AIR                   # ASSUMED: the gas-filled foam steepens like its gas
WAVE_REGIME_RATIO = 0.1                   # ASSUMED: content transit / loading time above which a wave is carried
LUMPED_RATIO = 0.1                        # ASSUMED: wall transit / loading time below which the wall is a piston
VISCOUS_CRITERION_LIMIT_M_S = 1.0         # ASSUMED: Viano & Lau 1988, from memory, not read
SAMPLE_SPACING_M = 0.005                  # presentation: one sample every 5 mm of depth

# Chest-wall speed bands (m/s): onset of trace, moderate and extensive lung injury. Axelsson & Yelverton 1996,
# quoted from memory, NOT read: ASSUMED until verified. Only lung has a criterion; other content is not graded.
WALL_SPEED_BANDS_M_S: Mapping[CavitationMedium, Tuple[float, float, float]] = {
    CavitationMedium.LUNG: (3.6, 7.5, 12.8),
}
GRADES = ("none", "trace", "contusion", "severe")


def front_speed_m_s(sound_speed_m_s: float, piston_speed_m_s: float, gas_filled: bool) -> float:
    """Speed of the front a piston drives: the sound speed, steepened into a shock in a gas-filled foam."""
    if not gas_filled:
        return sound_speed_m_s
    g = (SHOCK_GAMMA + 1.0) * piston_speed_m_s / (4.0 * sound_speed_m_s)
    return sound_speed_m_s * (g + math.sqrt(1.0 + g * g))


def piston_pressure_pa(medium: CavitationMedium, piston_speed_m_s: float) -> float:
    """Pressure rise in front of a piston: ``ρ U u`` (acoustic ``ρ c u`` for small ``u``)."""
    par = acoustics(medium)
    return par.density_kg_m3 * front_speed_m_s(par.sound_speed.value, piston_speed_m_s, par.gas_filled) \
        * piston_speed_m_s


def axial_ratio(depth_m: float, patch_radius_m: float) -> float:
    """``p(z) / p₀`` on the axis under a uniformly loaded disc (Boussinesq)."""
    if depth_m <= 0.0:
        return 1.0
    return 1.0 - (depth_m / math.hypot(patch_radius_m, depth_m)) ** 3


def depth_for_ratio(ratio: float, patch_radius_m: float) -> float:
    """Inverse of ``axial_ratio``: depth at which the pressure has fallen to ``ratio`` of the surface value."""
    if ratio >= 1.0:
        return 0.0
    if ratio <= 0.0:
        return math.inf
    b = (1.0 - ratio) ** (2.0 / 3.0)
    return patch_radius_m * math.sqrt(b / (1.0 - b))


@dataclass(frozen=True)
class WallRow:
    shell: str
    medium: str
    thickness_m: float
    sound_speed_m_s: float
    impedance_pa_s_m: float
    transit_s: float
    areal_mass_kg_m2: float


@dataclass(frozen=True)
class Zone:
    grade: str                               # trace | contusion | severe
    threshold_pa: float
    depth_m: float                           # on the axis, from the inner face of the wall
    radius_m: float                          # at the inner face of the wall
    volume_m3: float                         # half-ellipsoid


@dataclass(frozen=True)
class PressureWave:
    segment: str
    region: str
    content: str                             # medium behind the wall
    regime: str                              # wave | quasi_static
    lumped_valid: bool                       # the wall is thin against the loading time (piston assumption)
    wall_thickness_m: float                  # everything outside the cavity, garments and gaps included
    wall_transit_s: float
    loading_time_s: float                    # π √(μ / k)
    content_depth_m: float
    content_transit_s: float                 # at the low-amplitude sound speed
    patch_radius_m: float
    patch_mass_kg: float
    wall_speed_m_s: float
    deflection_m: float                      # F / k, from the strike model
    viscous_criterion_m_s: float             # wall speed × deflection / segment depth
    short_pulse_transmission: float          # pressure fraction a short pulse carries through the whole wall
    interface_reflection: float              # at the wall-to-content interface; negative = tension back into the wall
    fractured: bool                          # the strike model broke the shell: this is then not the main injury
    # wave regime only (None otherwise)
    front_speed_m_s: Optional[float] = None
    piston_mach: Optional[float] = None
    pressure_pa: Optional[float] = None      # peak, in the content at the wall
    force_limited: bool = False
    thresholds_pa: Optional[Tuple[float, float, float]] = None   # None = no criterion for this content
    probability: Optional[float] = None
    grade: Optional[str] = None
    contused: Optional[bool] = None
    zones: Tuple[Zone, ...] = ()
    rows: Tuple[WallRow, ...] = ()
    provenance: ProvenanceState = ProvenanceState.ESTIMATE


def grade_of(pressure_pa: float, thresholds_pa: Tuple[float, float, float]) -> str:
    return GRADES[sum(pressure_pa >= t for t in thresholds_pa)]


def pressure_wave_through(lc: LayeredCapsule, striker: Striker, peak_force_n: float, reduced_mass_kg: float,
                          stiffness_n_per_m: float, fractured: bool = False, t_axial: float = 0.5,
                          viscera: Optional[CavitationMedium] = None, segment: str = "") -> PressureWave:
    """Pressure wave behind the wall of a segment with a cavity; see the module docstring for the model."""
    shells = [s for s in lc.shells if s.z_range is None or s.z_range[0] <= t_axial <= s.z_range[1]]
    region = lc.placement.region
    core = next((s for s in shells if s.tissue_layer is TissueLayer.VISCERA), None)
    if core is None:
        raise ValueError(f"{region.value} has no cavity: there is no content behind a wall")
    content = medium_for(core.material, region, viscera)
    rows: List[WallRow] = []
    wall = transit = areal = 0.0
    solid = 0.0                               # wall thickness that spreads load (air gaps do not)
    plate = False
    transmission = 1.0
    z_prev: Optional[float] = None
    for s in reversed(shells):                # outside in
        if s is core:
            break
        medium = medium_for(s.material, region, viscera)
        mech = material(s.material).mechanical
        rho = cavitation(medium).density.value
        if mech.areal_density is not None:
            rho = bulk_density_kg_m3(mech, s.thickness)
        c = acoustics(medium).sound_speed.value
        z = impedance(medium, rho)
        if z_prev is not None:
            transmission *= pressure_transmission(z_prev, z)
        z_prev = z
        wall += s.thickness
        transit += s.thickness / c
        if s.material is not MaterialKind.AIR:
            solid += s.thickness
            areal += rho * s.thickness
        plate = plate or s.material is MaterialKind.ARMOR_STEEL
        rows.append(WallRow(s.name, medium.value, round(s.thickness, 6), c, round(z, 1),
                            round(s.thickness / c, 9), round(rho * s.thickness, 4)))
    par = acoustics(content)
    z_content = par.impedance
    reflection = pressure_reflection(z_prev, z_content) if z_prev is not None else 0.0
    if z_prev is not None:
        transmission *= pressure_transmission(z_prev, z_content)
    patch = striker.contact_radius_m + LOAD_SPREAD * solid
    if plate:
        patch = max(patch, PLATE_RADIUS_M)
    patch = min(patch, lc.skin_radius)
    patch_mass = math.pi * patch * patch * areal
    m, v = striker.effective_mass_kg, striker.speed_m_s
    u = m * v / (m + patch_mass)
    loading = math.pi * math.sqrt(reduced_mass_kg / stiffness_n_per_m)
    depth = 2.0 * core.r_outer
    content_transit = depth / par.sound_speed.value
    deflection = peak_force_n / stiffness_n_per_m
    common = dict(
        segment=segment, region=region.value, content=content.value,
        lumped_valid=transit <= LUMPED_RATIO * loading, wall_thickness_m=round(wall, 6),
        wall_transit_s=round(transit, 9), loading_time_s=round(loading, 6), content_depth_m=round(depth, 6),
        content_transit_s=round(content_transit, 6), patch_radius_m=round(patch, 6),
        patch_mass_kg=round(patch_mass, 4), wall_speed_m_s=round(u, 4), deflection_m=round(deflection, 6),
        viscous_criterion_m_s=round(u * deflection / (2.0 * lc.skin_radius), 4),
        short_pulse_transmission=round(transmission, 6), interface_reflection=round(reflection, 6),
        fractured=fractured, rows=tuple(rows))
    if content_transit < WAVE_REGIME_RATIO * loading:
        return PressureWave(regime="quasi_static", **common)
    front = front_speed_m_s(par.sound_speed.value, u, par.gas_filled)
    pressure = par.density_kg_m3 * front * u
    limit = peak_force_n / (math.pi * patch * patch)
    limited = pressure > limit
    pressure = min(pressure, limit)
    bands = WALL_SPEED_BANDS_M_S.get(content)
    thresholds = prob = grade = contused = None
    zones: List[Zone] = []
    if bands is not None:
        thresholds = tuple(round(piston_pressure_pa(content, b), 1) for b in bands)
        prob = round(fracture_probability(pressure, thresholds), 3)
        grade = grade_of(pressure, thresholds)
        contused = pressure >= thresholds[1]
        for name, thr in zip(GRADES[1:], thresholds):
            if pressure >= thr:
                d = min(depth_for_ratio(thr / pressure, patch), depth)
                zones.append(Zone(name, thr, round(d, 6), round(patch, 6),
                                  round(2.0 / 3.0 * math.pi * patch * patch * d, 9)))
    return PressureWave(regime="wave", front_speed_m_s=round(front, 3),
                        piston_mach=round(u / par.sound_speed.value, 4), pressure_pa=round(pressure, 1),
                        force_limited=limited, thresholds_pa=thresholds, probability=prob, grade=grade,
                        contused=contused, zones=tuple(zones), **common)


def strike_pressure_wave(body: LayeredBody, segment: str, striker: Striker, t_axial: float = 0.5,
                         viscera: Optional[CavitationMedium] = None, **strike_kw) -> Tuple[StrikeOutcome, PressureWave]:
    """``strike_blunt`` (unchanged) and the pressure wave behind the wall it struck."""
    outcome = strike_blunt(body, segment, striker, t_axial=t_axial, **strike_kw)
    lc = body.capsules[segment]
    resp = dict(strike_kw.get("response") or REGION_RESPONSE)[lc.placement.region]
    wave = pressure_wave_through(lc, striker, outcome.peak_force_n, outcome.reduced_mass_kg, resp.stiffness_n_per_m,
                                 fractured=outcome.fractured, t_axial=t_axial, viscera=viscera, segment=segment)
    return outcome, wave


# --- event ---------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class WaveSample:
    z_m: float                               # depth in the content, from the inner face of the wall
    arrival_s: float                         # when the front gets here (0 = contact)
    peak_pressure_pa: float
    grade: Optional[str]


@dataclass(frozen=True)
class PressureWaveEvent:
    segment: str
    region: str
    bone: str
    entry_point_m: Vec
    frame_x: Vec
    frame_y: Vec
    frame_z: Vec
    striker: Mapping[str, float]
    summary: Mapping[str, object]
    content_start_m: float                   # z of the inner face of the wall
    patch_radius_m: float
    pulse_duration_s: float
    duration_s: float                        # when the pulse has passed the last sample
    zones: Tuple[Zone, ...]
    samples: Tuple[WaveSample, ...]
    provenance: str = "ESTIMATE"

    def to_dict(self) -> Dict[str, object]:
        """JSON-ready, with a fixed key order (schema ``ce-pressure-wave/1``)."""
        return {
            "schema": SCHEMA, "segment": self.segment, "region": self.region, "bone": self.bone,
            "entry_point_m": list(self.entry_point_m),
            "frame": {"x": list(self.frame_x), "y": list(self.frame_y), "z": list(self.frame_z)},
            "striker": dict(self.striker), "summary": dict(self.summary),
            "content_start_m": self.content_start_m, "patch_radius_m": self.patch_radius_m, "pulse": PULSE,
            "pulse_duration_s": self.pulse_duration_s, "duration_s": self.duration_s, "provenance": self.provenance,
            "zones": [{"grade": z.grade, "threshold_pa": z.threshold_pa, "depth_m": z.depth_m,
                       "radius_m": z.radius_m, "volume_m3": z.volume_m3} for z in self.zones],
            "samples": [{"z_m": s.z_m, "arrival_s": s.arrival_s, "peak_pressure_pa": s.peak_pressure_pa,
                         "grade": s.grade} for s in self.samples],
        }

    @staticmethod
    def from_dict(d: Mapping[str, object]) -> PressureWaveEvent:
        if d["schema"] != SCHEMA:
            raise ValueError(f"unknown schema {d['schema']!r}")
        fr = d["frame"]
        return PressureWaveEvent(
            d["segment"], d["region"], d["bone"], tuple(d["entry_point_m"]), tuple(fr["x"]), tuple(fr["y"]),
            tuple(fr["z"]), dict(d["striker"]), dict(d["summary"]), d["content_start_m"], d["patch_radius_m"],
            d["pulse_duration_s"], d["duration_s"],
            tuple(Zone(z["grade"], z["threshold_pa"], z["depth_m"], z["radius_m"], z["volume_m3"])
                  for z in d["zones"]),
            tuple(WaveSample(s["z_m"], s["arrival_s"], s["peak_pressure_pa"], s["grade"]) for s in d["samples"]),
            d["provenance"])


def pressure_at(sample: WaveSample, t_s: float, pulse_duration_s: float) -> float:
    """Pressure rise at a sample at time ``t`` (reference implementation of the schema's half-sine pulse)."""
    tau = t_s - sample.arrival_s
    if tau <= 0.0 or tau >= pulse_duration_s:
        return 0.0
    return sample.peak_pressure_pa * math.sin(math.pi * tau / pulse_duration_s)


def front_depth_m(event: PressureWaveEvent, t_s: float) -> Optional[float]:
    """Depth of the front in the content at time ``t``; None before it enters."""
    s = event.samples
    if not s or t_s < s[0].arrival_s:
        return None
    for s0, s1 in zip(s, s[1:]):
        if t_s <= s1.arrival_s:
            span = s1.arrival_s - s0.arrival_s
            return s0.z_m + (s1.z_m - s0.z_m) * ((t_s - s0.arrival_s) / span if span > 0.0 else 1.0)
    return s[-1].z_m


def frames(event: PressureWaveEvent, fps: float = 24.0, slow_motion: float = 200.0,
           tail_frames: int = 2) -> List[Dict[str, object]]:
    """Sampled playback: one entry per rendered frame, ``slow_motion`` times slower than real time."""
    if fps <= 0.0 or slow_motion <= 0.0:
        raise ValueError("fps and slow_motion must be positive")
    dt = 1.0 / (fps * slow_motion)
    n = int(math.ceil(event.duration_s / dt)) + 1 + max(0, tail_frames)
    out = []
    for i in range(n):
        t = i * dt
        front = front_depth_m(event, t)
        out.append({"frame": i, "t_s": round(t, 9), "front_z_m": None if front is None else round(front, 6),
                    "pressure_pa": [round(pressure_at(s, t, event.pulse_duration_s), 1) for s in event.samples]})
    return out


def pressure_wave_event(wave: PressureWave, striker: Striker, bone: str, entry_point: Vec, inward: Vec, axis: Vec,
                        sample_spacing_m: float = SAMPLE_SPACING_M) -> PressureWaveEvent:
    """Build the event from a wave-regime ``PressureWave`` and where it happened."""
    if wave.regime != "wave" or wave.pressure_pa is None:
        raise ValueError(f"{wave.content} carries no wave under this blow (regime {wave.regime}): nothing to play")
    z = _unit(inward)
    along = tuple(axis[i] - _dot(axis, z) * z[i] for i in range(3))
    if _dot(along, along) < 1e-12:
        along = _perpendicular(z)
    y = _unit(along)
    x = _cross(y, z)
    par = acoustics(CavitationMedium(wave.content))
    c, a, p0, u0 = par.sound_speed.value, wave.patch_radius_m, wave.pressure_pa, wave.wall_speed_m_s
    n = max(1, int(math.ceil(wave.content_depth_m / sample_spacing_m)))
    samples: List[WaveSample] = []
    t = wave.wall_transit_s
    prev_depth, prev_speed = 0.0, front_speed_m_s(c, u0, par.gas_filled)
    for i in range(n + 1):
        depth = min(i * sample_spacing_m, wave.content_depth_m)
        ratio = axial_ratio(depth, a)
        speed = front_speed_m_s(c, u0 * ratio, par.gas_filled)       # the front slows as it weakens
        t += (depth - prev_depth) / (0.5 * (prev_speed + speed))
        prev_depth, prev_speed = depth, speed
        peak = p0 * ratio
        samples.append(WaveSample(round(depth, 6), round(t, 9), round(peak, 1),
                                  None if wave.thresholds_pa is None else grade_of(peak, wave.thresholds_pa)))
    summary = {
        "content": wave.content, "regime": wave.regime, "lumped_valid": wave.lumped_valid,
        "wall_speed_m_s": wave.wall_speed_m_s, "front_speed_m_s": wave.front_speed_m_s,
        "piston_mach": wave.piston_mach, "pressure_pa": wave.pressure_pa, "force_limited": wave.force_limited,
        "thresholds_pa": None if wave.thresholds_pa is None else list(wave.thresholds_pa),
        "probability": wave.probability, "grade": wave.grade, "contused": wave.contused,
        "fractured": wave.fractured, "viscous_criterion_m_s": wave.viscous_criterion_m_s,
        "deflection_m": wave.deflection_m, "interface_reflection": wave.interface_reflection,
        "short_pulse_transmission": wave.short_pulse_transmission,
    }
    return PressureWaveEvent(
        segment=wave.segment, region=wave.region, bone=bone, entry_point_m=tuple(round(q, 6) for q in entry_point),
        frame_x=tuple(round(q, 6) for q in x), frame_y=tuple(round(q, 6) for q in y),
        frame_z=tuple(round(q, 6) for q in z),
        striker={"effective_mass_kg": round(striker.effective_mass_kg, 6), "speed_m_s": striker.speed_m_s,
                 "contact_radius_m": striker.contact_radius_m},
        summary=summary, content_start_m=wave.wall_thickness_m, patch_radius_m=wave.patch_radius_m,
        pulse_duration_s=wave.loading_time_s, duration_s=round(samples[-1].arrival_s + wave.loading_time_s, 9),
        zones=wave.zones, samples=tuple(samples))


def blow_pressure_wave(body: LayeredBody, segment: str, striker: Striker, from_dir: Vec = (0.0, -1.0, 0.0),
                       t_axial: float = 0.5, viscera: Optional[CavitationMedium] = None, **strike_kw
                       ) -> Tuple[StrikeOutcome, PressureWave, Optional[PressureWaveEvent]]:
    """Central blow on one segment of the block body: strike outcome, pressure wave and its event (None when the
    content carries no wave). ``from_dir`` points from the body towards the attacker."""
    outcome, wave = strike_pressure_wave(body, segment, striker, t_axial=t_axial, viscera=viscera, **strike_kw)
    if wave.regime != "wave":
        return outcome, wave, None
    lc = body.capsules[segment]
    a, b = lc.placement.a, lc.placement.b
    centre = tuple(a[i] + (b[i] - a[i]) * t_axial for i in range(3))
    u = _unit(from_dir)
    shells = [s for s in lc.shells if s.z_range is None or s.z_range[0] <= t_axial <= s.z_range[1]]
    r_out = shells[-1].r_outer
    entry = tuple(centre[i] + u[i] * r_out for i in range(3))
    axis = tuple(b[i] - a[i] for i in range(3))
    if sum(q * q for q in axis) < 1e-12:
        axis = (0.0, 0.0, 1.0)
    return outcome, wave, pressure_wave_event(wave, striker, lc.placement.weight_bone, entry,
                                              (-u[0], -u[1], -u[2]), axis)


def _dot(a: Vec, b: Vec) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: Vec, b: Vec) -> Vec:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(a: Vec) -> Vec:
    n = math.sqrt(_dot(a, a))
    return (a[0] / n, a[1] / n, a[2] / n)


def _perpendicular(z: Vec) -> Vec:
    ref = (0.0, 0.0, 1.0) if abs(z[2]) < 0.9 else (1.0, 0.0, 0.0)
    return tuple(ref[i] - _dot(ref, z) * z[i] for i in range(3))
