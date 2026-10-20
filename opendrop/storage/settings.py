"""Persistent application settings manager for OpenDrop.
"""

import json
import logging
import platform
import uuid
from pathlib import Path
from typing import Optional

from opendrop.config import SETTINGS_FILE, get_default_download_dir
from opendrop.constants import DEFAULT_PORT
from opendrop.models import SettingsModel

logger = logging.getLogger(__name__)


class SettingsManager:
    """Manages reading and writing application settings to JSON."""

    def __init__(self, config_path: Optional[Path] = None) -> None:
        self.config_path = config_path or SETTINGS_FILE
        self._settings: SettingsModel = self._load()

    def _generate_default_settings(self) -> SettingsModel:
        """Create new initial configuration with unique UUID and hostname."""
        hostname = platform.node() or "OpenDrop-Device"
        new_id = str(uuid.uuid4())
        default_dir = str(get_default_download_dir())

        return SettingsModel(
            device_id=new_id,
            device_name=hostname,
            port=DEFAULT_PORT,
            download_dir=default_dir,
        )

    def _load(self) -> SettingsModel:
        """Read settings from disk, or initialize defaults if missing or invalid."""
        if not self.config_path.exists():
            default_settings = self._generate_default_settings()
            self._save(default_settings)
            return default_settings

        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return SettingsModel.model_validate(data)
        except Exception as exc:
            logger.warning("Could not read settings from %s, regenerating defaults: %s", self.config_path, exc)
            default_settings = self._generate_default_settings()
            self._save(default_settings)
            return default_settings

    def _save(self, settings: SettingsModel) -> None:
        """Serialize settings to disk."""
        try:
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(settings.model_dump(), f, indent=2, ensure_ascii=False)
        except Exception as exc:
            logger.error("Failed to save settings to %s: %s", self.config_path, exc)

    @property
    def settings(self) -> SettingsModel:
        """Get the current settings snapshot."""
        return self._settings

    def update_device_name(self, name: str) -> None:
        """Update and persist device name."""
        clean_name = name.strip() or platform.node() or "OpenDrop-Device"
        self._settings.device_name = clean_name
        self._save(self._settings)

    def update_download_dir(self, new_dir: Path) -> None:
        """Update and persist download directory."""
        new_dir.mkdir(parents=True, exist_ok=True)
        self._settings.download_dir = str(new_dir.resolve())
        self._save(self._settings)

    def update_port(self, port: int) -> None:
        """Update listening port."""
        self._settings.port = port
        self._save(self._settings)
