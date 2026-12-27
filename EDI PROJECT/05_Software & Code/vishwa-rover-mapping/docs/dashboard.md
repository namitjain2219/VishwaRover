# Live dashboard: one page to drive, see and map

**Status:** works in the simulator. With the real rover (27 Dec 2026): readings, STOP, Release and one phone work over Wi-Fi. Driving from the page and the second phone are not checked yet.

| | |
|---|---|
| Practise, no hardware | menu **28**, or `python -m dashboard.server --simulate` |
| Real rover | menu **27**, or `python -m dashboard.server` |
| Address | `http://127.0.0.1:8420`, only on this laptop. No internet needed |
| Settings | `config.yaml`, block `dashboard:` |
| Best view | press F11 in the browser (full screen) |

Close the control station, the preview and the recorder first: **only one program can use the rover link.**

## What is on the page
- **Top bar:** rover link, Wi-Fi, mode, path ahead, autonomy, and STOP.
- **Map (left):** *Live position* while driving. *Floor plan*, *3D* and *Trust* show a map that was built **after** a run. They are never live.
- **Right:** both cameras (click one to enlarge), the time between the two pictures, depth, and the numbers.
- **Bottom:** drive, exact moves, autonomy, record / build / replay, events.

| Key | Does |
|---|---|
| **Space** | STOP, everywhere on the page, also while typing |
| W S A D or arrows | forward, back, turn left, turn right (hold) |
| J K | slide left, slide right (hold) |
| Esc | closes the enlarged camera |

## Safety rules built into it
1. **STOP stays on** until you press Release. It is sent again until the rover confirms it, and again if the ESP32 restarts.
2. **Hold to drive.** The page proves about 11 times a second that the button is still held and that it still hears the rover. If the page closes, hangs, loses focus or goes quiet, the server tells the rover to stop. A press that was cut off never starts again by itself.
3. **The server never drives for a dead page.** Page in control silent for 2 s: stop, disarm, cancel the recording.
4. **One tab has control.** Other tabs can watch, and can press STOP.
5. **Autonomy starts disarmed** every time. When armed, the top bar and the autonomy block turn yellow and show the countdown.
6. Nothing old is shown as live. No new picture for 1 s: the picture is removed.

**What it can not protect against:** the ultrasonic sensor looks straight ahead only. Nothing sees the sides, the back or stairs. If the *laptop program itself* dies while autonomy is armed, the rover follows its own rules (it drives home). Keep the power switch in reach.

## Record, then build
1. Type a room name, choose the number of moves, press **Record run**. The rover drives, stops and takes a photo pair each time. You can not drive meanwhile. STOP and Cancel work.
2. Press **Build map**. It takes about 1 to 3 s per photo pair, much longer if other heavy programs run (it gives way to them on purpose).
3. Look at it: *Floor plan* (Measure: click two points), *3D* (drag to turn), *Trust* (which photos the map believed, and why).

Building with the real cameras needs `calibration/stereo_params.yml` (menu 8). Until then depth says "Calibration needed" and everything else works.

## Simulator
The word SIMULATOR stays on screen. Click it to break things on purpose: switch a phone off, freeze a picture, cut the Wi-Fi, put a hand in front of the sensor, jam the wheels, tilt the rover.

## First test with the real rover
Do these in order. Stop at the first one that fails.

**A. Wheels off the floor** (rover on a box, one person at the power switch)
1. Start IP Webcam on both phones. Start menu 27. All four lines on the loading screen should get a tick.
2. Press STOP, then Release. The page must say "The rover confirms it".
3. Set speed to about 45 %. Hold **W** for one second, let go. The wheels must stop at once. Try A, D, S, J, K.
4. Hold **W** and press **Space**. Wheels stop. Hold W again: nothing may happen until Release.
5. Hold **W** and close the browser tab. The wheels must stop within a second. **Do not go on if they do not.**
6. Hold **W** and pull the USB cable (or, over Wi-Fi, switch the laptop's Wi-Fi off). The wheels must stop by themselves. The page must say "No contact".
7. Hold your hand 15 cm in front of the sensor. Path says STOP and forward is refused.
8. Switch one phone's camera app off. That side says OFFLINE, the other plays on. Switch it on again.

**B. On the floor** (2 m free space, no stairs near, somebody walking beside it)

0. Set `config.yaml` → `rover` → `transport: udp`, so no cable is dragged along, and repeat A2 to A6 once with the wheels off the floor.
1. Exact move: 30 cm forward. Measure with a tape and write it down: the distance on the page is an estimate until this is checked.
2. Exact turn: 90°.
3. Drive slowly at a box. It must stop by itself at about 20 cm.
4. Record 5 moves. Check both photos of each pair in the replay.
5. Autonomy last: arm it, stand ready at STOP, wait for the countdown.

## If something is wrong
| Page says | Do |
|---|---|
| The rover has not answered yet | Power, same Wi-Fi, no other rover program open, `config.yaml` → `rover` |
| Camera OFFLINE | IP Webcam running? Phone on the same Wi-Fi? Open its address in the browser |
| View only | Another tab has control. Press Take control |
| Something already runs on 127.0.0.1:8420 | The dashboard is already open. Go to that address |
| Slow laptop | `config.yaml` → `dashboard.live_background: false` |

## For developers
Tests: `python -m pytest tests/test_dashboard.py` (safety rules) and `tests/test_dashboard_browser.py` (the real page in Edge; needs `pip install playwright`, skipped otherwise). `DASH_SHOTS=<folder>` keeps screenshots.
The recorder and the explorer get a `SharedLink` from `dashboard/hub.py`: they use the one rover link and can never lift a STOP or arm the rover.
