"""Global constants for OpenDrop.
"""

from enum import Enum

# Network & Discovery
SERVICE_TYPE: str = "_opendrop._tcp.local."
DEFAULT_PORT: int = 52525
MDNS_QUERY_TIMEOUT_MS: int = 3000

# File transfer settings
CHUNK_SIZE: int = 1024 * 1024  # 1 MB chunk for streaming
PART_EXTENSION: str = ".part"
TOKEN_EXPIRY_SECONDS: int = 300  # 5 minutes validity for single-use token
HTTP_CONNECT_TIMEOUT: float = 10.0
HTTP_REQUEST_TIMEOUT: float = 30.0

# Application info
APP_NAME: str = "OpenDrop"
APP_VERSION: str = "0.1.0"
APP_DESCRIPTION: str = "Fast, local and open-source file sharing."


class TransferStatus(str, Enum):
    """Lifecycle states of a file transfer."""
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    TRANSFERRING = "TRANSFERRING"
    COMPLETED = "COMPLETED"
    REJECTED = "REJECTED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class TransferDirection(str, Enum):
    """Direction of a file transfer."""
    INCOMING = "INCOMING"
    OUTGOING = "OUTGOING"
