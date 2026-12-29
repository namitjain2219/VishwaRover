"""Safety and behaviour tests of the dashboard (no hardware: SimRover + simulated cameras).

    python -m pytest tests/test_dashboard.py -v
"""
from __future__ import annotations

import copy
import json
import socket
import threading
import time

import pytest

from capture.sim import WORLD
from common.config import load_config
from dashboard.hub import EventLog, RoverHub, RunCancelled, SharedLink
from dashboard.jobs import plain_build_error
from dashboard.simulator import BENCH, SimRover


def until(check, timeout=3.0):
    end = time.time() + timeout
    while time.time() < end:
        if check():
            return True
        time.sleep(0.005)
    return bool(check())


class Page:
    """A pretend browser tab: answers status messages and holds buttons like the real page does."""

    def __init__(self, hub, tab="page-1"):
        self.hub, self.tab, self.frozen, self.holding, self.n = hub, tab, False, None, 0
        self.answers = []
        hub.take_control(tab)
        self.run = True
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        while self.run:
            n = self.hub.next_tick()
            if not self.frozen:
                self.n = n
                self.hub.alive(self.tab, n)
                if self.holding:
                    self.answers.append(self.hub.drive(self.tab, *self.holding, self.n))
            time.sleep(0.08)


@pytest.fixture
def rig():
    """(hub, rover, page) running in real time."""
    WORLD.reset()
    BENCH.reset()
    rovers = []

    def make():
        rovers.append(SimRover(auto_idle_s=1.0))
        return rovers[-1]
    hub = RoverHub(copy.deepcopy(load_config()), make, EventLog(), simulated=True).start()
    page = Page(hub)
    assert until(lambda: hub.contact == "OK" and not hub.disarm_wanted)
    yield hub, rovers, page
    page.run = False
    hub.close()
    for r in rovers:
        r._running = False
    BENCH.reset()


def moving(rovers):
    return rovers[-1].stopped_at is None


def texts(hub):
    return " | ".join(e["text"] for e in hub.events.after(0))


# ================================================================ STOP
def test_stop_blocks_driving_until_release(rig):
    hub, rovers, page = rig
    page.holding = ("a", "forward", 150)
    assert until(lambda: moving(rovers))
    hub.emergency_stop()
    assert until(lambda: not moving(rovers), 0.3)
    assert until(lambda: rovers[-1].estop)
    page.holding = ("b", "forward", 150)
    time.sleep(0.4)
    assert not moving(rovers) and any("Release" in a for a in page.answers)
    for refused in (hub.move(page.tab, "distance", 30), hub.explore(page.tab), hub.arm(page.tab, True), hub.go_home(page.tab)):
        assert "Release" in refused
    page.holding = None
    assert hub.release_stop(page.tab) == ""
    assert until(lambda: not rovers[-1].estop)
    time.sleep(0.2)
    assert not moving(rovers)                        # Release alone never moves the rover
    page.holding = ("c", "forward", 150)
    assert until(lambda: moving(rovers))


def test_a_press_that_was_held_through_stop_does_not_come_back(rig):
    hub, rovers, page = rig
    page.holding = ("a", "back", 150)
    assert until(lambda: moving(rovers))
    hub.emergency_stop()
    assert until(lambda: rovers[-1].estop)
    hub.release_stop(page.tab)
    time.sleep(0.5)                                  # the finger is still on the button
    assert not moving(rovers)


def test_stop_is_repeated_until_the_rover_confirms_it(rig):
    hub, rovers, page = rig
    rover, real, lost = rovers[-1], rovers[-1].send, []

    def lossy(text):
        if text == "E" and len(lost) < 4:
            lost.append(text)                        # Wi-Fi loses the first four
        else:
            real(text)
    rover.send = lossy
    hub.emergency_stop()
    assert not hub.snapshot()["stop"]["confirmed"]
    assert until(lambda: hub.snapshot()["stop"]["confirmed"], 2)
    assert len(lost) == 4


