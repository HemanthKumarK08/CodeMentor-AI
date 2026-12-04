import io
import os
import pytest
from app.models.user import User
from app.models.project import Project
from app.core.security import create_access_token
from app.services.project_service import validate_image_magic_bytes
from app.security.limits import IngestionError


@pytest.fixture
def auth_headers_user8837(db):
    user = db.query(User).filter(User.id == 8837).first()
    if not user:
        user = db.query(User).first()
    token = create_access_token(user.id)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def auth_headers_other_user(db):
    project = db.query(Project).filter(Project.id == "2e454516-8c27-4d22-91d6-fa905872e021").first()
    owner_id = project.user_id if project else 8837
    other_user = db.query(User).filter(User.id != owner_id).first()
    token = create_access_token(other_user.id)
    return {"Authorization": f"Bearer {token}"}


CAR_RACING_PROJECT_ID = "2e454516-8c27-4d22-91d6-fa905872e021"


# ==============================================================================
# WORKSTREAM A: FILE CONTENT COMPATIBILITY & VALIDATION TESTS
# ==============================================================================

def test_get_file_content_with_path_param(client, auth_headers_user8837):
    """GET /files/content with standard ?path= parameter returns 200 and source code."""
    res = client.get(
        f"/api/v1/projects/{CAR_RACING_PROJECT_ID}/files/content?path=src/ui/GamePanel.java",
        headers=auth_headers_user8837,
    )
    assert res.status_code == 200
    data = res.json()
    assert data["file_path"] == "src/ui/GamePanel.java"
    assert data["file_name"] == "GamePanel.java"
    assert data["language"] == "Java"
    assert data["is_binary"] is False
    assert "public class GamePanel" in data["content"]
    assert data["total_lines"] > 0


def test_get_file_content_with_file_path_param(client, auth_headers_user8837):
    """GET /files/content with ?file_path= compatibility alias returns 200 and identical content."""
    res = client.get(
        f"/api/v1/projects/{CAR_RACING_PROJECT_ID}/files/content?file_path=src/ui/GamePanel.java",
        headers=auth_headers_user8837,
    )
    assert res.status_code == 200
    data = res.json()
    assert data["file_path"] == "src/ui/GamePanel.java"
    assert "public class GamePanel" in data["content"]


def test_get_file_content_missing_both_params(client, auth_headers_user8837):
    """GET /files/content with neither path nor file_path returns 400 Bad Request."""
    res = client.get(
        f"/api/v1/projects/{CAR_RACING_PROJECT_ID}/files/content",
        headers=auth_headers_user8837,
    )
    assert res.status_code == 400
    err_msg = res.json()["error"]["message"]
    assert "Missing required parameter" in err_msg


def test_get_file_content_conflicting_params(client, auth_headers_user8837):
    """GET /files/content with conflicting path and file_path parameters returns 400 Bad Request."""
    res = client.get(
        f"/api/v1/projects/{CAR_RACING_PROJECT_ID}/files/content?path=src/ui/GamePanel.java&file_path=src/main/Main.java",
        headers=auth_headers_user8837,
    )
    assert res.status_code == 400
    err_msg = res.json()["error"]["message"]
    assert "Conflicting parameters" in err_msg


# ==============================================================================
# WORKSTREAM B: SECURE RAW IMAGE PREVIEW & VAULT CONTAINMENT TESTS
# ==============================================================================

def test_get_raw_png_image(client, auth_headers_user8837):
    """GET /files/raw?path=... returns 200, image/png MIME type, nosniff header, and binary payload."""
    res = client.get(
        f"/api/v1/projects/{CAR_RACING_PROJECT_ID}/files/raw?path=src/assets/player.png",
        headers=auth_headers_user8837,
    )
    assert res.status_code == 200
    assert res.headers["content-type"] == "image/png"
    assert res.headers.get("x-content-type-options") == "nosniff"
    assert "max-age=3600" in res.headers.get("cache-control", "")
    assert len(res.content) > 1000
    # PNG Magic bytes: \x89PNG\r\n\x1a\n
    assert res.content[:8] == b"\x89PNG\r\n\x1a\n"


def test_get_raw_jpeg_image(client, auth_headers_user8837):
    """GET /files/raw?path=... returns 200, image/jpeg MIME type, and valid JPEG signature."""
    res = client.get(
        f"/api/v1/projects/{CAR_RACING_PROJECT_ID}/files/raw?path=src/assets/road.jpg",
        headers=auth_headers_user8837,
    )
    assert res.status_code == 200
    assert res.headers["content-type"] == "image/jpeg"
    assert res.headers.get("x-content-type-options") == "nosniff"
    assert len(res.content) > 1000
    # JPEG Magic bytes: \xff\xd8\xff
    assert res.content[:3] == b"\xff\xd8\xff"


