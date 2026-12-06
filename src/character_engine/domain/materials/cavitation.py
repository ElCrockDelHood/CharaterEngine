"""Cavitation face of the material catalogue (A37). Additive and opt-in: ``catalog.py`` is not touched.

Two different phenomena are called "cavitation" around wounds, and a material can admit one, both or neither:

* **Temporary cavity** (wound ballistics): a fast penetrator throws the tissue radially; a cavity much wider than
  the penetrator opens for a few milliseconds and closes again. Needs a material that flows or stretches and then
  recoils: hydrated soft tissue and liquids. Parameters: ``cavity_strength`` (work per unit cavity volume the
  material itself opposes, on top of the ambient pressure) and ``failure_stretch`` (hoop stretch beyond which the
  displaced tissue is injured).
* **Tension cavitation** (true cavitation): the absolute pressure in a liquid or in a soft hydrated solid falls so
  low that a void opens. Onset needs a pressure drop of ``p_ambient − p_vapour`` (liquid with nuclei) plus, in a soft
  solid, the elastic cavitation limit ``5E/6`` (physics module). Needs a continuous liquid phase.

The catalogue has one ``VISCERA`` material (a lung-dominated thorax mix). Cavitation depends on what the cavity
really holds, so this module resolves it per region into the organ-level materials of ``organs.py`` (brain, lung,
hollow viscus, solid organ) and the two body liquids (blood, cerebrospinal fluid). Densities and moduli are read
from the catalogue and from ``organs.py``, never copied.

Honesty (AGENTS.md invariant 1): nothing here is PROVEN and no number was read from a paper in this pass. Densities
and moduli of the organ-level media are order-of-magnitude ESTIMATES recalled from general soft-tissue biomechanics;
``cavity_strength`` and ``failure_stretch`` are ASSUMED tuning values whose only anchor is the typical size of
temporary cavities in ballistic gelatin (see ``docs/audit/A37_CAVITATION.md``). Every value has a range.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Dict, Mapping, Optional

from ..anatomy.reference.source import ProvenanceState
from ..tissue import BodyRegion
from .catalog import MaterialKind, Quantity, material
from .organs import ORGAN_BY_REGION, OrganKind, organ

E = ProvenanceState.ESTIMATE
A = ProvenanceState.ASSUMED

CONTUSION = "contusion"        # elastic tissue: over-stretched zone bruises and recoils (blunt-like injury)
RUPTURE = "rupture"            # friable or stiff tissue: over-stretched zone tears (adds to the wound channel)


class CavitationMedium(Enum):
    SKIN = "skin"
    FAT = "fat"
    MUSCLE = "muscle"
    TENDON = "tendon"
    BONE = "bone"
    BRAIN = "brain"
    LUNG = "lung"
    SOLID_ORGAN = "solid_organ"          # liver, spleen, kidney
    HOLLOW_VISCUS = "hollow_viscus"      # stomach, bowel, bladder (wall + liquid content)
    BLOOD = "blood"
    CSF = "csf"                          # cerebrospinal fluid
    CLOTH_WOOL = "cloth_wool"
    PADDED_CLOTH = "padded_cloth"
    ARMOR_STEEL = "armor_steel"
    AIR = "air"


@dataclass(frozen=True)
class CavitationParams:
    medium: CavitationMedium
    density: Quantity                                 # kg/m^3
    youngs_modulus: Quantity                          # Pa (0 for liquids)
    cavity_strength: Optional[Quantity] = None        # Pa; None = no temporary cavity in this medium
    failure_stretch: Optional[Quantity] = None        # hoop stretch ratio; None = a liquid, nothing to tear
    stretch_outcome: str = CONTUSION
    tension_cavitation: bool = False
    reason: str = ""                                  # why a phenomenon is excluded (or a caveat)

    @property
    def temporary_cavity(self) -> bool:
        return self.cavity_strength is not None


def _q(value, low, high, unit, provenance=E, note=""):
    return Quantity(float(value), float(low), float(high), unit, provenance, note)


_CS_NOTE = ("tuning value: with muscle at 4e5 Pa the model gives temporary cavities of the size usually reported for "
            "ballistic gelatin (about 6 cm wide for a pistol bullet, about 20 cm for an expanding rifle bullet, both "
            "recalled, not re-read); other media scaled by stiffness. Not sourced")
_LF_NOTE = "tuning value in the order of magnitude of quasi-static failure strains; rate effects ignored. Not sourced"


def _from_catalog(medium: CavitationMedium, kind: MaterialKind, **kw) -> CavitationParams:
    mech = material(kind).mechanical
    return CavitationParams(medium, mech.density, mech.youngs_modulus, **kw)


def _from_organ(medium: CavitationMedium, kind: OrganKind, **kw) -> CavitationParams:
    mech = organ(kind).mechanical
    return CavitationParams(medium, mech.density, mech.youngs_modulus, **kw)


CAVITATION: Dict[CavitationMedium, CavitationParams] = {
    CavitationMedium.SKIN: _from_catalog(
        CavitationMedium.SKIN, MaterialKind.SKIN,
        cavity_strength=_q(1.0e6, 2.0e5, 3.0e6, "Pa", A, _CS_NOTE),
        failure_stretch=_q(2.0, 1.6, 2.5, "", A, _LF_NOTE), stretch_outcome=RUPTURE, tension_cavitation=True,
        reason="very elastic: recoils around the entry; beyond its failure stretch it splits (stellate tears)"),
    CavitationMedium.FAT: _from_catalog(
        CavitationMedium.FAT, MaterialKind.FAT,
        cavity_strength=_q(1.0e5, 2.0e4, 4.0e5, "Pa", A, _CS_NOTE),
        failure_stretch=_q(1.5, 1.3, 2.0, "", A, _LF_NOTE), stretch_outcome=CONTUSION, tension_cavitation=True),
    CavitationMedium.MUSCLE: _from_catalog(
        CavitationMedium.MUSCLE, MaterialKind.MUSCLE,
        cavity_strength=_q(4.0e5, 1.0e5, 1.0e6, "Pa", A, _CS_NOTE),
        failure_stretch=_q(2.0, 1.5, 3.0, "", A, _LF_NOTE), stretch_outcome=CONTUSION, tension_cavitation=True,
        reason="elastic, splits along its fibres and recoils: the classic tissue that tolerates the temporary cavity"),
    CavitationMedium.TENDON: _from_catalog(
        CavitationMedium.TENDON, MaterialKind.TENDON,
        cavity_strength=_q(5.0e6, 1.0e6, 2.0e7, "Pa", A, _CS_NOTE + "; stiff collagen, barely displaced"),
        failure_stretch=_q(1.10, 1.05, 1.15, "", A, _LF_NOTE), stretch_outcome=RUPTURE, tension_cavitation=False,
        reason="no tension cavitation: its elastic cavitation limit (5E/6, order 1 GPa) is far above its tensile "
               "strength, so the fibres break long before a void can open. It is dragged by the cavity of the "
               "muscle around it and tears at a small stretch"),
    CavitationMedium.BRAIN: _from_organ(
        CavitationMedium.BRAIN, OrganKind.BRAIN,
        cavity_strength=_q(3.0e4, 5.0e3, 1.0e5, "Pa", A, _CS_NOTE),
        failure_stretch=_q(1.2, 1.1, 1.5, "", A, _LF_NOTE), stretch_outcome=RUPTURE, tension_cavitation=True,
        reason="soft, inelastic and enclosed by the skull: the cavity cannot expand freely (confined-burst check)"),
    CavitationMedium.LUNG: _from_organ(
        CavitationMedium.LUNG, OrganKind.LUNG,
        cavity_strength=_q(2.0e4, 5.0e3, 1.0e5, "Pa", A, _CS_NOTE),
        failure_stretch=_q(2.5, 2.0, 3.5, "", A, _LF_NOTE), stretch_outcome=CONTUSION, tension_cavitation=False,
        reason="no tension cavitation: an air-filled foam, a pressure drop only expands the gas already there. Its "
               "low density also makes the temporary cavity small. Spalling at the air interfaces is not modelled"),
    CavitationMedium.SOLID_ORGAN: _from_organ(
        CavitationMedium.SOLID_ORGAN, OrganKind.SOLID_ORGAN,
        cavity_strength=_q(1.0e5, 2.0e4, 4.0e5, "Pa", A, _CS_NOTE),
        failure_stretch=_q(1.3, 1.15, 1.5, "", A, _LF_NOTE), stretch_outcome=RUPTURE, tension_cavitation=True,
        reason="dense and inelastic (liver, spleen, kidney): the temporary cavity tears it instead of bruising it"),
    CavitationMedium.HOLLOW_VISCUS: _from_organ(
        CavitationMedium.HOLLOW_VISCUS, OrganKind.HOLLOW_VISCUS,
        cavity_strength=_q(1.0e5, 2.0e4, 4.0e5, "Pa", A, _CS_NOTE),
        failure_stretch=_q(1.8, 1.4, 2.2, "", A, _LF_NOTE), stretch_outcome=CONTUSION, tension_cavitation=True,
        reason="liquid-filled loops cavitate; gas-filled loops do not (content is not tracked)"),
    CavitationMedium.BLOOD: _from_organ(
        CavitationMedium.BLOOD, OrganKind.BLOOD,
        cavity_strength=_q(0.0, 0.0, 1.0e4, "Pa", A, "liquid: only the ambient pressure opposes the cavity"),
        failure_stretch=None, tension_cavitation=True,
        reason="a liquid cannot tear: the cavity loads the wall that holds it (heart chamber, great vessel)"),
    CavitationMedium.CSF: _from_organ(
        CavitationMedium.CSF, OrganKind.CSF,
        cavity_strength=_q(0.0, 0.0, 1.0e4, "Pa", A, "liquid: only the ambient pressure opposes the cavity"),
        failure_stretch=None, tension_cavitation=True,
        reason="a liquid cannot tear; where contrecoup cavitation would start"),
    CavitationMedium.BONE: _from_catalog(
        CavitationMedium.BONE, MaterialKind.BONE,
        reason="no cavitation: cortical bone is a brittle mineralised solid (failure strain of a few percent) with "
               "no continuous liquid phase. It cannot stretch and recoil, so there is no temporary cavity, and its "
               "strength is orders of magnitude above any tension reached here: it fractures. A projectile turns "
               "its energy into fracture and secondary fragments (not modelled here). Marrow and cancellous bone "
               "are liquid-filled and can burst a long bone hydraulically: not modelled"),
    CavitationMedium.CLOTH_WOOL: _from_catalog(
        CavitationMedium.CLOTH_WOOL, MaterialKind.CLOTH_WOOL,
        reason="no cavitation: a dry, porous weave of fibres and air. No liquid to cavitate and nothing that "
               "flows radially; the projectile only cuts or pushes the fibres"),
    CavitationMedium.PADDED_CLOTH: _from_catalog(
        CavitationMedium.PADDED_CLOTH, MaterialKind.PADDED_CLOTH,
        reason="no cavitation: quilted fibres and air (see cloth). It only slows the projectile"),
    CavitationMedium.ARMOR_STEEL: _from_catalog(
        CavitationMedium.ARMOR_STEEL, MaterialKind.ARMOR_STEEL,
        reason="no cavitation: a crystalline metal. A hole in steel is permanent plastic flow, not a cavity that "
               "opens and closes, and steel only behaves like a fluid above roughly 1 km/s (hydrodynamic "
               "penetration), far beyond any weapon in this engine"),
    CavitationMedium.AIR: _from_catalog(
        CavitationMedium.AIR, MaterialKind.AIR,
        reason="no cavitation: a gas has no liquid phase to rupture"),
}

# VISCERA resolved by region (``organs.ORGAN_BY_REGION``); pass ``viscera`` to the models for a liver shot.
_ORGAN_MEDIUM: Mapping[OrganKind, CavitationMedium] = {k: CavitationMedium(k.value) for k in OrganKind}
VISCERA_MEDIUM_BY_REGION: Mapping[BodyRegion, CavitationMedium] = {
    region: _ORGAN_MEDIUM[kind] for region, kind in ORGAN_BY_REGION.items()}

_DIRECT: Mapping[MaterialKind, CavitationMedium] = {
    MaterialKind.SKIN: CavitationMedium.SKIN, MaterialKind.FAT: CavitationMedium.FAT,
    MaterialKind.MUSCLE: CavitationMedium.MUSCLE, MaterialKind.TENDON: CavitationMedium.TENDON,
    MaterialKind.BONE: CavitationMedium.BONE, MaterialKind.CLOTH_WOOL: CavitationMedium.CLOTH_WOOL,
    MaterialKind.PADDED_CLOTH: CavitationMedium.PADDED_CLOTH, MaterialKind.ARMOR_STEEL: CavitationMedium.ARMOR_STEEL,
    MaterialKind.AIR: CavitationMedium.AIR,
}


def cavitation(medium: CavitationMedium) -> CavitationParams:
    return CAVITATION[medium]


def medium_for(kind: MaterialKind, region: Optional[BodyRegion] = None,
               viscera: Optional[CavitationMedium] = None) -> CavitationMedium:
    """Cavitation medium of a catalogue material. ``VISCERA`` is resolved by region (or forced with ``viscera``)."""
    if kind is MaterialKind.VISCERA:
        if viscera is not None:
            return viscera
        return VISCERA_MEDIUM_BY_REGION.get(region, CavitationMedium.HOLLOW_VISCUS)
    return _DIRECT[kind]


def cavitation_table() -> list:
    """JSON-ready dump, one row per medium (same shape as ``catalog.material_table``)."""
    def dump(q: Optional[Quantity]):
        return None if q is None else {"value": q.value, "range": [q.low, q.high], "unit": q.unit,
                                       "provenance": q.provenance.value, "note": q.note}
    return [{"medium": p.medium.value, "temporary_cavity": p.temporary_cavity,
             "tension_cavitation": p.tension_cavitation,
             "stretch_outcome": p.stretch_outcome if p.failure_stretch else None,
             "density": dump(p.density), "youngs_modulus": dump(p.youngs_modulus),
             "cavity_strength": dump(p.cavity_strength), "failure_stretch": dump(p.failure_stretch),
             "reason": p.reason} for p in CAVITATION.values()]
