"""The dashboard page in a real browser (Microsoft Edge, no window), with the simulated rover and cameras.

    python -m pytest tests/test_dashboard_browser.py -v

Skipped when Playwright or Edge is not there. Set DASH_SHOTS=<folder> to keep screenshots.
The wheels' own clock (SimRover.stopped_at) says when the rover stopped, not the page.
"""
from __future__ import annotations

import copy
import os
import re
import socket
import subprocess
import sys
import threading
import time

import pytest

sync_api = pytest.importorskip("playwright.sync_api")
import uvicorn                                                                     # noqa: E402

from capture.sim import WORLD                                                      # noqa: E402
from common.config import load_config                                              # noqa: E402
from dashboard.server import Dashboard                                  # noqa: E402
from dashboard.simulator import BENCH                                              # noqa: E402
from tests.test_dashboard import until                                             # noqa: E402

with socket.socket() as _s:                                                         # a free port, so groups can run side by side
    _s.bind(("127.0.0.1", 0))
    PORT = _s.getsockname()[1]
URL = f"http://127.0.0.1:{PORT}/"


@pytest.fixture(scope="module")
def dash(tmp_path_factory):
    WORLD.reset()
    BENCH.reset()
    cfg = copy.deepcopy(load_config())
    base = tmp_path_factory.mktemp("dash")
    cfg.setdefault("dashboard", {})["port"] = PORT
    cfg["paths"]["recordings_dir"], cfg["paths"]["results_dir"] = str(base / "rec"), str(base / "res")
    d = Dashboard(cfg, simulate=True)
    server = uvicorn.Server(uvicorn.Config(d.app, host="127.0.0.1", port=PORT, log_level="error"))
    th = threading.Thread(target=server.run, daemon=True)
    th.start()
    assert until(lambda: server.started, 10)
    yield d
    server.should_exit = True
    until(lambda: not th.is_alive(), 15)
    BENCH.reset()


@pytest.fixture(scope="module")
def edge():
    with sync_api.sync_playwright() as p:
        try:
            b = p.chromium.launch(channel="msedge", args=["--enable-gpu", "--use-angle=d3d11"])
        except sync_api.Error as e:
            pytest.skip(f"Edge can not be started: {str(e)[:80]}")
        yield b
        b.close()


@pytest.fixture
def page(dash, edge):
    BENCH.reset()
    ctx = edge.new_context(viewport={"width": 1366, "height": 768})
    pg = ctx.new_page()
    pg.set_default_timeout(7000)
    pg.faults = []
    pg.on("pageerror", lambda e: pg.faults.append(str(e)))
    pg.goto(URL)
    pg.click("#enter")
    pg.wait_for_selector("#release", state="attached")
    pg.wait_for_function("() => document.querySelectorAll('.cam .live').length === 2 && !document.querySelector('[data-dir=forward]').disabled", timeout=12000)
    yield pg
    assert pg.faults == []
    ctx.close()
    BENCH.reset()
    dash.hub.emergency_stop()
    assert until(lambda: rover(dash).stopped_at is not None)
    dash.hub.take_control("cleaner")
    until(lambda: dash.hub.release_stop("cleaner") == "" and not rover(dash).estop)
    dash.hub.page_closed("cleaner")
    time.sleep(0.3)


def rover(dash):
    return dash.hub.link


def moving(dash):
    return rover(dash).stopped_at is None


def shot(pg, name):
    if os.environ.get("DASH_SHOTS"):
        pg.screenshot(path=os.path.join(os.environ["DASH_SHOTS"], name + ".png"))


def press(pg, selector):
    box = pg.locator(selector).bounding_box()
    pg.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    pg.mouse.down()


def cam(pg, i):
    return pg.locator(".cam header b").nth(i).inner_text()


