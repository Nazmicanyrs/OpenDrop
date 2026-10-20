"""File hashing, path sanitization, and collision resolution utilities.
"""

import hashlib
import logging
import re
from pathlib import Path
from typing import Callable, Optional

from opendrop.constants import CHUNK_SIZE

logger = logging.getLogger(__name__)

WINDOWS_RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9",
}


class SecurityError(Exception):
    """Raised when a security validation or traversal attempt fails."""
    pass


def compute_file_sha256(
    file_path: Path,
    chunk_size: int = CHUNK_SIZE,
    progress_callback: Optional[Callable[[int, int], None]] = None,
) -> str:
    """Compute the SHA-256 hash of a file efficiently without loading it fully into RAM.

    Args:
        file_path: Path to the target file.
        chunk_size: Byte size of chunks to read.
        progress_callback: Optional callback receiving (bytes_read, total_size).

    Returns:
        Hexadecimal SHA-256 string.
    """
    sha256 = hashlib.sha256()
    total_size = file_path.stat().st_size
    bytes_read = 0

    with file_path.open("rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            sha256.update(chunk)
            bytes_read += len(chunk)
            if progress_callback:
                progress_callback(bytes_read, total_size)

    return sha256.hexdigest().lower()


def verify_file_sha256(file_path: Path, expected_hash: str) -> bool:
    """Check if the file's SHA-256 matches expected_hash (case-insensitive)."""
    if not file_path.exists() or not file_path.is_file():
        return False
    actual_hash = compute_file_sha256(file_path)
    return actual_hash.lower() == expected_hash.strip().lower()


def sanitize_filename(filename: str) -> str:
    """Sanitize an untrusted user-supplied filename against path traversal.

    Strips directory separators, null bytes, relative traversal sequences,
    and reserved device names.

    Examples:
        '../../Windows/System32/test.dll' -> 'test.dll'
        '..\\..\\secret.txt' -> 'secret.txt'
        '/root/file' -> 'file'
        'C:\\Windows\\test.exe' -> 'test.exe'
        'CON' -> 'CON_file'
    """
    if not filename:
        return "unnamed_file"

    # Replace backslashes with forward slashes for uniform splitting
    normalized = filename.replace("\\", "/")
    # Extract only the final basename component
    basename = normalized.split("/")[-1].strip()

    # Remove any control characters or null bytes
    basename = "".join(ch for ch in basename if ord(ch) >= 32 and ch != "\x7f")

    # Filter out forbidden filesystem characters (< > : " / \ | ? *)
    basename = re.sub(r'[<>:"/\\|?*]', "_", basename)

    # Strip leading/trailing dots and spaces
    basename = basename.strip(". ")

    if not basename:
        return "unnamed_file"

    # Check for Windows reserved names
    stem = basename.split(".")[0].upper()
    if stem in WINDOWS_RESERVED_NAMES:
        basename = f"{basename}_safe"

    return basename


def get_safe_destination_path(target_dir: Path, filename: str) -> Path:
    """Resolve and verify that the destination path strictly resides within target_dir.

    Raises:
        SecurityError: If resolved destination escapes target_dir.
    """
    safe_name = sanitize_filename(filename)
    resolved_dir = target_dir.resolve()
    candidate_path = (resolved_dir / safe_name).resolve()

    try:
        # relative_to will throw ValueError if candidate_path is not inside resolved_dir
        candidate_path.relative_to(resolved_dir)
    except ValueError as exc:
        logger.error("Path traversal detected for filename %r: %s", filename, exc)
        raise SecurityError(f"Path traversal detected: {filename}") from exc

    return candidate_path


def resolve_filename_collision(target_dir: Path, filename: str) -> Path:
    """Generate a collision-free filename path if a file already exists.

    Example:
        'document.pdf' -> 'document (1).pdf', 'document (2).pdf'
    """
    safe_name = sanitize_filename(filename)
    dest_path = get_safe_destination_path(target_dir, safe_name)

    if not dest_path.exists():
        return dest_path

    stem = dest_path.stem
    suffix = dest_path.suffix
    counter = 1

    while True:
        new_name = f"{stem} ({counter}){suffix}"
        new_path = target_dir / new_name
        if not new_path.exists():
            return new_path
        counter += 1


def cleanup_part_file(part_path: Path) -> None:
    """Safely delete a partial download file if it exists."""
    try:
        if part_path.exists():
            part_path.unlink()
            logger.info("Cleaned up temporary part file: %s", part_path)
    except OSError as exc:
        logger.warning("Failed to clean up part file %s: %s", part_path, exc)
