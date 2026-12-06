"""Deliverable 1 reaction library: attack clip x defender stance x spacing -> contact -> wound -> reaction.

    blender -b --factory-startup --python runtime/blender/ce_reaction_library.py -- \
        --lib "C:/DEV/Proyectos/CharacterEngine/assets/descargas/quaternius_ual1/.../UAL1_Standard.glb" \
        --lib "C:/DEV/Proyectos/CharacterEngine/assets/descargas/quaternius_ual2/.../UAL2_Standard.glb"

Builds the two D1-2 fighters (``ce_fight_mockup.py``), then for every attack clip and defender stance found
in the given glTF animation libraries and every spacing, scans the attack at 4 subframes per frame (schema 6, Decision 56):
signed distance from the attacker's PLACEHOLDER sabre to the defender's collision capsules (negative = penetration). The first
contact becomes a wound (domain ``blade_contact_to_wound`` + ``assess_wound``, layer 1) and the wound picks a
reaction clip (domain ``reaction_for``, ASSUMED). Writes a JSON document Godot reads, renders one Workbench
sample per contacting (attack, stance) pair and logs one line per entry.

Not physics: the defender plays its stance clip up to the first contact and then its reaction clip (schema 2,
pose switch without blending); it does not react to the attack before contact. A stance shorter than the attack
holds its last pose. Spacing, envelope radii and the sabre are ESTIMATE / PLACEHOLDER; no energy.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import bpy  # type: ignore
from mathutils import Vector  # type: ignore

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ce_fight_mockup as mock  # noqa: E402

ROOT = mock.ROOT
ATTACKS = ("Sword_Attack", "Sword_Regular_A", "Sword_Regular_B", "Sword_Regular_C", "Sword_Regular_Combo",
           "Sword_Heavy_Combo", "Sword_Dash")
STANCES = ("Sword_Idle", "Sword_Block")
CLEAR_WIELDER = True             # turn the wrist so a fighter's own blade never enters its body (ce_weapon_clearance)
WIELDER_CLEARANCE: dict = {}     # "fighter:clip" -> wrist-fix record, written into the document
BUILD = None                     # the registered add-on build module, set by main()


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def clip_sources(libs):
    """clip short name -> library file, from the clip names inside each glTF (no scene changes)."""
    found = {}
    for lib in libs:
        before = set(bpy.data.actions)
        bpy.ops.import_scene.gltf(filepath=str(lib))
        for act in set(bpy.data.actions) - before:
            short = act.name.rsplit("_Armature", 1)[0]
            found.setdefault(short, lib)
        for obj in [o for o in bpy.data.objects if o.get("ce_role") is None and o.type in ("ARMATURE", "MESH")
                    and not o.name.startswith("CE_")]:
            bpy.data.objects.remove(obj, do_unlink=True)
        for act in set(bpy.data.actions) - before:
            bpy.data.actions.remove(act)
    return found


def play(props, fighter, lib: Path, clip: str):
    """Retarget ``clip`` from ``lib`` onto ``fighter`` (removes the previous source rig)."""
    for o in list(bpy.data.objects):
        if o.get("ce_role") == "mocap_source" and o.get("ce_character") == fighter.name:
            bpy.data.objects.remove(o, do_unlink=True)
    props.armature_name, props.bone_map, props.bvh_path, props.mocap_action = (
        fighter.name, "quaternius_ual", str(lib), clip)
    assert bpy.ops.character_engine.import_mocap() == {"FINISHED"}, clip
    if CLEAR_WIELDER and BUILD is not None:
        import ce_weapon_clearance  # lazy: it imports this module

        rec = ce_weapon_clearance.clear_wielder(BUILD, bpy.context.scene, fighter)
        if rec is not None:
            WIELDER_CLEARANCE[f"{fighter.name}:{clip}"] = rec
            if rec["frames_before"]:
                print(f"[reactions] wrist fix {fighter.name} {clip}: {rec['frames_before']} frames blade in own body "
                      f"(deepest {-rec['deepest_before_m'] * 100:.1f} cm) -> {rec['frames_after']}, "
                      f"max turn {rec['max_angle_deg']:.0f} deg", flush=True)
    act = fighter.animation_data.action
    return int(act.frame_range[0]), int(act.frame_range[1]), act.name


RENDER_AFTER_FRAMES = 8          # second sample render, this many frames into the reaction


def render_sample(scene, path: Path, distance: float) -> None:
    camera_for(distance)
    # each clip import can switch the scene back to EEVEE (black without lights)
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light, scene.display.shading.color_type = "STUDIO", "MATERIAL"
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def play_back_stance(*fighters) -> None:
    """Undo the reaction set-up: drop the NLA tracks and put each fighter's base action back."""
    for fighter in fighters:
        ad = fighter.animation_data
        if not ad.nla_tracks:
            continue                       # nothing was layered on this fighter
        for t in list(ad.nla_tracks):
            ad.nla_tracks.remove(t)
        ad.action = bpy.data.actions[fighter["ce_base_action"]]
    for o in list(bpy.data.objects):
        if o.get("ce_role") == "wound":
            bpy.data.objects.remove(o, do_unlink=True)


