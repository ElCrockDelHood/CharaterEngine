# A37 — Cavitation: temporary cavity of a projectile and tension cavitation

Status: ESTIMATE / ASSUMED, additive and opt-in (Decision 100). Code: `domain/materials/cavitation.py` (per-material
data), `domain/materials/organs.py` (organ-level materials), `domain/physics/cavitation.py` (models),
`domain/physics/cavity_event.py` (playable event `ce-cavity/1`), `scripts/cavity_events_demo.py` and
`runtime/blender/ce_cavity_event.py` (Blender importer); tests: `tests/unit/test_cavitation.py` (20) and
`tests/unit/test_cavity_event.py` (12). Spanish: `A37_CAVITATION.es.md`. Why: the owner asked for cavitation effects in every material where it is physically
possible. Nothing existing changes: `catalog.py`, `cut.py`, `blunt.py`, `strike_model.py`, `head_kinematics.py`, the
gameplay table and every earlier result stay as they are.

**No source was read in this pass.** The formulas come from energy balances and incompressibility (DERIVED); the
material parameters are ASSUMED or ESTIMATE, with ranges, and their only anchor is the typical size of temporary
cavities in ballistic gelatin, recalled and not re-read. The result is a plausible order of magnitude, not a
ballistic prediction.

## What "cavitation" means here

Two different phenomena share the name. A material can admit one, both or neither.

1. **Temporary cavity.** A fast projectile throws the tissue sideways; for a few milliseconds a cavity much wider than
   the projectile opens, then closes. It needs a material that flows or stretches and recoils: hydrated soft tissue
   and liquids.
2. **Tension cavitation** (cavitation proper). The absolute pressure in a liquid, or in a soft water-filled solid,
   falls so low that a void opens. It needs a continuous liquid phase.

## Answer per material

`v*` is the speed above which tissue is injured beyond the projectile's channel (sphere, `C_d` 0.45; in brackets for
a blade or a fist, `C_d` 1). The tension threshold is the pressure drop that is needed.

| Material | Temporary cavity | `v*` (m/s) | What over-stretching does | Tension cavitation (threshold) |
|---|---|---|---|---|
| Skin | yes | 116 (78) | splits (stellate) | yes (≈ 930 kPa, very stiff) |
| Fat | yes | 35 (23) | bruise | yes (≈ 98 kPa) |
| Muscle | yes | 79 (53) | bruise: opens between fibres and recoils | yes (≈ 137 kPa) |
| Tendon / fascia | dragged by the muscle | 65 (44) | tears at a small stretch | no |
| Brain | yes, enclosed by the skull | 16 (11) | tears | yes (≈ 98 kPa) |
| Lung | yes, small | 97 (65) | bruise | no |
| Solid organ (liver, spleen, kidney) | yes | 24 (16) | tears | yes (≈ 103 kPa) |
| Hollow viscus (bowel, bladder) | yes | 45 (30) | bruise | yes if liquid-filled (≈ 112 kPa) |
| Blood, cerebrospinal fluid | yes | n/a | a liquid cannot tear: it loads the wall that holds it | yes (≈ 95 kPa) |
| Cortical bone | no | | | no |
| Steel | no | | | no |
| Wool cloth, padded vest | no | | | no |
| Air | no | | | no |

Why not:

- **Cortical bone.** A brittle mineralised solid: it breaks at a strain of a few percent, so it cannot stretch and
  recoil, and it has no continuous liquid phase. Its strength is orders of magnitude above any tension reached here.
  A projectile's energy goes into fracture and fragments (A33 describes them for blows; not modelled for
  projectiles). Marrow and cancellous bone do hold liquid and can burst a long bone hydraulically: not modelled.
- **Steel.** A crystalline metal: a hole in steel is permanent plastic flow, not a cavity that opens and closes. It
  only behaves like a fluid above roughly 1 km/s, far beyond any weapon in this engine.
- **Cloth and padded vest.** Dry fibres and air. No liquid to cavitate and nothing that flows sideways; they only
  slow the projectile.
