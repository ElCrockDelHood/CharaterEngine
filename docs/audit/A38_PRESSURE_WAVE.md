# A38 — Pressure wave behind a wall that holds: lung contusion without a broken rib

Status: ESTIMATE / ASSUMED, additive and opt-in (Decision 101). Code: `domain/materials/acoustics.py` (sound speed and
impedance per medium), `domain/physics/pressure_wave.py` (model and playable event `ce-pressure-wave/1`),
`scripts/pressure_wave_demo.py`, `runtime/blender/ce_pressure_wave.py` (Blender importer); tests:
`tests/unit/test_pressure_wave.py` (14). Spanish: `A38_PRESSURE_WAVE.es.md`. Why: A37 listed wave propagation as not
applied; the owner asked to go on. Nothing existing changes: `catalog.py`, `strike_model.py`, `blunt.py`, the
gameplay table and every earlier result stay as they are.

**No source was read in this pass.** The formulas are closed and DERIVED (momentum, piston relation, Wood's equation,
Boussinesq). Sound speeds are textbook values recalled, the injury bands are a blast criterion recalled from memory
(Axelsson & Yelverton 1996) and the viscous criterion likewise (Viano & Lau 1988): all ASSUMED until someone reads
them. The result is a plausible order of magnitude and a correct ordering of blows, not a clinical prediction.

## A finding about the material system

The catalogue cannot give a sound speed. With its Poisson ratios (0.45 – 0.49) the bulk modulus `E / (3 (1 − 2ν))` of
muscle is about 0.8 MPa and the sound speed 28 m/s; the real one is about 1580 m/s. Soft tissue is water in a soft
frame: its bulk stiffness is that of water and a Poisson ratio written with two decimals cannot express it. The sound
speed is therefore its own column (`materials/acoustics.py`), keyed by the same media that A37 uses for the catalogue
materials and the organs. A test records this (`test_catalogue_elastic_constants_cannot_give_the_sound_speed`).

