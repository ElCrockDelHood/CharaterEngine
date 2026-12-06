"""Acoustic face of the materials: sound speed and impedance per medium (A38). Additive, opt-in.

A pressure pulse crosses a medium at its sound speed ``c`` and an interface between two media by their impedances
``Z = ρ c``. Neither can be derived from the catalogue: with the catalogue's Poisson ratios (0.45–0.49) the bulk
modulus ``E / (3 (1 − 2ν))`` of muscle comes out near 1 MPa and the sound speed near 30 m/s, fifty times too low.
Soft tissue is water held in a soft frame, its bulk stiffness is that of water (about 2.2 GPa) and no Poisson ratio
written with two decimals can express that. So the sound speed is its own column here, keyed by the same
``CavitationMedium`` that already resolves the catalogue materials and the organs (``medium_for``).

Provenance:

* Water-like tissue, bone, steel and air: ESTIMATE, values recalled from medical-ultrasound and engineering
  textbooks. Not read for this module, not in source_registry.
* Lung: DERIVED from ESTIMATE inputs with Wood's equation for a mixture of gas and incompressible tissue
  (``wood_sound_speed``), hence ESTIMATE. It gives about 26 m/s for the catalogue lung density; measured values
  recalled from the literature are 30–45 m/s because the parenchyma adds stiffness, and megahertz ultrasound sees a
  much higher speed that does not apply to a blow. The range covers both.
* Cloth: ASSUMED. The air moves through the fibres, so Wood's equation (sealed bubbles) does not apply; the speed is
  taken as that of air, with a wide range.

Densities are not repeated: they come from ``materials/cavitation.py`` (catalogue and organ values); garments use
their bulk density as laid out (``organs.bulk_density_kg_m3``) at the call site.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Optional

from ..anatomy.reference.source import ProvenanceState
from .catalog import Quantity
from .cavitation import CavitationMedium, cavitation
from .organs import OrganKind, organ

E = ProvenanceState.ESTIMATE
A = ProvenanceState.ASSUMED

P_ATM_PA = 101325.0                       # standard atmosphere (defined constant)
GAMMA_AIR = 1.4                           # ratio of specific heats of air (textbook value)
TISSUE_DENSITY_KG_M3 = 1060.0             # ESTIMATE: gas-free parenchyma, same as the solid organs
GAS_DENSITY_KG_M3 = 1.1                   # ESTIMATE: air at 37 °C


def wood_sound_speed(mixture_density_kg_m3: float, tissue_density_kg_m3: float = TISSUE_DENSITY_KG_M3,
                     gas_pressure_pa: float = P_ATM_PA, gamma: float = GAMMA_AIR) -> float:
    """Low-frequency sound speed of gas bubbles in an incompressible medium (Wood's equation).

    The gas fraction follows from the densities, ``φ = (ρ_t − ρ) / (ρ_t − ρ_gas)``; only the gas compresses, so the
    bulk modulus is ``K = γ p / φ`` (adiabatic) and ``c = √(K / ρ)``. DERIVED formula.
    """
    if not GAS_DENSITY_KG_M3 < mixture_density_kg_m3 < tissue_density_kg_m3:
        raise ValueError("the mixture density must lie between the gas and the tissue densities")
    phi = (tissue_density_kg_m3 - mixture_density_kg_m3) / (tissue_density_kg_m3 - GAS_DENSITY_KG_M3)
    return math.sqrt(gamma * gas_pressure_pa / (phi * mixture_density_kg_m3))


@dataclass(frozen=True)
class AcousticParams:
    medium: CavitationMedium
    sound_speed: Quantity                 # m/s, low-amplitude compression wave
    gas_filled: bool = False              # compressible foam: a strong push steepens into a shock (see pressure_wave)

    @property
    def density_kg_m3(self) -> float:
        return cavitation(self.medium).density.value

    @property
    def impedance(self) -> float:
        """``Z = ρ c`` in Pa·s/m, with the catalogue density (garments: use the bulk density at the call site)."""
        return self.density_kg_m3 * self.sound_speed.value


def _q(value, low, high, provenance=E, note=""):
    return Quantity(float(value), float(low), float(high), "m/s", provenance, note)


_US = "recalled from medical-ultrasound textbooks; not read for this module, not in source_registry"
_LUNG_C = round(wood_sound_speed(organ(OrganKind.LUNG).mechanical.density.value), 1)

ACOUSTICS: Dict[CavitationMedium, AcousticParams] = {p.medium: p for p in (
    AcousticParams(CavitationMedium.SKIN, _q(1600, 1500, 1700, note=_US)),
    AcousticParams(CavitationMedium.FAT, _q(1450, 1400, 1490, note=_US)),
    AcousticParams(CavitationMedium.MUSCLE, _q(1580, 1540, 1630, note=_US)),
    AcousticParams(CavitationMedium.TENDON, _q(1700, 1600, 1800, note=_US + "; along the fibre")),
    AcousticParams(CavitationMedium.BONE, _q(3500, 3000, 4100, note=_US + "; cortical bone")),
    AcousticParams(CavitationMedium.BRAIN, _q(1550, 1500, 1570, note=_US)),
    AcousticParams(CavitationMedium.LUNG, _q(_LUNG_C, 20, 45, note=(
        "Wood's equation with the catalogue lung density (DERIVED from ESTIMATE inputs); upper range = measured "
        "30-45 m/s recalled from the literature (parenchyma stiffness adds), not read")), gas_filled=True),
    AcousticParams(CavitationMedium.SOLID_ORGAN, _q(1570, 1540, 1600, note=_US)),
    AcousticParams(CavitationMedium.HOLLOW_VISCUS, _q(1500, 300, 1560, note=(
        _US + "; water-like when full of liquid, far lower with gas in the bowel (low end ASSUMED)"))),
    AcousticParams(CavitationMedium.BLOOD, _q(1575, 1550, 1590, note=_US)),
    AcousticParams(CavitationMedium.CSF, _q(1510, 1500, 1530, note=_US + "; water at 37 C")),
    AcousticParams(CavitationMedium.CLOTH_WOOL, _q(340, 100, 353, A, "air moving through the fibres: taken as air")),
    AcousticParams(CavitationMedium.PADDED_CLOTH, _q(340, 100, 353, A, "air moving through the fibres: taken as air")),
    AcousticParams(CavitationMedium.ARMOR_STEEL, _q(5900, 5800, 6000, note="carbon steel, engineering handbook value")),
    AcousticParams(CavitationMedium.AIR, _q(353, 343, 353, note="343 m/s at 20 C, 353 m/s at 37 C; textbook value")),
)}


def acoustics(medium: CavitationMedium) -> AcousticParams:
    return ACOUSTICS[medium]


def impedance(medium: CavitationMedium, density_kg_m3: Optional[float] = None) -> float:
    """``Z = ρ c``; pass ``density_kg_m3`` for a garment laid out at its bulk density."""
    par = ACOUSTICS[medium]
    return (par.density_kg_m3 if density_kg_m3 is None else density_kg_m3) * par.sound_speed.value


def pressure_transmission(z_from: float, z_to: float) -> float:
    """Pressure amplitude that crosses a flat interface at normal incidence: ``2 Z₂ / (Z₁ + Z₂)``."""
    return 2.0 * z_to / (z_from + z_to)


def pressure_reflection(z_from: float, z_to: float) -> float:
    """Reflected pressure amplitude: ``(Z₂ − Z₁) / (Z₁ + Z₂)``. Negative = the pulse comes back as tension."""
    return (z_to - z_from) / (z_from + z_to)


def acoustic_table() -> list:
    """JSON-ready dump, one row per medium (same style as ``catalog.material_table``)."""
    out = []
    for p in ACOUSTICS.values():
        q = p.sound_speed
        out.append({"medium": p.medium.value, "gas_filled": p.gas_filled,
                    "sound_speed": {"value": q.value, "range": [q.low, q.high], "unit": q.unit,
                                    "provenance": q.provenance.value, "note": q.note},
                    "density_kg_m3": p.density_kg_m3, "impedance_pa_s_m": round(p.impedance, 1)})
    return out
