"""Cavitation: temporary cavity of a fast penetrator and tension cavitation of body liquids (A37). Additive, opt-in.

Nothing here feeds back into ``cut.py``, ``blunt.py``, ``strike_model.py`` or any earlier result. Material data live
in ``materials/cavitation.py``; this module holds the three models.

1. **Temporary cavity** (``temporary_cavity_through``). A projectile of mass ``m``, presented area ``A = π r_p²`` and
   drag coefficient ``C_d`` crosses the layered capsule along a diameter. In each medium the retarding force has the
   classical Poncelet form ``F = A (½ ρ C_d v² + σ)``: the inertial term throws the medium radially (this is the
   energy of the temporary cavity), the strength term ``σ`` crushes the permanent channel (catalogue
   ``crush_stress``; an ASSUMED penetration stress for bone). Per unit path, the radial energy ``½ ρ C_d A v²`` is
   spent opening a cavity of radius ``R`` against ``p_c = p_ambient + cavity_strength``:

       π (R² − r_p²) p_c = ½ ρ C_d π r_p² v²      →      R = r_p √(1 + C_d ρ v² / (2 p_c))

   Tissue that sat at radius ``r0`` ends at ``√(r0² + R² − r_p²)`` (incompressible, cylindrical), a hoop stretch
   ``λ = √(1 + (R² − r_p²) / r0²)``. It exceeds the medium's ``failure_stretch`` inside

       r_d = √((R² − r_p²) / (λ_f² − 1))

   so the annulus ``r_p < r0 < r_d`` is injured beyond the channel: bruised where the tissue recoils (muscle, lung),
   torn where it does not (brain, liver). Both formulas are DERIVED (energy balance, incompressibility); their
   inputs are ASSUMED or ESTIMATE, so the results are ESTIMATE. The stretch zone only exists above the speed
   ``v* = √(2 p_c (λ_f² − 1) / (C_d ρ))`` (``stretch_onset_speed_m_s``). With ``C_d = 1`` (a blade or a fist) it is
   about 53 m/s in muscle, 77 m/s in skin, 44 m/s in tendon, 23 m/s in fat and 10–30 m/s in the organs. Hand weapons
   in this engine stay below about 30 m/s, under the threshold of skin, muscle and tendon; where they pass it (fat,
   organs) the zone is of the order of the blade's thickness (around a 4 mm blade: under 1 mm in fat, under 4 mm in
   brain). That is why cuts and blows keep their models and this one is for projectiles.

   The cavity section is averaged along the path over ± its own radius (``_smoothed``, ASSUMED rule), so a thin
   layer takes the cavity of what surrounds it and the cavity narrows near the entry, the exit and bone. A layer
   thinner than the projectile is a *sheet*: its tear or bruise is reported in its row but it is not counted as a
   wound volume.

2. **Confined cavity** (skull). The brain is nearly incompressible and the skull is a closed rigid box, so the
   cavity cannot open: the radial energy ``E_r`` left in the cranial content compresses it instead,
   ``Δp = √(2 K E_r / V)`` (``K`` bulk modulus of water, ``V`` content volume), and the skull bursts when ``Δp``
   exceeds ``2 t σ_t / r`` (thin sphere, ``t`` wall thickness, ``σ_t`` tensile strength of bone). Upper bound: the
   entry hole, the exit hole and the foramen magnum vent pressure and none of that is modelled.

3. **Tension cavitation** (``tension_threshold_pa``, ``contrecoup``). A liquid with nuclei cavitates when the
   absolute pressure reaches its vapour pressure, a drop of ``p_ambient − p_v`` (about 95 kPa at 37 °C). A soft
   incompressible solid additionally resists with its elastic cavitation limit ``5E/6`` (neo-Hookean result of Gent
   & Lindley 1959, quoted from memory, not re-read). For a head of linear acceleration ``a`` the pressure in the
   cranial content varies by ``ρ a L`` across the span ``L`` along the blow; opposite the blow it drops by
   ``f ρ a L`` (``f`` = 0.5 if the neutral point is at the centre, ASSUMED). ``contrecoup`` compares that drop with
   the threshold. This is an *onset possible* flag, not an injury probability: real onset depends on nuclei and on
   how long the tension lasts, and published thresholds span more than an order of magnitude.

Not modelled: yaw, tumbling, deformation and fragmentation of the projectile (they multiply ``C_d A``); secondary
bone fragments; oblique paths; the pressure wave ahead of the projectile; collapse and re-expansion cycles of the
cavity; blast; spalling at air interfaces (lung, gut gas); cavitation in joints; steel plate (rejected on purpose,
like in ``blunt.py``).
"""

