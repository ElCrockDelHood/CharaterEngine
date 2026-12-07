# Judo — feet on the mat and shock absorption

Status: stage 1 IMPLEMENTED (`domain/animation/judo_feet.py`), stages 2–5 PROPOSED. Owner requests, 2026-12-06:
"me interesa que los pies y la interacción con el plano suelo sean de calidad excelente" and "el sistema amortiguador
del cuerpo también de mucha calidad"; OK to change the clips the same day ("ok arranca").

Reference: the owner's internal study of the Kodokan channel (outside the repo, not redistributed). Only measured
ranges are used here; every number below is **ESTIMATE** (single-camera pose on demonstration videos) or **ASSUMED**.

## 1. What the clips did before (measured, `solve_frames`, 60 fps)

* Nothing went through the mat (the root puts the lowest bone point at the clearance).
* Planted feet slid: tori's feet travelled 1–4.8 m per clip while touching the mat, with single-frame jumps up to
  46.5 cm. The legs are authored as directions and the pelvis is interpolated on its own, so a foot "on the ground"
  follows the pelvis.
* The foot never rolled: its pitch stayed at the rest value (the `_FLAT` default), so no heel lift, no pivot on the ball.

## 2. Rules (owner + reference)

1. Nothing below the mat (0.5 cm tolerance).
2. A planted foot does not slide: its **ball** (metatarsal head, the pivot point) stays on one point while it carries
   weight. A planted foot may turn about the ball (pivot).
3. A foot that has to reach a new place while the fighter stands does it as **suri-ashi**: the heel lifts, the ball and
   toes stay on the mat and slide, the heel comes down at the new place ("caminamos con la punta en el suelo y
   levantamos el talón, suri y sukui"). The ankle rises 0–4 cm (reference: 0–4 cm). Never a lifted-and-dropped step.
4. When both feet of one fighter must move in the same interval, they move one after the other (one foot always
   carries the weight).
5. A heel lifts when the leg cannot reach a flat foot (the body leans over it) or while the foot pivots: the foot rolls
   onto the ball, up to 45°.
6. A leg with a reach target (a reap, a sweep, a hook) or a body that is not standing (pelvis under 60 % of its standing
   height: kneeling, falling, lying) is left as authored.

## 3. Stages

| Stage | Content | State |
|---|---|---|
| 1 | Feet on the mat: rules 1–6, as a pass over the solved frames (`plant_feet`) | IMPLEMENTED |
| 2 | Two stances: jigotai to move and withstand collisions, shizentai while gripped (weight "sitting" in the grip, feet light on the balls) — owner decision 2026-12-06 | PROPOSED |
| 3 | Absorption: falls accelerate to the contact and stop in 3–5 frames (reference 40–80 ms) instead of smoothstep's zero-speed arrival; ukemi arm slaps 1–2 frames before the trunk; knees yield when weight arrives (bamboo load 100–130°) | PROPOSED |
| 4 | Footwork per throw: tori's foot perpendicular at the midpoint of uke's feet at kuzushi, pivot foot, flat support foot in leg throws | PROPOSED |
| 5 | Migi / hidari: mirrorable clips, ai-yotsu and kenka-yotsu, side as a character attribute | PROPOSED |

## 4. Stage 1 — how `plant_feet` works

Per fighter and foot, on the solved frames:

* **Eligible frame**: standing (pelvis ≥ 60 % of the first frame's height) and the leg neither reaps, sweeps or hooks nor
  is the target of the other fighter's reap, sweep or hook on both surrounding keys.
* **Contact runs**: eligible frames where the lowest foot point is within 3 cm of the mat (the `clip_qa` contact
  height), or within 10 cm during kumikata and kuzushi (a foot that floated while gripping is put down).
* **Anchors**: the ball position at the run's start, at every key inside the run, and at the run's end. Consecutive
  anchors closer than 3 cm merge (the foot holds); farther apart they become a step between those frames.
* **Hold**: ball on the anchor, foot flat, yaw as authored (turning on the ball is a pivot; a turn over 1°/frame lifts
  the heel up to 20°).
* **Step (suri-ashi)**: the ball slides to the next anchor at the body's pace (smoothstep) with the toes on the mat;
  the heel rolls up 20° in the first quarter and down in the last quarter, and stays up between two steps in a row.
  With both feet stepping in the same interval, the farther one goes first (10–50 %) and the other after (50–90 %),
  unless that would push a foot past 3 m/s. A step longer than 40 cm (a stride) skims: the ball leaves the mat by at
  most 3 cm at mid-step.
* **Leg solve**: hip fixed, ankle = ball − foot vector, two-bone IK (`foot_lock.two_bone_ik`); if the ankle is out of
  reach the heel lifts in 5° steps up to 45°. Toes keep their rest slope (flat on the mat).
* **Clearance**: candidates with the knee in its authored plane or pulled over the toes, and the ball pushed up to
  10 cm off the other foot; the first with the legs apart (5 mm, as the clip clearance) and the knees in range wins.
  When no candidate keeps a leg out of a body, the frame leaves the plan and the plan is made again (up to 4 rounds),
  so the foot steps back to its authored place around it instead of jumping there.
* The pose (bone directions) and the world points are rebuilt together, so `frame_table` and the bake see the same
  feet. Head, hands and pelvis do not move.

Measured before and after: `docs/audit/A39_JUDO_FEET.md`.