def layer_reaction(props, sources, fighter, clip: str, start: int, blend_in: int):
    """Base action (held) underneath, ``clip`` retargeted onto ``fighter`` on top from ``start``.

    Returns (reaction action name, reaction length in frames). ``blend_in`` frames of NLA blend (ASSUMED).
    """
    base = fighter.animation_data.action
    base.use_fake_user = True
    fighter["ce_base_action"] = base.name
    _, _, react_name = play(props, fighter, sources[clip], clip)
    react = fighter.animation_data.action
    react.use_fake_user = True
    ad = fighter.animation_data
    ad.action = None
    base_strip = ad.nla_tracks.new().strips.new("base", int(base.frame_range[0]), base)
    base_strip.extrapolation = "HOLD"
    react_strip = ad.nla_tracks.new().strips.new("reaction", start, react)
    react_strip.extrapolation = "HOLD_FORWARD"
    react_strip.use_auto_blend = False
    react_strip.blend_in = float(blend_in)
    return react_name, int(react.frame_range[1] - react.frame_range[0])


def reaction_playback(build, props, sources, scene, attacker, defender, first, hit_point, wound, clip: str,
                      attack_end: int, renders: Path, render_tag, distance: float, blend_in: int,
                      attacker_reaction: bool, defender_stance: str) -> dict:
    """Defender plays ``clip`` from the frame after the first contact; re-measure until every clip ends.

    NLA per fighter: base strip (held) underneath, reaction strip on top from contact + 1 with ``blend_in``
    frames (ASSUMED). With ``attacker_reaction`` the attacker switches to its recovery clip the same way.
    The wound point is carried by the wounded bone from the contact pose.
    """
    from character_engine.domain.gameplay.reaction_library import attacker_reaction_for, blend_in_for
    f_contact = first["frame"]
    d_blend = blend_in_for(clip)                 # defender: per-clip table (ASSUMED); attacker: ``blend_in``
    react_name, react_len = layer_reaction(props, sources, defender, clip, f_contact + 1, d_blend)
    att = None
    end = max(attack_end, f_contact + 1 + react_len)
    if attacker_reaction:
        a_clip, a_rule = attacker_reaction_for(defender_stance, wound_region(wound))
        a_name, a_len = layer_reaction(props, sources, attacker, a_clip, f_contact + 1, blend_in)
        att = {"clip": a_clip, "clip_action": a_name, "rule": a_rule, "starts_frame": f_contact + 1,
               "blend_in_frames": blend_in, "provenance": "ASSUMED"}
        end = max(end, f_contact + 1 + a_len)

    t = first["time"]                            # the hit point was sampled at this subframe (Decision 56)
    scene.frame_set(int(math.floor(t)), subframe=t - math.floor(t))
    bpy.context.view_layer.update()
    pb = defender.pose.bones[first["bone"]]
    local = (defender.matrix_world @ pb.matrix).inverted() @ hit_point
    build.apply_wound(bpy.context, defender, hit_point, wound.wound_type.value, wound.depth_m, wound.width_m, None,
                      wound.bone_hit, provenance=wound.provenance)
    if render_tag:
        render_sample(scene, renders / f"{render_tag}_f{f_contact:03d}_contact.png", distance)

    frames, signed, consistent = [], [], 0
    for fr in range(f_contact, end + 1):
        scene.frame_set(fr)
        bpy.context.view_layer.update()
        gap, _, _ = mock.closest_sabre_contact(attacker, defender)
        frames.append(fr)
        signed.append(round(gap, 4))
        carried = (defender.matrix_world @ pb.matrix) @ local
        nearest, _ = build.nearest_canonical_bone(defender, carried, posed=True)
        consistent += nearest == first["bone"]
        if render_tag and fr == f_contact + RENDER_AFTER_FRAMES:
            render_sample(scene, renders / f"{render_tag}_f{fr:03d}_reaction.png", distance)
    after = signed[1:]
    separated = next((f for f, g in zip(frames[1:], after) if g > 0.0), None)
    return {
        "start_frame": f_contact, "clip": clip, "clip_action": react_name, "reaction_starts_frame": f_contact + 1,
        "blend_in_frames": d_blend, "frames": frames, "signed_distance_m": signed, "separated_at_frame": separated,
        "max_penetration_after_m": round(max([0.0] + [-g for g in after]), 4),
        "penetrating_at_end": signed[-1] <= 0.0,
        "wound_bone_consistent_ratio": round(consistent / len(frames), 4),
        "provenance": "ASSUMED",
        "attacker_reaction": att,
        "note": f"NLA blend-in {d_blend} frames (defender, per clip), {blend_in} (attacker); "
                + ("attacker switches to its recovery clip" if att else "attacker keeps playing its clip unchanged"),
    }