from __future__ import annotations

import bisect
import math
from dataclasses import dataclass
from typing import List, Optional, Tuple

from ..anatomy.reference.source import ProvenanceState
from ..materials.catalog import MaterialKind, Quantity, material
from ..materials.cavitation import (
    RUPTURE,
    CavitationMedium,
    cavitation,
    medium_for,
)
from ..materials.layered_capsule import LayeredCapsule, Shell
from ..materials.organs import bulk_density_kg_m3
from ..tissue import BodyRegion, TissueLayer
from ..trauma import Wound, WoundType

G = 9.81
P_ATM_PA = 101325.0                      # standard atmosphere (defined constant)
P_VAPOUR_37C_PA = 6280.0                 # water at 37 °C, 47 mmHg (textbook value, ESTIMATE: not in source_registry)
BULK_MODULUS_WATER_PA = 2.2e9            # textbook value (ESTIMATE: not in source_registry)
GENT_FACTOR = 5.0 / 6.0                  # elastic cavitation limit p = 5E/6 (Gent & Lindley 1959, from memory)
LEAD_DENSITY_KG_M3 = 11340.0             # textbook value (ESTIMATE: not in source_registry)

DRAG_SPHERE = 0.45                       # ASSUMED (0.3–0.6): sphere in a dense medium at high Reynolds number
BONE_PENETRATION_STRESS_PA = 1.5e8       # ASSUMED (1.0e8–2.0e8): order of cortical compressive strength
BONE_TENSILE_STRENGTH_PA = 8.0e7         # ASSUMED (5e7–1.5e8)
NEUTRAL_FRACTION = 0.5                   # ASSUMED (0.5–1.0): share of ρ·a·L that appears as tension opposite the blow
HEAD_SPAN_M = 0.16                       # ASSUMED (0.13–0.19): cranial content along a front-to-back blow
MUSKET_BALL_DIAMETER_M = 0.0175          # ASSUMED (0.0165–0.0185): .69-calibre class round ball
MUSKET_SPEED_M_S = 400.0                 # ASSUMED (300–450): smoothbore musket near the muzzle
STEP_M = 5.0e-4


@dataclass(frozen=True)
class Projectile:
    mass_kg: float
    speed_m_s: float
    diameter_m: float
    drag_coefficient: float = DRAG_SPHERE
    provenance: ProvenanceState = ProvenanceState.ASSUMED

    def __post_init__(self):
        if min(self.mass_kg, self.diameter_m, self.drag_coefficient) <= 0.0 or self.speed_m_s < 0.0:
            raise ValueError("mass, diameter and drag coefficient must be positive, speed non-negative")

    @property
    def radius_m(self) -> float:
        return 0.5 * self.diameter_m

    @property
    def area_m2(self) -> float:
        return math.pi * self.radius_m ** 2

    @property
    def kinetic_energy_j(self) -> float:
        return 0.5 * self.mass_kg * self.speed_m_s ** 2

    @staticmethod
    def lead_ball(diameter_m: float = MUSKET_BALL_DIAMETER_M, speed_m_s: float = MUSKET_SPEED_M_S) -> Projectile:
        """Round lead ball: mass DERIVED from the diameter and the density of lead."""
        return Projectile(LEAD_DENSITY_KG_M3 * math.pi * diameter_m ** 3 / 6.0, speed_m_s, diameter_m)


@dataclass(frozen=True)
class CavityRow:
    shell: str
    medium: str
    path_m: float                            # length travelled inside this shell
    speed_in_m_s: float
    speed_out_m_s: float
    crush_j: float                           # strength term: permanent channel
    radial_j: float                          # inertial term: temporary cavity
    temporary_radius_m: float                # widest cavity radius in the shell (0 = no cavity here)
    stretch_radius_m: float                  # widest over-stretched radius r_d (0 = none beyond the channel)
    stretch_outcome: Optional[str]           # contusion | rupture | None
    sheet: bool                              # thinner than the projectile: torn or bruised, but not a wound volume


