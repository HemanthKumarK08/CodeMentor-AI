import os
import shutil
import tempfile
import zipfile
from typing import BinaryIO, Dict, Any, List

from app.security.limits import (
    MAX_ZIP_UPLOAD_BYTES,
    MAX_EXTRACTED_BYTES,
    MAX_FILE_COUNT,
    MAX_INDIVIDUAL_FILE_BYTES,
    IngestionError,
    ZipSlipError,
    ZipBombError,
    FileLimitExceededError,
)
from app.security.path_guard import safe_join, ensure_clean_directory

OS_METADATA_DIR_NAMES = {"__macosx"}
OS_METADATA_FILE_NAMES = {
    ".ds_store",
    "thumbs.db",
    "ehthumbs.db",
    "desktop.ini",
}

PRESERVED_SOURCE_ROOT_NAMES = {
    "src", "source", "app", "lib", "libs", "pkg", "packages",
    "cmd", "internal", "api", "core", "client", "server",
    "frontend", "backend", "web", "docs", "test", "tests"
}


def is_os_metadata_path(filename: str) -> bool:
    """
    Identifies operating system metadata entries, such as macOS __MACOSX directories,
    AppleDouble ._* metadata shadow files, .DS_Store, and Windows Thumbs.db files.
    """
    clean = filename.replace("\\", "/").strip("/")
    parts = clean.split("/")
    for part in parts:
        lower_part = part.lower()
        if lower_part in OS_METADATA_DIR_NAMES:
            return True
        if lower_part in OS_METADATA_FILE_NAMES:
            return True
        if part.startswith("._"):
            return True
    return False


