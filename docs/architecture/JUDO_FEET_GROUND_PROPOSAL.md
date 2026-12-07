# Judo — feet on the mat and shock absorption

Status: stages 1–5 IMPLEMENTED (stage 5: kenka-yotsu entries specified, not built). Evidence: A39 (stage 1), A40 (2–5). Owner requests, 2026-12-06:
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
| 2 | Two stances: jigotai to move and withstand collisions, shizentai while gripped (weight "sitting" in the grip, feet light on the balls) — owner decision 2026-12-06 | IMPLEMENTED |
| 3 | Absorption: falls accelerate to the contact and stop in 3–5 frames (reference 40–80 ms) instead of smoothstep's zero-speed arrival; ukemi arm slaps 1–2 frames before the trunk; knees yield when weight arrives (bamboo load 100–130°) | IMPLEMENTED |
| 4 | Footwork per throw: tori's foot perpendicular at the midpoint of uke's feet at kuzushi, pivot foot, flat support foot in leg throws | IMPLEMENTED |
| 5 | Migi / hidari: mirrorable clips, ai-yotsu and kenka-yotsu, side as a character attribute | IMPLEMENTED |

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

## 5. Stage 2 — two stances (specification; implemented, A40)

Owner, 2026-12-06: "jigotai es para caminar y shizentai es para estar agarrado"; jigotai is "ir desplazándose en
potencialidad de fuerza para aguantar choques"; shizentai is "como estar sentado en el agarre y poder mover los pies de
puntas y ubicarlos".