def test_get_raw_image_svg_rejection_security_policy(client, auth_headers_user8837):
    """GET /files/raw explicitly rejects SVG files with 400 Bad Request and security rationale."""
    res = client.get(
        f"/api/v1/projects/{CAR_RACING_PROJECT_ID}/files/raw?path=src/assets/icon.svg",
        headers=auth_headers_user8837,
    )
    assert res.status_code == 400
    err_msg = res.json()["error"]["message"]
    assert "SVG format is not supported" in err_msg
    assert "security policy" in err_msg


def test_get_raw_image_source_file_rejection(client, auth_headers_user8837):
    """GET /files/raw rejects non-raster formats (e.g., .java source code) with 400 Bad Request."""
    res = client.get(
        f"/api/v1/projects/{CAR_RACING_PROJECT_ID}/files/raw?path=src/ui/GamePanel.java",
        headers=auth_headers_user8837,
    )
    assert res.status_code == 400
    err_msg = res.json()["error"]["message"]
    assert "Unsupported file format" in err_msg
    assert "only serves verified raster image assets" in err_msg


def test_get_raw_image_path_traversal_rejection(client, auth_headers_user8837):
    """GET /files/raw rejects directory traversal attempts ('..') with 400 Bad Request."""
    res = client.get(
        f"/api/v1/projects/{CAR_RACING_PROJECT_ID}/files/raw?path=../../etc/passwd",
        headers=auth_headers_user8837,
    )
    assert res.status_code == 400
    err_msg = res.json()["error"]["message"]
    assert "directory traversal" in err_msg


def test_get_raw_image_missing_file_rejection(client, auth_headers_user8837):
    """GET /files/raw returns 400 when requesting a non-existent image asset."""
    res = client.get(
        f"/api/v1/projects/{CAR_RACING_PROJECT_ID}/files/raw?path=src/assets/non_existent.png",
        headers=auth_headers_user8837,
    )
    assert res.status_code == 400
    err_msg = res.json()["error"]["message"]
    assert "does not exist in project" in err_msg


def test_get_raw_image_cross_user_isolation(client, auth_headers_other_user):
    """GET /files/raw enforces project authorization; returns 404 for another user's project."""
    res = client.get(
        f"/api/v1/projects/{CAR_RACING_PROJECT_ID}/files/raw?path=src/assets/player.png",
        headers=auth_headers_other_user,
    )
    assert res.status_code == 404
    err_msg = res.json()["error"]["message"]
    assert "not found or access is denied" in err_msg


def test_validate_image_magic_bytes_signatures(tmp_path):
    """Unit test for validate_image_magic_bytes signature verification."""
    # 1. Valid PNG
    png_file = tmp_path / "valid.png"
    png_file.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 100)
    is_valid, mime_type = validate_image_magic_bytes(str(png_file), ".png")
    assert is_valid is True and mime_type == "image/png"

    # 2. Valid JPEG
    jpg_file = tmp_path / "valid.jpg"
    jpg_file.write_bytes(b"\xff\xd8\xff\xe0" + b"0" * 100)
    is_valid, mime_type = validate_image_magic_bytes(str(jpg_file), ".jpg")
    assert is_valid is True and mime_type == "image/jpeg"

    # 3. Valid GIF
    gif_file = tmp_path / "valid.gif"
    gif_file.write_bytes(b"GIF89a" + b"0" * 100)
    is_valid, mime_type = validate_image_magic_bytes(str(gif_file), ".gif")
    assert is_valid is True and mime_type == "image/gif"

    # 4. Valid WebP
    webp_file = tmp_path / "valid.webp"
    webp_file.write_bytes(b"RIFF\x00\x00\x00\x00WEBPVP8 " + b"0" * 100)
    is_valid, mime_type = validate_image_magic_bytes(str(webp_file), ".webp")
    assert is_valid is True and mime_type == "image/webp"

    # 5. Corrupted / Spoofed file (text file renamed to .png) returns (False, "")
    spoofed_file = tmp_path / "spoofed.png"
    spoofed_file.write_bytes(b"<html><body>fake image</body></html>")
    is_valid, mime_type = validate_image_magic_bytes(str(spoofed_file), ".png")
    assert is_valid is False
    assert mime_type == ""
