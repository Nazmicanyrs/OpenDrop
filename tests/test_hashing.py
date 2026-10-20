"""Tests for SHA-256 calculation and verification.
"""

import hashlib
from pathlib import Path
import pytest

from opendrop.security.hashing import (
    compute_file_sha256,
    verify_file_sha256,
)


def test_compute_file_sha256(tmp_path: Path) -> None:
    test_file = tmp_path / "sample.txt"
    content = b"OpenDrop secure file sharing test content 123456789"
    test_file.write_bytes(content)

    expected_hash = hashlib.sha256(content).hexdigest()
    actual_hash = compute_file_sha256(test_file)

    assert actual_hash == expected_hash
    assert verify_file_sha256(test_file, expected_hash) is True
    assert verify_file_sha256(test_file, "wrong_hash_12345") is False


def test_compute_large_file_streaming(tmp_path: Path) -> None:
    test_file = tmp_path / "large_sample.bin"
    # Create a 2.5 MB file to verify chunking (> 1 MB chunk size)
    chunk = b"X" * (1024 * 1024)  # 1 MB
    test_file.write_bytes(chunk + chunk + b"HALF_MB")

    expected_hash = hashlib.sha256(test_file.read_bytes()).hexdigest()

    callbacks = []

    def on_progress(read_bytes: int, total_size: int) -> None:
        callbacks.append((read_bytes, total_size))

    actual_hash = compute_file_sha256(test_file, chunk_size=1024 * 1024, progress_callback=on_progress)

    assert actual_hash == expected_hash
    assert len(callbacks) >= 3
    assert callbacks[-1][0] == test_file.stat().st_size