def test_stop_survives_an_esp32_restart(rig):
    hub, rovers, page = rig
    hub.emergency_stop()
    assert until(lambda: rovers[-1].estop)
    rovers[-1].estop, rovers[-1].t_boot = False, time.time()      # restarted: clock at 0, stop forgotten
    assert until(lambda: "restarted" in texts(hub))
    assert until(lambda: rovers[-1].estop)
    assert hub.move(page.tab, "distance", 30)


def test_any_tab_may_stop_but_only_the_one_in_control_may_drive_or_release(rig):
    hub, rovers, page = rig
    assert "Take control" in hub.drive("other-tab", "x", "forward", 150, page.n)
    assert "Take control" in hub.move("other-tab", "distance", 30)
    hub.emergency_stop()
    assert hub.release_stop("other-tab") and hub.stop_latched


# ================================================================ dead-man rules
def test_silent_page_stops_the_rover(rig):
    hub, rovers, page = rig
    page.holding = ("a", "back", 150)
    assert until(lambda: moving(rovers))
    page.frozen, t0 = True, time.time()
    assert until(lambda: not moving(rovers), 1)
    assert rovers[-1].stopped_at - t0 < 0.6
    page.frozen = False                              # wakes up with the button still down: must stay stopped
    time.sleep(0.4)
    assert not moving(rovers)


def test_old_drive_messages_arriving_late_do_not_drive(rig):
    hub, rovers, page = rig
    old = page.n
    time.sleep(1.0)
    assert "late" in hub.drive(page.tab, "late", "forward", 150, old)
    assert hub.drive(page.tab, "made-up", "forward", 150, 10 ** 9)
    time.sleep(0.2)
    assert not moving(rovers)


def test_page_gone_during_a_measured_move(rig):
    hub, rovers, page = rig
    assert hub.move(page.tab, "distance", -80) == ""
    assert until(lambda: moving(rovers))
    page.frozen, t0 = True, time.time()
    assert until(lambda: not moving(rovers), 4)
    assert rovers[-1].stopped_at - t0 < hub.page_lost_s + 0.7
    assert abs(rovers[-1].x) < 0.78                  # it did not just finish the move


def test_page_gone_while_exploring_stops_and_disarms(rig):
    hub, rovers, page = rig
    hub.arm(page.tab, True)
    assert until(lambda: rovers[-1].armed)
    assert until(lambda: rovers[-1].mode == "EXPLORE" and moving(rovers), 4)      # started by itself
    page.frozen = True
    assert until(lambda: rovers[-1].mode == "MANUAL" and not rovers[-1].armed, 4)
    time.sleep(1.3)                                  # longer than the idle time: still nothing
    assert not moving(rovers) and rovers[-1].mode == "MANUAL"


def test_autonomy_starts_disarmed_even_if_the_rover_was_armed():
    WORLD.reset(), BENCH.reset()
    rover = SimRover(auto_idle_s=30)
    rover.send("Y1")
    assert rover.armed
    hub = RoverHub(load_config(), lambda: rover, EventLog(), simulated=True).start()
    Page(hub)
    assert until(lambda: not rover.armed, 2)
    hub.close()


def test_touching_a_drive_button_takes_over_from_exploring(rig):
    hub, rovers, page = rig
    assert hub.explore(page.tab) == ""
    assert until(lambda: rovers[-1].mode == "EXPLORE")
    page.holding = ("a", "back", 150)
    assert until(lambda: rovers[-1].mode == "MANUAL" and moving(rovers))


def test_stop_ends_exploring_and_the_explorer_can_not_drive_on(rig):
    hub, rovers, page = rig
    hub.explore(page.tab)
    assert until(lambda: moving(rovers))
    hub.emergency_stop()
    assert until(lambda: not moving(rovers), 0.3)
    rovers[-1].mode = "EXPLORE"                      # even if the rover claimed to explore
    time.sleep(0.4)
    assert not moving(rovers)


# ================================================================ rover link
def test_lost_contact_is_shown_and_comes_back_without_moving(rig):
    hub, rovers, page = rig
    page.holding = ("a", "back", 150)
    assert until(lambda: moving(rovers))
    BENCH.link_cut = True
    assert until(lambda: hub.contact == "LOST", 2)
    snap = hub.snapshot(page.tab)
    assert snap["rover"] is None and snap["last_position"] is not None      # no old numbers shown as live
    assert not moving(rovers)
    BENCH.link_cut = False
    assert until(lambda: hub.contact == "OK", 2)
    time.sleep(0.3)
    assert not moving(rovers)


