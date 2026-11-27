# Judo locomotion for the Q0 vertical slice — proposal

Status: ACCEPTED and implemented (owner 2026-11-26, "ok locomocion judo"; Decision 90). Written as a proposal on
2026-11-26; sections 2 and 5 are updated below with what was built. Scope: two judokas on the CE-GAME-v1 game rig in a Godot arena at
quality level Q0 (GT 740M, `gl_compatibility`). Owner of grips, kuzushi, throws and falls: the judo thread
(`JUDO_THROWS_PROPOSAL.md`). This document only covers how the fighters move until a throw clip starts.

## 1. What exists (measured 2026-11-26, read-only)

Source: `builds/animations/quality/retarget_report.json` (batch run 20261125T170615Z, Blender 3.6.23, leg grounding,
Decision 85) and `builds/reports/quality_tolerances.md` (Decision 89, game profile: MO-2 |median sole| ≤ 1 cm, MO-3
knee median ≤ 5°, p90 ≤ 10°).

| Clip (Quaternius UAL, Standard) | MO-2 sole median | sole p95 | MO-3 median / p90 | Foot slide (QA, fail > 0.2 m/s) |
|---|---|---|---|---|
| ual1/Idle_Loop | -0.03 cm PASS | 0.06 cm | 2.1° / 2.3° PASS | warn 0.06 |
| ual1/Walk_Loop | 0.00 cm PASS | 2.65 cm | 2.1° / 2.3° PASS | **fail** 0.31 |
| ual1/Walk_Formal_Loop | 0.00 cm PASS | 2.65 cm | 2.1° / 2.4° PASS | **fail** 0.26 |
| ual2/Walk_Carry_Loop | 0.00 cm PASS | 4.08 cm | 2.1° / 2.2° PASS | **fail** 0.27 |
| ual1/Crouch_Fwd_Loop | -0.06 cm PASS | 2.25 cm | 2.6° / 3.3° PASS | **fail** 0.82 |
| ual1/Jog_Fwd_Loop | -0.46 cm PASS | 2.14 cm | 2.2° / 2.9° PASS | **fail** 0.83 |

* **No strafe, no walk back, no turn and no side step exist.** The 86 clips of UAL1 + UAL2 Standard contain only
  forward walks, jog, sprint and crouch walk. Every walk passes MO-2 and MO-3 but fails the QA foot-slide check.
* Godot plays only `CESoulsAnimator`: 11 placeholder clips baked from `domain/animation/souls_clips.py`
  (`idle`, `walk` 40 f, `guard`, `dodge`…), rotation-only and in place; the arena moves the root in code (lock-on
  W/S/A/D). The retargeted UAL GLBs are not loaded by any Godot script. Nothing in `runtime/godot` reads judo data.
* PF-1 Q0 (`souls_arena_2_bodies`, GT 740M): mean 11.08 ms, p95 13.71 ms, PASS against 16.7 / 20 ms.

## 2. Proposal: minimal set

Judo steps are short and never cross the feet: **tsugi-ashi** (lead foot moves, rear foot follows, same lead) and
**ayumi-ashi** (normal alternating step). The UAL walks cannot produce tsugi-ashi or lateral/back steps, so the core set
is baked the same way as the Souls clips and the judo clips: key poses in pure Python, feet placed with
`foot_lock.two_bone_ik`, baked in Blender, played by an animator in Godot.

| Clip | Kind | Root displacement | Source |
|---|---|---|---|
| `jigotai_idle` | loop | 0 | `judo_clips.STAND` (= JIGOTAI) + small sway, new |
| `tsugi_fwd`, `tsugi_back`, `tsugi_left`, `tsugi_right` | one step cycle | stride ASSUMED 0.20 m | new, IK-placed feet |
| `turn_l45`, `turn_r45`, `turn_l90`, `turn_r90` | tai-sabaki, one foot then the other | 45° / 90° yaw | new |
| `ayumi_fwd` | approach outside grip range | 0.80 m per clip, ~0.86 m/s | new, built like the steps (owner: fix the slide) |

* Root motion is data (displacement per clip, exact) and the arena applies it, so there is no glide: the stance foot is
  locked by construction. Every step clip **starts and ends in `jigotai_idle`'s frame 0**, so any sequence of steps
  chains without blends.
