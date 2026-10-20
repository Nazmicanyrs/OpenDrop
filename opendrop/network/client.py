"""HTTP client for querying peers, initiating transfer requests, and streaming file uploads.
"""

import logging
from pathlib import Path
from typing import Callable, Generator, Optional

import httpx

from opendrop.constants import (
    CHUNK_SIZE,
    HTTP_CONNECT_TIMEOUT,
    HTTP_REQUEST_TIMEOUT,
)
from opendrop.models import (
    Device,
    DeviceInfoResponse,
    TransferDecisionResponse,
    TransferRequestPayload,
    TransferStatusResponse,
)
from opendrop.security.hashing import compute_file_sha256, sanitize_filename

logger = logging.getLogger(__name__)


class TransferClientError(Exception):
    """Base exception for client-side transfer errors."""
    pass


class TransferClient:
    """HTTP client communicating with remote OpenDrop peer instances."""

    def __init__(self) -> None:
        self.timeout = httpx.Timeout(
            timeout=HTTP_REQUEST_TIMEOUT,
            connect=HTTP_CONNECT_TIMEOUT,
        )

    def ping_device(self, base_url: str) -> Optional[DeviceInfoResponse]:
        """Check if remote node is responsive and returns device metadata."""
        url = f"{base_url.rstrip('/')}/api/v1/device"
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.get(url)
                if resp.status_code == 200:
                    return DeviceInfoResponse.model_validate(resp.json())
        except Exception as exc:
            logger.debug("Failed to ping device at %s: %s", base_url, exc)
        return None

    def request_transfer(
        self,
        device: Device,
        file_path: Path,
        local_device_id: str,
        local_device_name: str,
        sha256_hash: Optional[str] = None,
    ) -> TransferDecisionResponse:
        """Send transfer request to peer node and wait for user's decision.

        Args:
            device: Target peer.
            file_path: File to be sent.
            local_device_id: Identity of the sender.
            local_device_name: Friendly name of the sender.
            sha256_hash: Precomputed SHA-256 (computed if None).

        Returns:
            TransferDecisionResponse with accepted=True/False, transfer_id, and token.

        Raises:
            TransferClientError: On network or communication failure.
        """
        if not file_path.exists() or not file_path.is_file():
            raise TransferClientError(f"File not found: {file_path}")

        file_size = file_path.stat().st_size
        filename = file_path.name

        if not sha256_hash:
            logger.info("Computing SHA-256 for '%s' prior to request...", filename)
            sha256_hash = compute_file_sha256(file_path)

        payload = TransferRequestPayload(
            device_id=local_device_id,
            device_name=local_device_name,
            filename=filename,
            size=file_size,
            sha256=sha256_hash,
        )

        url = f"{device.base_url}/api/v1/transfer/request"

        # The receiver user has up to 60s to accept; give generous timeout
        request_timeout = httpx.Timeout(timeout=75.0, connect=HTTP_CONNECT_TIMEOUT)

        try:
            with httpx.Client(timeout=request_timeout) as client:
                resp = client.post(url, json=payload.model_dump())
                if resp.status_code != 200:
                    raise TransferClientError(
                        f"Server rejected request with status {resp.status_code}: {resp.text}"
                    )
                return TransferDecisionResponse.model_validate(resp.json())
        except httpx.RequestError as exc:
            logger.error("Network error while requesting transfer from %s: %s", device.device_name, exc)
            raise TransferClientError(f"Could not connect to {device.device_name}: {exc}") from exc

    def upload_file(
        self,
        device: Device,
        transfer_id: str,
        token: str,
        file_path: Path,
        progress_callback: Optional[Callable[[int, int], None]] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
    ) -> bool:
        """Stream file contents in 1 MB chunks to remote node.

        Args:
            device: Target peer.
            transfer_id: Identifier returned from request_transfer.
            token: Single-use authorization token.
            file_path: Local file path.
            progress_callback: Called on each chunk with (bytes_sent, total_size).
            cancel_check: Callback returning True if user cancelled upload.

        Returns:
            True if upload and server-side verification succeeded.

        Raises:
            TransferClientError: If upload fails or server verification fails.
        """
        if not file_path.exists() or not file_path.is_file():
            raise TransferClientError(f"File not found: {file_path}")

        total_size = file_path.stat().st_size
        url = f"{device.base_url}/api/v1/transfer/{transfer_id}"
        headers = {
            "X-Transfer-Token": token,
            "Content-Type": "application/octet-stream",
        }

        def stream_generator() -> Generator[bytes, None, None]:
            bytes_sent = 0
            with open(file_path, "rb") as f:
                while True:
                    if cancel_check and cancel_check():
                        raise TransferClientError("Upload cancelled by sender")

                    chunk = f.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    bytes_sent += len(chunk)
                    yield chunk
                    if progress_callback:
                        progress_callback(bytes_sent, total_size)

        # Allow sufficient timeout based on file size (min 60s)
        upload_timeout = httpx.Timeout(
            timeout=max(60.0, (total_size / (1024 * 512)) + 30.0),
            connect=HTTP_CONNECT_TIMEOUT,
        )

        try:
            with httpx.Client(timeout=upload_timeout) as client:
                resp = client.post(url, content=stream_generator(), headers=headers)
                if resp.status_code == 200:
                    logger.info("Upload completed successfully for transfer %s", transfer_id)
                    return True
                else:
                    err_msg = f"Upload failed (HTTP {resp.status_code}): {resp.text}"
                    logger.error(err_msg)
                    raise TransferClientError(err_msg)
        except httpx.RequestError as exc:
            logger.error("Streaming upload connection lost for %s: %s", transfer_id, exc)
            raise TransferClientError(f"Connection lost during upload: {exc}") from exc

    def get_transfer_status(self, device: Device, transfer_id: str) -> Optional[TransferStatusResponse]:
        """Query transfer state from remote node."""
        url = f"{device.base_url}/api/v1/transfer/{transfer_id}/status"
        try:
            with httpx.Client(timeout=self.timeout) as client:
                resp = client.get(url)
                if resp.status_code == 200:
                    return TransferStatusResponse.model_validate(resp.json())
        except Exception as exc:
            logger.debug("Failed to query transfer status: %s", exc)
        return None