- **Air.** A gas has no liquid phase to rupture.
- **Tendon, tension cavitation.** Its elastic cavitation limit (`5E/6`, order 1 GPa) is far above its tensile
  strength: the fibres break long before a void can open.
- **Lung, tension cavitation.** An air-filled foam: a pressure drop only expands the gas already there. Its low
  density also makes the temporary cavity small, the physical reason the lung tolerates a gunshot better than the
  liver.

The catalogue has one `VISCERA` material (a lung-dominated thorax mix). Cavitation depends on what the cavity really
holds, so the module resolves it by region: head = brain, thorax = lung, abdomen and pelvis = hollow viscus (force
the liver with `viscera=SOLID_ORGAN`).

## Models

1. **Temporary cavity** (`temporary_cavity_through`). The projectile (mass `m`, area `A = π r_p²`, drag `C_d`)
   crosses the layered capsule along a diameter. In each medium the retarding force has the classical Poncelet form
   `F = A (½ ρ C_d v² + σ)`: the inertial term throws the medium sideways (the energy of the temporary cavity) and
   the strength term `σ` crushes the permanent channel (catalogue `crush_stress`; 150 MPa ASSUMED for bone). Per
   unit path the radial energy opens a cavity of radius `R` against `p_c = p_ambient + cavity_strength`:

   `R = r_p · √(1 + C_d ρ v² / (2 p_c))`

   Tissue that sat at radius `r0` ends with a hoop stretch `λ = √(1 + (R² − r_p²) / r0²)` (incompressible). It
   exceeds the medium's failure stretch `λ_f` inside `r_d = √((R² − r_p²) / (λ_f² − 1))`: that annulus is bruised
   where the tissue recoils (muscle, lung) or torn where it does not (brain, liver). The cavity section is averaged
   along the path over ± its own radius (ASSUMED rule), so a thin layer takes the cavity of what surrounds it. A
   layer thinner than the projectile is a *sheet*: its tear is reported in its row but is not a wound volume.
   Garments use areal density / thickness as their density.
2. **Confined cavity** (skull). The brain is nearly incompressible and the skull is a closed rigid box: the cavity
   cannot open and the radial energy compresses the content, `Δp = √(2 K E_r / V)`. The skull bursts if `Δp`
   exceeds `2 t σ_t / r`. Upper bound: the holes and the foramen magnum vent, and that is not modelled.
3. **Tension cavitation** (`tension_threshold_pa`, `contrecoup`). A liquid with nuclei cavitates when the absolute
   pressure reaches its vapour pressure: a drop of `p_ambient − p_v` (≈ 95 kPa at 37 °C). A soft solid adds its
   elastic limit `5E/6` (Gent & Lindley 1959 for a neo-Hookean solid, quoted from memory). In a head with linear
   acceleration `a` the pressure of the content varies by `ρ a L` along the blow; opposite the blow it drops by
   `f ρ a L` (`f` = 0.5 ASSUMED). `contrecoup` compares that drop with the threshold. It is an *onset possible* flag,
   not an injury probability: real onset depends on nuclei and on how long the tension lasts.

## Results

**Hand weapons.** Below 30 m/s (faster than any blade or fist in the move tables) the threshold of skin, muscle and
tendon is not reached. Where it is (fat, organs) the zone is of the order of the blade's thickness: around a 4 mm
blade, under 1 mm in fat and under 4 mm in brain. Conclusion: cuts and blows do not need cavitation and their models
stay as they are; this model is for projectiles. Tested.

**Musket ball** (lead, 17.5 mm, 31.8 g; 400 m/s = 2546 J near the muzzle, 150 m/s = 358 J spent):

