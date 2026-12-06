# Face heads: realistic and stylized, one topology (Decisions 95, 96 and 97)

The meshes are **not** in this repository (Decision 46). `scripts/build_face_heads.py` builds them from the ICT-FaceKit
download in `C:/DEV/Proyectos/CharacterEngine/assets/ICT-FaceKit/download`, whose `REGISTRO_DESCARGA.md` records the URL, the commit, the SHA-256
of each file and the Defender scan. The output goes to `C:/DEV/Proyectos/CharacterEngine/assets/ICT-FaceKit/out/`.

| File | Tier | Style | Morph targets | Provenance |
|------|------|-------|---------------|------------|
| `face_head_realistic_game.glb` | Q1 | realistic | the 20 `GAME_FACE_SHAPES` | DERIVED |
| `face_head_realistic_game_lod1.glb` | Q1 | realistic | 20, on 8 301 vertices | DERIVED |
| `face_head_realistic_cinema.glb` | Q3 | realistic | all 52 ARKit shapes | DERIVED (`tongueOut` PLACEHOLDER) |
| `face_head_stylized_game.glb` | Q1 | stylized | 20 | ASSUMED |
| `face_head_stylized_game_lod1.glb` | Q1 | stylized | 20, on 8 301 vertices | ASSUMED |
| `face_head_stylized_cinema.glb` | Q3 | stylized | 52 | ASSUMED (`tongueOut` PLACEHOLDER) |

**Game LOD1 (Decision 97).**

- Blender 3.6 decimates the realistic game head: collapse to 30 %, X symmetry, then triangulate
  (`runtime/blender/ce_face_lod.py` → `out/lod1_topology.json`).
- Each LOD vertex is bound to the closest point of the full head (barycentric, offset ≤ 0.4 mm), and the 20 game shapes
  are carried through that binding.
- The stylized LOD is the same warp applied to the realistic LOD, so the two styles share the LOD topology as well.
- Measured on the GT 740M (`runtime/godot/tools/ce_face_perf.gd`, Godot 4.7 Compatibility, 1280×720, all shapes
  animated each frame):
  - two full game heads add about 5 ms to the frame;
  - two LOD1 heads add about 1.4 ms.

  The arena should use LOD1 in game.

**`tongueOut` (Decision 97)** is hand-modelled and marked **PLACEHOLDER**.

- No source has this shape. It moves only the ICT tongue dorsum (168 vertices found on the mesh) and its floor fold.
- It is sculpted on the jawOpen scan, so it is meant to be used with the mouth open:
  - the dorsum passes 0.9 cm above the lower incisor edge and ends 2.2 cm in front of it, over the lower lip;
  - it narrows as it lengthens (constant volume, Kier & Smith 1985).
- The parameters and the measured clearance are in `FACE_CONTRACT.json` → `shapes.hand_modelled`.
- It exists so that cinema RG-6 can count 52/52. A modeller can replace it at any time.

What this folder holds:

- `FACE_CONTRACT.json`:
  - the source (URL, commit, licence, SHA-256 of every input);
  - the topology: 26 719 vertices, the triangles hash, the part index ranges and the landmark vertices;
  - the nine vertex groups, as runs of indices;
  - the ICT → ARKit mapping;
  - the frame transform;
  - the head measures against ANSUR II;
  - the stylize parameters with their provenance;
  - RG-6 measured on the meshes;
  - the SHA-256 of each GLB.
- One Decision 90 manifest per GLB. They are MIT with attribution and pass the game licence gate. The MIT notice is in
  `NOTICE` §6 and must ship with any build that includes the heads.

**Regenerate and check:**

    python scripts/build_face_heads.py
    python scripts/build_face_heads.py --check

**Engine checks:**

    blender -b --factory-startup --python runtime/blender/ce_face_heads_check.py -- [--capture capture.json]
    godot --headless --path runtime/godot --script res://tools/ce_face_heads_check.gd -- C:/DEV/Proyectos/CharacterEngine/assets/ICT-FaceKit/out

## Expressions: face capture, not hand-made poses

1. A face tracker records the performer: MediaPipe Face Landmarker, on a webcam or on a video.
   - It has been installed since Decision 97: its model cards say Apache 2.0, and the download is registered in
     `C:/DEV/Proyectos/CharacterEngine/assets/MediaPipe/REGISTRO_DESCARGA.md`.
   - It runs in its own venv:

         C:/DEV/Proyectos/CharacterEngine/tools/face_capture_venv/Scripts/python.exe scripts/face_capture.py --camera 0 --seconds 10 -o take.json

   - Frames are not stored and nothing leaves the PC.
   - A loopback test, where MediaPipe reads renders of the posed heads, recovers the posed shapes
     (`builds/reports/face_heads/`).
2. Its output is converted to `ce-face-capture-1` with `domain/rigging/face_capture.from_mediapipe`. The format holds
   ARKit names, weights in [0, 1], and Left/Right on the subject's sides.
3. In Blender, `ce_face_heads_check.py --capture` keys the weights onto the shape keys of either style. Both styles share
   the shape names and the topology, so one capture drives both.
4. `face_capture.coverage` reports which shapes the capture drove (RG-6 on captured data).

`tongueOut` cannot be captured: MediaPipe does not output it. It has to be keyed by hand.
