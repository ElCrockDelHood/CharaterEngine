"""Structured licence terms of an asset and the licence gate (Decision 90, pure Python).

Free licence text lets a person read the licence; it does not let code keep a non-commercial asset out of a commercial
build. Every manifest therefore carries ``licence_terms``: a licence id from :data:`KNOWN_LICENCES` (SPDX where one
exists) and the flags that matter for shipping. The validator checks that the flags agree with the id, so a CC BY-NC
asset cannot claim commercial use.

The gate (:func:`licence_gate`), owner's choice (2026-12-03, "bloquear licencias NC"):

* **game / commercial builds:** an asset without commercial use, or for internal use only, is **blocked**;
* **Blender work:** the same asset only gets a **warning** (studying or measuring it is allowed, shipping it is not);
* every asset that needs attribution is listed with its exact text, for ``NOTICE``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping, Optional, Tuple

TARGETS: Tuple[str, ...] = ("game", "commercial", "blender")
BLOCKING_TARGETS: Tuple[str, ...] = ("game", "commercial")


@dataclass(frozen=True)
class LicenceKind:
    """What a licence id implies. ``None`` = the manifest states it (the licence does not fix it)."""
    commercial_use: Optional[bool]
    attribution_required: Optional[bool]
    share_alike: Optional[bool]
    internal_only: Optional[bool] = False


# Closed list; add an id (with what it implies) when an asset under a new licence enters.
KNOWN_LICENCES: Mapping[str, LicenceKind] = {
    "CC0-1.0": LicenceKind(True, False, False),
    "CC-BY-4.0": LicenceKind(True, True, False),
    "CC-BY-SA-4.0": LicenceKind(True, True, True),
    "CC-BY-SA-2.1-JP": LicenceKind(True, True, True),
    "CC-BY-NC-4.0": LicenceKind(False, True, False),
    "CC-BY-NC-SA-4.0": LicenceKind(False, True, True),
    "MIT": LicenceKind(True, True, False),
    "project-generated": LicenceKind(True, False, False),        # made by this project (no third-party geometry)
    "proprietary-internal": LicenceKind(False, None, None, True),  # may be studied, never shipped
}
FLAGS: Tuple[str, ...] = ("commercial_use", "attribution_required", "share_alike", "internal_only")


@dataclass(frozen=True)
class LicenceTerms:
    id: str
    commercial_use: bool
    attribution_required: bool
    share_alike: bool
    internal_only: bool
    attribution_text: str = ""

    @property
    def shippable(self) -> bool:
        return self.commercial_use and not self.internal_only


def terms_issues(raw) -> Tuple[Tuple[str, str, str], ...]:
    """(code, path, message) for a ``licence_terms`` object; empty when it is valid."""
    out = []
    if not isinstance(raw, Mapping):
        return (("bad_licence_terms", "licence_terms", "object with id and flags"),)
    lid = raw.get("id")
    kind = KNOWN_LICENCES.get(lid) if isinstance(lid, str) else None
    if kind is None:
        out.append(("unknown_licence", "licence_terms.id",
                    f"one of {sorted(KNOWN_LICENCES)} (add a new id with what it implies when an asset needs it)"))
    for flag in FLAGS:
        value = raw.get(flag)
        if not isinstance(value, bool):
            out.append(("bad_licence_terms", f"licence_terms.{flag}", "true or false"))
        elif kind is not None and getattr(kind, flag) is not None and getattr(kind, flag) != value:
            out.append(("licence_flags_mismatch", f"licence_terms.{flag}",
                        f"{lid} means {flag} = {str(getattr(kind, flag)).lower()}"))
    if raw.get("internal_only") is True and raw.get("commercial_use") is True:
        out.append(("licence_flags_mismatch", "licence_terms.commercial_use", "an internal-only asset is not commercial"))
    if raw.get("attribution_required") is True:
        text = raw.get("attribution_text")
        if not isinstance(text, str) or len(text.strip()) < 5:
            out.append(("attribution_not_read", "licence_terms.attribution_text",
                        "the exact attribution text the licensor asks for"))
    unknown = set(raw) - set(FLAGS) - {"id", "attribution_text"}
    if unknown:
        out.append(("unknown_field", "licence_terms", f"unknown keys {sorted(unknown)}"))
    return tuple(out)


def parse_terms(raw: Mapping) -> LicenceTerms:
    """Terms of a manifest that passed :func:`terms_issues`."""
    return LicenceTerms(raw["id"], raw["commercial_use"], raw["attribution_required"], raw["share_alike"],
                        raw["internal_only"], raw.get("attribution_text", ""))


@dataclass(frozen=True)
class GateResult:
    target: str
    blocked: Tuple[Tuple[str, str], ...]      # (asset_id, reason)
    warnings: Tuple[Tuple[str, str], ...]
    attributions: Tuple[Tuple[str, str], ...]  # (asset_id, exact text) for NOTICE

    @property
    def ok(self) -> bool:
        return not self.blocked


def licence_gate(assets: Iterable[Tuple[str, LicenceTerms]], target: str) -> GateResult:
    """Which assets may go into ``target`` ("game", "commercial" or "blender")."""
    if target not in TARGETS:
        raise ValueError(f"target must be one of {TARGETS}")
    blocked, warnings, attributions = [], [], []
    for asset_id, terms in assets:
        if not terms.shippable:
            reason = "internal use only" if terms.internal_only else f"{terms.id}: no commercial use"
            (blocked if target in BLOCKING_TARGETS else warnings).append((asset_id, reason))
        if terms.share_alike and target in BLOCKING_TARGETS:
            warnings.append((asset_id, f"{terms.id}: share-alike, derived assets carry the same licence"))
        if terms.attribution_required:
            attributions.append((asset_id, terms.attribution_text))
    return GateResult(target, tuple(blocked), tuple(warnings), tuple(attributions))
