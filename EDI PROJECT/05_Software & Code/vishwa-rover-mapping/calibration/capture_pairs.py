"""Task 5.2 - GUIDED capture of calibration photo pairs (no guessing which photos to take).

Run (cameras connected, rover still, someone holds the board in front of the cameras):
    python -m calibration.capture_pairs            # full-quality stream - the one we map with
    python -m calibration.capture_pairs --simulate # no hardware: synthetic board poses

Idea after AprilCal (Richardson, Strom & Olson, IROS 2013): the tool TELLS you where to hold
the board next, and saves a pair automatically only when it is useful:
  1. BOTH cameras see the board
  2. the board is held STILL (corners moved < 1 px between checks for 0.4 s) -> no blur
  3. the view is NEW: different place / size / tilt from every pair saved so far
It tracks 9 places in the picture (3x3), 3 distances (far / middle / near) and 4 tilts
(left / right / up / down) and shows what is still missing:
  "move the board to the TOP-LEFT", "bring it CLOSER", "tilt it to the LEFT" ...

Keys:  SPACE save now   U undo last   C finish + calibrate   Q quit
Photos go to <recordings_dir>/calib_<date>_<time>/left_000.png, right_000.png ...
"""
from __future__ import annotations

import argparse
import datetime as dt
import time
from dataclasses import dataclass

import cv2
import numpy as np

from calibration.boards import Board, Detection
from common.config import load_config, recordings_dir

DETECT_W = 960            # live detection runs on a smaller copy (fast); the saved photo is full size
POS_NAMES = [["TOP-LEFT", "TOP", "TOP-RIGHT"], ["LEFT", "CENTRE", "RIGHT"],
             ["BOTTOM-LEFT", "BOTTOM", "BOTTOM-RIGHT"]]


# ------------------------------------------------------------------ describing a view
@dataclass
class View:
    cx: float        # board centre, 0..1 across the picture
    cy: float        # 0..1 down the picture
    scale: float     # board size: sqrt(area share of the picture)
    tilt_h: float    # + = right edge looks bigger (board turned left), - = turned right
    tilt_v: float    # + = bottom edge bigger (top leans away), - = top edge bigger

    def vec(self) -> np.ndarray:
        return np.array([self.cx, self.cy, 2 * self.scale, 1.5 * self.tilt_h, 1.5 * self.tilt_v])

    @property
    def cell(self) -> tuple[int, int]:
        return min(2, int(self.cy * 3)), min(2, int(self.cx * 3))

    @property
    def size_class(self) -> int:              # 0 far, 1 middle, 2 near
        return 0 if self.scale < 0.22 else 2 if self.scale > 0.40 else 1

    @property
    def tilt_class(self) -> str:
        if max(abs(self.tilt_h), abs(self.tilt_v)) < 0.12:
            return "flat"
        if abs(self.tilt_h) >= abs(self.tilt_v):
            return "left" if self.tilt_h > 0 else "right"
        return "up" if self.tilt_v > 0 else "down"


def describe_view(det: Detection, board: Board, size) -> View | None:
    """Where/how big/how tilted the board is, from its corners (works for partial charuco too)."""
    if len(det) < 6:
        return None
    H, _ = cv2.findHomography(det.obj[:, :2].astype(np.float32), det.img.reshape(-1, 2), 0)
    if H is None:
        return None
    W, Ht = (board.cols - 1) * board.square, (board.rows - 1) * board.square
    quad = cv2.perspectiveTransform(np.array([[[0, 0]], [[W, 0]], [[W, Ht]], [[0, Ht]]], np.float32), H).reshape(4, 2)
    tl, tr, br, bl = quad
    w, h = size
    area = abs(cv2.contourArea(quad.astype(np.float32)))
    c = quad.mean(axis=0)
    edge = lambda a, b: float(np.linalg.norm(a - b)) + 1e-6
    return View(float(np.clip(c[0] / w, 0, 1)), float(np.clip(c[1] / h, 0, 1)), float(np.sqrt(area / (w * h))),
                float(np.log(edge(tr, br) / edge(tl, bl))), float(np.log(edge(bl, br) / edge(tl, tr))))


def is_novel(view: View, saved: list[View], min_dist: float = 0.12) -> bool:
    return all(np.linalg.norm(view.vec() - s.vec()) >= min_dist for s in saved)


