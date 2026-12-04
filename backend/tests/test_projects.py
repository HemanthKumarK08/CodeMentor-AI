import io
import os
import zipfile
import pytest
from unittest.mock import patch, MagicMock

from app.security.limits import (
    ZipSlipError,
    ZipBombError,
    FileLimitExceededError,
    InvalidRepositoryUrlError,
)
from app.repository.zip_handler import safe_extract_zip, validate_zip_magic_bytes
from app.repository.github_handler import validate_github_url, clone_public_repo
from app.repository.file_scanner import scan_repository, is_sql_database_dump, is_sensitive_or_ignored
from app.security.path_guard import safe_join, validate_relative_path


# ==============================================================================
# 1. ZIP SECURITY & EXTRACTION TESTS
# ==============================================================================

def test_validate_zip_magic_bytes():
    valid_zip_buf = io.BytesIO(b"PK\x03\x04restofzipcontent")
    assert validate_zip_magic_bytes(valid_zip_buf) is True

    fake_zip_buf = io.BytesIO(b"RIFFsomeavifile")
    assert validate_zip_magic_bytes(fake_zip_buf) is False


def test_safe_extract_valid_zip(tmp_path):
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w") as zf:
        zf.writestr("src/main.py", "print('hello world')\n")
        zf.writestr("src/schema.sql", "CREATE TABLE items (id INT);\n")

    zip_buf.seek(0)
    dest_dir = str(tmp_path / "extracted")
    result = safe_extract_zip(zip_buf, dest_dir)

    assert result["total_files"] == 2
    assert os.path.exists(os.path.join(dest_dir, "src", "main.py"))
    assert os.path.exists(os.path.join(dest_dir, "src", "schema.sql"))


def test_zip_slip_traversal_rejection(tmp_path):
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w") as zf:
        # Malicious traversal entry
        zf.writestr("../evil.sh", "malicious_payload\n")

    zip_buf.seek(0)
    dest_dir = str(tmp_path / "extracted_slip")

    with pytest.raises(ZipSlipError):
        safe_extract_zip(zip_buf, dest_dir)


def test_zip_symlink_rejection(tmp_path):
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w") as zf:
        info = zipfile.ZipInfo("symlink_entry")
        # Set Unix symlink mode: S_IFLNK (0o120000)
        info.external_attr = 0o120777 << 16
        zf.writestr(info, "/etc/passwd")

    zip_buf.seek(0)
    dest_dir = str(tmp_path / "extracted_symlink")

    with pytest.raises(Exception) as exc_info:
        safe_extract_zip(zip_buf, dest_dir)
    assert "Symbolic or hard links are prohibited" in str(exc_info.value)


def test_excessive_file_count_rejection(tmp_path):
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w") as zf:
        for i in range(2005):  # Exceeds MAX_FILE_COUNT (2000)
            zf.writestr(f"file_{i}.txt", "content\n")

    zip_buf.seek(0)
    dest_dir = str(tmp_path / "extracted_files")

    with pytest.raises(FileLimitExceededError):
        safe_extract_zip(zip_buf, dest_dir)


def test_zip_bomb_byte_decompression_limit(tmp_path):
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        # A file of 1MB that claims 0 or normal size
        zf.writestr("normal.txt", "a" * 1024)

    zip_buf.seek(0)
    dest_dir = str(tmp_path / "extracted_bomb")

    # Patch limit to small number for test
    with patch("app.repository.zip_handler.MAX_EXTRACTED_BYTES", 500):
        with pytest.raises(ZipBombError):
            safe_extract_zip(zip_buf, dest_dir)


# ==============================================================================
# 2. FILE SCANNING, SENSITIVE EXCLUSION & SQL PRESERVATION TESTS
# ==============================================================================

def test_file_scanner_preserves_sql_and_excludes_sensitive(tmp_path):
    repo = tmp_path / "sample_repo"
    repo.mkdir()

    # Valid source files
    (repo / "app.py").write_text("print('App')\n")
    (repo / "schema.sql").write_text("CREATE TABLE users (id INT PRIMARY KEY);\n")
    (repo / "queries.sql").write_text("SELECT * FROM users;\n")

    # Sensitive files
    (repo / ".env").write_text("SECRET_KEY=12345\n")
    (repo / "id_rsa").write_text("-----BEGIN RSA PRIVATE KEY-----\n")
    (repo / "server.key").write_text("private key\n")

    # Ignored directory
    node_modules = repo / "node_modules" / "express"
    node_modules.mkdir(parents=True)
    (node_modules / "index.js").write_text("module.exports = {};\n")

    # SQL Dump (should be excluded)
    (repo / "database.dump.sql").write_text("DUMP DATA\n")

    files, summary = scan_repository(str(repo))
    paths = [f.relative_path for f in files]

    # Verified inclusions
    assert "app.py" in paths
    assert "schema.sql" in paths
    assert "queries.sql" in paths

    # Verified exclusions
    assert ".env" not in paths
    assert "id_rsa" not in paths
    assert "server.key" not in paths
    assert any("node_modules" in p for p in paths) is False
    assert "database.dump.sql" not in paths

    assert summary["languages"].get("SQL") == 2
    assert summary["languages"].get("Python") == 1


