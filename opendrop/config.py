"""Configuration management and system paths for OpenDrop.
"""

import os
import platform
import logging
from pathlib import Path

from opendrop.constants import APP_NAME, DEFAULT_PORT


def get_app_data_dir() -> Path:
    """Return the platform-appropriate directory for application state."""
    system = platform.system()
    if system == "Windows":
        app_data = os.environ.get("APPDATA")
        base = Path(app_data) if app_data else Path.home() / "AppData" / "Roaming"
    elif system == "Darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        # Linux / Unix fallback following XDG Base Directory Specification
        xdg_config = os.environ.get("XDG_CONFIG_HOME")
        base = Path(xdg_config) if xdg_config else Path.home() / ".config"

    target_dir = base / APP_NAME
    target_dir.mkdir(parents=True, exist_ok=True)
    return target_dir


def get_default_download_dir() -> Path:
    """Return the default download directory (~/Downloads/OpenDrop)."""
    download_dir = Path.home() / "Downloads" / APP_NAME
    download_dir.mkdir(parents=True, exist_ok=True)
    return download_dir


def setup_logging(level: int = logging.INFO) -> None:
    """Configure structured console and file logging."""
    log_format = "%(asctime)s [%(levelname)s] [%(name)s] %(message)s"
    date_format = "%Y-%m-%d %H:%M:%S"

    # Setup basic configuration for root logger
    logging.basicConfig(
        level=level,
        format=log_format,
        datefmt=date_format,
    )

    # File handler inside app data dir
    try:
        log_file = get_app_data_dir() / "opendrop.log"
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setFormatter(logging.Formatter(log_format, date_format))
        logging.getLogger().addHandler(file_handler)
    except Exception as exc:
        logging.warning("Could not initialize file logging: %s", exc)


SETTINGS_FILE: Path = get_app_data_dir() / "settings.json"
HISTORY_FILE: Path = get_app_data_dir() / "history.json"
DOWNLOAD_DIR: Path = get_default_download_dir()


def get_relay_temp_dir() -> Path:
    """Return the temporary directory for web-to-web relayed transfers."""
    relay_dir = get_app_data_dir() / "relay_temp"
    relay_dir.mkdir(parents=True, exist_ok=True)
    return relay_dir

