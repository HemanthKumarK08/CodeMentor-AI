import re
import os
from typing import Tuple
from app.debugger.patch_validator import PatchValidator


class TestSafetyValidator:
    """Statically verifies generated test code and destination paths to ensure safety."""

    DANGEROUS_PATTERNS = [
        (re.compile(r"\b(?:subprocess\.Popen|subprocess\.run|subprocess\.call)\b"), "Subprocess execution is strictly forbidden in test code."),
        (re.compile(r"\b(?:os\.system|os\.popen)\b"), "Direct OS shell execution is strictly forbidden in test code."),
        (re.compile(r"\b(?:Runtime\.getRuntime\(\)\.exec|ProcessBuilder)\b"), "Java process execution is strictly forbidden in test code."),
        (re.compile(r"\b(?:child_process\.exec|child_process\.spawn)\b"), "Node.js child process execution is strictly forbidden in test code."),
        (re.compile(r"\b(?:eval|exec)\s*\("), "Dynamic code evaluation (`eval`/`exec`) is forbidden in test code."),
        (re.compile(r"\b(?:rmtree|shutil\.rmtree)\s*\([^)]*(?:/|root|etc|usr|bin)"), "Destructive filesystem operations are forbidden."),
    ]

    @classmethod
    def validate_script_content(cls, script_content: str) -> Tuple[bool, str]:
        """Validates that test script code contains no prohibited command execution or destructive patterns."""
        if not script_content or not script_content.strip():
            return False, "Test script content cannot be empty."

        for pattern, msg in cls.DANGEROUS_PATTERNS:
            if pattern.search(script_content):
                return False, f"Safety violation detected: {msg}"

        return True, "Script passed static safety inspection."

    @classmethod
    def validate_destination_path(cls, project_root: str, rel_path: str) -> Tuple[bool, str]:
        """Verifies that the target test file destination resides strictly inside the project vault."""
        is_valid, reason = PatchValidator.validate_patch(
            root_path=project_root,
            rel_file_path=rel_path,
            start_line=1,
            end_line=1,
            proposed_content="// test destination validation",
        )
        return is_valid, reason