* Reuse, no edits: `souls_clips.py` bake pattern (`scripts/bake_souls_clips.py`), the rest-frame conversion of
  `CESoulsAnimator.retarget_library`, `foot_lock.two_bone_ik`, `leg_quality.py` for MO-2/MO-3, the Souls arena
  lock-on input (W/S approach/retreat, A/D circle) with step-quantised movement instead of continuous speed.
* New: a `CEJudoAnimator` (or a second library on the same AnimationPlayer) and a "settle" controller that picks the
  next step to close the gap to the engage pose.

## 3. Hand-off to the judo clips

The five throw clips in `builds/judo/judo_clips.json` (working copy of the judo thread) share one frame-0 key:
phase `kumikata`, tori at the origin facing −Y, uke at y = −0.78 m (`UKE_Y`, ASSUMED) turned 180°, both in jigotai,
pelvis z 0.954, feet at x = ±0.22 m. Locomotion hands over exactly that, as the interface already agreed:

* `position_id = "standing.jigotai"`, `facing` = yaw of each fighter in the arena, pair frame = tori's root.
* Engage when separation is within 0.78 ± 0.05 m and relative yaw within 180 ± 10° (both ASSUMED); the residual is
  closed by one `tsugi` step or a ≤ 0.15 s root blend, never by sliding the feet.
* Foot pose at the hand-off = `jigotai_idle` frame 0, which is the throw clips' frame 0, so the first throw frame is a
  pose match. Later: `foot_l/foot_r` loaded flags for de-ashi-barai (which foot is stepping) come from the step clip
  phase.

## 4. Acceptance

1. MO-2 game on every new clip, through the batch report format (`legs.standard.sole_median_m` ≤ 1 cm).
2. MO-3 game: needs a reference (see open question 2). QA foot slide ≤ 0.05 m/s on stance frames (ESTIMATE).
3. PF-1 Q0: a `judo_arena_2_bodies` scenario in `scripts/godot_perf.py` within 16.7 / 20 ms on the GT 740M.
4. Godot test: a step sequence ends at the engage pose within the tolerances of section 3, logged by
   `scripts/engine_tests.py godot`.

## 5. Owner answers (2026-11-26) and what is still open

1. Stride 0.20 m, ~0.5 s per step: used, ASSUMED (no source).
2. MO-3 for procedural steps: NOT_MEASURED (no mocap source); thresholds untouched (Decision 89 thread).
3. The approach walk must pass the slide check: `ayumi_fwd` is built like the steps; slide 0.000 m/s.
4. Turns of 45° and 90°: both.

Still open: the engagement residual (up to half a stride and 22.5°, measured 2 cm in the reference scenarios) is closed by a
0.15 s root blend on uke that slides uke's feet; half-stride steps or 22.5° turns would shrink it. The swinging foot rises 5 cm
so it is never "in contact" while it travels; real suri-ashi slides the sole on the mat, which the batch QA would call a slide.
On main the throws' frame 0 floats 9.6 mm (the judo bake grounds the `root` bone); the judo thread's working copy fixes it.

## 6. Plan update (2026-11-27, owner feedback after playing)

Owner: the fighters "se acompañan", "se va hacia la espalda", one turn key gave two turns, open hands, no throws, uke only
mirrors. Measured causes and the split:

* Ours, fixed: the settle planner made uke retreat whenever tori advanced (the pair drifted towards uke's back); a held key
  was read again at the end of a turn; the hips turned in two halves. Uke is now a seeded opponent (Decision 91); one press
  is one move; hands close on engagement.
* The judo thread's data: the stance (`STAND`, nearly straight legs on main, head 7 mm behind the pelvis; their pending
  commit makes it a real jigotai, pelvis 0.855 m, feet ±0.27 m), grips, grip fighting (`kumikata_fight`: reach / cut / break /
  settle with a per-frame grips map) and kuzushi. Our clips re-solve from `STAND` at bake time (tested on the new values).
* Ours, next: Godot playback of their throws (`ce-judo-throws-godot/1`, arena states guard -> throw -> down); a provisional
  grip-fight clip with their phase names and grips map, replaced by theirs when it lands.