| Medium | Sound speed (m/s) | Impedance `ρc` (MPa·s/m) | Provenance |
|---|---|---|---|
| Skin, fat, muscle, tendon | 1600, 1450, 1580, 1700 | 1.76, 1.33, 1.67, 1.90 | ESTIMATE (recalled) |
| Cortical bone | 3500 | 6.65 | ESTIMATE (recalled) |
| Brain, solid organ, hollow viscus, blood, CSF | 1550, 1570, 1500, 1575, 1510 | about 1.5 – 1.7 | ESTIMATE (recalled) |
| **Lung** | **26** (range 20 – 45) | **0.0077** | DERIVED from ESTIMATE inputs (Wood's equation) |
| Wool cloth, padding | 340 (100 – 353) | 0.44, 0.085 | ASSUMED (air through the fibres) |
| Steel | 5900 | 46 | ESTIMATE (handbook, recalled) |
| Air | 353 | 0.0004 | ESTIMATE (textbook) |

The lung is the only body material that is slow: a gas-filled foam whose compressibility is that of its air and whose
inertia is that of its tissue. Everything below follows from that one number.

## Which regime

| Quantity | Value for a blow on the thorax |
|---|---|
| Wall transit (5.8 cm of skin, fat, muscle, rib) | 34 µs |
| Loading time of the blow, `π √(μ / k)` | 9 – 22 ms |
| Lung transit (14.5 cm) | 5.6 ms |
| Brain or bowel transit | about 0.1 ms |

* The wall is crossed hundreds of times faster than the blow lasts, so it moves as one piece, a **piston**. No wave in
  the wall is modelled for hand weapons, correctly.
* Brain, liver and liquid-filled bowel are also far faster than the blow: they carry no wave, they are squeezed and
  accelerated as a whole (`regime = "quasi_static"`, no wave pressure, no event). The head already has the contrecoup
  check of A37 for that.
* The lung needs about as long as the blow lasts: it carries a **wave** (`regime = "wave"`). The near side is
  compressed before the far side knows.

## Model

1. The load spreads through the wall at 45° (ASSUMED): a patch of radius `a = r_contact + wall thickness` moves, with
   mass `m_w = π a² Σ ρ t` (about 2 kg for a fist on the bare chest). A steel plate is rigid and moves over at least
   10 cm of radius (ASSUMED).
2. Striker and patch move together: `u = m v / (m + m_w)`. Upper bound, a fist is softer than this.
3. A piston at speed `u` drives a front of speed `U` and pressure `p = ρ U u`. In a gas-filled foam the front steepens,
   `U = c (g + √(1 + g²))`, `g = (γ + 1) u / (4 c)` (perfect-gas piston shock, ASSUMED to carry over). `p` is capped by
   what the blow can deliver, `F / π a²`.
4. Under the patch the pressure falls with depth as under a loaded disc on an elastic half-space (Boussinesq):
   `p(z) = p₀ (1 − (z / √(a² + z²))³)`. No material damping is added, none is known to this project.
5. Injury bands: wall speeds 3.6, 7.5 and 12.8 m/s (trace, moderate, extensive; blast research, from memory) become
   30, 69 and 132 kPa in the lung through step 3. `contused` uses the middle band and a probability is reported, as
   `strike_model` does for fracture. Zones are half-ellipsoids under the patch, as deep as the pressure stays above
   each band.
6. Reported beside it: the viscous criterion `VC = u · x / D` (limit about 1 m/s) and the interface coefficients.

## Results (ASSUMED example strikers; `scripts/pressure_wave_demo.py`)

| Blow on the thorax | Wall (m/s) | Lung pressure (kPa) | Grade | P(contusion) | Contusion depth (cm) | VC (m/s) |
|---|---|---|---|---|---|---|
| Push, 20 kg at 2 m/s | 1.8 | 14 | none | 0.00 | – | 0.09 |
| Punch, 2.9 kg at 9.1 m/s | 5.4 | 47 | trace | 0.22 | – | 0.72 |
| Kick, 8 kg at 9 m/s | 6.9 | 63 | trace | 0.42 | – | 1.31 |
| Mace, 1.5 kg at 20 m/s | 10.9 | 108 | contusion | 0.80 | 7.9 | 2.41 |
| Same mace over a 2 cm gambeson | 8.2 | 77 | contusion | 0.56 | 5.2 | 1.83 |
| Punch on the head or the abdomen | – | – | no wave (quasi-static) | – | – | – |

Reading: a slow heavy push does nothing to the lung however much energy it has; a punch can leave a trace; a light
fast weapon bruises the lung to several centimetres; padding helps by making the moving patch wider and heavier.

Note on "when the rib holds": with the current `strike_model` table the punch, the kick and the mace above all break
a rib (midpoint 3.3 kN), so in this engine the wave usually comes together with a fracture. The wave is computed in
both cases and the result carries the `fractured` flag; the two injuries are independent in the model.

## Short pulses, and why the lung survives them

From muscle or bone into lung the impedance falls by a factor of 200 to 900. A pulse shorter than the wall transit
(blast, a ball stopped by a plate) transmits 0.4 % of its pressure through the bare chest wall and 99.8 % comes back
into the wall as tension: the spalling mechanism of blast injury at air interfaces. The model reports both
coefficients (`short_pulse_transmission`, `interface_reflection`) and the flag `lumped_valid`, and stops there:
spalling is not modelled, and the piston numbers are not to be trusted when `lumped_valid` is False. The loading time
of a ball on a plate is not `π √(μ / k)` either, so that case needs its own model before any claim.

## Event `ce-pressure-wave/1`

Same frame convention as `ce-fracture/1` and `ce-cavity/1`: origin at the contact point on the outermost surface, `z`
inward, `y` along the segment, `x` lateral; metres, seconds, canonical axes.

* `content_start_m`: `z` of the inner face of the wall. `patch_radius_m`: radius of the moving patch.
* `samples[]`: `z_m` (depth in the content), `arrival_s`, `peak_pressure_pa`, `grade`. The pressure at a sample is a
  half-sine of length `pulse_duration_s` after its arrival (`pressure_at`).
* `zones[]`: `grade`, `threshold_pa`, `depth_m`, `radius_m`, `volume_m3`.
* `summary`: wall speed, front speed, piston Mach number, pressure, bands, probability, grade, `fractured`, VC.
* `ce-pressure-wave-frames/1`: sampled playback (front depth and pressure per sample, per rendered frame).

`runtime/blender/ce_pressure_wave.py` builds the wall patch, the travelling front and one growing half-ellipsoid per
grade. Tested headless on Blender 5.3 only. A Godot player needs only `samples`, `zones` and the half-sine.

## Not modelled

Heart and great vessels (commotio cordis); reflections inside the lung and at the mediastinum; the two lungs as
separate bodies (the capsule has one cavity); breathing phase; gas in the bowel (it would make the abdomen carry a
wave too); damping in the parenchyma; striker compliance; spalling; a wave in the wall; oblique blows.

## To verify by reading (owner or a sourced pass)

Axelsson & Yelverton 1996 (wall-speed bands); Viano & Lau 1988 (VC limit); measured sound speed of lung at low
frequency; the 45° spread. Until then every threshold here is ASSUMED.