def blade_line(fighter):
    """(base, tip) of the fighter's PLACEHOLDER sabre centre line (box: 4 base + 4 tip vertices)."""
    v = mock.world_verts(bpy.data.objects[f"{fighter.name}_Sabre_PLACEHOLDER"])
    return sum(v[:4], Vector()) / 4, sum(v[4:], Vector()) / 4


def blade_to_blade(attacker, defender):
    """Distance between the two blade centre lines and the midpoint of the closest pair (domain geometry)."""
    from character_engine.domain.gameplay.reaction_library import segment_distance
    a0, a1 = blade_line(attacker)
    d0, d1 = blade_line(defender)
    return segment_distance(tuple(a0), tuple(a1), tuple(d0), tuple(d1))


def parry_playback(props, sources, scene, attacker, defender, f_parry: int, attack_end: int, renders: Path,
                   render_tag, distance: float, blend_in: int, defender_stance: str) -> dict:
    """After a parry the attacker switches to the recoil clip (contact + 1, blend-in); the defender keeps its
    stance. Re-measures the body distance to see whether the blade still reaches the body (ASSUMED reaction)."""
    from character_engine.domain.gameplay.reaction_library import parry_reaction_for
    clip, rule = parry_reaction_for(defender_stance)
    name, length = layer_reaction(props, sources, attacker, clip, f_parry + 1, blend_in)
    if render_tag:
        scene.frame_set(f_parry)
        render_sample(scene, renders / f"{render_tag}_f{f_parry:03d}_parry.png", distance)
    frames, signed = [], []
    for fr in range(f_parry, max(attack_end, f_parry + 1 + length) + 1):
        scene.frame_set(fr)
        bpy.context.view_layer.update()
        gap, _, _ = mock.closest_sabre_contact(attacker, defender)
        frames.append(fr)
        signed.append(round(gap, 4))
        if render_tag and fr == f_parry + RENDER_AFTER_FRAMES:
            render_sample(scene, renders / f"{render_tag}_f{fr:03d}_recoil.png", distance)
    return {"start_frame": f_parry, "attacker_clip": clip, "attacker_action": name, "rule": rule,
            "starts_frame": f_parry + 1, "blend_in_frames": blend_in, "frames": frames, "signed_distance_m": signed,
            "body_reached_after_parry": any(s <= 0.0 for s in signed[1:]), "provenance": "ASSUMED",
            "note": "defender keeps its stance; the attacker recoils"}


def wound_region(wound) -> str:
    from character_engine.domain.trauma import assess_wound
    return assess_wound(wound).region.value


