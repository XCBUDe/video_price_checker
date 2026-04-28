import json
import os
import subprocess
import sys
from copy import deepcopy

APP_NAME = "视频报价筛查工具"
APP_VERSION = "1.1"

if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
LOG_DIR = os.path.join(BASE_DIR, "logs")

CONFIG_ALIASES = {
    "video_dir": "video_folder",
    "output_dir": "output_folder",
}


def find_ffmpeg():
    candidates = [
        os.path.join(BASE_DIR, "_internal", "ffmpeg", "ffmpeg.exe"),
        os.path.join(BASE_DIR, "ffmpeg", "ffmpeg.exe"),
    ]
    for drive in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        candidates.append(f"{drive}:\\ffmpeg\\bin\\ffmpeg.exe")

    for candidate in candidates:
        if os.path.exists(candidate):
            return os.path.normpath(candidate)

    try:
        result = subprocess.run(["where", "ffmpeg"], capture_output=True, text=True, check=False)
    except OSError:
        return None

    if result.returncode == 0:
        lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
        if lines:
            return os.path.normpath(lines[0])
    return None


def default_config():
    return {
        "video_folder": "",
        "output_folder": BASE_DIR,
        "ffmpeg_path": find_ffmpeg() or "",
        "libs_dir": os.path.join(BASE_DIR, "libs"),
        "cache_dir": os.path.join(BASE_DIR, "cache"),
        "temp_dir": os.path.join(BASE_DIR, "temp"),
        "log_dir": LOG_DIR,
        "whisper_model": "small",
        "frame_interval": 3,
        "max_workers": 2,
        "price_patterns": [],
        "custom_patterns": "",
    }


def normalize_path(value):
    if not isinstance(value, str):
        return value
    value = value.strip()
    if not value:
        return ""
    return os.path.normpath(value)


def _coerce_int(value, default_value, minimum):
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default_value
    return max(number, minimum)


def sanitize_config(raw_config):
    cfg = deepcopy(default_config())
    if not isinstance(raw_config, dict):
        raw_config = {}

    merged = dict(raw_config)
    for legacy_key, current_key in CONFIG_ALIASES.items():
        if legacy_key in merged and current_key not in merged:
            merged[current_key] = merged[legacy_key]

    for key, value in merged.items():
        cfg[key] = value

    for key in ("video_folder", "output_folder", "ffmpeg_path", "libs_dir", "cache_dir", "temp_dir", "log_dir"):
        cfg[key] = normalize_path(cfg.get(key, ""))

    cfg["output_folder"] = cfg["output_folder"] or BASE_DIR
    cfg["libs_dir"] = cfg["libs_dir"] or os.path.join(BASE_DIR, "libs")
    cfg["cache_dir"] = cfg["cache_dir"] or os.path.join(BASE_DIR, "cache")
    cfg["temp_dir"] = cfg["temp_dir"] or os.path.join(BASE_DIR, "temp")
    cfg["log_dir"] = cfg["log_dir"] or LOG_DIR
    cfg["whisper_model"] = (cfg.get("whisper_model") or "small").strip() or "small"
    cfg["frame_interval"] = _coerce_int(cfg.get("frame_interval"), 3, 1)
    cfg["max_workers"] = _coerce_int(cfg.get("max_workers"), 2, 1)

    if not isinstance(cfg.get("price_patterns"), list):
        cfg["price_patterns"] = []
    if not isinstance(cfg.get("custom_patterns"), str):
        cfg["custom_patterns"] = ""

    return cfg


def load_config():
    if not os.path.exists(CONFIG_PATH):
        return sanitize_config({})
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            return sanitize_config(json.load(f))
    except (OSError, json.JSONDecodeError):
        return sanitize_config({})


def ensure_runtime_dirs(cfg=None):
    data = sanitize_config(cfg or {})
    for key in ("cache_dir", "temp_dir", "log_dir"):
        os.makedirs(data[key], exist_ok=True)
    return data


def save_config(cfg):
    data = ensure_runtime_dirs(cfg)
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return data


def check_path_safe(path):
    try:
        path.encode("ascii")
        return True
    except UnicodeEncodeError:
        return False