def test_sql_dump_detection(tmp_path):
    dump_file = tmp_path / "backup.sql"
    dump_file.write_text("-- MySQL dump 10.13  Distrib 8.0\n-- Host: localhost\n")
    assert is_sql_database_dump(str(dump_file), 100) is True

    legit_file = tmp_path / "migration.sql"
    legit_file.write_text("ALTER TABLE users ADD COLUMN age INT;\n")
    assert is_sql_database_dump(str(legit_file), 50) is False


# ==============================================================================
# 3. GITHUB URL VALIDATION & CLONE DEFENSE TESTS
# ==============================================================================

def test_valid_github_url():
    valid = validate_github_url("https://github.com/octocat/Hello-World")
    assert valid["owner"] == "octocat"
    assert valid["repo"] == "Hello-World"
    assert valid["clean_url"] == "https://github.com/octocat/Hello-World.git"


def test_invalid_github_urls_rejected():
    # Non-HTTPS
    with pytest.raises(InvalidRepositoryUrlError):
        validate_github_url("http://github.com/owner/repo")

    # SSH
    with pytest.raises(InvalidRepositoryUrlError):
        validate_github_url("git@github.com:owner/repo.git")

    # Non-GitHub host (SSRF / internal IP)
    with pytest.raises(InvalidRepositoryUrlError):
        validate_github_url("https://127.0.0.1/owner/repo")

    with pytest.raises(InvalidRepositoryUrlError):
        validate_github_url("https://gitlab.com/owner/repo")

    # URL credentials
    with pytest.raises(InvalidRepositoryUrlError):
        validate_github_url("https://user:pass@github.com/owner/repo")

    # Query strings
    with pytest.raises(InvalidRepositoryUrlError):
        validate_github_url("https://github.com/owner/repo?ref=main")


# ==============================================================================
# 4. PATH GUARD & RELATIVE PATH VALIDATION TESTS
# ==============================================================================

def test_validate_relative_path_traversal():
    assert validate_relative_path("src/app/main.py") == "src/app/main.py"

    with pytest.raises(Exception):
        validate_relative_path("../../etc/passwd")

    with pytest.raises(Exception):
        validate_relative_path("/absolute/path.py")

    with pytest.raises(Exception):
        validate_relative_path("src/\0nullbyte.py")


# ==============================================================================
# 5. END-TO-END PROJECT ISOLATION API TESTS
# ==============================================================================

def test_project_isolation_user_a_and_b(client):
    # Register User A
    user_a_res = client.post("/api/v1/auth/register", json={
        "email": "user_a_isolation@example.com",
        "password": "Password123!",
        "full_name": "User Alpha"
    })
    token_a = user_a_res.json()["access_token"]

    # Register User B
    user_b_res = client.post("/api/v1/auth/register", json={
        "email": "user_b_isolation@example.com",
        "password": "Password123!",
        "full_name": "User Beta"
    })
    token_b = user_b_res.json()["access_token"]

    # User A creates a project via ZIP upload
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w") as zf:
        zf.writestr("src/secret_logic.py", "TOP_SECRET = 'alpha_secret'\n")
    zip_buf.seek(0)

    upload_res = client.post(
        "/api/v1/projects/import/zip",
        headers={"Authorization": f"Bearer {token_a}"},
        files={"file": ("alpha_project.zip", zip_buf, "application/zip")},
        data={"name": "Alpha Secure Project"}
    )
    assert upload_res.status_code == 202
    project_a_id = upload_res.json()["id"]

    # User A can get their project
    get_res_a = client.get(
        f"/api/v1/projects/{project_a_id}",
        headers={"Authorization": f"Bearer {token_a}"}
    )
    assert get_res_a.status_code == 200

    # User B CANNOT get User A's project (Must return 404)
    get_res_b = client.get(
        f"/api/v1/projects/{project_a_id}",
        headers={"Authorization": f"Bearer {token_b}"}
    )
    assert get_res_b.status_code == 404

    # User B CANNOT read User A's file tree or content
    tree_res_b = client.get(
        f"/api/v1/projects/{project_a_id}/files/tree",
        headers={"Authorization": f"Bearer {token_b}"}
    )
    assert tree_res_b.status_code == 404

    content_res_b = client.get(
        f"/api/v1/projects/{project_a_id}/files/content?path=src/secret_logic.py",
        headers={"Authorization": f"Bearer {token_b}"}
    )
    assert content_res_b.status_code == 404

    # User B CANNOT delete User A's project
    del_res_b = client.delete(
        f"/api/v1/projects/{project_a_id}",
        headers={"Authorization": f"Bearer {token_b}"}
    )
    assert del_res_b.status_code == 404

    # User A CAN delete their project safely
    del_res_a = client.delete(
        f"/api/v1/projects/{project_a_id}",
        headers={"Authorization": f"Bearer {token_a}"}
    )
    assert del_res_a.status_code == 200
