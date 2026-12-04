import os
import shutil
from typing import Optional
from app.security.limits import ZipSlipError, IngestionError


def safe_join(base_dir: str, *paths: str) -> str:
    """
    Safely joins path components to a base directory and verifies that the canonical
    result is strictly contained within base_dir.
    Prevents ZIP Slip and path traversal vulnerabilities.
    """
    canonical_base = os.path.realpath(base_dir)
    joined = os.path.join(canonical_base, *paths)
    canonical_dest = os.path.realpath(joined)

    # Enforce that canonical_base is a strict parent or equal to canonical_dest
    try:
        common = os.path.commonpath([canonical_base, canonical_dest])
    except ValueError:
        raise ZipSlipError(f"Path traversal detected: path references an external drive or invalid path.")

    if common != canonical_base:
        raise ZipSlipError(f"Path traversal detected: target escapes base directory.")

    return canonical_dest


def validate_relative_path(path: str) -> str:
    """
    Validates and normalizes a user-supplied relative file path.
    Rejects absolute paths, backslashes, directory traversal ('..'), and null bytes.
    """
    if not path or not isinstance(path, str):
        raise IngestionError("Invalid file path: path must be a non-empty string.")

    if "\0" in path:
        raise IngestionError("Invalid file path: null byte detected.")

    # Normalize forward slashes
    clean_path = path.replace("\\", "/").strip()

    if clean_path.startswith("/"):
        raise IngestionError("Invalid file path: absolute paths are not permitted.")

    parts = [p for p in clean_path.split("/") if p and p != "."]
    if any(p == ".." for p in parts):
        raise IngestionError("Invalid file path: directory traversal ('..') is not permitted.")

    if not parts:
        raise IngestionError("Invalid file path: path resolves to root.")

    return "/".join(parts)


def ensure_clean_directory(directory: str) -> None:
    """Removes a directory and its contents if present, then safely recreates it."""
    if os.path.exists(directory):
        shutil.rmtree(directory, ignore_errors=True)
    os.makedirs(directory, exist_ok=True)
