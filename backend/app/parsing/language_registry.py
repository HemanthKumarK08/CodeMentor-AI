import os
from typing import Optional, Dict

EXTENSION_TO_LANGUAGE: Dict[str, str] = {
    # Python
    ".py": "python",
    # JavaScript
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    # TypeScript
    ".ts": "typescript",
    ".tsx": "tsx",
    # Java
    ".java": "java",
    # SQL
    ".sql": "sql",
}

SUPPORTED_LANGUAGES = {"python", "javascript", "typescript", "tsx", "java", "sql"}


def detect_language_from_path(file_path: str) -> Optional[str]:
    """Detects canonical programming language identifier from file extension."""
    _, ext = os.path.splitext(file_path.lower())
    return EXTENSION_TO_LANGUAGE.get(ext)


def is_language_supported(language: str) -> bool:
    """Checks whether the specified language is supported by our Tree-sitter parsers."""
    return (language or "").lower() in SUPPORTED_LANGUAGES
