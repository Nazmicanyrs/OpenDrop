"""High-level transfer service coordinating outgoing uploads, progress calculation, and thread management.
"""

import logging
import threading
import time
import uuid
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from opendrop.constants import TransferDirection, TransferStatus
from opendrop.models import Device, HistoryItem, Transfer
from opendrop.network.client import TransferClient, TransferClientError
from opendrop.security.hashing import compute_file_sha256
from opendrop.storage.history import HistoryManager
from opendrop.storage.settings import SettingsManager

logger = logging.getLogger(__name__)


class TransferService:
    """Manages outgoing file transfers on background worker threads without freezing the UI."""

    def __init__(
        self,
        settings_mgr: SettingsManager,
        history_mgr: HistoryManager,
        on_transfer_updated: Optional[Callable[[Transfer], None]] = None,
        on_transfer_progress: Optional[Callable[[str, int, int, float], None]] = None,
        on_transfer_finished: Optional[Callable[[Transfer], None]] = None,
    ) -> None:
        self.settings_mgr = settings_mgr
        self.history_mgr = history_mgr
        self.client = TransferClient()

        self.on_transfer_updated = on_transfer_updated
        self.on_transfer_progress = on_transfer_progress
        self.on_transfer_finished = on_transfer_finished

        # Active transfers: transfer_id -> Transfer
        self._transfers: Dict[str, Transfer] = {}
        # Cancel flags: transfer_id -> bool
        self._cancel_flags: Dict[str, bool] = {}
        # Speed measurement trackers: transfer_id -> (last_time, last_bytes, current_speed)
        self._speed_trackers: Dict[str, Tuple[float, int, float]] = {}
        self._lock = threading.Lock()

    def send_file(self, device: Device, file_path: Path) -> str:
        """Initiate an asynchronous file transfer to target peer.

        Returns:
            transfer_id immediately, while work proceeds on a background thread.
        """
        transfer_id = str(uuid.uuid4())
        total_size = file_path.stat().st_size

        transfer = Transfer(
            transfer_id=transfer_id,
            sender_device_id=self.settings_mgr.settings.device_id,
            sender_device_name=self.settings_mgr.settings.device_name,
            filename=file_path.name,
            size=total_size,
            expected_sha256="",
            status=TransferStatus.PENDING,
        )

        with self._lock:
            self._transfers[transfer_id] = transfer
            self._cancel_flags[transfer_id] = False

        if self.on_transfer_updated:
            self.on_transfer_updated(transfer)

        # Launch worker thread
        worker = threading.Thread(
            target=self._run_outgoing_transfer,
            args=(transfer_id, device, file_path),
            daemon=True,
            name=f"Transfer-Worker-{transfer_id[:8]}",
        )
        worker.start()
        return transfer_id

    def cancel_transfer(self, transfer_id: str) -> None:
        """Mark transfer for cancellation."""
        with self._lock:
            if transfer_id in self._transfers:
                self._cancel_flags[transfer_id] = True
                transfer = self._transfers[transfer_id]
                transfer.status = TransferStatus.CANCELLED
                transfer.error_message = "Cancelled by user"

        if self.on_transfer_updated:
            self.on_transfer_updated(transfer)

    def get_active_transfers(self) -> List[Transfer]:
        """Return all ongoing transfers."""
        with self._lock:
            return list(self._transfers.values())

    def _is_cancelled(self, transfer_id: str) -> bool:
        with self._lock:
            return self._cancel_flags.get(transfer_id, False)

    def _run_outgoing_transfer(self, transfer_id: str, device: Device, file_path: Path) -> None:
        """Execution logic on background worker thread."""
        transfer = self._transfers[transfer_id]
        total_size = file_path.stat().st_size

        try:
            # 1. Compute SHA-256
            logger.info("Computing SHA-256 for %s...", file_path.name)
            sha256_hash = compute_file_sha256(file_path)
            transfer.expected_sha256 = sha256_hash

            if self._is_cancelled(transfer_id):
                return

            # 2. Request transfer from peer
            logger.info("Requesting transfer approval from %s (%s)...", device.device_name, device.base_url)
            decision = self.client.request_transfer(
                device=device,
                file_path=file_path,
                local_device_id=self.settings_mgr.settings.device_id,
                local_device_name=self.settings_mgr.settings.device_name,
                sha256_hash=sha256_hash,
            )

            if not decision.accepted or not decision.token:
                logger.info("Transfer was rejected by recipient %s: %s", device.device_name, decision.message)
                with self._lock:
                    transfer.status = TransferStatus.REJECTED
                    transfer.error_message = decision.message or "Rejected by peer"

                self.history_mgr.add_item(
                    HistoryItem(
                        transfer_id=transfer_id,
                        direction=TransferDirection.OUTGOING,
                        device_name=device.device_name,
                        filename=file_path.name,
                        size=total_size,
                        status=TransferStatus.REJECTED,
                    )
                )

                if self.on_transfer_updated:
                    self.on_transfer_updated(transfer)
                if self.on_transfer_finished:
                    self.on_transfer_finished(transfer)
                return

            if self._is_cancelled(transfer_id):
                return

            # 3. Accepted! Begin streaming upload
            with self._lock:
                transfer.status = TransferStatus.TRANSFERRING
                transfer.token = decision.token

            if self.on_transfer_updated:
                self.on_transfer_updated(transfer)

            last_time = time.time()
            last_bytes = 0
            current_speed = 0.0

            def on_chunk_sent(sent: int, total: int) -> None:
                nonlocal last_time, last_bytes, current_speed
                now = time.time()
                elapsed = now - last_time
                if elapsed >= 0.5:
                    current_speed = (sent - last_bytes) / elapsed
                    last_time = now
                    last_bytes = sent

                with self._lock:
                    transfer.received_bytes = sent

                if self.on_transfer_progress:
                    self.on_transfer_progress(transfer_id, sent, total, current_speed)

            # Perform HTTP streaming upload
            remote_transfer_id = decision.transfer_id
            self.client.upload_file(
                device=device,
                transfer_id=remote_transfer_id,
                token=decision.token,
                file_path=file_path,
                progress_callback=on_chunk_sent,
                cancel_check=lambda: self._is_cancelled(transfer_id),
            )

            # 4. Upload completed & verified
            with self._lock:
                transfer.status = TransferStatus.COMPLETED
                transfer.received_bytes = total_size

            self.history_mgr.add_item(
                HistoryItem(
                    transfer_id=transfer_id,
                    direction=TransferDirection.OUTGOING,
                    device_name=device.device_name,
                    filename=file_path.name,
                    size=total_size,
                    status=TransferStatus.COMPLETED,
                )
            )

            logger.info("Outgoing transfer %s successfully completed", transfer_id)

            if self.on_transfer_updated:
                self.on_transfer_updated(transfer)
            if self.on_transfer_finished:
                self.on_transfer_finished(transfer)

        except TransferClientError as t_err:
            logger.error("Transfer error for %s: %s", transfer_id, t_err)
            with self._lock:
                transfer.status = TransferStatus.FAILED
                transfer.error_message = str(t_err)

            self.history_mgr.add_item(
                HistoryItem(
                    transfer_id=transfer_id,
                    direction=TransferDirection.OUTGOING,
                    device_name=device.device_name,
                    filename=file_path.name,
                    size=total_size,
                    status=TransferStatus.FAILED,
                )
            )

            if self.on_transfer_updated:
                self.on_transfer_updated(transfer)
            if self.on_transfer_finished:
                self.on_transfer_finished(transfer)

        except Exception as exc:
            logger.exception("Unexpected error during transfer %s: %s", transfer_id, exc)
            with self._lock:
                transfer.status = TransferStatus.FAILED
                transfer.error_message = f"Unexpected error: {exc}"

            self.history_mgr.add_item(
                HistoryItem(
                    transfer_id=transfer_id,
                    direction=TransferDirection.OUTGOING,
                    device_name=device.device_name,
                    filename=file_path.name,
                    size=total_size,
                    status=TransferStatus.FAILED,
                )
            )

            if self.on_transfer_updated:
                self.on_transfer_updated(transfer)
            if self.on_transfer_finished:
                self.on_transfer_finished(transfer)
