"""Tests for path traversal prevention, token security, and filename collision handling.
"""

import time
from pathlib import Path
import pytest

from opendrop.security.hashing import (
    SecurityError,
    cleanup_part_file,
    get_safe_destination_path,
    resolve_filename_collision,
    sanitize_filename,
)
from opendrop.security.tokens import TokenManager


def test_sanitize_filename_path_traversal() -> None:
    cases = [
        ("../../Windows/System32/test.dll", "test.dll"),
        ("..\\..\\secret.txt", "secret.txt"),
        ("/root/file", "file"),
        ("C:\\Windows\\test.exe", "test.exe"),
        ("folder/subfolder/archive.zip", "archive.zip"),
        ("....//file.tar.gz", "file.tar.gz"),
        ("CON", "CON_safe"),
        ("NUL.txt", "NUL.txt_safe"),
        ("COM1", "COM1_safe"),
        ("", "unnamed_file"),
    ]

    for raw, expected in cases:
        sanitized = sanitize_filename(raw)
        assert sanitized == expected, f"Failed for {raw}: got {sanitized}, expected {expected}"


def test_safe_destination_path(tmp_path: Path) -> None:
    target_dir = tmp_path / "downloads"
    target_dir.mkdir()

    safe_path = get_safe_destination_path(target_dir, "../../secret.txt")
    # Must be directly inside target_dir
    assert safe_path.parent == target_dir
    assert safe_path.name == "secret.txt"


def test_resolve_filename_collision(tmp_path: Path) -> None:
    target_dir = tmp_path / "downloads"
    target_dir.mkdir()

    # Create initial file
    f1 = target_dir / "report.pdf"
    f1.write_text("first")

    # Second file should resolve to report (1).pdf
    p2 = resolve_filename_collision(target_dir, "report.pdf")
    assert p2.name == "report (1).pdf"
    p2.write_text("second")

    # Third file should resolve to report (2).pdf
    p3 = resolve_filename_collision(target_dir, "report.pdf")
    assert p3.name == "report (2).pdf"


def test_cleanup_part_file(tmp_path: Path) -> None:
    part_file = tmp_path / "download.zip.part"
    part_file.write_bytes(b"partial content")
    assert part_file.exists()

    cleanup_part_file(part_file)
    assert not part_file.exists()


def test_token_single_use() -> None:
    mgr = TokenManager(expiry_seconds=300)
    transfer_id = "test-transfer-123"

    token = mgr.generate_token(transfer_id)
    assert mgr.is_token_active(token) is True

    # First consumption succeeds
    assert mgr.validate_and_consume(token, transfer_id) is True

    # Second consumption must fail (single-use guarantee)
    assert mgr.validate_and_consume(token, transfer_id) is False
    assert mgr.is_token_active(token) is False


def test_token_wrong_transfer_id() -> None:
    mgr = TokenManager(expiry_seconds=300)
    token = mgr.generate_token("transfer-A")

    # Consuming with different transfer_id should fail
    assert mgr.validate_and_consume(token, "transfer-B") is False


def test_token_expiration() -> None:
    # 1 second expiry
    mgr = TokenManager(expiry_seconds=1)
    transfer_id = "expiring-transfer"

    token = mgr.generate_token(transfer_id)
    assert mgr.is_token_active(token) is True

    # Wait for expiration
    time.sleep(1.1)

    assert mgr.is_token_active(token) is False
    assert mgr.validate_and_consume(token, transfer_id) is False


def test_token_revocation() -> None:
    mgr = TokenManager(expiry_seconds=300)
    transfer_id = "cancel-me"

    token = mgr.generate_token(transfer_id)
    assert mgr.is_token_active(token) is True

    mgr.revoke_token(transfer_id)
    assert mgr.is_token_active(token) is False
    assert mgr.validate_and_consume(token, transfer_id) is False
