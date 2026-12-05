"""Credits shown first at start-up (Decision 97, owner 2026-12-05: "todo lo que usemos que tenga su respectivo
credito durante 5 segundos contados y luego que se pueda continuar, siempre en la primera plana del ingreso").

The list is one registry, :data:`CREDITS`, checked against ``NOTICE`` and the Decision 90 manifests by
``tests/unit/test_credits.py`` so it cannot drift:

* every numbered NOTICE section has a credit (its ``notice`` number);
* every manifest that requires attribution has its exact ``licence_terms.attribution_text`` on screen (added here by
  :func:`build`, never retyped);
* every credit says what was used and under which terms.

``scripts/build_credits.py`` writes the screen data to ``runtime/godot/credits/credits.json``.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Dict, Iterable, List, Mapping, Optional, Tuple

SECONDS = 5        # owner: shown 5 seconds with a countdown, then the player may continue


@dataclass(frozen=True)
class Credit:
    id: str
    title: str
    lines: Tuple[str, ...]          # what is shown, verbatim attribution first when one is required
    licence: str
    used_for: str
    notice: Optional[int] = None    # NOTICE section number, when the credit comes from one


CREDITS: Tuple[Credit, ...] = (
    Credit("bodyparts3d", "BodyParts3D",
           ("BodyParts3D, © The Database Center for Life Science licensed under CC Attribution 4.0 International",
            "Mitsuhashi N, Fujieda K, Tamura T, Kawamoto S, Takagi T, Okubo K (2008). Nucleic Acids Res."),
           "CC BY 4.0", "coordenadas del esqueleto medidas sobre sus mallas (adaptado)", notice=1),
    Credit("ict_facekit", "ICT-FaceKit (ICT Face Model Light)",
           ("https://github.com/USC-ICT/ICT-FaceKit",),
           "MIT", "cabezas y formas de expresión (adaptado)", notice=6),
    Credit("mediapipe", "MediaPipe Face Landmarker",
           ("Copyright The MediaPipe Authors (Google)", "https://github.com/google-ai-edge/mediapipe"),
           "Apache License 2.0", "captura facial: nombres de las formas y modelo de captura", notice=6),
    Credit("ansur_ii", "ANSUR II, 2012 Anthropometric Survey of U.S. Army Personnel",
           ("Gordon C.C. et al. (2015). U.S. Army Natick Soldier RD&E Center, NATICK/TR-15/007",
            "Cleared for unlimited public release. El Ejército de EE. UU. no avala este proyecto."),
           "publicación libre", "proporciones del cuerpo y de la cabeza", notice=2),
    Credit("busscher_2010", "Busscher et al. 2010",
           ("Busscher I. et al. (2010). Eur Spine J 19:1104",),
           "CC BY-NC (solo citado)", "contraste en una auditoría; ningún valor tomado", notice=3),
    Credit("published", "Fuentes publicadas",
           ("Drillis R., Contini R. (1966). Body Segment Parameters. NYU Technical Report 1166.03",
            "Trotter M., Gleser G.C. (1952); Trotter M. (1970). Stature from long bones",
            "Wu G. et al. (2002, 2005). ISB recommendations on joint coordinate systems. J Biomech",
            "Glocker M.L. et al. (2009). Baby schema in infant faces. Ethology 115:257-263",
            "Posselt U.; Abushouk S. et al. (2025), Open Dent J (CC BY 4.0)"),
           "citadas", "proporciones, convenciones y direcciones del estilizado", notice=4),
    Credit("outside", "Referencias usadas fuera del juego",
           ("human-atlas (MIT / CC BY 4.0); Quaternius Universal Animation Library (CC0)",
            "Manuales de judo y Anatomía Clínica (Pró), consultados, nunca copiados"),
           "varias", "ayudas de trabajo y clips de prueba; nada se distribuye", notice=5),
    Credit("godot", "Godot Engine",
           ("Copyright (c) 2014-present Godot Engine contributors; (c) 2007-2014 Juan Linietsky, Ariel Manzur",
            "https://godotengine.org/license"),
           "MIT", "motor del juego", notice=7),
    Credit("blender", "Blender",
           ("Blender Foundation, https://www.blender.org",),
           "GPL (herramienta; no se distribuye)", "línea de producción: modelado, rigging, render", notice=7),
    Credit("reaper", "REAPER 7.78",
           ("Cockos Incorporated, https://www.reaper.fm",
            "ReaPlugs (Cockos): ReaEQ, ReaComp, ReaGate, ReaFir, ReaVerb, ReaVerbate, ReaVoice, ReaTune"),
           "EULA comercial (herramienta; no se distribuye)", "producción musical y de sonido", notice=8),
    Credit("audio_plugins", "Plugins de audio",
           ("Liteon/deesser JSFX, (C) 2009 Lubomir I. Ivanov, GPL",
            "sstillwell/4x4 EQ JSFX, Stillwell",
            "AudioRealism ADM1x 1.6.0 (caja de ritmos)",
            "iZotope RX 12: Repair Assistant, Music Rebalance, Spectral De-noise, De-reverb, De-hum, "
            "Voice De-noise, Dialogue Isolate"),
           "GPL / licencias comerciales (herramientas; no se distribuyen)", "producción musical y de sonido",
           notice=8),
)

#: Audio tools found in the owner's REAPER (read-only inspection, 2026-12-05). ``scripts/scan_reaper.py --check`` fails
#: when REAPER reports an FX not in this list, so a new plugin cannot go uncredited.
AUDIO_TOOLS: Tuple[str, ...] = (
    "ReaEQ", "ReaComp", "ReaGate", "ReaFir", "ReaVerb", "ReaVerbate", "ReaVoice", "ReaTune",
    "Liteon/deesser", "sstillwell/4x4", "ADM1x", "RX 12 Repair Assistant", "RX 12 Music Rebalance",
    "RX 12 Spectral De-noise", "RX 12 De-reverb", "RX 12 De-hum", "RX 12 Voice De-noise", "RX 12 Dialogue Isolate",
)


def build(manifests: Iterable[Mapping]) -> Dict[str, object]:
    """Screen data: the registry plus, for every manifest that requires attribution, its exact attribution text on
    the credit of the same source (matched by ``origin_url``) or as its own credit."""
    credits: List[Dict[str, object]] = [asdict(c) for c in CREDITS]
    for c in credits:
        c["lines"] = list(c["lines"])
    by_url = {"github.com/USC-ICT/ICT-FaceKit": "ict_facekit", "dbarchive.biosciencedbc.jp": "bodyparts3d"}
    for m in sorted(manifests, key=lambda m: m.get("asset_id", "")):
        terms = m.get("licence_terms") or {}
        text = terms.get("attribution_text")
        if not terms.get("attribution_required") or not text:
            continue
        target = next((cid for key, cid in by_url.items() if key in str(m.get("origin_url", ""))), None)
        entry = next((c for c in credits if c["id"] == target), None)
        if entry is None:
            entry = {"id": f"asset_{m['asset_id']}", "title": m["asset_id"], "lines": [], "licence": terms.get("id"),
                     "used_for": "asset", "notice": None}
            credits.append(entry)
        if text not in entry["lines"]:
            entry["lines"].insert(0, text)
    return {"seconds": SECONDS, "title": "Créditos", "continue_label": "Continuar",
            "countdown_label": "Continuar en {s}…", "credits": credits}


def required_texts(manifests: Iterable[Mapping]) -> List[str]:
    return sorted({(m.get("licence_terms") or {}).get("attribution_text") for m in manifests
                   if (m.get("licence_terms") or {}).get("attribution_required")} - {None})