| Zone | Speed | Left in the body | Exits | Temporary cavity (radius) | Bruise / tear (radius) | Note |
|---|---|---|---|---|---|---|
| Head | 400 m/s | 1557 J | yes | 9.5 cm (wider than the skull) | tear through the whole brain | skull bursts: 50 MPa against 16 MPa |
| Head | 150 m/s | 358 J | no, stops in the far bone | 2.9 cm | tear 4.1 cm | skull holds: 11 MPa |
| Thorax | 400 m/s | 1641 J | yes | 7.2 cm | bruise 4.9 cm | lung: bruise, not tear |
| Abdomen (bowel) | 400 m/s | 1497 J | yes | 9.4 cm | bruise 6.9 cm | |
| Abdomen (liver) | 400 m/s | | yes | | tear 11.5 cm | the whole organ |
| Thigh | 400 m/s | 1952 J | yes | 5.9 cm | bruise 3.4 cm | |
| Thigh | 150 m/s | 358 J | no, stops in the femur | 3.2 cm | bruise 1.8 cm | |
| Forearm | 400 m/s | 1176 J | yes | 5.3 cm | bruise 3.0 cm | cavity wider than the forearm: it bursts |

All of them go through the unchanged `assess_wound` as `Wound(GUNSHOT)`: depth = path below the skin, width = channel
plus the torn zone, energy = what the projectile leaves in the body.

**Blows to the head** (peak force from `strike_model.py`, acceleration from `head_kinematics.py`). Contrecoup
cavitation would only start at about 145 g in this skull:

| Blow | Linear acceleration | Concussion probability (A16) | Cavitation index (1 = onset possible) |
|---|---|---|---|
| Jab (1.5 kg, 6 m/s) | 40 g | 7 % | 0.28 |
| Hard straight (2.9 kg, 9.1 m/s) | 77 g | 76 % | 0.53 |
| Kick (5 kg, 12 m/s) | 119 g | 99 % | 0.82 |
| Baton (1 kg, 25 m/s) | 142 g | 99 % | 0.98 |

An ordinary knockout happens well below the cavitation threshold: rotation (A16) explains the concussion, not
cavitation. It stays available as a flag for extreme blows.

## From the simulation to Blender and the runtime: event `ce-cavity/1`

The owner's goal is to simulate with materials instead of designing or generating procedurally, and to take that
simulation to Blender for cinematography and to the runtime for gameplay. `cavity_event.py` turns the result into
playable data, in the style of `ce-fracture/1`:

- **Where:** entry point and a local frame (`z` inward along the path, `y` along the segment axis, `x` lateral), in
  canonical coordinates.
- **What:** one ring every 5 mm of path with shell, medium, projectile speed, permanent channel radius, peak cavity
  radius, injured radius and whether it bruises or tears. `summary` carries energies, exit, skull or segment burst
  and the wound width.
- **When:** `arrival_s` (when the projectile gets there, `t = ∫ ds / v`) and `duration_s` per ring. The ring opens and
  closes in a half-sine, `R(τ) = r_p + (R − r_p) · sin(π τ / T)`, and stays at the permanent channel. `T = 2 t_R`
  with `t_R = 0.915 · R · √(ρ / p_c)`, the Rayleigh collapse time (spherical result quoted from memory, used here for
  a cylindrical cavity: an order of magnitude, ASSUMED). It gives 3 to 16 ms for the musket ball. The real cavity
  pulsates several times with decreasing amplitude: one pulse is modelled.

`frames(event, fps, slow_motion)` returns the sampled playback, one entry per rendered frame. At 24 fps real time the
whole cavity lasts less than one frame, so it plays in slow motion (200× by default, about a second and a half).

**How to use it**

1. `python scripts/cavity_events_demo.py` writes to `builds/cavity_events/` eight events (head, thorax, abdomen with
   bowel and with liver, thigh, forearm; at 400 and 150 m/s), their frames (`ce-cavity-frames/1`) and
   `organ_materials.json`.
2. `blender -b --factory-startup --python runtime/blender/ce_cavity_event.py -- --input <event.json> --out
   <scene.blend> [--slow 200] [--preview <image.png>]` builds the scene: `ce_cavity` (the cavity wall, one shape key
   per frame), `ce_injury_zone_*` (the injured zone, one material per outcome), `ce_projectile` (the animated ball,
   hidden once it leaves) and the empty `ce_cavity_event` at the entry point, parent of all and carrying the summary
   as properties. Blender computes no physics: it evaluates the same pulse formula as `radius_at`.
3. Godot reads the same JSON. There is no GDScript player yet: the contract and the frames are there.

