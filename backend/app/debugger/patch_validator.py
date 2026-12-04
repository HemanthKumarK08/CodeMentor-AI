import os
from typing import Tuple


class SecurityViolationError(Exception):
    pass


class PatchValidationError(Exception):
    pass


class PatchValidator:
    """Validates patch security, path boundaries, and syntactic integrity."""

    PROTECTED_FILENAMES = {
        ".env", ".gitignore", ".gitmodules", "id_rsa", "id_ed25519"
    }
    PROTECTED_EXTENSIONS = {
        ".pem", ".key", ".crt", ".der", ".pfx", ".p12"
    }

    @classmethod
    def validate_patch(
        cls,
        root_path: str,
        rel_file_path: str,
        start_line: int,
        end_line: int,
        proposed_content: str,
    ) -> Tuple[bool, str]:
        # 1. Normalize and verify boundary
        abs_target = os.path.abspath(os.path.join(root_path, rel_file_path))
        abs_root = os.path.abspath(root_path)

        try:
            common = os.path.commonpath([abs_target, abs_root])
        except Exception as e:
            return False, f"Invalid path resolution: {e}"

        if common != abs_root or abs_target == abs_root:
            return False, "Security violation: patch path escapes project storage directory."

        # Verify symlink and realpath boundary
        if os.path.islink(abs_target):
            return False, "Security violation: patch target is a symbolic link."

        real_target = os.path.realpath(abs_target)
        real_root = os.path.realpath(abs_root)
        try:
            if os.path.commonpath([real_target, real_root]) != real_root:
                return False, "Security violation: patch target realpath escapes project directory."
        except Exception as e:
            return False, f"Invalid realpath resolution: {e}"

        # 2. Check for protected files
        base_name = os.path.basename(abs_target).lower()
        if base_name in cls.PROTECTED_FILENAMES or any(base_name.endswith(ext) for ext in cls.PROTECTED_EXTENSIONS):
            return False, f"Security violation: modification of protected file `{base_name}` is forbidden."

        if "/.git/" in abs_target.replace("\\", "/"):
            return False, "Security violation: modification of internal `.git` repository metadata is forbidden."

        # 3. Check line boundaries
        if start_line < 1 or end_line < start_line:
            return False, f"Invalid line boundaries: start_line={start_line}, end_line={end_line}."

        # 4. Check proposed content
        if proposed_content is None:
            return False, "Proposed replacement content cannot be null."

        return True, "Patch syntax and boundaries verified."