def validate_zip_magic_bytes(file_stream: BinaryIO) -> bool:
    """Verifies that the stream begins with standard ZIP file magic signatures."""
    pos = file_stream.tell()
    try:
        header = file_stream.read(4)
        return header in (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")
    finally:
        file_stream.seek(pos)


def is_symlink_or_hardlink(info: zipfile.ZipInfo) -> bool:
    """Checks whether the ZIP entry represents a symbolic or hard link."""
    if hasattr(info, "is_symlink") and info.is_symlink():
        return True
    unix_mode = info.external_attr >> 16
    if unix_mode & 0o120000 == 0o120000:
        return True
    return False


def _purge_os_metadata_from_dir(directory: str) -> None:
    """Recursively deletes any OS metadata folders (__MACOSX) or files (._*, .DS_Store) in a directory."""
    for root, dirs, files in os.walk(directory, topdown=False):
        for fname in files:
            if is_os_metadata_path(fname):
                try:
                    os.remove(os.path.join(root, fname))
                except OSError:
                    pass
        for dname in dirs:
            if is_os_metadata_path(dname):
                try:
                    shutil.rmtree(os.path.join(root, dname), ignore_errors=True)
                except OSError:
                    pass


def unwrap_single_root_directory(extract_dir: str, max_depth: int = 3) -> None:
    """
    Unwraps unnecessary wrapper directories in-place while preserving legitimate
    application roots (like 'src', 'app', 'lib').
    Only unwraps if extract_dir contains exactly ONE non-metadata directory and ZERO files.
    """
    depth = 0
    while depth < max_depth:
        items = [
            item for item in os.listdir(extract_dir)
            if not is_os_metadata_path(item)
        ]
        if len(items) != 1:
            break

        single_item_name = items[0]
        single_item_path = os.path.join(extract_dir, single_item_name)
        if not os.path.isdir(single_item_path) or os.path.islink(single_item_path):
            break

        if single_item_name.lower().strip() in PRESERVED_SOURCE_ROOT_NAMES:
            break

        temp_move = tempfile.mkdtemp(dir=extract_dir, prefix="_unwrap_")
        try:
            for child in os.listdir(single_item_path):
                shutil.move(os.path.join(single_item_path, child), os.path.join(temp_move, child))
            os.rmdir(single_item_path)
            for child in os.listdir(temp_move):
                shutil.move(os.path.join(temp_move, child), os.path.join(extract_dir, child))
        finally:
            if os.path.exists(temp_move):
                shutil.rmtree(temp_move, ignore_errors=True)

        depth += 1


def safe_extract_zip(zip_source: Any, final_destination: str) -> Dict[str, Any]:
    """
    Safely extracts a ZIP archive into final_destination using a staging directory.
    Enforces ZIP Slip protection, ZIP Bomb byte limits, file count caps, and link rejection.
    Excludes OS metadata (__MACOSX, .DS_Store, ._*) and unwraps single wrapper directories.
    """
    temp_dir = tempfile.mkdtemp(prefix="codementor_extract_")
    total_extracted_bytes = 0
    total_files_extracted = 0

    try:
        # Check archive integrity
        try:
            zf = zipfile.ZipFile(zip_source, mode="r")
        except (zipfile.BadZipFile, zipfile.LargeZipFile) as e:
            raise IngestionError(f"Corrupted or invalid ZIP archive: {str(e)}")

        with zf:
            corrupt_file = zf.testzip()
            if corrupt_file:
                raise IngestionError(f"Corrupted file detected inside archive: {corrupt_file}")

            infolist = zf.infolist()

            # Filter out OS metadata entries from the count check
            meaningful_entries = [m for m in infolist if not is_os_metadata_path(m.filename)]

            # Check file count
            if len(meaningful_entries) > MAX_FILE_COUNT:
                raise FileLimitExceededError(
                    f"Archive contains {len(meaningful_entries)} entries, exceeding the maximum limit of {MAX_FILE_COUNT} files."
                )

            for member in infolist:
                # Exclude macOS and OS metadata files from extraction entirely
                if is_os_metadata_path(member.filename):
                    continue

                # Disallow symlinks and hardlinks
                if is_symlink_or_hardlink(member):
                    raise IngestionError(f"Symbolic or hard links are prohibited in uploaded archives: '{member.filename}'.")

                # Disallow individual files larger than limit
                if member.file_size > MAX_INDIVIDUAL_FILE_BYTES:
                    raise FileLimitExceededError(
                        f"File '{member.filename}' exceeds maximum allowed individual size of 10 MB."
                    )

                # Validate destination path against ZIP Slip
                target_path = safe_join(temp_dir, member.filename)

                # Directory entry
                if member.is_dir() or member.filename.endswith("/"):
                    os.makedirs(target_path, exist_ok=True)
                    continue

                # Ensure parent directory exists
                os.makedirs(os.path.dirname(target_path), exist_ok=True)

                # Stream file extraction in chunks with byte accumulator
                with zf.open(member, "r") as source_fp, open(target_path, "wb") as dest_fp:
                    while True:
                        chunk = source_fp.read(65536)  # 64 KB chunks
                        if not chunk:
                            break
                        total_extracted_bytes += len(chunk)
                        if total_extracted_bytes > MAX_EXTRACTED_BYTES:
                            raise ZipBombError(
                                f"Extracted size exceeded {MAX_EXTRACTED_BYTES // (1024*1024)} MB limit."
                            )
                        dest_fp.write(chunk)

                total_files_extracted += 1

        # Purge any metadata that might have been created dynamically
        _purge_os_metadata_from_dir(temp_dir)

        # Unwrap single root wrapper directory if present
        unwrap_single_root_directory(temp_dir)

        # Move validated contents to final destination
        ensure_clean_directory(final_destination)
        for item in os.listdir(temp_dir):
            src_item = os.path.join(temp_dir, item)
            dst_item = os.path.join(final_destination, item)
            shutil.move(src_item, dst_item)

        return {
            "total_files": total_files_extracted,
            "total_bytes": total_extracted_bytes,
            "destination": final_destination,
        }

    finally:
        # Guarantee cleanup of staging extraction folder
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)
