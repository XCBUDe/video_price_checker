import logging
import os
import sys
import traceback
from logging.handlers import RotatingFileHandler

from app_config import APP_NAME, APP_VERSION, BASE_DIR, CONFIG_PATH, check_path_safe, ensure_runtime_dirs, find_ffmpeg, load_config

LOGGER_NAME = "video_price_checker"


def setup_logging(config=None):
    cfg = ensure_runtime_dirs(config or load_config())
    logger = logging.getLogger(LOGGER_NAME)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    log_path = os.path.join(cfg["log_dir"], "app.log")
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")

    file_handler = RotatingFileHandler(log_path, maxBytes=1_000_000, backupCount=5, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)
    logger.propagate = False

    logger.info("%s %s logging initialized", APP_NAME, APP_VERSION)
    return logger


def run_startup_checks(config=None):
    cfg = ensure_runtime_dirs(config or load_config())
    checks = []

    checks.append({
        "level": "warning" if not check_path_safe(BASE_DIR) else "info",
        "message": f"工具目录：{BASE_DIR}",
        "code": "base_dir",
    })

    ffmpeg_path = cfg.get("ffmpeg_path") or find_ffmpeg() or ""
    if ffmpeg_path and os.path.exists(ffmpeg_path):
        checks.append({"level": "info", "message": f"ffmpeg 已就绪：{ffmpeg_path}", "code": "ffmpeg"})
    else:
        checks.append({"level": "warning", "message": "未检测到 ffmpeg，可在路径设置中手动指定。", "code": "ffmpeg_missing"})

    for key, label in (
        ("libs_dir", "依赖库目录"),
        ("cache_dir", "模型缓存目录"),
        ("temp_dir", "临时目录"),
        ("log_dir", "日志目录"),
    ):
        checks.append({
            "level": "info" if os.path.exists(cfg.get(key, "")) else "warning",
            "message": f"{label}：{cfg.get(key, '')}",
            "code": key,
        })

    if os.path.exists(CONFIG_PATH):
        checks.append({"level": "info", "message": f"配置文件：{CONFIG_PATH}", "code": "config"})
    else:
        checks.append({"level": "warning", "message": "配置文件不存在，将按默认配置运行。", "code": "config_missing"})

    return checks


def format_checks(checks):
    lines = []
    for item in checks:
        prefix = {"info": "[信息]", "warning": "[警告]", "error": "[错误]"}.get(item["level"], "[信息]")
        lines.append(f"{prefix} {item['message']}")
    return "\n".join(lines)


def log_exception(logger, context, exc):
    logger.error("%s: %s\n%s", context, exc, traceback.format_exc())


def install_global_exception_hook(logger=None):
    active_logger = logger or setup_logging()

    def _hook(exc_type, exc_value, exc_traceback):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
            return
        active_logger.error("Unhandled exception\n%s", "".join(traceback.format_exception(exc_type, exc_value, exc_traceback)))

    sys.excepthook = _hook