def camera_for(distance: float):
    cam = bpy.data.objects.get("LibCam") or bpy.data.objects.new("LibCam", bpy.data.cameras.new("LibCam"))
    if cam.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(cam)
    cam.data.lens = 35.0
    cam.location = (4.6, -distance / 2 - 1.2, 1.4)
    cam.rotation_euler = (Vector((-0.4, -distance / 2, 0.95)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam
    return cam


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--lib", type=Path, action="append", required=True, help="glTF animation library (repeatable)")
    ap.add_argument("--distances", default="0.9,1.2,1.6", help="fighter spacings in metres (ESTIMATE)")
    ap.add_argument("--attacks", default=",".join(ATTACKS))
    ap.add_argument("--stances", default=",".join(STANCES))
    ap.add_argument("--out", type=Path, default=ROOT / "builds" / "reactions" / "reaction_library_d1.json")
    ap.add_argument("--godot", type=Path,
                    default=ROOT / "runtime" / "godot" / "addons" / "character_engine" / "data"
                    / "reaction_library_d1.json")
    ap.add_argument("--renders", type=Path, default=ROOT / "builds" / "renders" / "reactions")
    ap.add_argument("--save", type=Path, default=None, help="optional .blend of the final scene (inspection)")
    ap.add_argument("--blend-in", type=int, default=4, help="NLA blend-in frames of the attacker reactions (ASSUMED; defender: per clip)")
    ap.add_argument("--no-attacker-reaction", action="store_true", help="attacker keeps playing its clip after a hit")
    ap.add_argument("--no-wrist-fix", action="store_true",
                    help="play the clips as retargeted, even where a fighter's own blade enters its body")
    a = ap.parse_args(argv)
    global CLEAR_WIELDER, BUILD
    CLEAR_WIELDER = not a.no_wrist_fix

    from character_engine.domain.gameplay.reaction_library import (
        SCHEMA_VERSION,
        SUBSTEPS,
        contact_frame,
        cut_depth_limit,
        deepest_penetration,
        entry_sha256,
        first_event,
        is_graze,
        parry_frames,
        reaction_for,
        sample_times,
        summary,
        validate_library,
        wound_depth,
    )
    from character_engine.domain.trauma import assess_wound, blade_contact_to_wound

    bpy.ops.wm.read_factory_settings(use_empty=True)
    build = BUILD = mock.load_addon()
    scene = bpy.context.scene
    props = scene.character_engine
    sources = clip_sources(a.lib)
    attacks = [c for c in a.attacks.split(",") if c in sources]
    stances = [c for c in a.stances.split(",") if c in sources]
    missing = [c for c in a.attacks.split(",") + a.stances.split(",") if c not in sources]
    print(f"[reactions] attacks {attacks} stances {stances} missing {missing}", flush=True)
    distances = [float(x) for x in a.distances.split(",")]

    defender = mock.make_fighter(props, build, "CE_Fighter_A", sources[stances[0]], stances[0])
    attacker = mock.make_fighter(props, build, "CE_Fighter_B", sources[attacks[0]], attacks[0])
    attacker.rotation_euler = (0.0, 0.0, math.pi)
    from character_engine.domain.rigging import COLLISION_SEGMENTS, block_placements
    segments = {p.name: p for p in block_placements(
        {n: (tuple(h), tuple(t)) for n, (h, t) in build.bone_points(defender).items()},
        float(defender.get("ce_stature_m", 1.80)), segments=COLLISION_SEGMENTS)}
    bpy.ops.mesh.primitive_plane_add(size=12.0)
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light, scene.display.shading.color_type = "STUDIO", "MATERIAL"
    scene.render.resolution_x, scene.render.resolution_y = 960, 540
    a.renders.mkdir(parents=True, exist_ok=True)

    entries = []
    for stance in stances:
        play(props, defender, sources[stance], stance)
        for attack in attacks:
            f0, f1, act_name = play(props, attacker, sources[attack], attack)
            rendered = False
            for d in distances:
                attacker.location = (0.0, -d, 0.0)
                frames, signed, blade, approach, forward, first, parry_at, prev_tip = [], [], [], [], [], None, {}, None
                toward = (defender.location - attacker.location)
                toward.z = 0.0
                toward.normalize()
                for fr in sample_times(f0, f1, SUBSTEPS):          # subframes (Decision 56)
                    scene.frame_set(int(math.floor(fr)), subframe=fr - math.floor(fr))
                    bpy.context.view_layer.update()
                    gap, seg, point = mock.closest_sabre_contact(attacker, defender)
                    bd, mid = blade_to_blade(attacker, defender)
                    frames.append(fr)
                    signed.append(round(gap, 4))
                    blade.append(round(bd, 4))
                    base, tip = blade_line(attacker)
                    approach.append(round((tip - prev_tip).dot(toward), 4) if prev_tip is not None else 0.0)
                    flat = tip - base
                    flat.z = 0.0
                    forward.append(round(flat.normalized().dot(toward), 4) if flat.length > 1e-9 else 0.0)
                    prev_tip = tip.copy()
                    if first is None and gap <= 0.0:
                        bone, _ = build.nearest_canonical_bone(defender, point, posed=True)
                        first = {"time": fr, "frame": contact_frame(fr), "segment": seg, "bone": bone,
                                 "penetration_m": None, "penetration_at_contact_m": round(-gap, 4),
                                 "cut_depth_limit_m": None,
                                 "entry_point": [round(c, 4) for c in point]}
                        hit_point = point
                    parry_at.setdefault(fr, [round(c, 4) for c in mid])
                event, event_frame = first_event(frames, signed, blade, approach, forward)
                if first:
                    first["penetration_m"] = round(deepest_penetration(frames, signed, first["time"]), 4)
                    first["cut_depth_limit_m"] = cut_depth_limit(segments[first["segment"]],
                                                                 build.SABRE_PLACEHOLDER_WIDTH_M)
                _, filtered = parry_frames(frames, blade, approach, forward)
                first_parry = parry_play = None
                if event != "body_hit":
                    first = None                         # a parry came first, or nothing happened
                if event == "parry":
                    first_parry = {"time": event_frame, "frame": contact_frame(event_frame),
                                   "blade_distance_m": blade[frames.index(event_frame)], "point": parry_at[event_frame]}
                    render_tag = None if rendered else f"{attack}__vs__{stance}__{d:.1f}m"
                    parry_play = parry_playback(props, sources, scene, attacker, defender, first_parry["frame"], f1,
                                                a.renders, render_tag, d, a.blend_in, stance)
                    rendered = rendered or render_tag is not None
                    play_back_stance(defender, attacker)
                wound = reaction = playback = None
                if first:
                    w = blade_contact_to_wound(first["bone"], wound_depth(first), build.SABRE_PLACEHOLDER_WIDTH_M)
                    asm = assess_wound(w)
                    wound = {"type": w.wound_type.value, "bone": w.bone_hit, "region": asm.region.value,
                             "depth_m": w.depth_m, "width_m": w.width_m,
                             "layers_breached": [x.value for x in asm.layers_breached],
                             "severity": asm.severity.value, "lethality": asm.lethality,
                             "bleeding_rate": asm.bleeding_rate, "fracture": asm.fracture,
                             "incapacitating": asm.incapacitating, "provenance": asm.provenance.value}
                if first and is_graze(wound["layers_breached"]):
                    event = "graze"                      # skin and fat only: no reaction clip (Decision 84)
                elif first:
                    clip, rule = reaction_for(wound["region"], wound["severity"], wound["lethality"],
                                              wound["incapacitating"])
                    reaction = {"clip": clip, "rule": rule, "provenance": "ASSUMED",
                                "note": "placeholder for a baked L2/L3 manifestation (Decisions 44-45)"}
                    render_tag = None if rendered else f"{attack}__vs__{stance}__{d:.1f}m"
                    playback = reaction_playback(build, props, sources, scene, attacker, defender, first, hit_point,
                                                 w, clip, f1, a.renders, render_tag, d, a.blend_in,
                                                 not a.no_attacker_reaction, stance)
                    rendered = rendered or render_tag is not None
                    play_back_stance(defender, attacker)
                entry = {
                    "id": f"{attack}__vs__{stance}__{d:.1f}m", "attack_clip": attack, "attack_action": act_name,
                    "defender_stance": stance, "distance_m": d, "distance_provenance": "ESTIMATE",
                    "substeps": SUBSTEPS, "frames": frames, "signed_distance_m": signed, "blade_distance_m": blade,
                    "blade_approach_m": approach, "blade_forward": forward, "filtered_parry_frames": filtered,
                    "min_distance_m": min(signed), "event": event,
                    "first_contact": first, "first_parry": first_parry, "wound": wound, "reaction": reaction,
                    "reaction_playback": playback, "parry_playback": parry_play,
                    "energy_j": None, "energy_basis": "UNKNOWN - no cited cutting-energy model; incision assessed "
                                                      "from depth and width only",
                    "seed": None, "determinism": "no randomness: fixed clips, frames, spacing and geometry",
                    "sabre": "PLACEHOLDER 0.90 x 0.035 m on SOCKET-hand_grip.R (Decision 48)",
                    "provenance": "estimate",
                }
                entry["sha256"] = entry_sha256(entry)
                entries.append(entry)
                after = (f", after: separated {playback['separated_at_frame']}, max pen "
                         f"{playback['max_penetration_after_m']}, at end {playback['penetrating_at_end']}, wound-bone "
                         f"{playback['wound_bone_consistent_ratio']}") if playback else ""
                if parry_play:
                    after = (f", parry f{first_parry['frame']} blade {first_parry['blade_distance_m']} m, body reached "
                             f"after: {parry_play['body_reached_after_parry']}")
                if filtered:
                    after += f", filtered parry frames {filtered}"
                print(f"[reactions] {entry['id']}: event {event}, min body {entry['min_distance_m']} m, "
                      f"min blade {min(blade)} m, contact {first['time'] if first else None}, "
                      f"reaction {reaction['clip'] if reaction else None}{after}, sha256 {entry['sha256'][:12]}",
                      flush=True)

    doc = {
        "schema_version": SCHEMA_VERSION,
        "library": "D1 reaction library (Granaderos fight mock-up)",
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "generated_by": "runtime/blender/ce_reaction_library.py (Blender " + bpy.app.version_string + ")",
        "bone_map": "quaternius_ual",
        "sources": [{"file": p.name, "sha256": file_sha256(p), "licence": "CC0 1.0 (Quaternius)"}
                    for p in a.lib],
        "rule": "graze (ASSUMED, Decision 84): a wound in skin and fat only plays no reaction. "
                "reaction_for (ASSUMED): lethal -> Death01; head/neck -> Hit_Head; incapacitating leg -> "
                "Hit_Knockback (fall); severe -> Hit_Knockback; else Hit_Chest. Parry (blade-to-blade distance <= "
                "PLACEHOLDER blade width before any body contact, in the strike phase: tip approaching the defender and blade pointing at it) -> "
                "attacker Hit_Chest recoil, no wound. Defender blend-in per clip: Death01 2, Hit_Knockback 2, "
                "Hit_Head 4, Hit_Chest 6 frames",
        "settings": {"attacker_blend_in_frames": a.blend_in, "defender_blend_in": "per clip (BLEND_IN_FRAMES)", "attacker_reaction": not a.no_attacker_reaction,
                     "provenance": "ASSUMED"},
        "limitations": ["defender reacts only after the first contact (no anticipation)",
                        "reactions start the frame after contact; NLA blend-in per clip (ASSUMED table)",
                        "wound depth capped by the A09 cut model with the PLACEHOLDER sabre (0.6 kg, 10 m/s, 30 J) "
                        "struck square to the segment: an upper bound (Decision 88)",
                        "scan at 4 subframes per frame; wound depth = deepest penetration sampled until the reaction "
                        "starts, the blade meeting no resistance (ASSUMED upper bound, Decision 56)",
                        "strike-phase filter uses only signs (ASSUMED): tip motion towards the defender and blade direction "
                        "along the facing axis; a cut moving sideways at the moment of contact may be filtered",
                        "parry = blade centre lines within the PLACEHOLDER blade width; the defender plays no "
                        "parry clip and only the attacker recoils (no blocked-hit clip in the CC0 libraries)",
                        "no dedicated fall/stagger clips: Hit_Knockback stands in for a fall, Hit_Chest for a stagger",
                        "attacker reaction is one recovery clip for every hit (ASSUMED)",
                        "stance shorter than the attack holds its last pose",
                        "contact measured against block-dummy capsules (envelope radii ESTIMATE)",
                        "PLACEHOLDER sabre; no energy model"],
        "wielder_clearance": {
            "enabled": CLEAR_WIELDER,
            "rule": "after each retarget the wrist (CAPITATE_R pivot, carpals together) turns by the smallest angle, "
                    "one axis per episode, 4-frame ramps, so the blade stays out of its own wielder; the first "
                    "PLACEHOLDER 0.10 m of the sabre is grip and may rest on the gripping forearm",
            "provenance": "PLACEHOLDER limits (1 deg steps, max 45 deg)",
            "clips": WIELDER_CLEARANCE,
        },
        "entries": entries,
    }
    problems = validate_library(doc)
    if problems:
        print(f"[reactions] INVALID {problems[:5]}", flush=True)
        return 1
    for path in (a.out, a.godot):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(doc, indent=1, sort_keys=False), encoding="utf-8")
    if a.save:
        a.save.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(a.save.resolve()))
    print(f"[reactions] summary {json.dumps(summary(doc))}", flush=True)
    print(f"[reactions] wrote {a.out} and {a.godot}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
