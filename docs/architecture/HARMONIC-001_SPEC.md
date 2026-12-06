# HARMONIC-001 — Harmonic motion layer (rest, guard, strikes)

Owner's ask (2026-11-15): at rest the character breathes, grooms, yawns; in combat the guard and feints change rhythm and
shape with fatigue, breathing and temperance; strikes come out of that motion, not as isolated clips. Full spec, with the
open questions for the owner: the Claude doc "Spec — Movimiento armónico (reposo, guardia y golpes)". Decision 93 puts F1
in force.

## Model (F1, in force)

`src/character_engine/domain/animation/harmonic.py`, pure Python, 60 Hz, deterministic (frame count, seed, inputs; no clock,
no system randomness).

| Variable | Range | Rises with | Falls with | Shows as |
|---|---|---|---|---|
| effort E | 0..1 | combat state (`EFFORT_BY_STATE`), stamina deficit | smoothed (0.6 s) | breath rate and depth |
| fatigue C | 0..1 | effort above `work_threshold` (~1 min of hard work) | minutes of rest | faster, deeper, chest breathing |
| temperance T | 0..1 | back to the character's base (8 s) | each hit taken (−0.15) | wobble of the rhythm; chest vs belly |
| composure | 0..1 | T smoothed over 0.4 s | — | what the body shows of T (no jump on the hit frame) |

* Rate: `rest_bpm + (effort_bpm − rest_bpm) · max(E, C)`, 14 → 40 breaths/min (ESTIMATE), times `1 + 0.25 (1 − composure) ·
  noise`, where noise is three sines at incommensurable frequencies with phases from the seed.
* Shape: inhale 40 % of the cycle at rest (1 : 1.5), 50 % under effort; cosine rise and fall, C1 at the joins.
* Depth: `1 + 0.8 C + 0.5 E`.
* Chest share: `0.30 + 0.60 · max(C, 1 − composure)`: composed = belly, tired or nervous = chest and shoulders.
* Output (`HarmonicPose.offsets_m`, rest-relative translations): `sternum_forward` (STERNUM 1.0, ribs 0.6; the clavicles
  hang from the sternum, so the arms ride along as before), `shoulder_lift` (clavicles up, only when the chest share passes
  0.5), `belly_forward` (no bone yet: a lumbar vertebra would carry the trunk; kept for a belly shape key). No leg bone ever.

Every parameter is ESTIMATE or PLACEHOLDER (`HarmonicParams`).

## Godot

* `modifiers/ce_harmonic.gd` (`CEHarmonic`): line-by-line port; numbers from `data/harmonic.json`
  (`runtime/godot/tests/make_harmonic_reference.py`). The test runner replays 4 reference runs (243 samples): difference 0.
* `CECharacter` installs `CEHarmonic` instead of the fixed sine (`harmonic_breathing = false` brings `CEBreathing` back).
* `CESoulsArena` (`harmonic = true`) steps it once per combat frame with the fighter's state and stamina, and calls `hit()` on
  the defender. Visual only: every Souls replay is unchanged.

## Phases

| Phase | Content | State |
|---|---|---|
| F1 | Domain core and variable breathing | **done** (Decision 93) |
| F2 | Guard sway, guard sag / snap and feints | **done** (Decision 98 amendment 1) |
| F3 | Strikes that start from the live pose; breath coupled (exhale on impact) | **done** (Decision 98 amendment 2) |
| F4 | Rest gestures (yawn, grooming) and sitting (seiza) | **done** (Decision 98 amendment 3; `posture_clips.py`, `CERestGestures`) |
| F5 | Blender bake and review video | **done** (Decision 98 amendment 5; `scripts/render_harmonic_review.py`), awaiting the owner's eye |

Owner's open questions (doc section 7): visual only or gameplay; temperance fixed or in-fight; sitting type; gesture
source; belly breathing. F1 takes the recommended answers where it needs one: visual only, temperance = base trait plus hits,
belly breathing when composed. The owner approved both specs in full on 2026-12-05 (Decision 98): sitting = seiza,
gestures animated in Blender as blocks.