def test_a_failing_link_is_opened_again():
    WORLD.reset(), BENCH.reset()
    made = []

    def make():
        if not made:
            made.append(None)
            raise OSError("could not open port 'COM10': FileNotFoundError")
        made.append(SimRover())
        return made[-1]
    hub = RoverHub(load_config(), make, EventLog(), simulated=True).start()
    assert until(lambda: "not found" in hub.link_error, 1)
    assert until(lambda: hub.contact == "OK", 4)
    made[-1].read = lambda: (_ for _ in ()).throw(OSError("ClearCommError failed"))
    assert until(lambda: "unplugged" in hub.link_error, 2)
    assert until(lambda: hub.contact == "OK" and len(made) == 3, 5)
    hub.close()


def lose_messages(rover, how_many):
    """The next `how_many` one-time commands never reach the rover (as on weak Wi-Fi). Returns what did arrive."""
    real, left, arrived = rover.send, [how_many], []

    def send(text):
        if text.split()[0] in ("T", "D", "X", "G", "Z", "S"):
            if left[0] > 0:
                left[0] -= 1
                return
            arrived.append(text)
        real(text)
    rover.send = send
    return arrived


def test_a_lost_command_is_sent_again_but_done_only_once(rig):
    hub, rovers, page = rig
    arrived = lose_messages(rovers[-1], 2)
    assert hub.move(page.tab, "turn", 90) == ""
    assert until(lambda: hub.t.turning, 2.5)
    assert until(lambda: not hub.t.turning, 5)
    time.sleep(1.0)
    assert arrived == ["T 90"] and 80 < hub.t.heading_deg < 100
    arrived = lose_messages(rovers[-1], 1)
    hub.explore(page.tab)
    assert until(lambda: hub.t.mode == "EXPLORE", 2)
    lose_messages(rovers[-1], 2)
    hub.halt(page.tab)                                       # a lost ordinary stop is repeated too
    assert until(lambda: hub.t.mode == "MANUAL" and not moving(rovers), 2)


def test_a_command_never_starts_late(rig):
    hub, rovers, page = rig
    arrived = lose_messages(rovers[-1], 999)
    hub.move(page.tab, "distance", 30)
    assert until(lambda: "The rover did not start" in texts(hub), 5)
    rovers[-1].__dict__.pop("send")                          # messages get through again: nothing may happen now
    time.sleep(0.8)
    assert not moving(rovers) and not hub.t.driving
    lose_messages(rovers[-1], 1)
    hub.move(page.tab, "turn", 90)
    hub.emergency_stop()
    hub.release_stop(page.tab)
    time.sleep(1.0)
    assert not hub.t.turning and abs(hub.t.heading_deg) < 3 and arrived == []


def test_drive_home_turns_round_and_arrives(rig):
    hub, rovers, page = rig
    assert hub.move(page.tab, "distance", 60) == ""
    assert until(lambda: hub.t.driving, 2) and until(lambda: not hub.t.driving, 6)
    assert hub.t.home_dist > 0.4
    assert hub.go_home(page.tab) == ""
    assert until(lambda: hub.t.mode == "HOME" and hub.t.turning, 3)      # home is behind it: a measured turn, not a plain spin
    assert until(lambda: hub.t.mode == "PARKED", 15)
    assert hub.t.home_dist < 0.3 and not hub.t.need_help


def test_the_explorer_repeats_a_lost_turn_but_not_a_done_one():
    from types import SimpleNamespace
    from sensors.auto_explore import Explorer
    sent = []
    ex = Explorer(SimpleNamespace(planner_turn=sent.append, heartbeat=lambda: None), {})
    t = SimpleNamespace(turning=False, heading_deg=179.0)
    ex._send_turn(30, 0.0)
    assert not ex._turn_done(t, 0.1) and not ex._turn_done(t, 0.7) and sent == [30, 30]      # nothing happened: again
    t.turning = True
    assert not ex._turn_done(t, 1.0)
    t.turning, t.heading_deg = False, -151.0
    assert ex._turn_done(t, 4.0) and sent == [30, 30]
    ex._send_turn(30, 10.0)                                                                  # never answered: at most 4 times
    assert any(ex._turn_done(t, 10.0 + i * 0.1) for i in range(1, 40)) and len(sent) == 6


