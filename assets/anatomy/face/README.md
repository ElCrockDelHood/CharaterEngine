# Face heads: realistic and stylized, one topology (Decisions 95 and 96)

The meshes are **not** in this repository (Decision 46). `scripts/build_face_heads.py` builds them from the ICT-FaceKit
download in `C:/DEV/Assets/ICT-FaceKit/download`, whose `REGISTRO_DESCARGA.md` records the URL, the commit, the SHA-256
of each file and the Defender scan. The output goes to `C:/DEV/Assets/ICT-FaceKit/out/`.

| File | Tier | Style | Morph targets | Provenance |
|------|------|-------|---------------|------------|
| `face_head_realistic_game.glb` | Q1 | realistic | the 20 `GAME_FACE_SHAPES` | DERIVED |
| `face_head_realistic_cinema.glb` | Q3 | realistic | 51 ARKit shapes (no `tongueOut`) | DERIVED |
| `face_head_stylized_game.glb` | Q1 | stylized | 20 | ASSUMED |
| `face_head_stylized_cinema.glb` | Q3 | stylized | 51 | ASSUMED |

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
    godot --headless --path runtime/godot --script res://tools/ce_face_heads_check.gd -- C:/DEV/Assets/ICT-FaceKit/out

## Expressions: face capture, not hand-made poses

1. A face tracker records the performer. The intended tracker is MediaPipe Face Landmarker on a webcam. It is **not
   installed**: the licence of its model file has to be read first.
2. Its output is converted to `ce-face-capture-1` with `domain/rigging/face_capture.from_mediapipe`. The format holds
   ARKit names, weights in [0, 1], and Left/Right on the subject's sides.
3. In Blender, `ce_face_heads_check.py --capture` keys the weights onto the shape keys of either style. Both styles share
   the shape names and the topology, so one capture drives both.
4. `face_capture.coverage` reports which shapes the capture drove (RG-6 on captured data).

`tongueOut` can be neither captured nor shown: no source has it.
