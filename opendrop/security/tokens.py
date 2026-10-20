"""Cryptographically secure single-use transfer token management.
"""

import logging
import secrets
import threading
import time
from typing import Dict, Optional, Tuple

from opendrop.constants import TOKEN_EXPIRY_SECONDS

logger = logging.getLogger(__name__)


class TokenManager:
    """Thread-safe manager for generating, validating, and consuming single-use transfer tokens."""

    def __init__(self, expiry_seconds: int = TOKEN_EXPIRY_SECONDS) -> None:
        self.expiry_seconds = expiry_seconds
        # Maps token string -> (transfer_id, expiration_timestamp)
        self._tokens: Dict[str, Tuple[str, float]] = {}
        # Reverse map transfer_id -> token string for revocation
        self._transfer_to_token: Dict[str, str] = {}
        self._lock = threading.Lock()

    def generate_token(self, transfer_id: str) -> str:
        """Create a new cryptographically secure single-use token for a transfer."""
        with self._lock:
            # Revoke any prior token for this transfer if one exists
            old_token = self._transfer_to_token.get(transfer_id)
            if old_token and old_token in self._tokens:
                del self._tokens[old_token]

            token = secrets.token_urlsafe(32)
            expiration = time.time() + self.expiry_seconds
            self._tokens[token] = (transfer_id, expiration)
            self._transfer_to_token[transfer_id] = token
            logger.info("Generated single-use token for transfer %s (expires in %ss)", transfer_id, self.expiry_seconds)
            return token

    def validate_and_consume(self, token: str, expected_transfer_id: str) -> bool:
        """Verify token validity for a specific transfer and atomically consume it.

        Returns True if valid, active, and matching expected_transfer_id; False otherwise.
        """
        with self._lock:
            # Housekeeping: prune expired tokens
            now = time.time()
            expired_keys = [t for t, (_, exp) in self._tokens.items() if exp < now]
            for exp_token in expired_keys:
                tid, _ = self._tokens.pop(exp_token)
                self._transfer_to_token.pop(tid, None)

            token_data = self._tokens.get(token)
            if not token_data:
                logger.warning("Token validation failed: token does not exist or was already consumed")
                return False

            transfer_id, expiration = token_data
            if now > expiration:
                logger.warning("Token validation failed: token has expired for transfer %s", transfer_id)
                self._tokens.pop(token, None)
                self._transfer_to_token.pop(transfer_id, None)
                return False

            if transfer_id != expected_transfer_id:
                logger.warning(
                    "Token validation mismatch: expected transfer %s, token assigned to %s",
                    expected_transfer_id,
                    transfer_id,
                )
                return False

            # Valid! Atomically consume it (single-use guarantee)
            del self._tokens[token]
            self._transfer_to_token.pop(transfer_id, None)
            logger.info("Successfully validated and consumed token for transfer %s", transfer_id)
            return True

    def revoke_token(self, transfer_id: str) -> None:
        """Revoke any active token associated with transfer_id."""
        with self._lock:
            token = self._transfer_to_token.pop(transfer_id, None)
            if token and token in self._tokens:
                del self._tokens[token]
                logger.info("Revoked active token for transfer %s", transfer_id)

    def is_token_active(self, token: str) -> bool:
        """Check if token is currently present and unexpired without consuming it."""
        with self._lock:
            token_data = self._tokens.get(token)
            if not token_data:
                return False
            _, expiration = token_data
            return time.time() <= expiration
