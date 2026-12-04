import os
from typing import List, Optional, Tuple, Dict, Any
from app.debugger.debugger_schemas import CitationRef
from app.debugger.patch_validator import PatchValidator


class CitationValidationError(Exception):
    pass


class CitationValidator:
    """Validates AI-generated source code citations against actual on-disk repository files."""

    @classmethod
    def validate_citation(
        cls,
        project_root: str,
        citation: CitationRef,
    ) -> Tuple[bool, Optional[CitationRef], str]:
        """Validate that a citation references an actual, readable file and valid line range in the project.
        
        Returns:
            Tuple[bool, Optional[CitationRef], str]: (is_valid, validated_citation, reason)
        """
        if not citation.file_path or not citation.file_path.strip():
            return False, None, "Citation rejected: empty file path."

        # Normalize paths and check for traversal
        abs_root = os.path.abspath(project_root)
        abs_file = os.path.abspath(os.path.join(project_root, citation.file_path))

        try:
            if os.path.commonpath([abs_file, abs_root]) != abs_root or abs_file == abs_root:
                return False, None, "Citation rejected: file path escapes project directory."
        except Exception as e:
            return False, None, f"Citation path resolution failed: {e}"

        # Reject symlinks
        if os.path.islink(abs_file):
            return False, None, "Citation rejected: referenced path is a symbolic link."

        # Check realpath boundary
        real_root = os.path.realpath(abs_root)
        real_file = os.path.realpath(abs_file)
        try:
            if os.path.commonpath([real_file, real_root]) != real_root:
                return False, None, "Citation rejected: realpath escapes project directory."
        except Exception:
            return False, None, "Citation realpath check failed."

        # Confirm existence
        if not os.path.isfile(abs_file):
            return False, None, f"Citation rejected: file `{citation.file_path}` does not exist in repository vault."

        # Check protected files
        base_name = os.path.basename(abs_file).lower()
        if base_name in PatchValidator.PROTECTED_FILENAMES or any(base_name.endswith(ext) for ext in PatchValidator.PROTECTED_EXTENSIONS):
            return False, None, f"Citation rejected: referencing protected file `{base_name}` is prohibited."

        if "/.git/" in abs_file.replace("\\", "/"):
            return False, None, "Citation rejected: referencing `.git` internals is prohibited."

        # Verify line range
        start_line = citation.start_line
        end_line = citation.end_line or start_line
        if start_line < 1 or end_line < start_line:
            return False, None, f"Citation rejected: invalid line range {start_line}-{end_line}."

        try:
            with open(abs_file, "r", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()
        except Exception as e:
            return False, None, f"Citation rejected: unreadable file: {e}"

        total_lines = len(lines)
        if start_line > total_lines:
            return False, None, f"Citation rejected: start line {start_line} exceeds file line count ({total_lines})."

        # Bounded end line
        bounded_end = min(end_line, total_lines)

        validated = CitationRef(
            file_path=citation.file_path,
            start_line=start_line,
            end_line=bounded_end,
            symbol_name=citation.symbol_name,
        )
        return True, validated, "Citation verified against actual repository source."

    @classmethod
    def validate_citations(
        cls,
        project_root: str,
        citations: List[CitationRef],
    ) -> List[CitationRef]:
        """Filters a list of citations, retaining only verified on-disk locations."""
        valid_list = []
        for c in citations:
            is_valid, validated, _ = cls.validate_citation(project_root, c)
            if is_valid and validated:
                valid_list.append(validated)
        return valid_list

    @classmethod
    def classify_diagnosis_confidence(
        cls,
        has_primary_frame: bool,
        has_source_match: bool,
        has_citations: bool,
    ) -> str:
        """Determines the diagnostic confidence tier."""
        if has_primary_frame and has_source_match:
            return "CONFIRMED_CAUSE"
        elif has_source_match and has_citations:
            return "LIKELY_CAUSE"
        elif has_source_match:
            return "POSSIBLE_CAUSE"
        else:
            return "INSUFFICIENT_EVIDENCE"
