"""Persistent transfer history manager for OpenDrop.
"""

import json
import logging
import threading
from pathlib import Path
from typing import List, Optional

from opendrop.config import HISTORY_FILE
from opendrop.models import HistoryItem

logger = logging.getLogger(__name__)


class HistoryManager:
    """Thread-safe manager for recording and querying transfer history."""

    def __init__(self, history_path: Optional[Path] = None, max_records: int = 200) -> None:
        self.history_path = history_path or HISTORY_FILE
        self.max_records = max_records
        self._lock = threading.Lock()
        self._items: List[HistoryItem] = self._load()

    def _load(self) -> List[HistoryItem]:
        """Load history items from JSON file."""
        if not self.history_path.exists():
            return []

        try:
            with open(self.history_path, "r", encoding="utf-8") as f:
                raw_list = json.load(f)
            return [HistoryItem.model_validate(item) for item in raw_list]
        except Exception as exc:
            logger.warning("Could not read history from %s: %s", self.history_path, exc)
            return []

    def _save(self) -> None:
        """Serialize history items to disk."""
        try:
            self.history_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.history_path, "w", encoding="utf-8") as f:
                dump_data = [item.model_dump() for item in self._items]
                json.dump(dump_data, f, indent=2, ensure_ascii=False)
        except Exception as exc:
            logger.error("Failed to save history to %s: %s", self.history_path, exc)

    def add_item(self, item: HistoryItem) -> None:
        """Add a new history item at the beginning of the list and persist."""
        with self._lock:
            # Check if this transfer already exists in history; update if so
            for idx, existing in enumerate(self._items):
                if existing.transfer_id == item.transfer_id:
                    self._items[idx] = item
                    self._save()
                    return

            self._items.insert(0, item)
            # Enforce max records
            if len(self._items) > self.max_records:
                self._items = self._items[: self.max_records]
            self._save()

    def get_items(self) -> List[HistoryItem]:
        """Return a copy of the current history items list (newest first)."""
        with self._lock:
            return list(self._items)

    def clear(self) -> None:
        """Clear all stored history records."""
        with self._lock:
            self._items.clear()
            self._save()
