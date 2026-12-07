# A41 — Judo: the ukemi slap first, no shove at contact, kenka-yotsu entries

Date: 2026-12-07. Follows A40 (its three open items). Spec: `docs/architecture/JUDO_FEET_GROUND_PROPOSAL.md`
sections 6 (slap, no shove, yoko ukemi) and 8 (kenka-yotsu). Decision 104.

## Method

Each throw's `kake → fall → landing` keys solved on their own (`_solve_frames_raw` on those three keys, the same per-key
clearance), 60 fps, the anatomical game skeleton. Hand: lowest point of the slapping side's forearm, hand and fingers.
Pelvis speed from frame to frame. Overlaps over `CLEAR_M` (5 mm) per frame. The full clips are checked by the suite
(`test_ukemi_hand_reaches_the_mat_first_and_the_fall_brakes_without_a_shove` on de-ashi-barai, every frame).

## The slap reaches the mat first (VERIFIED)

| Clip | landing key | hand on the mat (≤ 1.5 cm), before (A40) | after | pelvis within 2 cm of its landing height |
|---|---|---|---|---|
| seoi-nage | 123 | 122 | 120 | 122 |
| o-goshi | 123 | 123 | 120 | 122 |
| o-soto-gari | 102 | 102 | 99 | 101 |
| o-uchi-gari | 102 | 102 | 99 | 101 |
| ko-uchi-gari | 93 | 92 | 90 | 92 |
| de-ashi-barai | 86 | never (hand 22–24 cm up at the landing) | 83 | 85 |

The hand touches 3 frames before the landing key, the pelvis reaches its landing height 1–2 frames after the hand
(reference: 1–2 frames). The amount of bend is found per frame by a bracketed search (8 solves at most) that keeps the
hand on the mat side of zero, so no frame lifts the body. The first try (one linear estimate) put the hand 1–3 cm
under the mat on the first slap frame; the "nothing under the mat" pass then lifted the body, and the brake showed a
stall and catch-up (3.29 → 1.84 → 3.31 m/s): replaced. A hand still high three frames out came down to the mat in
one frame (de-ashi, 41 cm: the suite's continuity test failed); it now comes down at most 0.15 m a frame over the 3
frames before (31 → 16 → 1 cm).

De-ashi-barai (yoko ukemi, on the right side): the bottom arm was authored along the body with no sideways component,
so lying on that side it stayed at shoulder height. Angled 55 % toward the mat it propped the body 66 cm up on a
straight arm; 25 % still 42 cm; 12 % lies normally (pelvis 28 cm, trunk 8 cm). In the air the same arm reached out to
the down side and touched the mat 9 frames early, pinning and lifting the falling body; it now crosses in front of
the body in the air and slaps out at contact.

## No shove at contact (VERIFIED)

Uke's pelvis speed (m/s), the last 4 frames before the landing key:

| Clip | A40 | after |
|---|---|---|
| o-uchi-gari | 3.06, 2.20, **5.86, 6.07** | 3.03, 2.17, 1.30, 0.43 |
| o-soto-gari | 3.06, **4.30, 8.82, 3.97** | 2.94, 2.10, 1.26, 0.42 |
| de-ashi-barai | 3.68, 2.63, 1.35, 0.67 (pelvis 0.25 m) | 3.79, 2.70, 1.62, 0.54 |
| ko-uchi-gari | 3.01, 2.15, 1.29, 0.44 | 3.00, 2.14, 1.29, 0.43 |
| o-goshi | 3.24, 2.37, 1.50, 0.67 | 3.01, 2.13, 1.27, 0.51 |
| seoi-nage | 2.85, 2.09, 1.45, 1.10 | 2.84, 2.01, 1.19, 0.46 |

Cause (logged on o-uchi-gari, frame 101): tori's reaping right calf crosses uke's left leg, which swings up into
`LYING`; on the frames before, the in-between clearance turned the legs, but those carried fixes fade toward the next
key and on the last frame the pass moved uke's whole body 8.6 cm instead, because a move up to 6 cm from the path was
free. In-betweens of uke's fall (kake → fall → landing) now get no free move (`HOME_IN_BETWEEN_M = 0`; keys and the
other in-betweens keep `HOME_M` 6 cm). Limited to the 4 brake frames, the carried fixes of the frames before were
pulled back at the end and the o-uchi shove came back; limited to fall → landing, de-ashi's top hand stepped 34 cm in
one kake → fall frame. With uke held to its path, the clearance pass shoved tori's free right arm in o-goshi's fall
instead (16 cm in a frame, over the Godot display limit): after letting go of the belt it swung from round uke's
waist to the landing pose straight through uke's legs; it now goes forward and down along uke's back
(`_FREE_ARM_DOWN`, both hip throws); with 2 cm the shove was
halved (4.7 cm), with 0 it is gone and the leg turns instead. Overlaps in the segment after the change: o-uchi one
frame 6 mm, o-soto two frames up to 2 cm, ko-uchi none, de-ashi up to 3.8 cm on two frames (tori's left ball against
uke's slapping forearm); seoi-nage and o-goshi are unchanged from before (the same frames with 6 cm free).

De-ashi-barai over every frame (the suite's bounded check): 12 frames over 5 mm, as before (bound 12, depth bound
12 cm). Largest step of a hand, foot or head: 0.26 m a frame (limit 0.30). On the way there: uke's top (left) arm,
authored forward in the air, went 5–13 cm through tori's spine and pelvis, and the clearance pass re-tilted it every
frame (hand steps up to 0.36 m); it now goes out to the side and up, clear of tori. The bottom arm at 12 % toward the
mat slapped where tori's left foot stands, and the slap (which gives way to tori's body) reached the mat only with the
trunk; at about 45° from the body (yoko ukemi) it lands clear, 3 frames before the landing key.

