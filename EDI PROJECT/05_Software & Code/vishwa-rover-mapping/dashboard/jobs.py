"""The two long jobs of the page: record a run, build its map. One at a time.

Recording uses capture/record_run.py unchanged, through the hub's SharedLink and the shared cameras.
Building runs mapping/build_map.py as a separate program at low priority, so its heavy work can not
slow down the loop that watches over the rover, and it can be cancelled.
"""
from __future__ import annotations

import csv
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

from capture.record_run import RunRecorder, make_run_dir
from common.config import ROOT, project_dir, recordings_dir

IDLE = {"kind": None, "state": "idle", "done": 0, "total": 0, "text": "", "run": None}


class Jobs:
    def __init__(self, cfg: dict, hub, video, events, sim_rig=None):
        self.cfg, self.hub, self.video, self.events, self.sim_rig = cfg, hub, video, events, sim_rig
        self.job = dict(IDLE)
        self.recorder: RunRecorder | None = None
        self.run_epochs: dict[str, int] = {}         # run -> position zero point it was recorded with
        self._proc: subprocess.Popen | None = None
        self._cancelled = False
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    @property
    def busy(self) -> bool:
        return self.job["state"] == "running"

    def snapshot(self) -> dict:
        j = dict(self.job)
        if j["kind"] == "record" and self.recorder and self.busy:
            j["done"] = min(self.recorder.idx, j["total"])
        return j

    def close(self) -> None:
        self.cancel("the dashboard was closed")
        if self._thread:
            self._thread.join(6)

    def cancel(self, why: str = "cancelled from the page") -> None:
        if not self.busy:
            return
        if self.job["kind"] == "record":
            self.hub.cancel_recording(why)
        else:
            self._cancelled = True
            if self._proc:
                self._proc.terminate()

    # ================================================================ record
    def record(self, tab: str, place: str, steps: int) -> str:
        with self._lock:
            if self.busy:
                return "Another job is still running."
            if not self.video.stereo or not self.video.both_live():
                off = [s for s in ("left", "right") if self.video._state[s] != "LIVE"]
                return f"Recording needs both cameras live. Not live: {' and '.join(off)}."
            base = recordings_dir(self.cfg)
            if shutil.disk_usage(base).free < 500e6:
                return f"Less than 500 MB free on {base.anchor or base}. Free some space first."
            link, why = self.hub.begin_recording(tab)
            if why:
                return why
            try:
                steps = max(1, min(60, int(steps)))
                if self.sim_rig is not None:
                    place = f"sim-{place}" if not place.startswith("sim") else place
                out = make_run_dir(base, place[:40])
                if self.sim_rig is not None:         # simulated pictures need the simulated cameras' calibration
                    self.sim_rig.calibration().save(out / "stereo_params.yml")
                self.recorder = RunRecorder(self.cfg, self.video.stereo, link, out, place, log=lambda *_: None)
            except Exception as exc:
                self.hub.end_recording()
                return f"Could not start the recording: {exc}"
            self.run_epochs[out.name] = self.hub.epoch
            self.job = {"kind": "record", "state": "running", "done": 0, "total": steps + 1, "run": out.name,
                        "text": "Taking photos: drive, stop, photo"}
            self.events.add(f"Recording started: {steps} moves, a photo pair after each", "ok")
            self._thread = threading.Thread(target=self._record, args=(out, steps), name="record", daemon=True)
            self._thread.start()
            return ""

    def _record(self, out: Path, steps: int) -> None:
        first_event = self.events.after(0)[-1]["id"] - 1
        try:
            s = self.recorder.run(steps)
        except Exception as exc:
            s = {"pairs": self.recorder.idx, "aborted": f"error: {exc}"}
        finally:
            self.hub.end_recording()
            self.hub._send("S")
        why = re.sub(r"^error: ", "", s.get("aborted") or "")
        if self.sim_rig is not None:
            self._mark_simulated(out)
        with open(out / "events.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["t", "level", "text"])
            w.writerows([e["t"], e["level"], e["text"]] for e in self.events.after(first_event))
        n = s["pairs"]
        if why:
            self._finish("failed", n, f"Recording ended early: {why}. {n} photo pairs were kept.", "warn")
        else:
            self._finish("done", n, f"Recording finished: {n} photo pairs. Build the map next.", "ok")

    def _mark_simulated(self, out: Path) -> None:
        path, r = out / "meta.json", self.sim_rig
        try:
            meta = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
            meta.update(simulated=True, camera_mount={"forward_m": r.cam_forward, "left_m": r.baseline / 2,
                                                      "height_m": r.cam_height, "pitch_deg": 0.0})
            path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
        except (OSError, ValueError):
            pass

    def _finish(self, state: str, done: int, text: str, level: str) -> None:
        self.job.update(state=state, done=done, text=text)
        self.events.add(text, level)

    # ================================================================ build
    def results_dir(self) -> Path:
        return project_dir(self.cfg.get("paths", {}).get("results_dir", "results"))

    def build(self, run_dir: Path) -> str:
        with self._lock:
            if self.busy:
                return "Another job is still running."
            t = self.hub.t
            if t and t.mode in ("EXPLORE", "HOME"):
                return "The rover is driving by itself. Build the map when it has stopped."
            try:
                with open(run_dir / "poses.csv", newline="", encoding="utf-8") as f:
                    frames = sum(1 for _ in csv.DictReader(f))
            except OSError:
                return "This run has no poses.csv, so there is nothing to build from."
            if frames < 2:
                return f"This run has only {frames} photo pair(s). A map needs at least 2."
            self._cancelled = False
            self.job = {"kind": "build", "state": "running", "done": 0, "total": frames, "run": run_dir.name,
                        "text": "Starting the map builder"}
            self.events.add(f"Building the map from {frames} photo pairs")
            self._thread = threading.Thread(target=self._build, args=(run_dir, frames), name="build", daemon=True)
            self._thread.start()
            return ""

    def _build(self, run_dir: Path, frames: int) -> None:
        out, t0, tail = self.results_dir() / run_dir.name, time.time(), []
        cmd = [sys.executable, "-u", "-m", "mapping.build_map", str(run_dir), "--out", str(out)]
        env = {**os.environ, "PYTHONIOENCODING": "utf-8", "OMP_NUM_THREADS": str(max(2, (os.cpu_count() or 4) // 2))}
        flags = (subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW) if os.name == "nt" else 0
        try:
            self._proc = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                          text=True, encoding="utf-8", errors="replace", creationflags=flags)
            for line in self._proc.stdout:
                line = line.strip()
                tail = (tail + [line])[-30:] if line else tail
                m = re.match(r"\[(\d+)\]", line)
                if m:
                    self.job["done"] = min(self.job["done"] + 1, frames)
                    self.job["text"] = "Joining all photos into one surface" if self.job["done"] >= frames else "Placing each photo in the room"
                elif line.startswith("pose graph"):
                    self.job["text"] = "Straightening the path, then joining all photos"
            code = self._proc.wait()
        except Exception as exc:
            code, tail = -1, [str(exc)]
        self._proc = None
        if self._cancelled:
            self._finish("failed", self.job["done"], "Map building cancelled.", "warn")
        elif code == 0 and (out / "report.json").exists():
            self._finish("done", frames, f"Map ready after {time.time() - t0:.0f} s", "ok")
        else:
            self._finish("failed", self.job["done"], f"The map could not be built: {plain_build_error(tail)}", "danger")


def plain_build_error(tail: list[str]) -> str:
    last = next((x for x in reversed(tail) if re.match(r"^[\w.]*(Error|Exception|Interrupt)\b", x)), tail[-1] if tail else "")
    if "stereo_params.yml not found" in last:
        return "the cameras are not calibrated yet. Run the calibration photos first (start.py menu)."
    if "missing image" in last:
        return "a photo file is missing from the run folder."
    if "calibration was made at" in last:
        return "the photos have another size than the calibration. Use the same camera setting as during calibration."
    if "MemoryError" in last or "bad allocation" in last:
        return "the laptop ran out of memory. Close other programs and try again."
    return re.sub(r"^[\w.]*(Error|Exception):\s*", "", last)[:220] or "the map builder stopped without a message."
