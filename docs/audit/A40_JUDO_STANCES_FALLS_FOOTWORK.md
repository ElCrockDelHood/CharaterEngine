# A40 — Judo stances, falls, footwork per throw, migi / hidari (stages 2–5)

Decision 103. Spec: `docs/architecture/JUDO_FEET_GROUND_PROPOSAL.md` sections 5–8. Code: `domain/animation/judo_clips.py`
(`MIGI_SHIZENTAI`, settle key, `impact` / `hermite` fall timing, per-bone lying clearance, `PIVOT_L`, o-uchi reap,
`_ko_uchi_gari`, `OGOSHI_LOAD` / `OGOSHI_LIFT`, `hidari` / `yotsu` / `throw_clip`), `judo_feet.py` (heel kept up when the
clip raises it; heel up only while the foot moves; faster staggered steps), `physics/judo.py` (`ko_uchi_gari`),
`character/templates.py` (`judo_side`). Tests: `tests/unit/test_judo_feet.py` (8 new). Date: 2026-12-07.

## Method

The six clips were solved without the stage 1 pass (`FOOT_PLANT = False`, about 5–10 min per clip), then the pass was
applied, as in A39. Key poses were checked one by one with `solve_key` / `clear_key` while authoring. Skeleton points, not
the mesh. Every number is from the game skeleton at rest proportions.

## Stage 2 — stances (VERIFIED)

On the settle key (frame 18) of every clip, both fighters: knees 151.5° / 155.5°, pelvis 0.964 of standing, ankles 0.43
leg lengths apart, right foot 0.25 pelvis heights ahead (Kodokan guard: 150–170°, 0.92–1.0, 0.35–0.6, 0–0.6). Frame 0 is
the jigotai hand-off unchanged (knees 130.6°, pelvis 0.897, ankles 0.58). The feet re-place one after the other (left
frames 14–16, then right; kuzushi step left 20–25, right 26–31 in o-uchi), heels back down between steps. No frame with
both feet of a standing fighter off the mat before the throw, except uke lifted onto tori's hips in seoi-nage and o-goshi
(as authored).

Found and fixed on the way: the heel stayed up through a whole chain of steps (both heels 20° up for 18 frames, knees
bent to 132–138°), so a foot now rolls only while it moves; a step that moved both feet at once is now staggered up to
4.8 m/s (was 3 m/s). O-soto-gari's uke braces in jigotai: in shizentai uke's forward right foot stood in the path of
tori's swinging leg and the in-betweens jumped up to 28 cm a frame.

## Stage 3 — falls (VERIFIED, with one limit)

Uke's pelvis speed (m/s) over the last frames before the landing key:

| Clip | before (stage 2) | after |
|---|---|---|
| ko-uchi-gari | (new) | 1.44 at the fall key, accelerates to 3.30, brake 3.01 → 2.15 → 1.29 → 0.44 → 0.03 |
| o-goshi | 0.33 at the fall key, ~3.4 flat, slows over 8 frames | 1.61, accelerates to 3.62, brake 3.24 → 2.37 → 1.50 → 0.67 → 0 |
| seoi-nage | 0.45, ~3.0, slows over 8 frames | 1.30, up to 3.18, brake 2.85 → 2.09 → 1.45 → 1.10 → 0 |
| o-uchi-gari | 0.51, 3.18, then 5.63 / 6.27 / 0.05 | 1.35, up to 3.36, 3.06 / 2.20, then 5.86 / 6.07 / 0.05 |
| o-soto-gari | 0.50, 3.22, then 0.74 / 0.04 | 1.39, up to 3.34, 3.06 / 4.30 / 8.82 / 3.97 / 0.04 |