## Kenka-yotsu (VERIFIED on keys)

`KENKA_CLIPS` (tori migi, uke hidari), not in `JUDO_CLIPS` (the Godot table is unchanged until the arena picks by
side). `throw_clip(throw_id, side, uke_side)` gives them; a throw without an entry raises.

* `o_uchi_gari_kenka`: settle with uke's left foot forward and both pairs of grips (4); the lapel arms are on the same
  side and crossed 7 cm into each other with the plain mirror of uke's grip, so uke's lapel arm goes over the top
  (higher, elbow up): no overlap. Uke's pelvis between the feet (0 over the right, back foot; 1 over the left, front
  foot): 0.39 settled, **0.16 loaded** onto the back leg, **0.65 when the weight comes back**, then the reap takes the
  left calf (miss 0). Keys: the worst overlap 7 mm (tori's left hand on uke's upper arm at the entry), nothing under
  the mat.
* `kumikata_kenka`: from ai-yotsu migi (uke's right foot forward), uke lets go, squares up with the hands up (tori's
  grips miss 11 cm on that key: uke's arms are fighting), steps the left foot forward and grips hidari: ends in
  kenka-yotsu with 4 grips, no overlap.

## Not done

* Kenka-yotsu entries of seoi-nage, o-goshi, o-soto-gari, ko-uchi-gari, de-ashi-barai: no source in the study (only
  o-uchi's is described); waiting for the owner.
* The arena does not pick clips by both fighters' sides yet (Godot table unchanged for kenka).
* Seoi-nage and o-goshi keep in-between overlaps of 1–7 cm at the turn into the fall (pre-existing, unchanged). Logged
  on o-goshi, kake → fall: before the clearance pass, uke's legs go 13–17 cm through tori's pelvis and spine on every
  frame and the pass fixes it with arm swings of up to 243°; uke's pelvis jumps 12 cm into the fall key (7 m/s, then
  1.5 m/s). With uke held to its path in the fall, tori's gripping right hand steps 12.5 cm into that key (9.2 cm
  before), a long-way turn that Godot cannot slow: the Godot check "no hand moves > 10 cm per displayed frame" fails at
  12.7 cm (87 of 88 pass). Holding uke to its path only from the fall key on keeps that step as it was but sends
  de-ashi's top hand 34 cm in one kake → fall frame (the suite's 30 cm limit). The fix is the hip throws' turnover
  (uke's legs over tori, not through), next.
* The 1–2 cm bounce after contact (stage 3, left out).
