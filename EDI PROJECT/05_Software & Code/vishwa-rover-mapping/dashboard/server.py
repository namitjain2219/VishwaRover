"""Vishwa Rover live dashboard: one web page, on this laptop only.

    python -m dashboard.server                 # real rover + both phones (addresses in config.yaml)
    python -m dashboard.server --simulate      # no hardware at all, marked SIMULATOR on the page

This program holds the rover link and both camera streams. Close other rover tools first.
Stop it with Ctrl+C: the rover is stopped and disarmed on the way out.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import socket
import struct
import sys
import threading
import time
import webbrowser
from contextlib import asynccontextmanager
from pathlib import Path

os.environ.setdefault("OPENCV_LOG_LEVEL", "ERROR")        # camera addresses must not end up on the screen
os.environ.setdefault("OPENCV_FFMPEG_LOGLEVEL", "-8")

from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route, WebSocketRoute
from starlette.staticfiles import StaticFiles
from starlette.websockets import WebSocketDisconnect

from capture.stereo_pair import StereoCamera
from common.config import load_config
from dashboard.hub import EventLog, RoverHub
from dashboard.jobs import Jobs
from dashboard.library import Library
from dashboard.video import DEPTH, LEFT, RIGHT, DepthWorker, VideoHub

HOST = "127.0.0.1"            # this laptop only, on purpose not a setting
STATIC = Path(__file__).parent / "static"
MAX_UNANSWERED = 30           # status messages a page may leave unanswered before it gets no more


class Dashboard:
    """Everything behind the page. Also used directly by the tests."""

    def __init__(self, cfg: dict | None = None, simulate: bool = False):
        self.cfg = cfg = cfg or load_config()
        self.simulate = simulate
        self.settings = cfg.get("dashboard", {}) or {}
        self.port = int(self.settings.get("port", 8420))
        self.events = EventLog()
        self.bench, rig, problem = None, None, ""
        if simulate:
            from capture.sim import WORLD
            from dashboard.simulator import BENCH, SimRover, room_view
            self.bench, rig = BENCH, room_view().rig
            BENCH.reset()
            WORLD.reset()
            make_link = SimRover
            stereo = StereoCamera.from_config(cfg, sources=("sim:left?scene=room", "sim:right?scene=room"), use_timing=False)
        else:
            make_link = self._open_real_link
            try:
                stereo = StereoCamera.from_config(cfg)
            except ValueError:
                stereo, problem = None, "No camera address in config.yaml"
        self.hub = RoverHub(cfg, make_link, self.events, simulated=simulate)
        self.video = VideoHub(cfg, stereo, self.events, problem)
        self.depth = DepthWorker(self.video, cfg, rig.calibration() if rig else None)
        self.jobs = Jobs(cfg, self.hub, self.video, self.events, rig)
        self.library = Library(cfg)
        self.app = build_app(self)

    def _open_real_link(self):
        from sensors.rover_link import RoverLink
        link = RoverLink(self.cfg["rover"])
        if link.transport == "serial":
            link._ser.write_timeout = 0.5            # a hanging cable must not freeze the loop that stops the rover
        return link

    def start(self) -> None:
        self.events.add("Dashboard started" + (" with the simulator" if self.simulate else ""))
        self.video.start()
        self.depth.start()
        self.hub.start()

    def close(self) -> None:
        self.jobs.close()
        self.hub.close()                             # stops and disarms the rover
        self.depth.close()
        self.video.close()

    def status(self, tab: str) -> dict:
        return {"rover": self.hub.snapshot(tab), "cameras": self.video.snapshot(), "depth": self.depth.snapshot(),
                "job": self.jobs.snapshot(), "bench": self.bench.as_dict() if self.bench else None}

    def hello(self) -> dict:
        d, r = self.cfg.get("drive", {}), self.cfg.get("rover", {})
        return {"t": "hello", "simulator": self.simulate, "speed": int(d.get("default_speed", 150)),
                "live_background": bool(self.settings.get("live_background", True)),
                "record_steps": int(self.settings.get("record_steps", 12)),
                "step_cm": self.cfg.get("capture", {}).get("step_cm", 30), "transport": r.get("transport")}

    # ================================================================ commands from the page
    def command(self, tab: str, m: dict) -> str:
        """Runs one command. Returns "" or, in plain words, why it was refused."""
        h, kind = self.hub, m.get("t")
        if kind == "stop":
            h.emergency_stop()
        elif kind == "drive":
            return h.drive(tab, str(m.get("hold"))[:40], m.get("dir"), int(m.get("speed", 0)), int(m.get("n", 0)))
        elif kind == "release":
            h.release_drive(tab, m.get("hold"))
        elif kind == "unlock":
            return h.release_stop(tab)
        elif kind == "halt":
            return h.halt(tab)
        elif kind == "move":
            return h.move(tab, m.get("kind"), float(m.get("value", 0)))
        elif kind == "arm":
            return h.arm(tab, bool(m.get("on")))
        elif kind == "explore":
            return h.explore(tab)
        elif kind == "home":
            return h.go_home(tab)
        elif kind == "set_home":
            return h.set_home(tab)
        elif kind == "control":
            h.take_control(tab)
        elif kind == "record":
            return self.jobs.record(tab, str(m.get("place") or "room"), int(m.get("steps", 12)))
        elif kind == "build":
            if h.snapshot(tab)["control"] != "mine":
                return "Another browser tab has control. Press Take control first."
            rec, _ = self.library.folders(str(m.get("run")))
            info = next((r for r in self.library.runs() if r["name"] == m.get("run")), None)
            if not rec or not info:
                return "This run was not found."
            return self.jobs.build(rec) if info["can_build"] else f"{info['why_not']}: this run can not be built into a map yet."
        elif kind == "cancel_job":
            self.jobs.cancel()
        elif kind == "bench" and self.bench:
            self.bench.set(str(m.get("name")), bool(m.get("on")))
        else:
            return "Unknown command."
        return ""


# ==================================================================== web server
def build_app(dash: Dashboard) -> Starlette:
    wake: set[asyncio.Event] = set()

    def allowed(conn) -> bool:
        """Only our own page may talk to us: another web site open in the same browser could otherwise
        connect to 127.0.0.1 and drive the rover."""
        hosts = {f"127.0.0.1:{dash.port}", f"localhost:{dash.port}"}
        origin = conn.headers.get("origin", "")
        return conn.headers.get("host") in hosts and (not origin or origin.split("://", 1)[-1] in hosts)

    @asynccontextmanager
    async def life(_app):
        loop = asyncio.get_running_loop()

        def ring():
            for e in list(wake):
                e.set()

        def picture():
            try:
                loop.call_soon_threadsafe(ring)
            except RuntimeError:                     # the server is shutting down
                pass
        dash.video.on_picture = picture
        await run_in_threadpool(dash.start)
        yield
        dash.video.on_picture = lambda: None
        await run_in_threadpool(dash.close)

    # ---------------------------------------------------------------- status + commands
    async def control(ws):
        if not allowed(ws):
            await ws.close(4403)
            return
        await ws.accept()
        try:
            first = json.loads(await asyncio.wait_for(ws.receive_text(), 5))
            tab = str(first["id"])[:60]
        except WebSocketDisconnect:                  # the page left before it said its name
            return
        except Exception:
            await ws.close(4400)
            return
        hub, answered, sent_n = dash.hub, [0], 0
        if hub.owner is None or hub.owner_closed or hub.owner == tab:
            hub.take_control(tab)
        await ws.send_text(json.dumps(dash.hello()))
        out = asyncio.Lock()

        async def say(obj):
            async with out:
                await ws.send_text(json.dumps(obj))

        async def listen():
            while True:
                m = json.loads(await ws.receive_text())
                if m.get("t") == "alive":
                    answered[0] = max(answered[0], int(m.get("n", 0)))
                    hub.alive(tab, int(m.get("n", 0)))
                    continue
                try:                                 # quick ones directly, slow ones (files, disk) beside the loop
                    slow = m.get("t") in ("record", "build", "cancel_job")
                    why = await run_in_threadpool(dash.command, tab, m) if slow else dash.command(tab, m)
                except Exception as exc:
                    why = f"That did not work: {exc}"
                await say({"t": "answer", "to": m.get("t"), "ref": m.get("hold"), "why": why})

        async def tell():
            nonlocal sent_n
            epoch, path_i, seen_i, event_id = -1, 0, 0, 0
            while True:
                if sent_n - answered[0] < MAX_UNANSWERED:
                    n = hub.next_tick()
                    answered[0], sent_n = max(answered[0], n - 1) if not sent_n else answered[0], n
                    msg = {"t": "status", "n": n, "now": time.time(), **await run_in_threadpool(dash.status, tab)}
                    with hub.lock:
                        if hub.epoch != epoch:
                            epoch, path_i, seen_i, msg["fresh"] = hub.epoch, 0, 0, True
                        msg["path"], path_i = hub.path[path_i:path_i + 2000], min(len(hub.path), path_i + 2000)
                        msg["seen"], seen_i = hub.seen_log[seen_i:seen_i + 4000], min(len(hub.seen_log), seen_i + 4000)
                    msg["events"] = dash.events.after(event_id)
                    if msg["events"]:
                        event_id = msg["events"][-1]["id"]
                    await say(msg)
                await asyncio.sleep(0.1)

        jobs = [asyncio.create_task(listen()), asyncio.create_task(tell())]
        try:
            await asyncio.wait(jobs, return_when=asyncio.FIRST_COMPLETED)
        finally:
            hub.page_closed(tab)
            for j in jobs:
                j.cancel()
            await asyncio.gather(*jobs, return_exceptions=True)

    # ---------------------------------------------------------------- pictures
    async def pictures(ws):
        """Sends the newest picture of each camera, and the next one only after the page has drawn it."""
        if not allowed(ws):
            await ws.close(4403)
            return
        await ws.accept()
        ready, bell = {LEFT: True, RIGHT: True, DEPTH: True}, asyncio.Event()
        want_depth, big = [False], [None]
        wake.add(bell)

        async def listen():
            while True:
                m = json.loads(await ws.receive_text())
                if "drawn" in m:
                    ready[int(m["drawn"])] = True
                if "depth" in m:
                    want_depth[0] = bool(m["depth"])
                if "large" in m:
                    big[0] = m["large"] if m["large"] in ("left", "right") else None
                bell.set()

        async def send():
            sent = {}
            while True:
                now = time.time()
                if want_depth[0]:
                    dash.depth.wanted_until = time.monotonic() + 2
                if big[0]:
                    dash.video.large[big[0]] = now + 2
                for ch in (LEFT, RIGHT, DEPTH):
                    p = dash.video.live_picture(ch)
                    if p and ready[ch] and (sent.get(ch) != p.seq) and (ch != DEPTH or want_depth[0]):
                        ready[ch], sent[ch] = False, p.seq
                        await ws.send_bytes(struct.pack("<BxxxIdd", ch, p.seq & 0xFFFFFFFF, p.t_arrival, time.time()) + p.jpeg)
                try:
                    await asyncio.wait_for(bell.wait(), 0.5)
                except asyncio.TimeoutError:
                    pass
                bell.clear()

        jobs = [asyncio.create_task(listen()), asyncio.create_task(send())]
        try:
            await asyncio.wait(jobs, return_when=asyncio.FIRST_COMPLETED)
        finally:
            wake.discard(bell)
            for j in jobs:
                j.cancel()
            await asyncio.gather(*jobs, return_exceptions=True)

    # ---------------------------------------------------------------- plain requests
    async def stop(request):
        """Second way in for STOP, used by the page when its live connection is down."""
        if not allowed(request):
            return Response(status_code=403)
        dash.hub.emergency_stop()
        return JSONResponse({"contact": dash.hub.contact})

    def reader(fn, kind="json"):
        async def answer(request):
            if not allowed(request):
                return Response(status_code=403)
            try:
                data = await run_in_threadpool(fn, request)
            except (FileNotFoundError, ValueError) as exc:
                return JSONResponse({"error": str(exc)}, status_code=404)
            except Exception as exc:
                return JSONResponse({"error": f"This map could not be read ({type(exc).__name__})."}, status_code=500)
            return JSONResponse(data) if kind == "json" else Response(data, media_type=kind)
        return answer

    lib, p = dash.library, lambda r, k: r.path_params[k]

    def floor(request):
        name = p(request, "name")
        return {**lib.floor(name), "same_zero": dash.jobs.run_epochs.get(name) == dash.hub.epoch}

    async def index(_request):
        return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-store"})

    class Fresh(StaticFiles):
        def file_response(self, *args, **kw):
            r = super().file_response(*args, **kw)
            r.headers["Cache-Control"] = "no-cache"
            return r

    app = Starlette(lifespan=life, routes=[
        Route("/", index),
        WebSocketRoute("/ws", control),
        WebSocketRoute("/ws/pictures", pictures),
        Route("/api/stop", stop, methods=["POST"]),
        Route("/api/runs", reader(lambda r: lib.runs())),
        Route("/api/runs/{name}/floor", reader(floor)),
        Route("/api/runs/{name}/shape/{kind}", reader(lambda r: lib.shape(p(r, "name"), p(r, "kind")), "application/octet-stream")),
        Route("/api/runs/{name}/replay", reader(lambda r: lib.replay(p(r, "name")))),
        Route("/api/runs/{name}/photo/{side}/{idx:int}", reader(
            lambda r: lib.photo(p(r, "name"), p(r, "side"), p(r, "idx"), int(r.query_params.get("w", 640))), "image/jpeg")),
        Mount("/static", Fresh(directory=STATIC)),
    ])
    app.state.dash = dash
    return app


def port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex((HOST, port)) != 0


def main() -> None:
    import uvicorn
    ap = argparse.ArgumentParser(description="Vishwa Rover live dashboard")
    ap.add_argument("--simulate", action="store_true", help="simulated rover and cameras, no hardware needed")
    ap.add_argument("--port", type=int, default=None)
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()
    cfg = load_config()
    if args.port:
        cfg.setdefault("dashboard", {})["port"] = args.port
    port = int((cfg.get("dashboard") or {}).get("port", 8420))
    url = f"http://{HOST}:{port}"
    if not port_free(port):                          # checked before anything touches the rover link
        sys.exit(f"Something already runs on {url}. If it is the dashboard, just open that address. "
                 "Otherwise change dashboard.port in config.yaml.")
    dash = Dashboard(cfg, simulate=args.simulate)
    print(f"\n  Vishwa Rover dashboard{' (SIMULATOR, no hardware)' if args.simulate else ''}\n  {url}\n  Ctrl+C stops it.\n")
    if not args.no_browser and (cfg.get("dashboard") or {}).get("open_browser", True):
        threading.Timer(1.5, webbrowser.open, (url,)).start()
    uvicorn.run(dash.app, host=HOST, port=port, log_level="warning", access_log=False, ws_max_size=65536,
                timeout_graceful_shutdown=2)


if __name__ == "__main__":
    main()
