"""Desktop shortcut target: open the live dashboard, starting it first if it is not running yet."""
import os
import subprocess
import sys
import time
import urllib.request
import webbrowser

PORT = 8421
URL = f"http://127.0.0.1:{PORT}/"


def running() -> bool:
    try:
        with urllib.request.urlopen(URL, timeout=2) as page:
            return b"Vishwa Rover" in page.read(4000)
    except OSError:
        return False


if __name__ == "__main__":
    if running():
        webbrowser.open(URL)
        sys.exit()
    os.system("title Vishwa Rover dashboard")
    print("Starting the Vishwa Rover dashboard. Keep this window open; close it to stop the dashboard.\n")
    here = os.path.dirname(os.path.abspath(__file__))
    server = subprocess.Popen([sys.executable, "-m", "dashboard.server", "--port", str(PORT), "--no-browser"], cwd=here,
                              env={**os.environ, "OPENCV_FFMPEG_LOGLEVEL": "-8"})   # no red lines while a phone camera is off
    try:
        while server.poll() is None and not running():
            time.sleep(0.5)
        if server.poll() is None:
            webbrowser.open(URL)
            server.wait()
    except KeyboardInterrupt:
        server.wait()
    if server.returncode:
        input("\nThe dashboard stopped with an error (see above). Press Enter to close.")
