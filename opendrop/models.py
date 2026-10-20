"""Data models for OpenDrop network, storage, and transfers.
"""

from typing import Optional
import time
from pydantic import BaseModel, Field

from opendrop.constants import TransferStatus, TransferDirection, DEFAULT_PORT


class Device(BaseModel):
    """Represents a discovered OpenDrop peer on the local network."""
    device_id: str
    device_name: str
    ip_address: str
    port: int = DEFAULT_PORT
    last_seen: float = Field(default_factory=time.time)

    @property
    def base_url(self) -> str:
        """HTTP base URL for connecting to this device."""
        return f"http://{self.ip_address}:{self.port}"


class Transfer(BaseModel):
    """Represents an active or recorded file transfer session."""
    transfer_id: str
    sender_device_id: str
    sender_device_name: str
    filename: str
    size: int
    expected_sha256: str
    received_bytes: int = 0
    status: TransferStatus = TransferStatus.PENDING
    created_at: float = Field(default_factory=time.time)
    token: Optional[str] = None
    error_message: Optional[str] = None

    @property
    def progress_percentage(self) -> float:
        """Calculate the completion percentage (0.0 to 100.0)."""
        if self.size <= 0:
            return 100.0 if self.status == TransferStatus.COMPLETED else 0.0
        return min(100.0, (self.received_bytes / self.size) * 100.0)


class DeviceInfoResponse(BaseModel):
    """Payload returned by GET /api/v1/device."""
    device_id: str
    device_name: str
    port: int
    version: str


class TransferRequestPayload(BaseModel):
    """Payload sent by sender to POST /api/v1/transfer/request."""
    device_id: str
    device_name: str
    filename: str
    size: int
    sha256: str


class TransferDecisionResponse(BaseModel):
    """Response returned for transfer decision."""
    accepted: bool
    transfer_id: str
    token: Optional[str] = None
    message: Optional[str] = None


class TransferStatusResponse(BaseModel):
    """Payload returned by GET /api/v1/transfer/{transfer_id}/status."""
    transfer_id: str
    status: TransferStatus
    received_bytes: int
    size: int
    error: Optional[str] = None


class HistoryItem(BaseModel):
    """Persistent transfer history record."""
    transfer_id: str
    direction: TransferDirection
    device_name: str
    filename: str
    size: int
    status: TransferStatus
    timestamp: float = Field(default_factory=time.time)


class SettingsModel(BaseModel):
    """Persistent user and application settings."""
    device_id: str
    device_name: str
    port: int = DEFAULT_PORT
    download_dir: str
