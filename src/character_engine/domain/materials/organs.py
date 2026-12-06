"""Organ-level materials: what the single catalogue ``VISCERA`` really is in each cavity, plus the body liquids (A37).

Additive on purpose. ``catalog.MATERIALS`` is embedded in the material-sample results (``material_table``), so adding
kinds there would move their recorded ``sha256``; these entries live beside the catalogue with the same shape
(``MechanicalParams`` + ``OpticalParams``) and the same JSON dump, so a renderer adapter treats both alike.

Mechanical values are order-of-magnitude ESTIMATES recalled from general soft-tissue biomechanics, not sourced and
not in source_registry; crush values are ASSUMED tuning values like the catalogue's. Optical values are ASSUMED
look-development choices (OpenPBR names). The subset of OpenPBR carried here has no transmission, so blood and
cerebrospinal fluid are drawn as glossy opaque liquids.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Dict, Mapping, Optional

from ..anatomy.reference.source import ProvenanceState
from ..tissue import BodyRegion
from .catalog import MechanicalParams, OpticalParams, Quantity

E = ProvenanceState.ESTIMATE
A = ProvenanceState.ASSUMED


class OrganKind(Enum):
    BRAIN = "brain"
    LUNG = "lung"
    SOLID_ORGAN = "solid_organ"          # liver, spleen, kidney
    HOLLOW_VISCUS = "hollow_viscus"      # stomach, bowel, bladder (wall + liquid content)
    BLOOD = "blood"
    CSF = "csf"                          # cerebrospinal fluid


@dataclass(frozen=True)
class OrganMaterial:
    kind: OrganKind
    mechanical: MechanicalParams
    optical: Optional[OpticalParams]
    notes: str = ""

    @property
    def name(self) -> str:
        return self.kind.value


def _q(value, low, high, unit, provenance=E, note=""):
    return Quantity(float(value), float(low), float(high), unit, provenance, note)


_NOTE = "order of magnitude recalled from general soft-tissue biomechanics; not sourced, not in source_registry"
_CUT = "blade cutting energy per unit area, order of magnitude; to be sourced"
_CRUSH = "blunt-impact plateau model, tuning value; NOT sourced"
_LIQUID = "liquid: no shear stiffness, nothing to cut or crush"

ORGANS: Dict[OrganKind, OrganMaterial] = {
    OrganKind.BRAIN: OrganMaterial(OrganKind.BRAIN, MechanicalParams(
        density=_q(1040, 1030, 1050, "kg/m^3", note=_NOTE),
        youngs_modulus=_q(3.0e3, 5.0e2, 1.0e4, "Pa", note=_NOTE + "; strongly rate dependent"),
        poisson_ratio=_q(0.49, 0.45, 0.499, "", note=_NOTE + "; near incompressible"),
        friction=_q(0.1, 0.05, 0.3, ""),
        cut_energy=_q(2.0e2, 5.0e1, 1.0e3, "J/m^2", note=_CUT),
        crush_stress=_q(1.0e4, 2.0e3, 5.0e4, "Pa", A, _CRUSH),
        crush_strain=_q(0.5, 0.3, 0.7, "", A, _CRUSH)),
        OpticalParams(base_color=(0.80, 0.66, 0.62), specular_roughness=0.30, specular_ior=1.4,
                      subsurface_weight=0.8, subsurface_color=(0.85, 0.60, 0.55), subsurface_radius=0.003,
                      coat_weight=0.5, coat_roughness=0.10),
        notes="Cranial content. Replaces the lung-dominated VISCERA mix in the head (density was 600 kg/m^3)."),
    OrganKind.LUNG: OrganMaterial(OrganKind.LUNG, MechanicalParams(
        density=_q(300, 200, 500, "kg/m^3", note=_NOTE + "; inflated lung"),
        youngs_modulus=_q(5.0e3, 1.0e3, 2.0e4, "Pa", note=_NOTE),
        poisson_ratio=_q(0.30, 0.20, 0.45, "", note=_NOTE + "; compressible foam"),
        friction=_q(0.1, 0.05, 0.3, ""),
        cut_energy=_q(5.0e2, 1.0e2, 2.0e3, "J/m^2", note=_CUT),
        crush_stress=_q(1.0e4, 2.0e3, 5.0e4, "Pa", A, _CRUSH),
        crush_strain=_q(0.7, 0.5, 0.9, "", A, _CRUSH)),
        OpticalParams(base_color=(0.78, 0.48, 0.48), specular_roughness=0.50, specular_ior=1.4,
                      subsurface_weight=0.7, subsurface_color=(0.80, 0.40, 0.40), subsurface_radius=0.004,
                      coat_weight=0.2, coat_roughness=0.25),
        notes="Air-filled foam: light, compressible."),
    OrganKind.SOLID_ORGAN: OrganMaterial(OrganKind.SOLID_ORGAN, MechanicalParams(
        density=_q(1060, 1050, 1080, "kg/m^3", note=_NOTE),
        youngs_modulus=_q(1.0e4, 1.0e3, 5.0e4, "Pa", note=_NOTE),
        poisson_ratio=_q(0.49, 0.45, 0.499, "", note=_NOTE),
        friction=_q(0.1, 0.05, 0.3, ""),
        cut_energy=_q(5.0e2, 1.0e2, 2.0e3, "J/m^2", note=_CUT),
        crush_stress=_q(5.0e4, 1.0e4, 3.0e5, "Pa", A, _CRUSH),
        crush_strain=_q(0.4, 0.2, 0.6, "", A, _CRUSH)),
        OpticalParams(base_color=(0.35, 0.08, 0.06), specular_roughness=0.30, specular_ior=1.4,
                      subsurface_weight=0.5, subsurface_color=(0.45, 0.10, 0.08), subsurface_radius=0.002,
                      coat_weight=0.5, coat_roughness=0.10),
        notes="Liver, spleen, kidney: dense and friable."),
    OrganKind.HOLLOW_VISCUS: OrganMaterial(OrganKind.HOLLOW_VISCUS, MechanicalParams(
        density=_q(1000, 900, 1050, "kg/m^3", note=_NOTE + "; wall + content mix"),
        youngs_modulus=_q(2.0e4, 5.0e3, 1.0e5, "Pa", note=_NOTE),
        poisson_ratio=_q(0.45, 0.3, 0.49, "", note=_NOTE),
        friction=_q(0.1, 0.05, 0.3, ""),
        cut_energy=_q(1.0e3, 2.0e2, 5.0e3, "J/m^2", note=_CUT),
        crush_stress=_q(2.0e4, 5.0e3, 1.0e5, "Pa", A, _CRUSH),
        crush_strain=_q(0.6, 0.4, 0.8, "", A, _CRUSH)),
        OpticalParams(base_color=(0.80, 0.55, 0.50), specular_roughness=0.35, specular_ior=1.4,
                      subsurface_weight=0.6, subsurface_color=(0.80, 0.45, 0.40), subsurface_radius=0.003,
                      coat_weight=0.5, coat_roughness=0.15),
        notes="Stomach, bowel, bladder."),
    OrganKind.BLOOD: OrganMaterial(OrganKind.BLOOD, MechanicalParams(
        density=_q(1060, 1050, 1065, "kg/m^3", note=_NOTE),
        youngs_modulus=_q(0, 0, 0, "Pa", note=_LIQUID),
        poisson_ratio=_q(0.5, 0.5, 0.5, "", note="incompressible liquid"),
        friction=_q(0, 0, 0, ""), cut_energy=_q(0, 0, 0, "J/m^2", note=_LIQUID)),
        OpticalParams(base_color=(0.30, 0.01, 0.01), specular_roughness=0.08, specular_ior=1.35,
                      subsurface_weight=0.3, subsurface_color=(0.40, 0.02, 0.02), subsurface_radius=0.001,
                      coat_weight=1.0, coat_roughness=0.03)),
    OrganKind.CSF: OrganMaterial(OrganKind.CSF, MechanicalParams(
        density=_q(1007, 1000, 1010, "kg/m^3", note=_NOTE + "; water-like"),
        youngs_modulus=_q(0, 0, 0, "Pa", note=_LIQUID),
        poisson_ratio=_q(0.5, 0.5, 0.5, "", note="incompressible liquid"),
        friction=_q(0, 0, 0, ""), cut_energy=_q(0, 0, 0, "J/m^2", note=_LIQUID)),
        OpticalParams(base_color=(0.90, 0.92, 0.92), specular_roughness=0.05, specular_ior=1.33,
                      coat_weight=1.0, coat_roughness=0.02)),
}

# What VISCERA stands for in each region with a cavity. ASSUMED: the central frontal path through the abdomen and the
# pelvis meets mostly bowel / bladder (the liver is a deliberate choice of the caller).
ORGAN_BY_REGION: Mapping[BodyRegion, OrganKind] = {
    BodyRegion.HEAD: OrganKind.BRAIN,
    BodyRegion.THORAX: OrganKind.LUNG,
    BodyRegion.ABDOMEN: OrganKind.HOLLOW_VISCUS,
    BodyRegion.PELVIS: OrganKind.HOLLOW_VISCUS,
}


def organ(kind: OrganKind) -> OrganMaterial:
    return ORGANS[kind]


def organ_for(region: Optional[BodyRegion]) -> OrganKind:
    return ORGAN_BY_REGION.get(region, OrganKind.HOLLOW_VISCUS)


def bulk_density_kg_m3(mech: MechanicalParams, thickness_m: float) -> float:
    """Density of a layer as laid out: areal density / thickness for garments, the catalogue density otherwise.

    The catalogue stores the *fibre* density of wool (1300 kg/m^3); a 3 mm coat of 0.35 kg/m^2 is about 117 kg/m^3.
    """
    if mech.areal_density is not None and thickness_m > 0.0:
        return mech.areal_density.value / thickness_m
    return mech.density.value


def organ_table() -> list:
    """JSON-ready dump with the shape of ``catalog.material_table`` (``kind``, ``mechanical``, ``optical_openpbr``)."""
    out = []
    for kind, m in ORGANS.items():
        mech = {}
        for field_name in m.mechanical.__dataclass_fields__:
            q = getattr(m.mechanical, field_name)
            if q is not None:
                mech[field_name] = {"value": q.value, "range": [q.low, q.high], "unit": q.unit,
                                    "provenance": q.provenance.value, "note": q.note}
        opt = None
        if m.optical is not None:
            opt = {k: getattr(m.optical, k) for k in m.optical.__dataclass_fields__ if k != "provenance"}
            opt["provenance"] = m.optical.provenance.value
        out.append({"kind": kind.value, "mechanical": mech, "optical_openpbr": opt, "notes": m.notes})
    return out
