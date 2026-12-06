"""Cavity event: the temporary cavity of a projectile as data a renderer or a runtime can play back (A37).

``cavitation.py`` computes *how wide* the cavity is along the path; this module adds *where* (a frame on the body)
and *when* (arrival, peak and closing time of every ring), so the Blender and Godot threads can draw the wound opening
and closing instead of designing it by hand. Nothing here feeds back into wounds or any earlier result. Schema
``ce-cavity/1`` (``CavityEvent.to_dict``) is the contract, in the style of ``ce-fracture/1``.

Timing (ASSUMED, the only new physics here):

* **Arrival**: the projectile reaches path position ``s`` at ``t = ∫ ds / v`` with the speeds of ``cavitation.py``.
* **Opening and closing**: each ring opens and closes in a half-sine, ``R(τ) = r_p + (R − r_p) · sin(π τ / T)`` for
  ``0 ≤ τ ≤ T`` after the arrival, and stays at the permanent channel radius ``r_p`` afterwards. ``T = 2 t_R`` with
  ``t_R = 0.915 · R · √(ρ / p_c)``, the Rayleigh collapse time of an empty cavity of radius ``R`` in a liquid of density
  ``ρ`` under the pressure ``p_c = p_ambient + cavity_strength`` (spherical result, quoted from memory, used here for a
  cylindrical cavity: an order of magnitude). It gives a few milliseconds for a musket ball, the usual order.
  ``radius_at`` is the reference implementation; the Blender importer and a Godot player evaluate the same formula.
* The real cavity pulsates a few times with decreasing amplitude: not modelled, one pulse only.

Local frame (same convention as ``ce-fracture/1``): origin at the entry point on the outermost surface, ``z`` inward
along the path, ``y`` along the segment axis, ``x`` lateral. A ring at path position ``s`` is the circle of radius
``R`` around ``(0, 0, s)`` in the ``x``–``y`` plane. Lengths in metres, times in seconds, canonical axes (Z-up).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Mapping, Optional, Tuple

from ..materials.cavitation import CavitationMedium, cavitation
from .body_strike import LayeredBody
from .cavitation import P_ATM_PA, CavityResult, Projectile, temporary_cavity_through

Vec = Tuple[float, float, float]
SCHEMA = "ce-cavity/1"
RAYLEIGH_FACTOR = 0.915                  # collapse time of an empty spherical cavity (Rayleigh 1917, from memory)
RING_SPACING_M = 0.005                   # presentation: one ring every 5 mm of path
PULSE = "half_sine"


@dataclass(frozen=True)
class CavityRing:
    s_m: float                           # path position from the entry point
    shell: str
    medium: str
    speed_m_s: float                     # projectile speed here
    arrival_s: float                     # when the projectile gets here (0 = entry)
    permanent_radius_m: float            # the channel that stays once the cavity has closed
    cavity_radius_m: float               # peak temporary radius (0 = no cavity in this ring)
    stretch_radius_m: float              # injured radius beyond the channel (0 = none)
    outcome: Optional[str]               # contusion | rupture | None
    duration_s: float                    # T: the ring is open from arrival to arrival + T
    sheet: bool = False                  # layer thinner than the projectile: its injury is not a wound volume


@dataclass(frozen=True)
class CavityEvent:
    segment: str
    region: str
    bone: str
    entry_point_m: Vec
    frame_x: Vec
    frame_y: Vec
    frame_z: Vec
    projectile: Mapping[str, float]
    summary: Mapping[str, object]
    path_length_m: float                 # how far the projectile travelled (to the exit or to where it stopped)
    duration_s: float                    # when the last ring has closed
    rings: Tuple[CavityRing, ...]
    provenance: str = "ESTIMATE"

    def to_dict(self) -> Dict[str, object]:
        """JSON-ready, with a fixed key order (schema ``ce-cavity/1``)."""
        return {
            "schema": SCHEMA, "segment": self.segment, "region": self.region, "bone": self.bone,
            "entry_point_m": list(self.entry_point_m),
            "frame": {"x": list(self.frame_x), "y": list(self.frame_y), "z": list(self.frame_z)},
            "projectile": dict(self.projectile), "summary": dict(self.summary),
            "path_length_m": self.path_length_m, "duration_s": self.duration_s, "pulse": PULSE,
            "provenance": self.provenance,
            "rings": [{"s_m": r.s_m, "shell": r.shell, "medium": r.medium, "speed_m_s": r.speed_m_s,
                       "arrival_s": r.arrival_s, "permanent_radius_m": r.permanent_radius_m,
                       "cavity_radius_m": r.cavity_radius_m, "stretch_radius_m": r.stretch_radius_m,
                       "outcome": r.outcome, "duration_s": r.duration_s, "sheet": r.sheet} for r in self.rings],
        }

    @staticmethod
    def from_dict(d: Mapping[str, object]) -> CavityEvent:
        if d["schema"] != SCHEMA:
            raise ValueError(f"unknown schema {d['schema']!r}")
        fr = d["frame"]
        return CavityEvent(
            d["segment"], d["region"], d["bone"], tuple(d["entry_point_m"]), tuple(fr["x"]), tuple(fr["y"]),
            tuple(fr["z"]), dict(d["projectile"]), dict(d["summary"]), d["path_length_m"], d["duration_s"],
            tuple(CavityRing(r["s_m"], r["shell"], r["medium"], r["speed_m_s"], r["arrival_s"],
                             r["permanent_radius_m"], r["cavity_radius_m"], r["stretch_radius_m"], r["outcome"],
                             r["duration_s"], r["sheet"]) for r in d["rings"]),
            d["provenance"])


def rayleigh_time_s(radius_m: float, density_kg_m3: float, pressure_pa: float) -> float:
    return RAYLEIGH_FACTOR * radius_m * math.sqrt(density_kg_m3 / pressure_pa)


def radius_at(ring: CavityRing, t_s: float) -> float:
    """Radius of the ring at time ``t_s`` after the entry: 0 before the projectile arrives, the half-sine pulse while
    the cavity is open, the permanent channel afterwards."""
    tau = t_s - ring.arrival_s
    if tau < 0.0:
        return 0.0
    if ring.duration_s <= 0.0 or tau >= ring.duration_s or ring.cavity_radius_m <= ring.permanent_radius_m:
        return ring.permanent_radius_m
    return ring.permanent_radius_m + (ring.cavity_radius_m - ring.permanent_radius_m) * math.sin(
        math.pi * tau / ring.duration_s)


def projectile_position_m(event: CavityEvent, t_s: float) -> Optional[float]:
    """Path position of the projectile at ``t_s``; the stopping point once it has stopped; None once it has left."""
    rings = event.rings
    if t_s <= 0.0:
        return 0.0
    for r0, r1 in zip(rings, rings[1:]):
        if t_s <= r1.arrival_s:
            span = r1.arrival_s - r0.arrival_s
            return r0.s_m + (r1.s_m - r0.s_m) * ((t_s - r0.arrival_s) / span if span > 0.0 else 1.0)
    return None if event.summary["exited"] else event.path_length_m


def frames(event: CavityEvent, fps: float = 24.0, slow_motion: float = 200.0,
           tail_frames: int = 2) -> List[Dict[str, object]]:
    """Sampled playback: one entry per rendered frame, ``slow_motion`` times slower than real time.

    At 24 fps real time a whole cavity lasts a fraction of one frame; 200× shows it in about a second.
    """
    if fps <= 0.0 or slow_motion <= 0.0:
        raise ValueError("fps and slow_motion must be positive")
    dt = 1.0 / (fps * slow_motion)
    n = int(math.ceil(event.duration_s / dt)) + 1 + max(0, tail_frames)
    out = []
    for i in range(n):
        t = i * dt
        pos = projectile_position_m(event, t)
        out.append({"frame": i, "t_s": round(t, 9), "projectile_s_m": None if pos is None else round(pos, 6),
                    "radii_m": [round(radius_at(r, t), 6) for r in event.rings]})
    return out


def cavity_event(result: CavityResult, proj: Projectile, segment: str, region: str, bone: str, entry_point: Vec,
                 inward: Vec, axis: Vec, ambient_pa: float = P_ATM_PA,
                 ring_spacing_m: float = RING_SPACING_M) -> CavityEvent:
    """Build the event from a ``CavityResult`` (which must carry its ``profile``) and where it happened."""
    if not result.profile:
        raise ValueError("the cavity result has no profile")
    z = _unit(inward)
    along = tuple(axis[i] - _dot(axis, z) * z[i] for i in range(3))
    if _dot(along, along) < 1e-12:                 # path along the axis: any perpendicular will do
        along = _perpendicular(z)
    y = _unit(along)
    x = _cross(y, z)
    r_p = result.permanent_radius_m
    rings: List[CavityRing] = []
    t = prev_s = 0.0
    prev_v = proj.speed_m_s
    next_ring = 0.0
    last = len(result.profile) - 1
    for i, p in enumerate(result.profile):
        ds = p.s_m - prev_s
        mean_v = 0.5 * (prev_v + p.speed_m_s)
        if ds > 0.0 and mean_v > 0.0:
            t += ds / mean_v
        prev_s, prev_v = p.s_m, p.speed_m_s
        if p.s_m + 1e-12 < next_ring and i != last:
            continue
        next_ring = p.s_m + ring_spacing_m
        row = result.rows[p.row]
        duration = 0.0
        if p.cavity_radius_m > r_p and row.medium != "air":
            par = cavitation(CavitationMedium(row.medium))
            if par.cavity_strength is not None:
                duration = 2.0 * rayleigh_time_s(p.cavity_radius_m, par.density.value,
                                                 ambient_pa + par.cavity_strength.value)
        rings.append(CavityRing(
            s_m=round(p.s_m, 6), shell=row.shell, medium=row.medium, speed_m_s=round(p.speed_m_s, 3),
            arrival_s=round(t, 9), permanent_radius_m=round(r_p, 6),
            cavity_radius_m=round(p.cavity_radius_m, 6) if duration > 0.0 else 0.0,
            stretch_radius_m=round(p.stretch_radius_m, 6),
            outcome=row.stretch_outcome if p.stretch_radius_m > 0.0 else None, duration_s=round(duration, 9),
            sheet=row.sheet))
    c = result.confined
    summary = {
        "energy_in_j": result.energy_in_j, "deposited_j": result.deposited_j, "residual_j": result.residual_j,
        "exited": result.exited, "exit_speed_m_s": round(result.profile[-1].speed_m_s, 3) if result.exited else 0.0,
        "stopped_in": result.stopped_in, "depth_below_skin_m": result.depth_below_skin_m,
        "max_temporary_radius_m": result.max_temporary_radius_m,
        "max_contusion_radius_m": result.max_contusion_radius_m, "max_rupture_radius_m": result.max_rupture_radius_m,
        "wound_width_m": round(result.wound_width_m, 6), "segment_burst": result.segment_burst,
        "confined": None if c is None else {"overpressure_pa": c.overpressure_pa,
                                            "burst_pressure_pa": c.burst_pressure_pa, "burst": c.burst},
    }
    return CavityEvent(
        segment=segment, region=region, bone=bone, entry_point_m=tuple(round(v, 6) for v in entry_point),
        frame_x=tuple(round(v, 6) for v in x), frame_y=tuple(round(v, 6) for v in y),
        frame_z=tuple(round(v, 6) for v in z),
        projectile={"mass_kg": round(proj.mass_kg, 6), "speed_m_s": proj.speed_m_s, "diameter_m": proj.diameter_m,
                    "drag_coefficient": proj.drag_coefficient},
        summary=summary, path_length_m=round(result.profile[-1].s_m, 6),
        duration_s=round(max(r.arrival_s + r.duration_s for r in rings), 9), rings=tuple(rings))


def shot_cavity(body: LayeredBody, segment: str, proj: Projectile, from_dir: Vec = (0.0, -1.0, 0.0),
                t_axial: float = 0.5, viscera: Optional[CavitationMedium] = None
                ) -> Tuple[CavityResult, CavityEvent]:
    """Central shot through one segment of the block body (same convention as ``strike_fracture``): the cavity
    result and its event. ``from_dir`` points from the body towards the shooter."""
    lc = body.capsules[segment]
    result = temporary_cavity_through(lc, proj, t_axial=t_axial, viscera=viscera)
    a, b = lc.placement.a, lc.placement.b
    centre = tuple(a[i] + (b[i] - a[i]) * t_axial for i in range(3))
    u = _unit(from_dir)
    shells = [s for s in lc.shells if s.z_range is None or s.z_range[0] <= t_axial <= s.z_range[1]]
    r_out = shells[-1].r_outer
    entry = tuple(centre[i] + u[i] * r_out for i in range(3))
    axis = tuple(b[i] - a[i] for i in range(3))
    if sum(c * c for c in axis) < 1e-12:            # point segment (neck, abdomen, pelvis): the body's vertical
        axis = (0.0, 0.0, 1.0)
    return result, cavity_event(result, proj, segment, lc.placement.region.value, lc.placement.weight_bone, entry,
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