def next_hint(saved: list[View], target: int) -> str:
    """What the person holding the board should do next."""
    if len(saved) >= target:
        return f"{target} pairs done - press C to calibrate (more variety still helps)"
    cells = {v.cell for v in saved}
    for r in range(3):
        for c in range(3):
            if (r, c) not in cells:
                return f"move the board to the {POS_NAMES[r][c]} of the picture"
    sizes = {v.size_class for v in saved}
    if 2 not in sizes:
        return "bring the board CLOSER (fill about half the picture)"
    if 0 not in sizes:
        return "move the board FURTHER away"
    tilts = {v.tilt_class for v in saved}
    for t, text in (("left", "turn the board to the LEFT (~30 deg)"), ("right", "turn the board to the RIGHT (~30 deg)"),
                    ("up", "tilt the board's top AWAY from the cameras"), ("down", "tilt the board's top TOWARDS the cameras")):
        if t not in tilts:
            return text
    return "keep going: new places + tilts, especially the picture CORNERS, near and far"


# ------------------------------------------------------------------ the capture logic (no GUI)
class GuidedCapture:
    def __init__(self, board: Board, out_dir, target: int = 30, still_px: float = 1.0, still_s: float = 0.4):
        self.board = board
        self.out = out_dir
        self.target = target
        self.still_px, self.still_s = still_px, still_s
        self.saved: list[View] = []
        self.files: list[tuple] = []
        self._prev = None            # (corners_left_small, corners_right_small)
        self._still_since = None
        self.status = "show the board to BOTH cameras"
        self.last_dets = (None, None)

    def _small(self, img):
        h, w = img.shape[:2]
        s = DETECT_W / w if w > DETECT_W else 1.0
        return (cv2.resize(img, (round(w * s), round(h * s)), interpolation=cv2.INTER_AREA) if s < 1 else img), s

    def offer(self, left: np.ndarray, right: np.ndarray, now: float | None = None, force: bool = False) -> bool:
        """Look at one live pair; save it if it is useful. Returns True if saved."""
        now = time.time() if now is None else now
        (ls, sl), (rs, _) = self._small(left), self._small(right)
        dl, dr = self.board.detect(ls, accurate=False), self.board.detect(rs, accurate=False)
        self.last_dets = (dl, dr)
        need = self.board.n_corners if self.board.kind == "chessboard" else int(0.6 * self.board.n_corners)
        if dl is None or dr is None or len(dl) < need or len(dr) < need:
            self.status = "board not seen by " + ("both cameras" if dl is None and dr is None else
                                                  "LEFT camera" if dl is None else "RIGHT camera" if dr is None
                                                  else "both fully - show more of it")
            self._prev, self._still_since = None, None
            return False
        # still? compare with the previous look (same corner IDs)
        moved = np.inf
        if self._prev is not None:
            moved = max(self._motion(self._prev[0], dl), self._motion(self._prev[1], dr))
        self._prev = (dl, dr)
        if moved > self.still_px:
            self._still_since = None
            self.status = "hold the board STILL ..."
            if not force:
                return False
        elif self._still_since is None:
            self._still_since = now
        if not force and now - self._still_since < self.still_s:
            self.status = "hold still ..."
            return False
        size = (ls.shape[1], ls.shape[0])
        view = describe_view(dl, self.board, size)
        if view is None:
            return False
        if not force and not is_novel(view, self.saved):
            self.status = "already have this view - " + next_hint(self.saved, self.target)
            return False
        self._save(left, right, view)
        return True

    @staticmethod
    def _motion(a: Detection, b: Detection) -> float:
        shared, ia, ib = np.intersect1d(a.ids, b.ids, return_indices=True)
        if len(shared) < 4:
            return np.inf
        return float(np.mean(np.linalg.norm(a.img[ia].reshape(-1, 2) - b.img[ib].reshape(-1, 2), axis=1)))

    def _save(self, left, right, view: View) -> None:
        i = len(self.files)
        lf, rf = self.out / f"left_{i:03d}.png", self.out / f"right_{i:03d}.png"
        if not (cv2.imwrite(str(lf), left) and cv2.imwrite(str(rf), right)):
            raise RuntimeError("could not save photos - disk full?")
        self.saved.append(view)
        self.files.append((lf, rf))
        self._still_since = None
        self.status = f"SAVED pair {i + 1}. Next: " + next_hint(self.saved, self.target)

    def undo(self) -> None:
        if self.files:
            for f in self.files.pop():
                f.unlink(missing_ok=True)
            self.saved.pop()
            self.status = "removed the last pair"

    def coverage_image(self, cell_px: int = 30) -> np.ndarray:
        """Small 3x3 map: green = place already covered."""
        img = np.zeros((3 * cell_px, 3 * cell_px, 3), np.uint8)
        counts = np.zeros((3, 3), int)
        for v in self.saved:
            counts[v.cell] += 1
        for r in range(3):
            for c in range(3):
                col = (0, min(255, 90 + 55 * counts[r, c]), 0) if counts[r, c] else (40, 40, 90)
                cv2.rectangle(img, (c * cell_px + 1, r * cell_px + 1), ((c + 1) * cell_px - 2, (r + 1) * cell_px - 2), col, -1)
        return img


