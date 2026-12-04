import os
import stat
import pytest
from app.debugger.patch_manager import (
    PatchManager,
    StaleRollbackError,
    BackupIntegrityError,
    StalePatchError,
)
from app.debugger.patch_validator import SecurityViolationError


def test_patch_apply_and_rollback_happy_path(tmp_path):
    # Setup temporary file
    test_file = tmp_path / "Calculator.java"
    original_code = (
        "public class Calculator {\n"
        "    public int divide(int a, int b) {\n"
        "        return a / b;\n"
        "    }\n"
        "}\n"
    )
    test_file.write_text(original_code, encoding="utf-8")
    original_hash = PatchManager.compute_file_hash(str(test_file))

    # Apply patch
    proposed_fix = (
        "        if (b == 0) {\n"
        "            throw new IllegalArgumentException(\"Divider cannot be zero\");\n"
        "        }\n"
        "        return a / b;\n"
    )
    apply_res = PatchManager.apply_patch(
        project_root=str(tmp_path),
        rel_file_path="Calculator.java",
        start_line=3,
        end_line=3,
        proposed_content=proposed_fix,
        expected_original_hash=original_hash,
    )

    assert apply_res["success"] is True
    backup_path = apply_res["backup_reference"]
    updated_hash = apply_res["updated_hash"]
    assert os.path.exists(backup_path)

    # Verify backup file permissions are restrictive (0o600)
    backup_mode = stat.S_IMODE(os.stat(backup_path).st_mode)
    assert backup_mode == 0o600

    # Perform atomic rollback
    rollback_res = PatchManager.rollback(
        project_root=str(tmp_path),
        rel_file_path="Calculator.java",
        backup_path=backup_path,
        expected_original_hash=original_hash,
        expected_updated_hash=updated_hash,
    )

    assert rollback_res["success"] is True
    assert rollback_res["restored_hash"] == original_hash
    assert test_file.read_text(encoding="utf-8") == original_code


def test_rollback_rejects_stale_modification(tmp_path):
    test_file = tmp_path / "Service.java"
    test_file.write_text("public class Service {}\n", encoding="utf-8")
    original_hash = PatchManager.compute_file_hash(str(test_file))

    apply_res = PatchManager.apply_patch(
        project_root=str(tmp_path),
        rel_file_path="Service.java",
        start_line=1,
        end_line=1,
        proposed_content="public class Service { /* patched */ }\n",
        expected_original_hash=original_hash,
    )
    backup_path = apply_res["backup_reference"]
    updated_hash = apply_res["updated_hash"]

    # Simulate user modifying the live file after patch was applied
    test_file.write_text("public class Service { /* user edited something new */ }\n", encoding="utf-8")

    with pytest.raises(StaleRollbackError, match="Stale rollback rejected: Live file `Service.java` has been modified"):
        PatchManager.rollback(
            project_root=str(tmp_path),
            rel_file_path="Service.java",
            backup_path=backup_path,
            expected_original_hash=original_hash,
            expected_updated_hash=updated_hash,
        )


def test_rollback_rejects_tampered_backup(tmp_path):
    test_file = tmp_path / "App.java"
    test_file.write_text("public class App {}\n", encoding="utf-8")
    original_hash = PatchManager.compute_file_hash(str(test_file))

    apply_res = PatchManager.apply_patch(
        project_root=str(tmp_path),
        rel_file_path="App.java",
        start_line=1,
        end_line=1,
        proposed_content="public class App { /* patched */ }\n",
        expected_original_hash=original_hash,
    )
    backup_path = apply_res["backup_reference"]
    updated_hash = apply_res["updated_hash"]

    # Simulate malicious modification/tampering of backup file
    with open(backup_path, "w", encoding="utf-8") as f:
        f.write("MALICIOUS BACKUP INJECTION")

    with pytest.raises(BackupIntegrityError, match="Backup integrity violation: Backup file .* has been tampered"):
        PatchManager.rollback(
            project_root=str(tmp_path),
            rel_file_path="App.java",
            backup_path=backup_path,
            expected_original_hash=original_hash,
            expected_updated_hash=updated_hash,
        )


def test_rollback_rejects_path_escaping_backup_dir(tmp_path):
    test_file = tmp_path / "Model.java"
    test_file.write_text("class Model {}\n", encoding="utf-8")

    # Outside file trying to masquerade as backup
    outside_file = tmp_path / "secret.txt"
    outside_file.write_text("secret", encoding="utf-8")

    with pytest.raises(SecurityViolationError, match="escapes project backup directory"):
        PatchManager.rollback(
            project_root=str(tmp_path),
            rel_file_path="Model.java",
            backup_path=str(outside_file),
        )


def test_rollback_rejects_symlinks(tmp_path):
    backup_dir = tmp_path / ".backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    real_backup = backup_dir / "real.bak"
    real_backup.write_text("content", encoding="utf-8")

    symlink_backup = backup_dir / "symlink.bak"
    os.symlink(str(real_backup), str(symlink_backup))

    with pytest.raises(SecurityViolationError, match="Backup reference is a symbolic link"):
        PatchManager.rollback(
            project_root=str(tmp_path),
            rel_file_path="Model.java",
            backup_path=str(symlink_backup),
        )