def drawn(pg, i):
    """A number that changes when the camera picture on the page changes."""
    return pg.evaluate("i => { const c = document.querySelectorAll('.cam canvas')[i], d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let s = 0; for (let k = 0; k < d.length; k += 97) s = (s * 31 + d[k]) >>> 0; return s; }", i)


# ---------------------------------------------------------------- driving and STOP
def test_hold_a_button_drives_and_letting_go_stops(dash, page):
    press(page, "[data-dir=forward]")
    assert until(lambda: moving(dash))
    time.sleep(1.5)
    assert moving(dash)
    t = time.time()
    page.mouse.up()
    assert until(lambda: not moving(dash), 1)
    took = 1000 * (rover(dash).stopped_at - t)
    print(f"\nletting go -> wheels at rest after {took:.0f} ms")
    assert took > 0                                  # it was still driving until the button came up
    press(page, "[data-dir=forward]")
    shot(page, "driving")
    page.mouse.up()


@pytest.mark.parametrize("how", ["button", "space", "space in a text field"])
def test_stop_from_button_and_keyboard_blocks_until_release(dash, page, how):
    page.keyboard.down("s")
    assert until(lambda: moving(dash))
    if how == "button":
        press(page, "#stop")
        page.mouse.up()
    else:
        if "field" in how:
            page.keyboard.up("s")
            page.focus("#place")
        page.keyboard.press("Space")
        assert page.input_value("#place") == ""
    assert until(lambda: rover(dash).estop and not moving(dash), 1)
    page.wait_for_selector("#al-stop:not([hidden])")
    page.wait_for_function("() => document.querySelector('#al-stop p').textContent.includes('confirms')")
    shot(page, "stopped")
    page.keyboard.up("s")
    page.evaluate("document.activeElement.blur()")
    page.keyboard.down("w")
    time.sleep(0.6)
    assert not moving(dash)
    page.keyboard.up("w")
    assert page.locator("[data-dir=forward]").is_disabled()
    page.click("#release")
    page.wait_for_function("() => !document.querySelector('[data-dir=forward]').disabled")
    assert not moving(dash) and not rover(dash).estop
    page.keyboard.down("w")
    assert until(lambda: moving(dash))
    page.keyboard.up("w")
    assert until(lambda: not moving(dash))


def test_closing_the_page_while_driving_stops_the_rover(dash, edge):
    times = []
    for _ in range(4):
        ctx = edge.new_context(viewport={"width": 1366, "height": 768})
        pg = ctx.new_page()
        pg.set_default_timeout(7000)
        pg.goto(URL)
        pg.click("#enter")
        pg.wait_for_function("() => !document.querySelector('[data-dir=forward]').disabled")
        press(pg, "[data-dir=back]")
        assert until(lambda: moving(dash))
        time.sleep(0.5)
        t = time.time()
        pg.close()
        assert until(lambda: not moving(dash), 3)
        times.append(1000 * (rover(dash).stopped_at - t))
        ctx.close()
    print("\npage closed while driving -> wheels at rest after", ", ".join(f"{x:.0f}" for x in times), "ms")
    assert max(times) < 1000


def test_a_page_that_hangs_while_driving_stops_the_rover(dash, page):
    press(page, "[data-dir=back]")
    assert until(lambda: moving(dash))
    page.evaluate("() => { setTimeout(() => { const end = Date.now() + 3000; while (Date.now() < end); }, 30); }")
    t = time.time() + 0.03
    assert until(lambda: not moving(dash), 2.5)
    print(f"\npage hangs while driving -> wheels at rest after {1000 * (rover(dash).stopped_at - t):.0f} ms")
    page.wait_for_function("() => true")
    page.mouse.up()


def test_losing_the_window_focus_stops_the_rover(dash, page):
    page.keyboard.down("w")
    assert until(lambda: moving(dash))
    page.evaluate("dispatchEvent(new Event('blur'))")
    assert until(lambda: not moving(dash), 1)
    time.sleep(0.4)
    assert not moving(dash)                          # the key is still down, but that press is over
    page.keyboard.up("w")