Tested with headless Blender 5.3 (`bpy` module): the scene builds, the animation opens and closes the cavity and the
preview render comes out. Not tested on Blender 3.6 or with the interface.

## Organ-level materials (`organs.py`)

Brain, lung, solid organ, hollow viscus, blood and cerebrospinal fluid, with mechanical parameters (with ranges) and
an OpenPBR look for rendering, and the same JSON dump as `material_table`. They sit beside the catalogue, not inside
it: `MATERIALS` is embedded in the material-sample results, and adding entries would move their recorded `sha256`.
Cavitation reads density and modulus from there. `bulk_density_kg_m3` gives the bulk density of a garment (areal
density / thickness).

## Constants

| Constant | Value | Range | State |
|---|---|---|---|
| Atmospheric pressure | 101 325 Pa | | definition |
| Vapour pressure of water at 37 °C | 6280 Pa | | handbook, not registered |
| Bulk modulus of water | 2.2 GPa | | handbook, not registered |
| Density of lead | 11 340 kg/m³ | | handbook, not registered |
| `C_d` of a sphere | 0.45 | 0.3–0.6 | ASSUMED |
| Bone penetration stress | 150 MPa | 100–200 MPa | ASSUMED |
| Bone tensile strength | 80 MPa | 50–150 MPa | ASSUMED |
| Contrecoup neutral fraction `f` | 0.5 | 0.5–1.0 | ASSUMED |
| Musket ball: diameter, speed | 17.5 mm, 400 m/s | 16.5–18.5 mm, 300–450 m/s | ASSUMED |
| `cavity_strength` and `failure_stretch` per medium | see `cavitation_table()` | with range | ASSUMED |
| Density and modulus of brain, lung, organs, blood | see `cavitation_table()` | with range | ESTIMATE |

## Not modelled

Yaw, deformation and fragmentation of the projectile (they multiply `C_d · A`); bone fragments from a projectile;
oblique paths; the pressure wave ahead of the projectile; collapse and re-expansion cycles of the cavity; blast;
spalling at air interfaces (lung, gut gas); cavitation in joints; steel plate (rejected on purpose, like in
`blunt.py`). The tear radius in the brain is the free-field one clipped to the skull: the cavity is confined, so it
is an upper bound.

## Corrections and improvements to the material system

Applied (2026-11-15, without moving any earlier result):

1. **`VISCERA` by organ.** Done in `organs.py`: brain, lung, solid organ, hollow viscus, blood and cerebrospinal
   fluid, with mechanics and look. The brain used the lung-dominated thorax mix before (600 kg/m³, off by a factor
   1.7). The earlier models (`blunt.py`, `cut.py`) still use `VISCERA`.
2. **Cloth density.** `CLOTH_WOOL` stores the fibre density (1300 kg/m³): the 3 mm coat of sample 2 is really about
   117 kg/m³, 11 times less. `bulk_density_kg_m3` gives the bulk value and the cavitation model uses it. The
   catalogue value is untouched.
3. **Bone stress.** The catalogue has a bone `crush_strain` without `crush_stress`. The cavitation model uses its own
   penetration stress (150 MPa, ASSUMED). The catalogue is untouched.

Not applied, and why:

- **Changing the values inside `catalog.py`** (items 1 to 3 in the catalogue itself): `material_table()` is embedded
  in the sample results and changes their recorded `sha256`. They have to be regenerated on the owner's machine with
  the full suite. A decision step, not a physics one.
- **Making `blunt.py` and `cut.py` use the organs:** moves head and abdomen wounds and the Godot reference
  (`strike_physics.json`). Same reason.
- **Dynamic properties** (stiffness against strain rate): no sourced values and no model consumes them yet. Adding
  them now would be a dead parameter.
- **Wave propagation** (sound speed per material, for lung contusion when the rib holds): a new model, not a
  correction. Done afterwards as A38 (`A38_PRESSURE_WAVE.md`, Decision 101).
- **Heart and great vessels as separate volumes:** needs geometry, not only materials.
- **Registering handbook values** in `source_registry`: needs the citations read, and no source was read in this pass.
