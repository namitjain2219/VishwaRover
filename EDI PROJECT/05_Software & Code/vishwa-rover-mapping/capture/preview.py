"""Live view of both cameras - use it for camera setup (4.1) and mounting (4.6).

Run:   python -m capture.preview              (low-quality stream2, smooth)
       python -m capture.preview --record     (full-quality stream1)
       python -m capture.preview --simulate   (no hardware)

Shows per camera: FPS, frame age, reconnects, sharpness, and the left-right time gap.
Keys:  G  horizontal guide lines on/off (both phones level? a height difference is fine)
       S  save the current pair as PNG (to the recordings folder)
       Q  quit
"""
from __future__ import annotations

import argparse
import datetime as dt

import cv2
import numpy as np

from capture.stereo_pair import StereoCamera, sharpness
from common.config import load_config, recordings_dir


def _panel(frame, stats: dict, width: int, guides: bool) -> np.ndarray:
    if frame is None:
        img = np.zeros((width * 9 // 16, width, 3), np.uint8)
        cv2.putText(img, f"{stats['name']}: no picture", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
        cv2.putText(img, str(stats.get("last_error", ""))[:60], (20, 80), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 1)
        return img
    h, w = frame.image.shape[:2]
    img = cv2.resize(frame.image, (width, round(h * width / w)), interpolation=cv2.INTER_AREA)
    if guides:
        for y in range(0, img.shape[0], img.shape[0] // 8):
            cv2.line(img, (0, y), (img.shape[1], y), (0, 255, 255), 1)
    text = (f"{stats['name']}  {stats['fps']:.1f} fps  age {stats['age_s'] or 0:.2f}s  "
            f"reconn {stats['reconnects']}  sharp {sharpness(frame):.0f}")
    cv2.putText(img, text, (10, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 3)
    cv2.putText(img, text, (10, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
    return img


def main() -> None:
    ap = argparse.ArgumentParser(description="Live view of both cameras")
    ap.add_argument("--record", action="store_true", help="show the full-quality stream")
    ap.add_argument("--simulate", action="store_true")
    ap.add_argument("--width", type=int, default=640, help="width of each camera panel")
    args = ap.parse_args()

    cfg = load_config()
    stereo = StereoCamera.from_config(cfg, "record" if args.record else "preview",
                                      sources=("sim", "sim") if args.simulate else None).start()
    guides = True
    try:
        while True:
            pair = stereo.latest_pair()
            st = stereo.stats()
            left = _panel(pair.left if pair else stereo.left.latest(), st["left"], args.width, guides)
            right = _panel(pair.right if pair else stereo.right.latest(), st["right"], args.width, guides)
            hgt = max(left.shape[0], right.shape[0])
            view = np.hstack([cv2.copyMakeBorder(p, 0, hgt - p.shape[0], 0, 0, cv2.BORDER_CONSTANT) for p in (left, right)])
            gap = f"left-right gap {pair.gap_ms:+.0f} ms" if pair else "waiting for both cameras..."
            cv2.putText(view, gap + "   [G] guides  [S] save pair  [Q] quit", (10, view.shape[0] - 12),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
            cv2.imshow("Vishwa Rover cameras", view)
            key = cv2.waitKey(30) & 0xFF
            if key in (ord("q"), 27):
                break
            if key == ord("g"):
                guides = not guides
            if key == ord("s") and pair:
                stamp = f"{dt.datetime.now():%Y%m%d_%H%M%S}"
                folder = recordings_dir(cfg) / "snapshots"
                folder.mkdir(parents=True, exist_ok=True)
                cv2.imwrite(str(folder / f"{stamp}_left.png"), pair.left.image)
                cv2.imwrite(str(folder / f"{stamp}_right.png"), pair.right.image)
                print(f"saved pair to {folder}")
    finally:
        stereo.stop()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
