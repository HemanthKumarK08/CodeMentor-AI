import os
import tempfile
import pytest
from app.debugger.patch_manager import PatchManager, StalePatchError
from app.debugger.patch_validator import PatchValidator, SecurityViolationError


def test_atomic_patch_application_and_hash():
    with tempfile.TemporaryDirectory() as tmp_dir:
        test_file = os.path.join(tmp_dir, "Example.java")
        initial_content = "line 1\nline 2\nline 3 (buggy)\nline 4\nline 5\n"
        with open(test_file, "w") as f:
            f.write(initial_content)

        orig_hash = PatchManager.compute_file_hash(test_file)

        # Apply patch on line 3
        res = PatchManager.apply_patch(
            project_root=tmp_dir,
            rel_file_path="Example.java",
            start_line=3,
            end_line=3,
            proposed_content="line 3 (fixed)\n",
            expected_original_hash=orig_hash,
        )

        assert res["success"] is True
        assert res["original_hash"] == orig_hash
        assert res["updated_hash"] != orig_hash

        # Verify on-disk content
        with open(test_file, "r") as f:
            updated = f.read()
        assert "line 3 (fixed)" in updated
        assert "line 3 (buggy)" not in updated

        # Verify backup exists
        assert os.path.isfile(res["backup_reference"])


def test_stale_patch_rejection():
    with tempfile.TemporaryDirectory() as tmp_dir:
        test_file = os.path.join(tmp_dir, "Example.java")
        with open(test_file, "w") as f:
            f.write("content A\n")

        fake_stale_hash = "0000000000000000000000000000000000000000000000000000000000000000"

        with pytest.raises(StalePatchError):
            PatchManager.apply_patch(
                project_root=tmp_dir,
                rel_file_path="Example.java",
                start_line=1,
                end_line=1,
                proposed_content="content B\n",
                expected_original_hash=fake_stale_hash,
            )


def test_atomic_rollback():
    with tempfile.TemporaryDirectory() as tmp_dir:
        test_file = os.path.join(tmp_dir, "Example.java")
        initial_content = "original line 1\noriginal line 2\n"
        with open(test_file, "w") as f:
            f.write(initial_content)

        orig_hash = PatchManager.compute_file_hash(test_file)

        res = PatchManager.apply_patch(
            project_root=tmp_dir,
            rel_file_path="Example.java",
            start_line=2,
            end_line=2,
            proposed_content="modified line 2\n",
            expected_original_hash=orig_hash,
        )

        # Roll back
        rb_res = PatchManager.rollback(
            project_root=tmp_dir,
            rel_file_path="Example.java",
            backup_path=res["backup_reference"],
        )

        assert rb_res["success"] is True
        assert rb_res["restored_hash"] == orig_hash

        with open(test_file, "r") as f:
            restored = f.read()
        assert restored == initial_content


def test_path_traversal_and_protected_file_rejection():
    with tempfile.TemporaryDirectory() as tmp_dir:
        # Directory traversal attempt
        valid, msg = PatchValidator.validate_patch(
            root_path=tmp_dir,
            rel_file_path="../../etc/passwd",
            start_line=1,
            end_line=1,
            proposed_content="hack",
        )
        assert valid is False
        assert "escapes project" in msg

        # Protected file attempt (.env)
        valid, msg = PatchValidator.validate_patch(
            root_path=tmp_dir,
            rel_file_path=".env",
            start_line=1,
            end_line=1,
            proposed_content="SECRET=123",
        )
        assert valid is False
        assert "protected file" in msg

        # .git metadata attempt
        valid, msg = PatchValidator.validate_patch(
            root_path=tmp_dir,
            rel_file_path=".git/config",
            start_line=1,
            end_line=1,
            proposed_content="corrupt",
        )
        assert valid is False
        assert "protected file" in msg or ".git" in msg