@dataclass(frozen=True)
class CavityPoint:
    """One integration sample along the path (input of ``cavity_event.py``; not rounded)."""

    s_m: float                               # path position of the sample's end, from the outermost surface
    row: int                                 # index into ``CavityResult.rows``
    speed_m_s: float                         # projectile speed at the sample's end
    cavity_radius_m: float                   # smoothed temporary-cavity radius here (0 = no cavity)
    stretch_radius_m: float                  # over-stretched radius here (0 = none beyond the channel)


@dataclass(frozen=True)
class ConfinedCavity:
    radial_j: float                          # radial energy left inside the closed shell
    volume_m3: float
    overpressure_pa: float                   # upper bound
    burst_pressure_pa: float
    burst: bool


@dataclass(frozen=True)
class CavityResult:
    energy_in_j: float
    deposited_j: float
    residual_j: float                        # kinetic energy left at the exit (0 if the projectile stopped)
    exited: bool
    stopped_in: str                          # shell name, or "through"
    depth_below_skin_m: float                # path length below the entry skin surface
    permanent_radius_m: float
    max_temporary_radius_m: float
    max_contusion_radius_m: float            # widest bruised radius (elastic media, sheets excluded), capped
    max_rupture_radius_m: float              # widest torn radius (friable media, sheets excluded), capped
    segment_burst: bool                      # the cavity is wider than the segment (or than the skull, for brain)
    confined: Optional[ConfinedCavity]       # closed rigid shell (skull) only
    rows: Tuple[CavityRow, ...]
    provenance: ProvenanceState = ProvenanceState.ESTIMATE
    profile: Tuple[CavityPoint, ...] = ()    # the cavity along the path, for drawing and animation

    @property
    def wound_width_m(self) -> float:
        """Width of destroyed tissue: the channel, widened where the stretch zone tears."""
        return 2.0 * max(self.permanent_radius_m, self.max_rupture_radius_m)


def cavity_pressure_pa(medium: CavitationMedium, ambient_pa: float = P_ATM_PA) -> float:
    p = cavitation(medium)
    if p.cavity_strength is None:
        raise ValueError(f"{medium.value} does not form a temporary cavity: {p.reason}")
    return ambient_pa + p.cavity_strength.value


def temporary_radius_ratio(medium: CavitationMedium, speed_m_s: float, drag_coefficient: float = DRAG_SPHERE,
                           ambient_pa: float = P_ATM_PA) -> float:
    """``R / r_p`` of the free-field temporary cavity at this speed."""
    rho = cavitation(medium).density.value
    return math.sqrt(1.0 + drag_coefficient * rho * speed_m_s ** 2 / (2.0 * cavity_pressure_pa(medium, ambient_pa)))


def stretch_radius_ratio(medium: CavitationMedium, speed_m_s: float, drag_coefficient: float = DRAG_SPHERE,
                         ambient_pa: float = P_ATM_PA) -> float:
    """``r_d / r_p``: over-stretched radius in units of the channel radius (≤ 1 means no zone beyond the channel)."""
    lam = cavitation(medium).failure_stretch
    if lam is None:
        return 0.0
    ratio2 = temporary_radius_ratio(medium, speed_m_s, drag_coefficient, ambient_pa) ** 2 - 1.0
    return math.sqrt(ratio2 / (lam.value ** 2 - 1.0))


def stretch_onset_speed_m_s(medium: CavitationMedium, drag_coefficient: float = DRAG_SPHERE,
                            ambient_pa: float = P_ATM_PA) -> Optional[float]:
    """Speed above which tissue beyond the channel is over-stretched; None for media with nothing to tear."""
    p = cavitation(medium)
    if p.cavity_strength is None or p.failure_stretch is None:
        return None
    return math.sqrt(2.0 * cavity_pressure_pa(medium, ambient_pa) * (p.failure_stretch.value ** 2 - 1.0)
                     / (drag_coefficient * p.density.value))


def hoop_stretch(r0_m: float, cavity_radius_m: float, channel_radius_m: float) -> float:
    """Hoop stretch of tissue that sat at ``r0`` when the channel opens to the cavity radius (incompressible)."""
    return math.sqrt(1.0 + (cavity_radius_m ** 2 - channel_radius_m ** 2) / r0_m ** 2)


