# A39 — Judo feet planted on the mat (stage 1)

Decision 102. Spec: `docs/architecture/JUDO_FEET_GROUND_PROPOSAL.md`. Code: `domain/animation/judo_feet.py`, called from
`judo_clips._solve_frames` when `FOOT_PLANT` is on. Tests: `tests/unit/test_judo_feet.py`. Date: 2026-12-06.

## Method

The five clips were solved without the pass (`_solve_frames` before the change, about 3–5 min per clip) and the pass was
applied to the same frames. Measured on the skeleton points (ankle, ball, toe tip), not on the mesh sole.

* **Slide**: the ball moving on the mat while the foot is flat (heel lifted under about 8°, ball within 3 cm of the mat) and
  the body standing. Sliding with the heel up (suri-ashi) and a stride that skims are what the pass makes on purpose and are
  not counted.
* **Before the throw**: phases kumikata, kuzushi, tsukuri and kake. After the throw (fall, landing, osaekomi) tori walks
  and kneels into kesa-gatame; most of that is not standing and is left as authored.

## Results — before the throw, slide per foot (cm, total over the phases; worst single frame)

| Clip | tori left | tori right | uke left | uke right |
|---|---|---|---|---|
| seoi-nage | 87.5 → 0.0 | 88.7 → 0.0 | 37.3 → 0.3 | 38.7 → 0.3 |
| o-goshi | 113.2 → 17.0 (6.0/frame) | 98.3 → 16.6 (6.1/frame) | 37.3 → 0.3 | 38.7 → 0.3 |
| o-soto-gari | 98.7 → 0.3 | 39.0 → 0.3 | 41.0 → 0.3 | 61.3 → 8.2 (3.4/frame) |
| o-uchi-gari | 144.2 → 18.9 (3.6/frame) | 71.5 → 0.0 | 43.0 → 0.0 | 64.8 → 54.2 (9.6/frame) |
| de-ashi-barai | 43.1 → 0.0 | 69.9 → 0.0 | 91.0 → 10.9 (2.9/frame) | 89.4 → 10.4 (6.4/frame) |

Unchanged in every clip: nothing under the mat (0.0 cm), head, hands and pelvis (0.0 mm), every bone length. Knees out of
range, worst degree per clip in the order of the table: 20.1 → 20.1, 20.1 → 20.1, 0.0 → 0.6, 51.0 → 51.0, 3.9 → 3.4 (the
large ones are authored). Frames with an overlap over 5 mm: 17 → 18, 24 → 27, 3 → 4, 5 → 9, 3 → 6, the deepest unchanged
in every clip (the new ones are 5–20 mm, mostly a planted shin brushing the other shin while the body turns).

## What is left (not hidden)

* **o-uchi-gari, uke's right foot** keeps 54 cm: during kake tori's reaping leg enters between uke's legs and every planted
  position of that foot puts a leg into the other; those frames are re-planned around and stay authored. Needs the throw's
  footwork re-authored (stage 4).
* **o-goshi, tori's feet** keep 17 cm each, for the same reason while tori turns in against uke's hips.
* **After the throw** tori's walk into kesa-gatame still drags a foot in places (seoi-nage right foot 105 cm, with the
  authored 46.5 cm single-frame jump at the kneel). The pass does not touch a body under 60 % of its standing height.
* The steps go straight from key to key; the authored feet of the hip throws turned in arcs (tai-sabaki). Arcs come with
  stage 4 (pivot foot per throw).
* Weight is not modelled: "flat on the mat" stands in for "carrying weight".

## Reproduce

```
python scripts/test.py -k judo_feet
```

The before/after numbers come from a local evaluation over pickled frames (not in the repo; it re-solves every clip,
about 20 minutes).
