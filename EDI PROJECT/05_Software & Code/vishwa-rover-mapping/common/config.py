"""Loads config.yaml (+ the private secrets.yaml) and gives project-relative paths.

Habit #5: pathlib everywhere, no hard-coded C:\\ paths.
secrets.yaml holds passwords (camera account) and is NEVER uploaded to GitHub (.gitignore).
"""
from __future__ import annotations

import copy
from pathlib import Path
from urllib.parse import quote

import yaml

ROOT = Path(__file__).resolve().parents[1]


def _deep_merge(base: dict, extra: dict) -> dict:
    """Copy of `base` with `extra` merged in (nested dicts are merged, not replaced)."""
    out = copy.deepcopy(base)
    for key, value in (extra or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def load_config(path: Path | None = None, secrets_path: Path | None = None) -> dict:
    """config.yaml merged with secrets.yaml (if it exists, same folder)."""
    path = Path(path) if path else ROOT / "config.yaml"
    with open(path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    secrets_path = Path(secrets_path) if secrets_path else path.parent / "secrets.yaml"
    if secrets_path.exists():
        with open(secrets_path, "r", encoding="utf-8") as f:
            cfg = _deep_merge(cfg, yaml.safe_load(f) or {})
    return cfg


def project_dir(relative: str) -> Path:
    """Folder from config.yaml (e.g. 'data') as a full path; created if missing.
    Absolute paths (e.g. 'D:/VishwaRover-data') are used as they are."""
    p = Path(relative)
    p = p if p.is_absolute() else ROOT / p
    p.mkdir(parents=True, exist_ok=True)
    return p


def recordings_dir(cfg: dict) -> Path:
    """Where big recordings go. Prefers paths.recordings_dir (on D:), falls back to data_dir."""
    paths = cfg.get("paths", {})
    wanted = paths.get("recordings_dir")
    if wanted:
        drive = Path(wanted).anchor           # e.g. "D:\\" - does that drive exist on this laptop?
        if not drive or Path(drive).exists():
            try:
                return project_dir(wanted)
            except OSError:
                pass
    return project_dir(paths.get("data_dir", "data"))


# ---------------------------------------------------------------- cameras
def _parse_source(value):
    """'' -> None (build an RTSP URL from secrets.yaml), '0' / 0 -> int webcam index,
    anything else -> string (phone URL such as http://<ip>:8080/video, a video file, or 'sim')."""
    if value is None or value == "":
        return None
    if isinstance(value, int):
        return value
    text = str(value).strip()
    return int(text) if text.isdigit() else text


def camera_sources(cfg: dict, stream: str = "record") -> tuple:
    """(left_source, right_source) for OpenCV.

    stream: "record" (full quality) or "preview" (low quality) - only used for RTSP cameras.
    The project cameras are two Android phones (IP Webcam, decided 10 Dec 2026): their
    http://<ip>:8080/video URLs go straight into cameras.left_source / right_source.
    Returns ints for webcams, strings for files / "sim" / RTSP URLs.
    """
    cams = cfg.get("cameras", {})
    stream_name = cams.get("record_stream" if stream == "record" else "preview_stream",
                           "stream1" if stream == "record" else "stream2")
    out = []
    for side in ("left", "right"):
        src = _parse_source(cams.get(f"{side}_source"))
        if src is None:
            ip = cams.get(f"{side}_ip")
            user, password = cams.get("user"), cams.get("password")
            if not (ip and user and password):
                raise ValueError(
                    f"No {side} camera configured. Set cameras.{side}_source in config.yaml: the phone's "
                    f"IP Webcam address (http://<phone-ip>:8080/video), 0 = webcam, a video file, or 'sim'. "
                    f"(RTSP cameras: put user / password / {side}_ip in secrets.yaml instead.)")
            # quote() so passwords with @ : / # still work inside the URL
            src = cams.get("url_template", "rtsp://{user}:{password}@{ip}:554/{stream}").format(
                user=quote(str(user), safe=""), password=quote(str(password), safe=""),
                ip=ip, stream=stream_name)
        out.append(src)
    return tuple(out)


def mask_secret(source) -> str:
    """Hide the password in an RTSP URL before printing / saving it."""
    text = str(source)
    if "://" in text and "@" in text:
        scheme, rest = text.split("://", 1)
        creds, host = rest.rsplit("@", 1)
        user = creds.split(":", 1)[0]
        return f"{scheme}://{user}:***@{host}"
    return text


def public_config(cfg: dict) -> dict:
    """Copy of the config that is safe to save in a recording (no passwords)."""
    out = copy.deepcopy(cfg)
    cams = out.get("cameras", {})
    for key in ("password", "user"):
        if key in cams:
            cams[key] = "***"
    for key in ("left_source", "right_source"):
        if key in cams:
            cams[key] = mask_secret(cams[key])
    return out
