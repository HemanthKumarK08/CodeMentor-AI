import os
import hashlib
from typing import Dict, List, Optional, Tuple, Any

# Directories to unconditionally ignore during codebase scanning
IGNORED_DIRECTORIES = {
    "node_modules",
    "__macosx",
    "__MACOSX",
    ".git",
    ".svn",
    ".hg",
    "__pycache__",
    ".venv",
    "venv",
    "env",
    "site-packages",
    "build",
    "dist",
    "out",
    "target",
    "vendor",
    ".idea",
    ".vscode",
    ".next",
    ".nuxt",
    ".cache",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "coverage",
    ".gradle",
}

# Operating system metadata files to exclude
OS_METADATA_FILE_NAMES = {
    ".ds_store",
    "thumbs.db",
    "ehthumbs.db",
    "desktop.ini",
}

OS_METADATA_DIR_NAMES = {
    "__macosx",
}

# Explicit sensitive files and credential patterns to exclude
SENSITIVE_EXACT_NAMES = {
    ".env",
    ".env.local",
    ".env.production",
    ".env.development",
    ".env.staging",
    ".env.test",
    "id_rsa",
    "id_ed25519",
    "id_ecdsa",
    "id_dsa",
    "credentials.json",
    "service_account.json",
    "service-account.json",
}

SENSITIVE_EXTENSIONS = {
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".keystore",
    ".jks",
    ".der",
    ".crt",
    ".cer",
}

# Binary and compiled extensions that are never source code
BINARY_EXTENSIONS = {
    ".exe", ".dll", ".so", ".dylib", ".bin", ".o", ".obj", ".class",
    ".pyc", ".pyo", ".wasm", ".jar", ".war", ".ear", ".7z", ".rar",
    ".zip", ".tar", ".gz", ".bz2", ".xz", ".iso", ".dmg", ".pkg",
    ".png", ".jpg", ".jpeg", ".gif", ".ico", ".svg", ".webp", ".bmp",
    ".mp3", ".mp4", ".mov", ".avi", ".mkv", ".wav", ".flac", ".ogg",
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".sqlite", ".sqlite3", ".db", ".dump", ".dmp",
}

# Standard language mapping for CodeMentor AI
LANGUAGE_MAP = {
    ".py": "Python",
    ".pyw": "Python",
    ".js": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".jsx": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".mts": "TypeScript",
    ".cts": "TypeScript",
    ".java": "Java",
    ".sql": "SQL",
    # Additional common technical file formats
    ".json": "JSON",
    ".md": "Markdown",
    ".markdown": "Markdown",
    ".html": "HTML",
    ".htm": "HTML",
    ".css": "CSS",
    ".scss": "CSS",
    ".sass": "CSS",
    ".less": "CSS",
    ".yaml": "YAML",
    ".yml": "YAML",
    ".toml": "TOML",
    ".xml": "XML",
    ".sh": "Shell",
    ".bash": "Shell",
    ".zsh": "Shell",
    ".command": "Shell",
    ".go": "Go",
    ".rs": "Rust",
    ".c": "C",
    ".cpp": "C++",
    ".h": "C/C++ Header",
    ".hpp": "C++ Header",
    ".txt": "Plain Text",
}


def is_os_metadata(name: str, relative_path: str = "") -> bool:
    """
    Checks whether a file or directory name represents OS-generated metadata,
    including .DS_Store, Thumbs.db, AppleDouble shadow files (._*), and __MACOSX.
    """
    lower_name = name.lower()
    if lower_name in OS_METADATA_FILE_NAMES or lower_name in OS_METADATA_DIR_NAMES:
        return True
    if name.startswith("._"):
        return True
    if relative_path:
        parts = relative_path.replace("\\", "/").split("/")
        for part in parts:
            lp = part.lower()
            if lp in OS_METADATA_DIR_NAMES or lp in OS_METADATA_FILE_NAMES:
                return True
            if part.startswith("._"):
                return True
    return False


def is_appledouble_file(file_path: str) -> bool:
    """Detects AppleDouble header magic bytes (0x00051607 or 0x00051600)."""
    try:
        with open(file_path, "rb") as f:
            header = f.read(4)
            return header in (b"\x00\x05\x16\x07", b"\x00\x05\x16\x00")
    except Exception:
        return False


def is_binary_content(file_path: str) -> bool:
    """Detects whether a file contains binary content by inspecting the first 8 KB for null bytes."""
    try:
        with open(file_path, "rb") as f:
            chunk = f.read(8192)
            if b"\x00" in chunk:
                return True
        return False
    except Exception:
        return True