# ------------------------------------------------------------------ front ends
def _draw(img, det: Detection | None, width=640):
    h, w = img.shape[:2]
    s = width / w
    view = cv2.resize(img, (width, round(h * s)), interpolation=cv2.INTER_AREA)
    if det is not None:
        k = width / min(w, DETECT_W)
        for p in det.img.reshape(-1, 2) * k:
            cv2.circle(view, (int(p[0]), int(p[1])), 3, (0, 255, 0), -1)
    return view


def run_live(cfg, board, out, target) -> GuidedCapture:
    from capture.stereo_pair import StereoCamera
    cap = GuidedCapture(board, out, target)
    with StereoCamera.from_config(cfg, "record") as stereo:
        if not stereo.wait_ready(15):
            raise RuntimeError(f"cameras not ready: {stereo.stats()}")
        while True:
            pair = stereo.latest_pair()
            key = cv2.waitKey(30) & 0xFF
            if pair is not None:
                cap.offer(pair.left.image, pair.right.image, force=(key == ord(" ")))
                L = _draw(pair.left.image, cap.last_dets[0])
                R = _draw(pair.right.image, cap.last_dets[1])
                view = np.hstack([L, R])
                cv2.putText(view, f"{len(cap.files)}/{target}  {cap.status}", (10, 25), cv2.FONT_HERSHEY_SIMPLEX,
                            0.6, (0, 0, 0), 4)
                cv2.putText(view, f"{len(cap.files)}/{target}  {cap.status}", (10, 25), cv2.FONT_HERSHEY_SIMPLEX,
                            0.6, (0, 255, 255), 1)
                cov = cap.coverage_image()
                view[-cov.shape[0] - 10:-10, 10:10 + cov.shape[1]] = cov
                cv2.imshow("Calibration capture  [SPACE save  U undo  C calibrate  Q quit]", view)
            if key == ord("u"):
                cap.undo()
            if key in (ord("q"), 27, ord("c")):
                break
    cv2.destroyAllWindows()
    cap.finish_with_calibration = key == ord("c")
    return cap


def run_simulated(board, out, target, seed=11) -> GuidedCapture:
    """Synthetic person holding the board: each pose is held for a few frames (so 'still' works)."""
    from calibration.synthetic import SyntheticStereo
    sim = SyntheticStereo(board, seed=seed)
    cap = GuidedCapture(board, out, target)
    t = 0.0
    for _ in range(400):
        if len(cap.files) >= target:
            break
        rvec, tvec = sim.random_pose()
        left = sim.render("left", rvec, tvec)
        right = sim.render("right", rvec, tvec) if left is not None else None
        if left is None or right is None:
            continue
        for _ in range(4):                 # held still for 4 checks, 0.2 s apart
            t += 0.2
            if cap.offer(left, right, now=t):
                break
    cap.finish_with_calibration = True
    return cap


def main() -> None:
    ap = argparse.ArgumentParser(description="Guided capture of stereo calibration photos")
    ap.add_argument("--simulate", action="store_true")
    ap.add_argument("--target", type=int, default=None)
    args = ap.parse_args()
    cfg = load_config()
    board = Board.from_config(cfg)
    target = args.target or int(cfg.get("calibration", {}).get("target_pairs", 30))
    out = recordings_dir(cfg) / f"calib_{dt.datetime.now():%Y%m%d_%H%M%S}"
    out.mkdir(parents=True)
    print(f"board: {board.describe()}   photos -> {out}")
    cap = run_simulated(board, out, target) if args.simulate else run_live(cfg, board, out, target)
    print(f"saved {len(cap.files)} pairs in {out}")
    if getattr(cap, "finish_with_calibration", False) and len(cap.files) >= 8:
        from calibration import calibrate
        import sys
        sys.argv = ["calibrate", str(out)] + (["--no-save"] if args.simulate else [])
        calibrate.main()


if __name__ == "__main__":
    main()