def test_programs_can_never_lift_a_stop_or_arm(rig):
    hub, rovers, page = rig
    link = SharedLink(hub, "test")
    hub.emergency_stop()
    link.release(), link.arm(True), link.drive_distance(30)
    time.sleep(0.3)
    assert rovers[-1].estop and not rovers[-1].armed and not moving(rovers)


def test_a_cancelled_recording_can_not_send_any_more(rig):
    hub, rovers, page = rig
    link, why = hub.begin_recording(page.tab)
    assert why == "" and "recording" in hub.move(page.tab, "distance", 30)
    hub.emergency_stop()
    with pytest.raises(RunCancelled):
        link.drive_distance(30)
    hub.end_recording()


# ================================================================ the whole program over a real connection
@pytest.fixture(scope="module")
def served(tmp_path_factory):
    import uvicorn
    from dashboard.server import Dashboard
    tmp = tmp_path_factory.mktemp("dash")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    cfg = copy.deepcopy(load_config())
    cfg.setdefault("dashboard", {})["port"] = port
    cfg["paths"]["recordings_dir"], cfg["paths"]["results_dir"] = str(tmp / "rec"), str(tmp / "res")
    dash = Dashboard(cfg, simulate=True)
    server = uvicorn.Server(uvicorn.Config(dash.app, host="127.0.0.1", port=port, log_level="error"))
    th = threading.Thread(target=server.run, daemon=True)
    th.start()
    assert until(lambda: dash.hub.contact == "OK" and dash.video.both_live() or dash.video.snapshot() is None, 10)
    yield dash, f"127.0.0.1:{port}"
    server.should_exit = True
    th.join(15)


class Browser:
    """A real WebSocket client that behaves like the page."""

    def __init__(self, address, tab):
        from websockets.sync.client import connect
        self.ws = connect(f"ws://{address}/ws", origin=f"http://{address}")
        self.ws.send(json.dumps({"id": tab}))
        self.hold, self.last, self.answers, self.open = None, {}, [], True
        self.th = threading.Thread(target=self._loop, daemon=True)
        self.th.start()
        assert until(lambda: self.last.get("t") == "status")

    def _loop(self):
        try:
            while self.open:
                m = json.loads(self.ws.recv())
                if m["t"] == "status":
                    self.last = m
                    self.say(t="alive", n=m["n"])
                    if self.hold:
                        self.say(t="drive", hold=self.hold, dir="back", speed=150, n=m["n"])
                elif m["t"] == "answer":
                    self.answers.append(m)
        except Exception:
            self.open = False

    def say(self, **m):
        self.ws.send(json.dumps(m))

    def kill(self):
        """Like a crashed or killed browser: the connection just ends."""
        self.open = False
        self.ws.socket.shutdown(socket.SHUT_RDWR)
        self.ws.socket.close()


def test_closing_the_page_while_driving_stops_the_rover(served):
    dash, address = served
    b = Browser(address, "closing")
    b.hold = "h1"
    assert until(lambda: dash.hub.link.stopped_at is None)
    time.sleep(0.3)
    t0 = time.time()
    b.kill()
    assert until(lambda: dash.hub.link.stopped_at is not None, 2)
    took = dash.hub.link.stopped_at - t0
    print(f"\npage killed while driving -> wheels stopped after {took * 1000:.0f} ms")
    assert took < 0.6
    assert until(lambda: dash.hub.owner is None, 4)


def test_other_web_sites_can_not_reach_the_rover(served):
    from websockets.exceptions import InvalidStatus
    from websockets.sync.client import connect
    import httpx
    dash, address = served
    with pytest.raises(InvalidStatus):
        connect(f"ws://{address}/ws", origin="https://evil.example")
    assert httpx.post(f"http://{address}/api/stop", headers={"origin": "https://evil.example"}).status_code == 403
    assert httpx.get(f"http://{address}/api/runs", headers={"host": "evil.example"}).status_code == 403
    for path in ("..%2f..%2fconfig/floor", "run_x/floor", "..%5cconfig/replay"):
        assert httpx.get(f"http://{address}/api/runs/{path}").status_code == 404
    assert not dash.hub.stop_latched