def _path(shells: List[Shell]) -> List[Tuple[Shell, float]]:
    """Diametral path: (shell, length travelled in it), entry side, core, then exit side."""
    legs: List[Tuple[Shell, float]] = []
    outside_in = list(reversed(shells))
    for s in outside_in[:-1]:
        legs.append((s, s.thickness))
    core = outside_in[-1]
    legs.append((core, 2.0 * core.r_outer if core.r_inner == 0.0 else core.thickness))
    if core.r_inner == 0.0:
        for s in shells[1:]:
            legs.append((s, s.thickness))
    return legs


def temporary_cavity_through(lc: LayeredCapsule, proj: Projectile, t_axial: float = 0.5,
                             viscera: Optional[CavitationMedium] = None,
                             ambient_pa: float = P_ATM_PA) -> CavityResult:
    """Fire ``proj`` through the capsule along a diameter at ``t_axial``; see the module docstring for the model."""
    shells = [s for s in lc.shells if s.z_range is None or s.z_range[0] <= t_axial <= s.z_range[1]]
    region = lc.placement.region
    r_skin = lc.skin_radius
    r_p, area, cd, m = proj.radius_m, proj.area_m2, proj.drag_coefficient, proj.mass_kg
    v2 = proj.speed_m_s ** 2
    energy_in = proj.kinetic_energy_j
    legs = []                                    # per shell: everything the second pass needs
    xs: List[float] = []                         # sample end positions along the path
    excess: List[float] = []                     # free-field R² − r_p² of each sample (0 where no cavity can form)
    owner: List[int] = []
    speeds: List[float] = []
    stopped = "through"
    depth = x = 0.0
    confined_radial = 0.0
    for s, length in _path(shells):
        if s.material is MaterialKind.AIR:
            v = math.sqrt(v2)
            legs.append((s, None, length, v, v, 0.0, 0.0, math.inf))
            xs.append(x + length), excess.append(0.0), owner.append(len(legs) - 1), speeds.append(v)
            x += length
            continue
        if s.material is MaterialKind.ARMOR_STEEL:
            raise ValueError("steel plate needs its own penetration model; the cavitation model does not cover it")
        par = cavitation(medium_for(s.material, region, viscera))
        mech = material(s.material).mechanical
        if s.material is MaterialKind.BONE:
            sigma = BONE_PENETRATION_STRESS_PA
        elif mech.crush_stress is not None:
            sigma = mech.crush_stress.value
        else:
            raise ValueError(f"{s.material.value} has no crush stress; the cavitation model does not cover it")
        rho = par.density.value
        if mech.areal_density is not None:
            rho = bulk_density_kg_m3(mech, s.thickness)          # garments: bulk density, not fibre density
        clearance = math.inf                     # room for the cavity: the segment, or the skull for its content
        if s.tissue_layer is not None:
            clearance = s.r_outer if s.tissue_layer is TissueLayer.VISCERA and region is BodyRegion.HEAD else r_skin
        v_in = math.sqrt(v2)
        crush = radial = travelled = 0.0
        stopped_here = False
        while travelled < length - 1e-12:
            dx = min(STEP_M, length - travelled)
            free = 0.0
            if par.cavity_strength is not None:
                free = r_p * r_p * cd * rho * v2 / (2.0 * (ambient_pa + par.cavity_strength.value))
            d_radial = 0.5 * rho * cd * area * v2 * dx
            d_crush = sigma * area * dx
            left = 0.5 * m * v2
            if d_radial + d_crush >= left:
                frac = left / (d_radial + d_crush)
                radial += d_radial * frac
                crush += d_crush * frac
                dx *= frac
                v2 = 0.0
                stopped_here = True
            else:
                radial += d_radial
                crush += d_crush
                v2 -= 2.0 * (d_radial + d_crush) / m
            travelled += dx
            xs.append(x + travelled), excess.append(free), owner.append(len(legs)), speeds.append(math.sqrt(v2))
            if stopped_here:
                break
        x += travelled
        if s.tissue_layer is not None:
            depth += travelled
        if s.tissue_layer is TissueLayer.VISCERA:
            confined_radial += radial
        legs.append((s, par, travelled, v_in, math.sqrt(v2), crush, radial, clearance))
        if stopped_here:
            stopped = s.name
            break
    smooth = _smoothed(xs, excess, r_p)
    rows: List[CavityRow] = []
    max_temp = max_contusion = max_rupture = 0.0
    burst = False
    for i, (s, par, travelled, v_in, v_out, crush, radial, clearance) in enumerate(legs):
        if par is None:
            rows.append(CavityRow(s.name, "air", round(travelled, 6), round(v_in, 3), round(v_out, 3), 0.0, 0.0,
                                  0.0, 0.0, None, True))
            continue
        peak = max((e for e, o in zip(smooth, owner) if o == i), default=0.0)
        sheet = s.thickness < proj.diameter_m
        temp = math.sqrt(peak + r_p * r_p) if par.cavity_strength is not None and peak > 0.0 else 0.0
        stretch = 0.0
        if par.failure_stretch is not None and peak > 0.0:
            stretch = math.sqrt(peak / (par.failure_stretch.value ** 2 - 1.0))
            stretch = min(stretch, clearance) if stretch > r_p else 0.0
        if not sheet:
            max_temp = max(max_temp, temp)
            burst = burst or temp > clearance
            if par.stretch_outcome == RUPTURE:
                max_rupture = max(max_rupture, stretch)
            else:
                max_contusion = max(max_contusion, stretch)
        rows.append(CavityRow(s.name, par.medium.value, round(travelled, 6), round(v_in, 3), round(v_out, 3),
                              round(crush, 4), round(radial, 4), round(temp, 6), round(stretch, 6),
                              par.stretch_outcome if stretch > 0.0 else None, sheet))
    profile: List[CavityPoint] = []
    for xe, e, o, v in zip(xs, smooth, owner, speeds):
        par, clearance = legs[o][1], legs[o][7]
        cav = strz = 0.0
        if par is not None and e > 0.0:
            if par.cavity_strength is not None:
                cav = math.sqrt(e + r_p * r_p)
            if par.failure_stretch is not None:
                strz = math.sqrt(e / (par.failure_stretch.value ** 2 - 1.0))
                strz = min(strz, clearance) if strz > r_p else 0.0
        profile.append(CavityPoint(xe, o, v, cav, strz))
    residual = 0.5 * m * v2
    confined = _confined(lc, shells, confined_radial) if region is BodyRegion.HEAD else None
    return CavityResult(
        energy_in_j=round(energy_in, 4), deposited_j=round(energy_in - residual, 4), residual_j=round(residual, 4),
        exited=stopped == "through", stopped_in=stopped, depth_below_skin_m=round(min(depth, 2.0 * r_skin), 6),
        permanent_radius_m=round(r_p, 6), max_temporary_radius_m=round(max_temp, 6),
        max_contusion_radius_m=round(max_contusion, 6), max_rupture_radius_m=round(max_rupture, 6),
        segment_burst=burst, confined=confined, rows=tuple(rows), profile=tuple(profile))


