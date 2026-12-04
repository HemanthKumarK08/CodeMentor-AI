import hashlib
import os
import shutil
import tempfile
from datetime import datetime
from typing import Any, Dict, Optional, Tuple

from app.debugger.patch_validator import PatchValidator, PatchValidationError, SecurityViolationError


class StalePatchError(Exception):
    pass


class StaleRollbackError(Exception):
    pass


class BackupIntegrityError(Exception):
    pass


class PatchApplicationError(Exception):
    pass


class PatchManager:
    """Manages atomic patching, hash validation, automatic backups, and rollback capabilities."""

    @staticmethod
    def compute_file_hash(abs_path: str) -> str:
        """Compute SHA-256 hash of a file on disk."""
        if not os.path.exists(abs_path):
            raise FileNotFoundError(f"File not found: {abs_path}")
        sha256 = hashlib.sha256()
        with open(abs_path, "rb") as f:
            while chunk := f.read(65536):
                sha256.update(chunk)
        return sha256.hexdigest()

    @classmethod
    def get_backup_dir(cls, project_root: str) -> str:
        """Get or create the designated timestamped backups directory for a project."""
        backup_dir = os.path.join(project_root, ".backups")
        os.makedirs(backup_dir, exist_ok=True)
        # Restrict permissions on backup directory to owner only
        try:
            os.chmod(backup_dir, 0o700)
        except OSError:
            pass
        return backup_dir

    @classmethod
    def create_backup(cls, project_root: str, rel_file_path: str) -> Tuple[str, str]:
        """Create a timestamped backup copy before any modification.
        
        Returns:
            Tuple[str, str]: (backup_abs_path, original_file_sha256)
        """
        abs_target = os.path.abspath(os.path.join(project_root, rel_file_path))
        if not os.path.exists(abs_target):
            raise FileNotFoundError(f"Target file does not exist: {abs_target}")

        # Check for symlink
        if os.path.islink(abs_target):
            raise SecurityViolationError(f"Target file `{rel_file_path}` is a symbolic link. Modification rejected.")

        original_hash = cls.compute_file_hash(abs_target)
        backup_dir = cls.get_backup_dir(project_root)

        # Sanitize filename for backup storage
        clean_name = rel_file_path.replace("/", "__").replace("\\", "__")
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S_%f")
        backup_filename = f"{clean_name}_{timestamp}_{original_hash[:8]}.bak"
        backup_abs_path = os.path.join(backup_dir, backup_filename)

        shutil.copy2(abs_target, backup_abs_path)
        # Set restrictive permissions (owner read/write only)
        try:
            os.chmod(backup_abs_path, 0o600)
        except OSError:
            pass

        # Verify backup integrity immediately
        backup_hash = cls.compute_file_hash(backup_abs_path)
        if backup_hash != original_hash:
            try:
                os.remove(backup_abs_path)
            except OSError:
                pass
            raise BackupIntegrityError("Backup creation verification failed: SHA-256 hash mismatch.")

        return backup_abs_path, original_hash

    @classmethod
    def apply_patch(
        cls,
        project_root: str,
        rel_file_path: str,
        start_line: int,
        end_line: int,
        proposed_content: str,
        expected_original_hash: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Apply a patch atomically with hash verification and automatic backup."""
        # 1. Validate patch security and boundaries
        is_valid, reason = PatchValidator.validate_patch(
            project_root, rel_file_path, start_line, end_line, proposed_content
        )
        if not is_valid:
            raise SecurityViolationError(f"Patch validation failed: {reason}")

        abs_target = os.path.abspath(os.path.join(project_root, rel_file_path))
        real_target = os.path.realpath(abs_target)
        real_root = os.path.realpath(project_root)

        # Strict symlink verification
        if os.path.islink(abs_target):
            raise SecurityViolationError(f"Target file `{rel_file_path}` is a symbolic link. Patching forbidden.")

        try:
            if os.path.commonpath([real_target, real_root]) != real_root:
                raise SecurityViolationError("Target file realpath escapes project directory.")
        except Exception as e:
            raise SecurityViolationError(f"Invalid path resolution: {e}")

        if not os.path.exists(abs_target):
            raise FileNotFoundError(f"Target file does not exist: {rel_file_path}")

        # 2. Verify hash (prevent stale patch application)
        current_hash = cls.compute_file_hash(abs_target)
        if expected_original_hash and current_hash != expected_original_hash:
            raise StalePatchError(
                f"Stale patch detected: Target file `{rel_file_path}` has been modified on disk. "
                f"Expected hash {expected_original_hash[:8]}, found {current_hash[:8]}."
            )

        # 3. Create backup copy before touching the original
        backup_path, original_hash = cls.create_backup(project_root, rel_file_path)

        # 4. Read existing lines
        with open(abs_target, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()

        total_lines = len(lines)
        if start_line > total_lines + 1:
            raise PatchValidationError(
                f"start_line ({start_line}) exceeds file line count ({total_lines})."
            )

        normalized_proposed = proposed_content
        if normalized_proposed and not normalized_proposed.endswith("\n"):
            normalized_proposed += "\n"

        proposed_line_list = normalized_proposed.splitlines(keepends=True) if normalized_proposed else []

        # 5. Build modified content
        before_lines = lines[: start_line - 1]
        after_lines = lines[end_line:] if end_line <= total_lines else []

        new_lines = before_lines + proposed_line_list + after_lines
        new_content = "".join(new_lines)

        # 6. Atomic write: write to temp file on same filesystem, flush & sync, then os.replace
        target_dir = os.path.dirname(abs_target)
        temp_fd, temp_path = tempfile.mkstemp(dir=target_dir, prefix=".patch_tmp_")
        try:
            with open(temp_fd, "w", encoding="utf-8") as temp_file:
                temp_file.write(new_content)
                temp_file.flush()
                os.fsync(temp_file.fileno())

            # Atomic swap
            os.replace(temp_path, abs_target)
        except Exception as e:
            if os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except OSError:
                    pass
            raise PatchApplicationError(f"Failed to apply patch atomically: {e}")

        # 7. Compute updated hash
        updated_hash = cls.compute_file_hash(abs_target)

        return {
            "success": True,
            "rel_file_path": rel_file_path,
            "backup_reference": backup_path,
            "original_hash": original_hash,
            "updated_hash": updated_hash,
            "start_line": start_line,
            "end_line": end_line,
            "lines_before": total_lines,
            "lines_after": len(new_lines),
        }

    @classmethod
    def rollback(
        cls,
        project_root: str,
        rel_file_path: str,
        backup_path: str,
        expected_original_hash: Optional[str] = None,
        expected_updated_hash: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Roll back a file from its backup copy atomically.
        
        Strict Safety Invariants:
        1. Backup must reside strictly inside {project_root}/.backups/.
        2. No symlinks are permitted for target or backup paths.
        3. Backup integrity is verified (backup SHA-256 must match expected_original_hash).
        4. Stale rollback is prevented (current live file hash must match expected_updated_hash).
        """
        abs_target = os.path.abspath(os.path.join(project_root, rel_file_path))
        abs_backup = os.path.abspath(backup_path)
        backup_dir = os.path.abspath(os.path.join(project_root, ".backups"))

        # 1. Reject symlinks
        if os.path.islink(abs_backup):
            raise SecurityViolationError("Security violation: Backup reference is a symbolic link.")
        if os.path.islink(abs_target):
            raise SecurityViolationError("Security violation: Target file is a symbolic link.")

        # 2. Strict path confinement: backup must reside inside .backups directory
        real_backup = os.path.realpath(abs_backup)
        real_backup_dir = os.path.realpath(backup_dir)
        try:
            if os.path.commonpath([real_backup, real_backup_dir]) != real_backup_dir or real_backup == real_backup_dir:
                raise SecurityViolationError("Security violation: Backup reference escapes project backup directory.")
        except Exception as e:
            raise SecurityViolationError(f"Invalid path confinement check: {e}")

        if not os.path.isfile(abs_backup):
            raise FileNotFoundError(f"Backup file not found or invalid: {backup_path}")

        # 3. Verify backup integrity against recorded original hash
        backup_sha = cls.compute_file_hash(abs_backup)
        if expected_original_hash and backup_sha != expected_original_hash:
            raise BackupIntegrityError(
                f"Backup integrity violation: Backup file `{os.path.basename(backup_path)}` has been tampered with or corrupted. "
                f"Expected SHA-256 {expected_original_hash[:12]}, found {backup_sha[:12]}."
            )

        # 4. Verify live file hash against recorded updated hash (prevent overwriting newer user changes)
        if not os.path.isfile(abs_target):
            raise FileNotFoundError(f"Live target file not found: {abs_target}")

        current_live_sha = cls.compute_file_hash(abs_target)
        if expected_updated_hash and current_live_sha != expected_updated_hash:
            raise StaleRollbackError(
                f"Stale rollback rejected: Live file `{rel_file_path}` has been modified on disk since the patch was applied. "
                f"Expected hash {expected_updated_hash[:12]}, current live hash {current_live_sha[:12]}. "
                f"Rollback aborted to prevent silent loss of newer changes."
            )

        # 5. Atomic restore
        target_dir = os.path.dirname(abs_target)
        temp_fd, temp_path = tempfile.mkstemp(dir=target_dir, prefix=".rollback_tmp_")
        try:
            shutil.copy2(abs_backup, temp_path)
            os.replace(temp_path, abs_target)
        except Exception as e:
            if os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except OSError:
                    pass
            raise PatchApplicationError(f"Failed to restore file from backup: {e}")

        restored_hash = cls.compute_file_hash(abs_target)
        return {
            "success": True,
            "rel_file_path": rel_file_path,
            "restored_hash": restored_hash,
            "message": f"Successfully rolled back `{rel_file_path}` from backup.",
        }