def test_stop_also_works_without_the_live_connection(served):
    import httpx
    dash, address = served
    assert httpx.post(f"http://{address}/api/stop", headers={"origin": f"http://{address}"}).status_code == 200
    assert until(lambda: dash.hub.t.estop)
    b = Browser(address, "releaser")
    until(lambda: b.last["rover"]["control"] == "mine", 3) or b.say(t="control")
    assert until(lambda: b.last["rover"]["control"] == "mine")
    b.say(t="unlock")
    assert until(lambda: not dash.hub.t.estop)
    b.kill()


def test_one_camera_off_leaves_the_other_live_and_recovers(served):
    dash, _ = served
    state = lambda: (dash.video.state("left"), dash.video.state("right"))
    assert until(lambda: state() == ("LIVE", "LIVE"), 5)
    BENCH.set("left_off", True)
    assert until(lambda: state()[0] == "RECONNECTING", 3)
    assert dash.video.live_picture(0) is None and dash.video.live_picture(1) is not None
    assert until(lambda: state()[0] == "OFFLINE", 7)
    n = dash.video.camera("right").frames
    time.sleep(0.5)
    assert state()[1] == "LIVE" and dash.video.camera("right").frames > n + 4
    assert dash.video.snapshot()["gap_ms"] is None and dash.video.snapshot()["left"]["fps"] is None
    BENCH.set("left_off", False)
    assert until(lambda: state() == ("LIVE", "LIVE"), 5)


def test_a_frozen_picture_is_not_called_live(served):
    dash, _ = served
    assert until(lambda: dash.video.state("right") == "LIVE", 5)
    BENCH.set("right_frozen", True)
    assert until(lambda: dash.video.state("right") != "LIVE", 3)
    assert dash.video.live_picture(1) is None
    BENCH.set("right_frozen", False)
    assert until(lambda: dash.video.state("right") == "LIVE", 6)


def test_record_from_the_page_and_stop_it(served):
    dash, address = served
    b = Browser(address, "recorder")
    b.say(t="control")
    assert until(lambda: b.last["rover"]["control"] == "mine" and dash.video.both_live(), 6)
    b.say(t="record", place="lab", steps=1)
    assert until(lambda: b.last["job"]["state"] == "done", 25), b.last["job"]
    run = dash.library.runs()[0]
    assert run["photos"] == 2 and run["simulated"] and run["can_build"]
    assert len(dash.library.replay(run["name"])["frames"]) == 2
    b.say(t="record", place="lab", steps=20)
    assert until(lambda: b.last["job"]["state"] == "running" and dash.jobs.recorder.idx >= 1, 15)
    b.say(t="stop")
    assert until(lambda: b.last["job"]["state"] == "failed", 6)
    assert "STOP was pressed" in b.last["job"]["text"]
    assert until(lambda: dash.hub.t.estop and dash.hub.link.stopped_at is not None)
    b.say(t="unlock")
    assert until(lambda: not dash.hub.t.estop)
    b.kill()


def test_build_errors_are_readable():
    assert "not calibrated" in plain_build_error(["Traceback", "FileNotFoundError: C:/x/stereo_params.yml not found - run"])
    assert "memory" in plain_build_error(["numpy.core._exceptions._ArrayMemoryError: Unable", "MemoryError: x"])
    from calibration.stereo_model import DAMAGED
    assert plain_build_error(["Traceback", f"ValueError: {DAMAGED}"]) == DAMAGED
    assert plain_build_error([])


def test_without_calibration_depth_says_so_and_the_rest_works():
    from dashboard.video import DepthWorker

    class NoVideo:
        pictures = {}

        def both_live(self):
            return True
    cfg = copy.deepcopy(load_config())
    cfg["paths"]["calibration_file"] = "calibration/not_there.yml"
    d = DepthWorker(NoVideo(), cfg).start()
    assert until(lambda: d.snapshot()["status"] == "UNCALIBRATED", 1)
    d.close()