def _smoothed(xs: List[float], excess: List[float], r_p: float) -> List[float]:
    """Cavity section ``R² − r_p²`` averaged over ± its own free-field radius along the path.

    A cavity cannot change radius over an axial distance shorter than that radius (ASSUMED smoothing rule), so a
    thin layer takes the cavity of what surrounds it. Outside the body and in media that form no cavity (bone,
    cloth) the section counts as zero, which also narrows the cavity near the entry, the exit and bone.
    """
    cum = [0.0]
    prev = 0.0
    for xe, e in zip(xs, excess):
        cum.append(cum[-1] + e * (xe - prev))
        prev = xe
    starts = [0.0] + xs[:-1]

    def integral(to: float) -> float:
        if to <= 0.0:
            return 0.0
        if to >= prev:
            return cum[-1]
        k = bisect.bisect_right(xs, to)
        return cum[k] + excess[k] * (to - starts[k])

    out = []
    for x0, x1, e in zip(starts, xs, excess):
        mid = 0.5 * (x0 + x1)
        w = math.sqrt(e + r_p * r_p)
        out.append((integral(mid + w) - integral(mid - w)) / (2.0 * w))
    return out


def _confined(lc: LayeredCapsule, shells: List[Shell], radial_j: float) -> Optional[ConfinedCavity]:
    bone = next((s for s in shells if s.tissue_layer is TissueLayer.BONE and s.thickness > 0.0), None)
    core = next((s for s in shells if s.tissue_layer is TissueLayer.VISCERA), None)
    if bone is None or core is None or not lc.profile.has_cavity:
        return None
    r = core.r_outer
    a, b = lc.placement.a, lc.placement.b
    axis = math.sqrt(sum((b[i] - a[i]) ** 2 for i in range(3)))
    volume = math.pi * r * r * axis + 4.0 / 3.0 * math.pi * r ** 3
    over = math.sqrt(2.0 * BULK_MODULUS_WATER_PA * radial_j / volume)
    limit = 2.0 * bone.thickness * BONE_TENSILE_STRENGTH_PA / r
    return ConfinedCavity(round(radial_j, 4), round(volume, 6), round(over, 1), round(limit, 1), over >= limit)


