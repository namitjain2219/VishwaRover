"""VISHWA ROVER - START MENU.  Every tool in one place, pick it by number.

Easiest:  double-click START.bat in this folder.
Or:       python start.py            (menu)
          python start.py 7          (run item 7 straight away)
          python start.py --list     (just print the menu)

Each item says what it needs:  [no hardware]  [ESP32]  [cameras]  [ESP32 + cameras]
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# (section, title, needs, python module or special action, extra arguments, question to ask first)
MENU = [
    ("ROVER (ESP32)", "Ultrasonic monitor - live distance + safety state", "ESP32", "sensors.ultrasonic_monitor", [], None),
    ("ROVER (ESP32)", "Control station - drive with keys, autonomy, F/B 30 cm moves", "ESP32", "sensors.drive_keyboard", [], None),
    ("ROVER (ESP32)", "Explore now - control station that starts exploring at once", "ESP32", "sensors.auto_explore", [], None),
    ("CAMERAS", "Live camera preview (both cameras, FPS, gap, level lines)", "cameras", "capture.preview", [], None),
    ("CAMERAS", "LED sync test - measure each camera's delay", "ESP32 + cameras", "capture.sync_test", [], None),
    ("CAMERAS", "Record a mapping run (stop-and-shoot)", "ESP32 + cameras", "capture.record_run", ["--steps", "20"], "Place name, e.g. lab"),
    ("CALIBRATION", "Make the printable calibration board (A4 PDF)", "no hardware", "calibration.make_board", [], None),
    ("CALIBRATION", "Calibration photos, guided (press C at the end to calibrate)", "cameras", "calibration.capture_pairs", [], None),
    ("CALIBRATION", "Calibrate again from the newest saved photos", "no hardware", "calibration.calibrate", ["--latest"], None),
    ("CALIBRATION", "Calibration health check - are the cameras still lined up?", "cameras", "calibration.check_rectify", [], None),
    ("DEPTH + 3D MAP", "Depth tuner - sliders on a saved pair (S saves to config.yaml)", "no hardware", "depth.tune_sgbm", [], "Run folder (Enter = simulated room)"),
    ("DEPTH + 3D MAP", "Build the 3D map + floor plan of a recorded run", "no hardware", "mapping.build_map", ["--view"], "Run folder"),
    ("DEPTH + 3D MAP", "View a finished map (3D)", "no hardware", "mapping.view_map", [], "results/<run> folder"),
    ("DEPTH + 3D MAP", "Measure in a finished map (SHIFT+click pairs of points)", "no hardware", "mapping.view_map", ["--measure"], "results/<run> folder"),
    ("PRACTICE (simulator, no hardware)", "Run all automated tests", "no hardware", "pytest", ["-q", "-p", "no:anyio", "-p", "no:dash"], None),
    ("PRACTICE (simulator, no hardware)", "Simulated live camera preview", "no hardware", "capture.preview", ["--simulate"], None),
    ("PRACTICE (simulator, no hardware)", "Simulated LED sync test", "no hardware", "capture.sync_test", ["--simulate"], None),
    ("PRACTICE (simulator, no hardware)", "Simulated mapping run (8 steps)", "no hardware", "capture.record_run", ["--simulate", "--steps", "8"], "Place name, e.g. sim"),
    ("PRACTICE (simulator, no hardware)", "Simulated calibration (guided capture + calibrate)", "no hardware", "calibration.capture_pairs", ["--simulate", "--target", "25"], None),
    ("PRACTICE (simulator, no hardware)", "Simulated 3D-room run with ground truth (then build its map)", "no hardware", "simworld.make_run", [], None),
    ("PRACTICE (simulator, no hardware)", "Depth recipe benchmark (raw / CLAHE / full) on the simulated room", "no hardware", "depth.benchmark", [], None),
    ("NAVIGATION (no hardware)", "Plan a route home on a finished map (A* -> PT/PD moves)", "no hardware", "mapping.navigator", [], "results/<run> folder"),
    ("NAVIGATION (no hardware)", "Plan a route to the nearest unexplored edge (frontier)", "no hardware", "mapping.navigator", ["--frontier"], "results/<run> folder"),
    ("FOLDERS", "Open the recordings folder (runs, calibration photos)", "-", "@recordings", [], None),
    ("FOLDERS", "Open the docs folder (all explanations)", "-", "@docs", [], None),
    ("FOLDERS", "Open settings (config.yaml)", "-", "@config", [], None),
    # new items go at the end: the numbers above are used as "python start.py 7"
    ("DASHBOARD (one page: drive, both cameras, map)", "Live dashboard with the real rover", "ESP32 + cameras", "dashboard.server", [], None),
    ("DASHBOARD (one page: drive, both cameras, map)", "Live dashboard, SIMULATOR (no rover, no phones)", "no hardware", "dashboard.server", ["--simulate"], None),
]


def print_menu() -> None:
    print("\n" + "=" * 70)
    print("  VISHWA ROVER - START MENU            (settings: config.yaml)")
    print("=" * 70)
    section = None
    for i, (sec, title, needs, *_rest) in enumerate(MENU, start=1):
        if sec != section:
            section = sec
            print(f"\n  {sec}")
        tag = "" if needs == "-" else f"[{needs}]"
        print(f"   {i:>2}  {title:<62} {tag}")
    print("\n    0  Quit")


def open_path(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True) if path.suffix == "" else None
    print(f"opening {path}")
    if os.name == "nt":
        os.startfile(path)                      # Windows: opens Explorer / the default editor
    else:
        subprocess.run(["xdg-open" if sys.platform.startswith("linux") else "open", str(path)])


def run_item(n: int) -> None:
    sec, title, needs, target, args, question = MENU[n - 1]
    print(f"\n>>> {title}   [{needs}]\n")
    if target.startswith("@"):
        sys.path.insert(0, str(ROOT))
        from common.config import load_config, recordings_dir
        paths = {"@recordings": lambda: recordings_dir(load_config()),
                 "@docs": lambda: ROOT / "docs", "@config": lambda: ROOT / "config.yaml"}
        open_path(paths[target]())
        return
    extra = list(args)
    if question and question.startswith(("Run folder", "results/")):
        answer = input(f"{question}: ").strip().strip('"')
        extra = ([answer] if answer else (["--simulate"] if "simulated" in question else [])) + extra
    elif question:
        answer = input(f"{question} (Enter = 'test'): ").strip() or "test"
        extra = ["--place", answer] + extra
    cmd = [sys.executable, "-m", target, *extra]
    try:
        code = subprocess.run(cmd, cwd=ROOT).returncode
    except KeyboardInterrupt:
        code = "stopped"
    print(f"\n<<< finished ({'OK' if code == 0 else code})")


def main() -> None:
    args = sys.argv[1:]
    if args and args[0] in ("--list", "-l"):
        print_menu()
        return
    if args and args[0].isdigit():
        n = int(args[0])
        if 1 <= n <= len(MENU):
            run_item(n)
        else:
            print(f"no item {n}")
        return
    while True:
        print_menu()
        choice = input("\nType a number and press Enter: ").strip()
        if choice in ("0", "q", "quit", ""):
            if choice == "":
                continue
            break
        if choice.isdigit() and 1 <= int(choice) <= len(MENU):
            run_item(int(choice))
            input("\nPress Enter to go back to the menu ...")
        else:
            print("not a menu number")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nbye")
