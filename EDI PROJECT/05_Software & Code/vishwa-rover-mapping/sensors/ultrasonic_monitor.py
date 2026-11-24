"""Phase 6 test tool: shows the live ultrasonic distance + safety state and saves it to a CSV.

Run from the project folder:
    python -m sensors.ultrasonic_monitor
    python -m sensors.ultrasonic_monitor --true-cm 50     # you placed an object at exactly 50 cm

Stop with Ctrl+C. The CSV goes to data/ultrasonic_<date-time>.csv
"""
import argparse
import csv
import time
from datetime import datetime

from common.config import load_config, project_dir
from sensors.rover_link import RoverLink


def bar(cm: float, width: int = 40) -> str:
    if cm < 0:
        return "?" * width
    filled = int(min(cm, 200) / 200 * width)   # bar shows 0-200 cm
    return "#" * filled + "-" * (width - filled)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--true-cm", type=float, default=None,
                    help="real distance measured with a tape, saved next to each reading")
    args = ap.parse_args()

    cfg = load_config()
    link = RoverLink(cfg["rover"])
    out = project_dir(cfg["paths"]["data_dir"]) / f"ultrasonic_{datetime.now():%Y%m%d_%H%M%S}.csv"
    print(f"Logging to {out}\nCtrl+C to stop.\n")

    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["pc_time", "esp_ms", "distance_cm", "state", "true_cm"])
        last_ping = 0.0
        try:
            while True:
                # "S" tells a Wi-Fi ESP32 where to send telemetry, and keeps the motors stopped.
                if time.time() - last_ping > 1.0:
                    link.stop()
                    last_ping = time.time()
                packets, other = link.read()
                for msg in other:
                    print(f"\n{msg}")
                for t in packets:
                    w.writerow([f"{time.time():.3f}", t.ms, t.distance_cm, t.state, args.true_cm or ""])
                    print(f"\r{t.distance_cm:7.1f} cm  {t.state:<5}  [{bar(t.distance_cm)}]", end="", flush=True)
                time.sleep(0.01)
        except KeyboardInterrupt:
            print("\nStopped.")
        finally:
            link.close()


if __name__ == "__main__":
    main()