def is_sql_database_dump(file_path: str, file_size: int) -> bool:
    """
    Distinguishes legitimate SQL source files (queries, schemas, migrations)
    from automated database dumps.
    """
    lower_path = file_path.lower()
    if lower_path.endswith(".dump.sql") or lower_path.endswith(".dmp.sql") or lower_path.endswith(".sql.dump"):
        return True

    # SQL files exceeding 5 MB with dump indicators
    if file_size > 5 * 1024 * 1024:
        return True

    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            header = f.read(2048).lower()
            if "mysql dump" in header or "mariadb dump" in header or "pg_dump" in header:
                return True
    except Exception:
        pass

    return False


def is_sensitive_or_ignored(file_name: str, relative_path: str) -> bool:
    """Checks whether a file matches sensitive credential patterns, OS metadata, or ignored names."""
    if is_os_metadata(file_name, relative_path):
        return True

    lower_name = file_name.lower()
    if lower_name in SENSITIVE_EXACT_NAMES or lower_name.startswith(".env."):
        return True

    ext = os.path.splitext(lower_name)[1]
    if ext in SENSITIVE_EXTENSIONS or ext in BINARY_EXTENSIONS:
        return True

    return False


def compute_file_sha256_and_lines(file_path: str) -> Tuple[str, int]:
    """Computes SHA-256 hash and line count of a source file."""
    hasher = hashlib.sha256()
    line_count = 0

    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            hasher.update(chunk)
            line_count += chunk.count(b"\n")

    return hasher.hexdigest(), max(line_count, 1)


class ScannedFileInfo:
    def __init__(
        self,
        relative_path: str,
        file_name: str,
        extension: str,
        language: str,
        size_bytes: int,
        line_count: int,
        sha256_hash: str,
    ):
        self.relative_path = relative_path
        self.file_name = file_name
        self.extension = extension
        self.language = language
        self.size_bytes = size_bytes
        self.line_count = line_count
        self.sha256_hash = sha256_hash


def scan_repository(repo_root: str) -> Tuple[List[ScannedFileInfo], Dict[str, Any]]:
    """
    Recursively scans the repository directory, filtering out ignored folders,
    OS metadata (__MACOSX, .DS_Store, ._*), binaries, and sensitive files.
    Returns the list of valid ScannedFileInfo and aggregate metrics.
    """
    scanned_files: List[ScannedFileInfo] = []
    total_lines = 0
    language_counts: Dict[str, int] = {}

    for root, dirs, files in os.walk(repo_root):
        # Filter directories in-place to prevent os.walk from recursing into ignored trees
        dirs[:] = [
            d for d in dirs
            if d not in IGNORED_DIRECTORIES
            and d.lower() not in OS_METADATA_DIR_NAMES
            and not d.startswith(".")
        ]

        for fname in sorted(files):
            full_path = os.path.join(root, fname)
            rel_path = os.path.relpath(full_path, repo_root).replace("\\", "/")

            # Skip symlinks
            if os.path.islink(full_path):
                continue

            # Skip OS metadata and sensitive or ignored files
            if is_os_metadata(fname, rel_path):
                continue

            if is_sensitive_or_ignored(fname, rel_path):
                continue

            # Skip AppleDouble metadata files by binary magic header
            if is_appledouble_file(full_path):
                continue

            try:
                stat = os.stat(full_path)
            except OSError:
                continue

            file_size = stat.st_size

            # Skip empty files or files exceeding 10 MB individual cap
            if file_size == 0 or file_size > 10 * 1024 * 1024:
                continue

            ext = os.path.splitext(fname)[1].lower()

            # Handle SQL files specifically to preserve code while rejecting dumps
            if ext == ".sql" and is_sql_database_dump(full_path, file_size):
                continue

            # Strict binary content inspection: legitimate source files never contain null bytes
            if is_binary_content(full_path):
                continue

            # Determine language
            language = LANGUAGE_MAP.get(ext, "Plain Text" if fname.startswith(".") else "Unknown")

            sha256_hash, line_count = compute_file_sha256_and_lines(full_path)
            total_lines += line_count
            language_counts[language] = language_counts.get(language, 0) + 1

            scanned_files.append(
                ScannedFileInfo(
                    relative_path=rel_path,
                    file_name=fname,
                    extension=ext,
                    language=language,
                    size_bytes=file_size,
                    line_count=line_count,
                    sha256_hash=sha256_hash,
                )
            )

    summary = {
        "total_files": len(scanned_files),
        "total_lines": total_lines,
        "languages": language_counts,
    }

    return scanned_files, summary