* The fall no longer stops in the air at the `fall` key (speed there was 0.3–0.5 m/s; now 1.3–1.6, continuous).
* The slapping arm reaches the mat: before, the lying body was set down by its lowest bone at the trunk's clearance and the
  hand stayed 18 cm up; with per-bone radii the hand lands at 4 cm (axis; fingers 1 cm). De-ashi-barai's uke had been left
  propped 59 cm up on a straightened arm; a lying trunk that floats now costs in the clearance search and it lies at 25 cm
  (side, shoulder under it).
* Nothing goes under the mat in between: a fighter held at a height (`root.z`, kneeling or kesa) whose lowest point dips
  under 0 is raised by that much, on keys and in-betweens. In kesa-gatame tori's right hand wrapped 11 cm behind uke's neck,
  which lies on the mat, and its fingertips were 5 mm in the mat whatever the root height; the target is now 8 cm behind and 6 cm higher
  (still round the neck, grip miss 0); tori's lowest point is then the right foot ball, 1.8 cm up.
* **Limit**: in o-uchi-gari, o-soto-gari and de-ashi-barai the clearance search shoves uke 9 cm sideways for one frame just
  before the contact (the 5.9 / 8.8 m/s spikes above); it was there before (o-uchi 5.6 / 6.3) and shows more now that the
  fall is fast. The arm gets its landing orientation 2 frames early, but hand and trunk touch the mat on the same frame (the
  hand can only get there first if the arm overshoots below its resting place): PENDING.

## Stage 4 — footwork per throw (VERIFIED on keys)

* O-uchi-gari: tori's left foot turns 45° out at kuzushi (yaw −50° against −95°); the reap takes uke's calf at 90 %; uke's
  reaped ankle at 0.02 of the pelvis height at the first kake key (was 0.87 at the reap), tori's reaping ankle 12 cm off the
  mat at the second, back on the mat at the fall.
* Ko-uchi-gari (new clip): tori's right ankle 7 cm off the mat behind-inside uke's right heel (miss 0.3 cm), tori's support
  knee bent to bring the hip down; at the draw uke's heel slides 17 cm forward and stays at 9 cm; uke falls back, ushiro
  ukemi, kesa-gatame. `THROWS["ko_uchi_gari"]` (back-right, right foot removed), throw key "6".
* O-goshi: at the loaded keys tori's ankles 0.28 leg lengths apart, heels 24.7° up (on the balls); heels down at kake.

Before the throw, slide of a flat foot per foot (cm, A39 stage 1 → now): seoi-nage tori 0 / 0 → 0.3 / 0.4, uke 0.3 / 0.3 →
0.4 / 0.7; o-goshi tori 17.0 / 16.6 → 2.6 / 10.8; o-soto-gari tori 0.3 / 0.3 → 2.0 / 2.2, uke 0.3 / 8.2 → 13.9 / 48.5;
o-uchi-gari tori 18.9 / 0 → 1.0 / 42.9, uke 0 / 54.2 → 37.8 / 26.3; de-ashi-barai tori 0 / 0 → 0 / 0.4, uke 10.9 / 10.4 →
13.0 / 9.7; ko-uchi-gari tori 1.1 / 29.3, uke 0.6 / 0.2. The large values are legs that sweep the mat on purpose (o-uchi:
tori's reaping right leg and uke's reaped left leg; ko-uchi: tori's hooking leg; o-soto: uke's reaped right leg, whose
in-betweens still jump up to 22 cm a frame as before).

## Stage 5 — migi / hidari (VERIFIED)

`hidari(hidari(clip)) == clip` for every clip; the mirrored keys of o-uchi-gari solve to the mirror image of the migi
solves within 5 mm on every bone point, with the same grips. Kenka-yotsu entries and the grip fight between ai-yotsu and
kenka-yotsu: specified, not built.

## Not done

The Blender contact sheets were not regenerated (the Godot table and GLB were, with ko-uchi on key 6); the 1–2 cm bounce
after contact. Done later in A41: the arm slapping before the trunk, the sideways shove at the contact, kenka-yotsu
o-uchi-gari and the guard change.