def test_when_the_program_ends_nothing_looks_live(edge):
    with socket.socket() as k:
        k.bind(("127.0.0.1", 0))
        port = k.getsockname()[1]
    program = subprocess.Popen([sys.executable, "-m", "dashboard.server", "--simulate", "--no-browser", "--port", str(port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        assert until(lambda: socket.socket().connect_ex(("127.0.0.1", port)) == 0, 20)
        ctx = edge.new_context(viewport={"width": 1366, "height": 768})
        pg = ctx.new_page()
        pg.goto(f"http://127.0.0.1:{port}/")
        pg.click("#enter")
        pg.wait_for_function("() => document.querySelectorAll('.cam .live').length === 2", timeout=15000)
    finally:
        program.kill()
    pg.wait_for_selector("#al-gone:not([hidden])", timeout=6000)
    time.sleep(0.5)
    shot(pg, "program_gone")
    assert pg.locator(".cam .live").count() == 0 and pg.inner_text("#n-ahead") == "No data"
    assert drawn(pg, 0) == 0 and drawn(pg, 1) == 0
    ctx.close()


def test_watching_tab_can_take_control_and_release_while_stopped(dash, page):
    """29 Dec 2026: Take control was hidden while stopped, so a second tab could never press Release."""
    other = page.context.new_page()
    try:
        other.goto(URL)
        other.click("#enter")
        other.keyboard.press("Space")
        other.wait_for_selector("#al-stop", state="visible")
        assert other.is_disabled("#release")
        other.click("#take")
        other.click("#release")                      # waits until it is enabled
        other.wait_for_selector("#al-stop", state="hidden")
    finally:
        other.close()


def test_second_tab_can_only_watch_and_stop(dash, page):
    other = page.context.new_page()
    other.goto(URL)
    other.click("#enter")
    other.wait_for_selector("#al-ctrl:not([hidden])")
    shot(other, "second_tab")
    assert other.locator("[data-dir=forward]").is_disabled() and not other.locator("#stop").is_disabled()
    other.keyboard.press("Space")
    assert until(lambda: rover(dash).estop)
    other.close()


# ---------------------------------------------------------------- cameras
def test_one_camera_off_the_other_plays_on_and_it_recovers(dash, page):
    page.click("#simplate")
    page.check("[name=left_off]")
    page.wait_for_function("() => document.querySelector('.cam b').textContent.includes('OFFLINE')", timeout=12000)
    page.click("#simplate")
    shot(page, "left_offline")
    assert "LIVE" in cam(page, 1)
    press(page, "[data-dir=left]")                   # turning changes what a working camera shows
    a = drawn(page, 1)
    time.sleep(1)
    assert drawn(page, 1) != a
    page.mouse.up()
    assert page.locator(".cam .plate").nth(0).is_visible() and drawn(page, 0) == 0
    BENCH.set("left_off", False)
    page.wait_for_function("() => document.querySelectorAll('.cam .live').length === 2", timeout=15000)
    assert drawn(page, 0) != 0


def test_a_frozen_picture_is_taken_away(dash, page):
    BENCH.set("left_frozen", True)
    page.wait_for_function("() => /RECONNECTING|OFFLINE/.test(document.querySelector('.cam b').textContent)", timeout=6000)
    assert drawn(page, 0) == 0 and "LIVE" in cam(page, 1)


def test_enlarging_a_camera_keeps_stop_and_both_feeds(dash, page):
    page.click(".cam[data-ch='1'] .eye")
    page.wait_for_function("() => { const c = document.querySelector('#zoom canvas'); return c.getContext('2d').getImageData(c.width / 2, c.height - 9, 1, 1).data[3] === 255; }")
    shot(page, "enlarged")
    assert page.locator("#stop").is_visible() and page.locator(".cam canvas").nth(0).is_visible()
    page.keyboard.press("Escape")
    assert page.locator("#zoom").is_hidden()


# ---------------------------------------------------------------- link, autonomy, warnings
def test_lost_link_is_impossible_to_miss_and_comes_back(dash, page):
    BENCH.set("link_cut", True)
    page.wait_for_selector("#al-lost:not([hidden])", timeout=4000)
    time.sleep(1)
    shot(page, "link_lost")
    assert "No contact" in page.inner_text("#al-lost") and page.locator("[data-dir=forward]").is_disabled()
    BENCH.set("link_cut", False)
    page.wait_for_selector("#al-lost", state="hidden", timeout=8000)
    page.wait_for_function("() => !document.querySelector('[data-dir=forward]').disabled", timeout=5000)


def test_autonomy_is_obvious_counts_down_and_a_drive_button_takes_over(dash, page):
    assert "Disarmed" in page.inner_text("#f-auto")
    page.click("#arm")
    page.wait_for_function("() => /ARMED, \\d+ s/.test(document.querySelector('#f-auto').textContent)")
    page.wait_for_selector("#al-auto:not([hidden])", timeout=12000)
    shot(page, "countdown")
    page.wait_for_function("() => document.querySelector('#f-mode').textContent.includes('EXPLORE')", timeout=16000)
    assert until(lambda: moving(dash), 5)
    shot(page, "exploring")
    page.keyboard.down("s")
    page.wait_for_function("() => document.querySelector('#f-mode').textContent.includes('MANUAL')", timeout=3000)
    page.keyboard.up("s")
    page.click("#arm")
    page.wait_for_function("() => document.querySelector('#f-auto').textContent.includes('Disarmed')")


def test_obstacle_stops_forward_and_is_told_in_plain_words(dash, page):
    BENCH.set("obstacle", True)
    page.wait_for_function("() => document.querySelector('#f-path').textContent.includes('STOP')", timeout=4000)
    shot(page, "obstacle")
    assert re.search(r"\d+ cm", page.inner_text("#events"))
    page.keyboard.down("w")
    time.sleep(0.5)
    assert not moving(dash)
    page.keyboard.up("w")


@pytest.mark.parametrize("size", [(1366, 768), (1366, 650), (1920, 1080), (1920, 950)])
def test_page_fits_without_hiding_stop(dash, page, size):
    page.set_viewport_size({"width": size[0], "height": size[1]})
    time.sleep(0.6)
    shot(page, f"fit_{size[0]}x{size[1]}")
    seen = page.evaluate("""() => { const out = [], W = innerWidth, H = innerHeight;
        for (const e of document.querySelectorAll('#stop, #dock button, #dock input, #dock select, .cam, .nums dd, .checks li, .field, #f-auto dd')) {
            const r = e.getBoundingClientRect(); if (r.width && (r.left < -1 || r.top < -1 || r.right > W + 1 || r.bottom > H + 1)) out.push(e.id || e.className || e.textContent); }
        for (const e of document.querySelectorAll('button, .field dd, .nums dd, .checks li, .blindnote, .cam header')) if (e.offsetParent && e.scrollWidth > e.clientWidth + 1) out.push('cut off: ' + (e.id || e.textContent));
        const box = document.querySelector('.nums'); if (box.scrollHeight > box.clientHeight + 1) out.push('numbers overflow ' + box.scrollHeight + '>' + box.clientHeight);
        const s = document.querySelector('#stop').getBoundingClientRect(); if (document.elementFromPoint(s.x + s.width / 2, s.y + s.height / 2).closest('#stop') === null) out.push('STOP covered');
        for (const e of document.querySelectorAll('.checks li, .nums dd, #dock button, #dock h2')) { const r = e.getBoundingClientRect(); if (!e.contains(document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2))) out.push('covered: ' + e.textContent); }
        const m = document.querySelector('#map').getBoundingClientRect(); if (m.width * m.height < 0.25 * W * H) out.push('map only ' + Math.round(100 * m.width * m.height / W / H) + '%');
        return out; }""")
    assert seen == []


# ---------------------------------------------------------------- record, build, look
def test_record_build_view_and_replay_from_the_page(dash, page):
    page.fill("#place", "test-room")
    page.fill("#steps", "5")
    page.click("#record")
    page.wait_for_function("() => document.querySelector('#jobcount').textContent.includes('photo pair')")
    assert page.locator("[data-dir=forward]").is_disabled()              # the recording has the wheels
    page.wait_for_function("() => /photo pair [3-6] of/.test(document.querySelector('#jobcount').textContent)", timeout=60000)
    shot(page, "recording")
    page.wait_for_selector("#jobtext.done, #jobtext.failed", timeout=90000)
    assert "done" in page.get_attribute("#jobtext", "class"), page.inner_text("#jobtext")
    page.click("[data-view=plan]")
    page.wait_for_selector("#empty button")
    shot(page, "no_map_yet")
    t = time.time()
    page.click("#build")
    page.wait_for_selector("#jobtext.done, #jobtext.failed", state="detached")
    # the builder runs at low priority on purpose, so on a busy laptop it can take minutes instead of 20 s
    page.wait_for_selector("#jobtext.done, #jobtext.failed", timeout=240000)
    assert "done" in page.get_attribute("#jobtext", "class"), page.inner_text("#jobtext")
    print(f"\nmap built in {time.time() - t:.0f} s")
    page.wait_for_function("() => document.querySelector('#legend').textContent.includes('Free')")
    time.sleep(1)
    shot(page, "new_plan")
    page.click("#replay")
    page.wait_for_selector("#replaybar:not([hidden])")
    page.wait_for_function("() => document.querySelectorAll('.cam .rep').length === 2")
    page.select_option("#r-speed", "12")
    a = page.inner_text("#r-time")
    time.sleep(1.5)
    assert page.inner_text("#r-time") != a and drawn(page, 0) != 0
    page.click("#r-play")
    page.fill("#r-pos", "800")
    shot(page, "new_replay")
    page.keyboard.down("s")                                              # driving always wins over a replay
    page.wait_for_selector("#replaybar", state="hidden")
    page.keyboard.up("s")


def test_a_failed_build_says_why_in_plain_words(dash, page):
    name = "run_20260101_000000_broken"
    folder = os.path.join(dash.cfg["paths"]["recordings_dir"], name)
    os.makedirs(os.path.join(folder, "left"))
    os.makedirs(os.path.join(folder, "right"))
    with open(os.path.join(folder, "poses.csv"), "w") as f:
        f.write("idx,t_stop,command,x_m,y_m,heading_deg,distance_cm,state,done_ok,still,gap_ms,left_file,right_file\n")
        f.write("0,1000.0,,0,0,0,100,CLEAR,1,1,5,left/0000.png,right/0000.png\n")
        f.write("1,1005.0,D 30,0.3,0,0,100,CLEAR,1,1,5,left/0001.png,right/0001.png\n")   # a build needs 2 pairs
    with open(os.path.join(folder, "stereo_params.yml"), "w") as f:
        f.write("damaged file")
    page.reload()
    page.wait_for_function("n => [...document.querySelectorAll('#run option')].some(o => o.value === n)", arg=name)
    page.wait_for_function("() => !document.querySelector('[data-dir=forward]').disabled")
    page.select_option("#run", name)
    page.wait_for_function("() => !document.querySelector('#build').disabled")
    page.click("#build")
    page.wait_for_selector("#jobtext.failed", timeout=120000)    # a busy laptop needs over 40 s to start the builder
    why = page.inner_text("#jobtext")
    print("\nshown:", why)
    shot(page, "build_failed")
    assert len(why) > 15 and "Traceback" not in why and "Error:" not in why
    assert "calibration file is damaged" in why
    assert not page.locator("#build").is_disabled() and page.locator(".cam .live").count() == 2