* **Jigotai** (`STAND`, alias `JIGOTAI`, unchanged): low and wide, knees loaded like a spring. Used while moving
  without a grip (all of `judo_locomotion`), for the hand-off into a throw (frame 0 of every throw clip stays jigotai,
  so the `ce-judo-engage/1` contract and `handoff_error` do not change), and by a fighter who braces against a push
  (uke's resisting lean in o-uchi-gari keeps its wide legs).
* **Shizentai** (`MIGI_SHIZENTAI`, new; not the formal `posture_clips.SHIZENTAI` of the rest postures): the weight sits in the grip and the hips; knees nearly straight and soft,
  feet at hip width, the right (lapel-side) foot a little ahead, feet light. Targets from the Kodokan guard
  measurements (study section 10), checked on the rest skeleton:

  | Measure | Kodokan | `MIGI_SHIZENTAI` | `STAND` (jigotai) |
  |---|---|---|---|
  | knees | 150–170° | 152–153° | 131° |
  | pelvis / standing pelvis | 0.92–1.0 (spec 0.93–0.97) | 0.96 | 0.90 |
  | ankles apart / leg length | 0.35–0.6 (spec 0.45) | 0.45 | 0.60 |
  | front foot ahead / pelvis height | 0–0.6 (spec 0.2–0.3) | 0.25, right foot | 0 |

* **Settling into the grip**: every throw clip gets a `kumikata` key at authored frame 5 (frame 8 after the 1.5×
  timing) where both fighters are in shizentai at their starting roots, holding the same grips. Between frame 0 and
  that key the pelvis rises about 5 cm and the feet re-place by suri-ashi (stage 1 does the steps: one foot after the
  other, ball on the mat).
* **Kuzushi on shizentai**: kuzushi keys (and de-ashi-barai's first tsukuri key) that take their legs from `STAND`
  take them from `MIGI_SHIZENTAI` instead; keys with their own legs keep them. The entry (tsukuri, kake) lowers the body
  as authored: "se baja recién al entrar".
* **Feet light**: no new rule; shizentai feet re-place by suri-ashi on the ball (stage 1, rule 3).

Verification: per clip, knees, pelvis ratio, ankle width and front-foot advance of both fighters on the settle key
(inside the ranges above); frame 0 identical to before (hand-off); feet: no slide while planted, no frame with both
feet of a standing fighter off the mat, the stage 1 audit numbers not worse; clearance (bodies apart, knees in range).

## 6. Stage 3 — absorption (specification; implemented, A40; slap first and no shove, A41)

Reference (study section 14.1, ESTIMATE): uke's hip stops in 40–80 ms on the mat; the slapping arm reaches the mat
before the trunk; the chin stays tucked. The clips used smoothstep for every in-between, so uke slowed to a stop in the
air at the `fall` key and then floated down to the `landing` key, arriving at zero speed: no impact at all.

* **Uke's fall is one motion**: the in-betweens from the last `kake` key through `fall` to `landing` are timed as one
  throw. Kake → fall starts from rest and arrives moving (Hermite, end slope matched to the next segment's start
  speed through the pelvis distance of each segment, so the speed is continuous at the `fall` key, at most 3× the
  mean); fall → landing starts at that speed, **accelerates** (constant acceleration) and **brakes in the last 4
  frames** (66 ms at 60 fps, inside 40–80 ms) to zero at the landing key, so the stop is short and has no jump.
* **The arm first**: uke's arms in the fall → landing segment run 2 frames ahead of the trunk, so the slapping arm is
  on the mat before the back or the side arrives (reference: 1–2 frames).
* **The slapping arm reaches the mat**: measured before, uke's slapping hand stayed 18 cm above the mat in the landing
  (the lying body was set down by its lowest bone at the trunk's clearance, 11 cm, so no limb could get closer than
  the trunk). Now a lying body keeps each bone its own block-body radius off the mat, capped at the clearance (pelvis
  and spine still 11 cm; forearm 4 cm, hand 1.8 cm, fingers 1 cm, thigh 8 cm, calf 5.5 cm), and `LYING`'s left arm
  goes out at about 40° from the body, palm to the mat: the hand lands at 4 cm (axis), resting on the mat.
* **The slap goes past its resting place** (added after A40: with the arm only running ahead, hand and trunk still
  touched on the same frame, because the arm's resting place is above the mat by as much as the trunk's). In the last
  `SLAP_FRAMES` (3) frames before the landing key, the slapping arm (the one lying lower at the landing key, so the
  mirror is covered) bends toward the mat past its pose, by just enough for the hand to touch the mat (finger radius)
  while the trunk is still above its landing height; at the landing key it is back at rest. The amount is found per
  frame from two solves (no overshoot and the full overshoot `SLAP_REACH`, the arm direction plus 1.2 of the body's
  down direction, ASSUMED), on the in-between as it leaves the clearance pass, so nothing after it lifts the arm
  again and no hand goes under the mat to lift the body. A hand that is still high comes down at most `SLAP_STEP_M`
  (0.15 m, 9 m/s, ASSUMED) a frame over the 3 frames before those (de-ashi's crossed arm: 31 → 16 → 1 cm), so it
  does not snap to the mat in one frame.
* **No shove at contact**: an in-between that the clearance pass has to fix may no longer move uke off its own path
  for free (`HOME_IN_BETWEEN_M` = 0 in uke's fall, kake → fall → landing; keys and the other in-betweens keep 6 cm): with 6 cm free, the pass moved uke's whole body 9 cm sideways
  for one frame before the contact instead of turning a leg, which showed as a 6–9 m/s spike in the brake.
* **De-ashi-barai (yoko ukemi)**: the bottom (right) arm crosses in front of the body in the air and slaps out to the
  mat at contact, about 45° from the body and 12 % toward the mat (steeper propped the body up on it, along the body
  it slapped where tori's foot stands); the top (left) arm goes out to the side and up in the air, clear of tori.
* **The slap gives way to tori**: a bend that would put the hand deeper into tori than it already is is not taken.
* Tori keeps smoothstep (follows through and settles on the grip); the landing → osaekomi segments are unchanged.
* Not in this stage: the 1–2 cm bounce after contact (left out: a bounce under the clearance pass could send a bone
  into the mat), the bamboo load and knee yield on tori's steps (stage 4 footwork).

Verification: per clip, uke's pelvis speed peaks in the last third of the fall and drops from its peak to under 10 %
within 3–5 frames of the landing key; no frame where uke's pelvis speed falls under 20 % of its peak between the last
kake key and the brake (no stop in the air); the first frame with a hand on the mat (≤ 3 cm) comes 1–2 frames before
the first frame with the pelvis at its landing height; nothing under the mat; clip clearance unchanged.

## 7. Stage 4 — footwork per throw (specification; implemented, A40)

Owner, 2026-12-07: "o-uchi gran siega interior y ko-uchi es gancho interior; se hace pivote acercando el contrario y
con el de adelante ingreso al ataque interior; o-goshi desequilibra hacia adelante de uke y se mete haciendo pivote
con las dos piernas, cargando con cadera y rodando sobre ella". Reference: the owner's study, sections 10 and 15
(Kodokan 185, 188, 207; ESTIMATE).

* **Pivot that draws uke in** (o-uchi-gari, ko-uchi-gari): at kuzushi tori's back (left) foot turns about 40° out on
  its ball (heel up while it turns, stage 1 pivot) as tori pulls; only then the front (right) foot goes in, between
  uke's feet.
* **O-uchi-gari is a big inner reap**, not a hook: tori's right leg goes in between uke's feet and sweeps uke's left
  leg from the inside, from front to back in a wide arc, low (uke's swept foot under 0.3 of the pelvis height while tori
  reaps; it was 0.87), the contact low on uke's calf (target at 90 % of the calf, was 75 %); tori's weight on the
  left support foot, flat.
* **Ko-uchi-gari, new clip**: a small inner hook. Tori's right sole takes uke's right heel from the inside and draws it
  the way uke's toes point (towards tori); tori stays close and upright; uke loses the forward foot and falls on the
  back (ushiro ukemi), then kesa-gatame like the other throws.
* **O-goshi, two-foot pivot**: uke broken to the front; tori's right foot goes in, the left swings round behind, and
  both end close together between uke's feet, on the balls, knees bent (the bamboo load); at kake the heels go down,
  the knees extend and uke rolls over the hip. Seoi-nage keeps its own entry.
* **Kuzushi foot**: in the hip throws, the first foot in (right) lands in front of the midpoint of uke's feet, turned
  across the line of attack (the 90° pivot key).

Verification: per clip, contact sheet of the keys (`scripts/judo_contact_sheet.py`); o-uchi: uke's reaped ankle height
/ pelvis height ≤ 0.3 during the reap, tori's left foot flat and holding; o-goshi: tori's ankles ≤ 0.35 leg lengths
apart and heels up at the loaded key, heels down at kake; ko-uchi: tori's right foot within 5 cm of uke's right heel at
the hook keys, uke falls backward; every clip: stage 1–3 checks and clearance as before.

## 8. Stage 5 — migi and hidari (specification; implemented, A40; kenka-yotsu o-uchi and guard change, A41)

Owner, 2026-12-06: "migi y hidari"; "los agarres los luchamos cambiando la posición ai-yotsu y kenka-yotsu".

* **Side is a character attribute**: `CharacterParameters.judo_side`, `"migi"` (default: right foot and lapel hand
  forward) or `"hidari"`.
* **Every clip mirrors**: `judo_clips.hidari(clip)` mirrors a migi clip across the fighters' sagittal plane (world x
  → −x): left and right bone names swap, the left component of every pose direction, reach offset and pole changes
  sign, gripping limbs swap (`arm_l` ↔ `arm_r`, `leg_l` ↔ `leg_r`), root x changes sign and turns about the vertical
  and the forward-back axis change sign (a pitch about x stays). The clip id gets `_hidari`. A mirrored clip solves to
  the mirror image of the migi solve (checked on the keys, within 1 mm).
* **Pairings**: migi against migi and hidari against hidari are **ai-yotsu** (the existing clips and their mirrors);
  migi against hidari is **kenka-yotsu**. `judo_clips.yotsu(a, b)` names the pairing; `throw_clip(throw_id, side)`
  picks the clip for tori's side when both share it.
* **Kenka-yotsu throws**: the entries change (Wolf, study section 7: o-uchi in kenka-yotsu loads uke's weight onto
  the back leg first), so they are clips of their own, in their own table `KENKA_CLIPS` (tori migi, uke hidari;
  `hidari()` of one gives tori hidari against uke migi). They are not in `JUDO_CLIPS`, so the Godot throw table and
  arena keep the ai-yotsu clips until the arena picks a clip by both fighters' sides.
  * **Uke hidari in a migi clip**: uke's pose, grips, swing and tilt are mirrored about uke's own sagittal plane
    (bone names swap, the left component changes sign), uke's place stays. `HIDARI_SHIZENTAI` is the mirror of
    `MIGI_SHIZENTAI`. Uke's grips: left hand on tori's right lapel, right hand on tori's left sleeve (the mirror of
    `UKE_GRIPS`); tori's grips do not change (right hand on uke's left lapel, left hand on uke's right sleeve).
  * **Settle**: the settle key of a kenka clip puts tori in migi-shizentai and uke in hidari-shizentai, so the two
    forward feet (tori's right, uke's left) face each other on the same side.
  * **`o_uchi_gari` in kenka-yotsu** (study section 7, Wolf): tori steps into the triangle (right foot forward between
    uke's feet) and, all at once, loads uke's weight onto uke's back (right) leg: sleeve hand down, lapel hand up a
    little, pushing toward uke's head; uke leans back with the right knee bent and the left foot light. Uke's weight
    comes back onto the left leg; tori reaps the left leg as it lands, from the inside, low (the same reap, drive,
    fall and landing as the ai-yotsu clip). ASSUMED: the load lasts 5 authored frames, the return 5.
  * **Guard change** `kumikata_kenka` (study 14.3 C, items 12-13): from ai-yotsu migi, uke releases, steps (suri-ashi)
    so that the left foot goes forward, and grips again in hidari; tori keeps the grips. Ends in kenka-yotsu.
  * `throw_clip(throw_id, side, uke_side=side)` gives the kenka clip when the sides differ; a throw without a kenka
    clip raises (o-uchi is the only one with a source; the others wait for the owner's study).

Verification: mirror of a mirror is the clip itself; mirrored key solves match the mirrored migi solves (bone points
within 1 mm, grips the same ids on the other side); `CharacterParameters()` defaults to migi.
