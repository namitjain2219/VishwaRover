"""The Wi-Fi link must allow listening before the first command (Windows error 10022, 27 Dec 2026)."""
from sensors.rover_link import RoverLink


def test_read_before_anything_was_sent():
    link = RoverLink({"transport": "udp", "udp_host": "127.0.0.1", "udp_port": 9})
    try:
        assert link.read() == ([], [])
    finally:
        link._sock.close()
