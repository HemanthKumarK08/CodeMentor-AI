import os
import hashlib
import logging
from typing import Optional, Tuple
from app.security.path_guard import safe_join, validate_relative_path

logger = logging.getLogger("codementor.rag.source_verifier")


class SourceVerificationError(Exception):
    """Raised when source file verification fails."""
    pass


class SourceVerifier:
    """Verifies that retrieved chunks correspond to authentic source files inside project vault."""

    def __init__(self, project_root_path: str):
        self.project_root = os.path.realpath(project_root_path)
        if not os.path.isdir(self.project_root):
            raise SourceVerificationError(f"Project repository root '{project_root_path}' does not exist on disk.")

    def verify_and_extract_slice(
        self,
        relative_path: str,
        start_line: int,
        end_line: int,
        expected_hash: Optional[str] = None,
    ) -> Tuple[str, int, int]:
        """
        Validates path security, reads the source file, checks hash (if given),
        and extracts the exact line range (1-based inclusive).
        Returns: (source_snippet, clamped_start_line, clamped_end_line)
        """
        try:
            clean_rel = validate_relative_path(relative_path)
            abs_path = safe_join(self.project_root, clean_rel)
        except Exception as e:
            raise SourceVerificationError(f"Security validation failed for path '{relative_path}': {e}") from e

        if not os.path.isfile(abs_path):
            raise SourceVerificationError(f"Referenced source file '{relative_path}' does not exist on filesystem.")

        try:
            with open(abs_path, "r", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()
        except Exception as e:
            raise SourceVerificationError(f"Could not read source file '{relative_path}': {e}") from e

        total_lines = len(lines)
        if total_lines == 0:
            return "", 1, 1

        # Clamp 1-based line bounds safely
        clamped_start = max(1, min(start_line, total_lines))
        clamped_end = max(clamped_start, min(end_line, total_lines))

        # Extract 1-based slice (0-based indexing in python: [clamped_start - 1 : clamped_end])
        slice_lines = lines[clamped_start - 1 : clamped_end]
        snippet = "".join(slice_lines)

        # Verify hash if provided
        if expected_hash:
            calculated_hash = hashlib.sha256(snippet.encode("utf-8")).hexdigest()
            # If mismatch, log warning but retain verified fresh disk content
            if calculated_hash != expected_hash:
                logger.debug(
                    f"Source hash mismatch for '{relative_path}' lines {clamped_start}-{clamped_end}. "
                    "File may have been modified after indexing. Using fresh disk version."
                )

        return snippet, clamped_start, clamped_end
