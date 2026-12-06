"""Face capture with MediaPipe Face Landmarker -> ``ce-face-capture-1`` JSON (Decision 97).

Runs in its own venv outside the repo (MediaPipe pulls OpenCV, NumPy and Matplotlib; the project venv stays lean):

    C:/DEV/Proyectos/CharacterEngine/tools/face_capture_venv/Scripts/python.exe scripts/face_capture.py --camera 0 --seconds 10 -o take.json
    ... scripts/face_capture.py --video take.mp4 -o take.json
    ... scripts/face_capture.py --images frames_dir -o take.json        # still images, IMAGE mode

The model is ``<CE assets>/MediaPipe/download/face_landmarker.task`` (see ``infrastructure/paths.py``) (Apache 2.0, see its REGISTRO_DESCARGA.md).
Then key it in Blender: ``runtime/blender/ce_face_heads_check.py -- --capture take.json``. Nothing is sent anywhere;
frames are not stored, only the 52 scores per frame. MediaPipe's model card puts surveillance and identity recognition
out of scope; this tool only measures expressions.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from character_engine.domain.rigging.face_capture import MEDIAPIPE_BLENDSHAPES, from_mediapipe  # noqa: E402
from character_engine.infrastructure.paths import asset  # noqa: E402

MODEL = asset("MediaPipe", "download", "face_landmarker.task")


def _scores(result) -> list | None:
    if not result.face_blendshapes:
        return None
    cats = {c.category_name: c.score for c in result.face_blendshapes[0]}
    return [float(cats.get(n, 0.0)) for n in MEDIAPIPE_BLENDSHAPES]


def capture(args) -> dict:
    import cv2
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision

    image_mode = args.images is not None
    opts = vision.FaceLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(args.model)), output_face_blendshapes=True, num_faces=1,
        running_mode=vision.RunningMode.IMAGE if image_mode else vision.RunningMode.VIDEO)
    times, rows, missed = [], [], 0
    with vision.FaceLandmarker.create_from_options(opts) as lm:
        if image_mode:
            files = sorted(p for p in Path(args.images).iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg"))
            for k, p in enumerate(files):
                frame = cv2.cvtColor(cv2.imread(str(p)), cv2.COLOR_BGR2RGB)
                s = _scores(lm.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=frame)))
                if s is None:
                    missed += 1
                    continue
                times.append(k / args.fps)
                rows.append(s)
            source = f"mediapipe-face-landmarker images ({len(files)} files)"
        else:
            cap = cv2.VideoCapture(args.camera, cv2.CAP_DSHOW) if args.video is None else cv2.VideoCapture(str(args.video))
            fps = cap.get(cv2.CAP_PROP_FPS) or args.fps
            start, k = time.monotonic(), 0
            while cap.isOpened():
                ok, frame = cap.read()
                if not ok:
                    break
                t = k / fps if args.video else time.monotonic() - start
                if args.video is None and t > args.seconds:
                    break
                res = lm.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB,
                                                   data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)), int(t * 1000))
                s = _scores(res)
                if s is None:
                    missed += 1
                else:
                    times.append(t)
                    rows.append(s)
                k += 1
            cap.release()
            source = "mediapipe-face-landmarker " + (f"video {Path(args.video).name}" if args.video else f"camera {args.camera}")
    out = from_mediapipe(times, rows, args.fps, source=source)
    out["frames_without_face"] = missed
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--camera", type=int)
    src.add_argument("--video", type=Path)
    src.add_argument("--images", type=Path)
    ap.add_argument("--seconds", type=float, default=10.0)
    ap.add_argument("--fps", type=float, default=30.0)
    ap.add_argument("--model", type=Path, default=MODEL)
    ap.add_argument("-o", "--out", type=Path, required=True)
    a = ap.parse_args()
    data = capture(a)
    a.out.write_text(json.dumps(data, indent=1), encoding="utf-8")
    print(f"wrote {a.out}: {len(data['frames'])} frames, {data['frames_without_face']} without a face")
    return 0 if data["frames"] else 1


if __name__ == "__main__":
    sys.exit(main())