def gunshot_wound(bone_hit: str, result: CavityResult) -> Wound:
    """``Wound(GUNSHOT)`` for the unchanged ``assess_wound``: depth = path below the skin, width = destroyed width,
    energy = what the projectile left in the body."""
    return Wound(bone_hit=bone_hit, wound_type=WoundType.GUNSHOT, depth_m=round(result.depth_below_skin_m, 4),
                 width_m=round(result.wound_width_m, 4), energy_j=result.deposited_j,
                 provenance=ProvenanceState.ESTIMATE)


def tension_threshold_pa(medium: CavitationMedium, ambient_pa: float = P_ATM_PA) -> Optional[Quantity]:
    """Pressure drop below ambient at which tension cavitation can start: ``p_ambient − p_v + 5E/6``.

    None for media that cannot cavitate in tension. The value is a floor (liquid full of nuclei); the range comes
    from the range of ``E`` only.
    """
    par = cavitation(medium)
    if not par.tension_cavitation:
        return None
    base = ambient_pa - P_VAPOUR_37C_PA
    e = par.youngs_modulus
    return Quantity(base + GENT_FACTOR * e.value, base + GENT_FACTOR * e.low, base + GENT_FACTOR * e.high, "Pa",
                    ProvenanceState.ESTIMATE, "p_ambient - p_vapour(37 C) + 5E/6; onset floor, nuclei assumed")


@dataclass(frozen=True)
class Contrecoup:
    linear_g: float
    span_m: float
    tension_pa: float                        # pressure drop opposite the blow
    min_absolute_pressure_pa: float          # can be negative: the content is then in true tension
    threshold_pa: float
    index: float                             # tension / threshold; >= 1 = onset possible
    critical_g: float                        # linear acceleration at which index = 1
    onset_possible: bool
    provenance: ProvenanceState = ProvenanceState.ESTIMATE


def contrecoup(linear_g: float, span_m: float = HEAD_SPAN_M, medium: CavitationMedium = CavitationMedium.BRAIN,
               neutral_fraction: float = NEUTRAL_FRACTION, ambient_pa: float = P_ATM_PA) -> Contrecoup:
    """Tension opposite a blow that gives the head ``linear_g`` (``head_kinematics.HeadKinematics.linear_g``)."""
    if linear_g < 0.0 or span_m <= 0.0 or not 0.0 < neutral_fraction <= 1.0:
        raise ValueError("linear_g >= 0, span > 0 and 0 < neutral_fraction <= 1 required")
    thr = tension_threshold_pa(medium, ambient_pa)
    if thr is None:
        raise ValueError(f"{medium.value} cannot cavitate in tension: {cavitation(medium).reason}")
    per_g = neutral_fraction * cavitation(medium).density.value * G * span_m
    tension = per_g * linear_g
    return Contrecoup(linear_g=round(linear_g, 2), span_m=round(span_m, 4), tension_pa=round(tension, 1),
                      min_absolute_pressure_pa=round(ambient_pa - tension, 1), threshold_pa=round(thr.value, 1),
                      index=round(tension / thr.value, 4), critical_g=round(thr.value / per_g, 1),
                      onset_possible=tension >= thr.value)


def contrecoup_of(head, lc: Optional[LayeredCapsule] = None, **kw) -> Contrecoup:
    """Contrecoup check of a ``head_kinematics.HeadKinematics``; the span is the cranial cavity of ``lc`` if given."""
    span = HEAD_SPAN_M
    if lc is not None:
        core = next((s for s in lc.shells if s.tissue_layer is TissueLayer.VISCERA), None)
        if core is not None:
            span = 2.0 * core.r_outer
    return contrecoup(head.linear_g, span, **kw)
