import uuid
import tempfile
import os
import pytest
from app.models.project import Project
from app.models.repository_file import RepositoryFile


def _register_user(client, email_prefix: str = "debug_user"):
    unique_email = f"{email_prefix}_{uuid.uuid4().hex[:8]}@example.com"
    payload = {
        "email": unique_email,
        "password": "SecurePassword123!",
        "full_name": "Debugger Tester",
    }
    res = client.post("/api/v1/auth/register", json=payload)
    assert res.status_code == 201
    data = res.json()
    return data["user"]["id"], data["access_token"]


def _create_mock_project(db, user_id: int):
    proj_id = str(uuid.uuid4())
    tmp_path = tempfile.mkdtemp(prefix="debug_test_")
    src_dir = os.path.join(tmp_path, "src", "game")
    os.makedirs(src_dir, exist_ok=True)
    game_file = os.path.join(src_dir, "GamePanel.java")
    with open(game_file, "w") as f:
        f.write(
            "package game;\n"
            "public class GamePanel {\n"
            "    public void check(String role) {\n"
            '        if (role == "admin") {\n'  # Defect: == string comparison
            "            System.out.println(role);\n"
            "        }\n"
            "    }\n"
            "}\n"
        )

    project = Project(
        id=proj_id,
        user_id=user_id,
        name="Buggy Game Project",
        source_type="ZIP",
        local_path=tmp_path,
        total_files=1,
        total_lines=9,
        status="READY",
        is_indexed=True,
    )
    db.add(project)
    db.flush()

    repo_file = RepositoryFile(
        project_id=proj_id,
        file_path="src/game/GamePanel.java",
        file_name="GamePanel.java",
        file_extension=".java",
        language="Java",
        file_size_bytes=120,
        line_count=9,
        sha256_hash="mockhash",
        is_indexed=True,
        parse_status="PARSED",
        symbol_count=2,
    )
    db.add(repo_file)
    db.commit()
    return project, tmp_path


def test_debugger_unauthenticated_rejected(client, db):
    u_id, _ = _register_user(client)
    proj, _ = _create_mock_project(db, u_id)

    res = client.post(f"/api/v1/projects/{proj.id}/debugger/analyze", json={})
    assert res.status_code == 401


def test_debugger_user_isolation(client, db):
    u1_id, u1_token = _register_user(client, "user_one")
    u2_id, u2_token = _register_user(client, "user_two")
    proj, _ = _create_mock_project(db, u1_id)

    # User 2 tries to run static analysis on User 1's project
    res = client.post(
        f"/api/v1/projects/{proj.id}/debugger/analyze",
        headers={"Authorization": f"Bearer {u2_token}"},
        json={},
    )
    assert res.status_code == 403


def test_debugger_static_analysis_and_issues(client, db):
    u_id, token = _register_user(client, "tester")
    proj, _ = _create_mock_project(db, u_id)
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Trigger static analysis
    res = client.post(
        f"/api/v1/projects/{proj.id}/debugger/analyze",
        headers=headers,
        json={"severity_threshold": "LOW"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["project_id"] == proj.id
    assert data["total_issues"] >= 1
    issue = data["issues"][0]
    assert "String comparison" in issue["title"]

    # 2. List issues
    res_list = client.get(f"/api/v1/projects/{proj.id}/debugger/issues", headers=headers)
    assert res_list.status_code == 200
    assert len(res_list.json()) >= 1

    # 3. Get metrics
    res_metrics = client.get(f"/api/v1/projects/{proj.id}/debugger/metrics", headers=headers)
    assert res_metrics.status_code == 200
    metrics = res_metrics.json()
    assert metrics["total_issues"] >= 1


def test_debugger_stacktrace_analysis(client, db):
    u_id, token = _register_user(client, "st_tester")
    proj, tmp_dir = _create_mock_project(db, u_id)
    headers = {"Authorization": f"Bearer {token}"}

    raw_trace = """java.lang.NullPointerException: role is null
\tat game.GamePanel.check(GamePanel.java:4)
"""
    res = client.post(
        f"/api/v1/projects/{proj.id}/debugger/stacktrace/analyze",
        headers=headers,
        json={"stacktrace_text": raw_trace},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["error_type"] == "java.lang.NullPointerException"
    assert data["primary_frame"] is not None
    assert "GamePanel.java" in data["primary_frame"]["file_path"]


def test_debugger_patch_lifecycle_and_rollback(client, db):
    u_id, token = _register_user(client, "patch_tester")
    proj, tmp_dir = _create_mock_project(db, u_id)
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Generate fix patch
    fix_res = client.post(
        f"/api/v1/projects/{proj.id}/debugger/fixes/generate",
        headers=headers,
        json={
            "file_path": "src/game/GamePanel.java",
            "line_number": 4,
            "error_context": 'String comparison using reference equality `==` with "admin"',
        },
    )
    assert fix_res.status_code == 200
    patch_data = fix_res.json()
    patch_id = patch_data["id"]
    assert patch_data["validation_status"] == "VALID"

    # 2. Approve and apply fix
    app_res = client.post(
        f"/api/v1/projects/{proj.id}/debugger/fixes/{patch_id}/approve",
        headers=headers,
    )
    assert app_res.status_code == 200
    app_data = app_res.json()
    assert app_data["status"] == "APPLIED"

    # Verify target file has changed
    target_file = os.path.join(tmp_dir, "src", "game", "GamePanel.java")
    with open(target_file, "r") as f:
        new_content = f.read()
    assert 'role == "admin"' not in new_content

    # 3. Roll back fix
    rb_res = client.post(
        f"/api/v1/projects/{proj.id}/debugger/fixes/{patch_id}/rollback",
        headers=headers,
    )
    assert rb_res.status_code == 200
    rb_data = rb_res.json()
    assert rb_data["status"] == "ROLLED_BACK"

    # Verify target file has been restored
    with open(target_file, "r") as f:
        restored_content = f.read()
    assert 'role == "admin"' in restored_content


def test_debugger_tests_preview_and_execute(client, db):
    u_id, token = _register_user(client, "test_tester")
    proj, tmp_dir = _create_mock_project(db, u_id)
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Preview tests
    prev_res = client.post(
        f"/api/v1/projects/{proj.id}/debugger/tests/preview",
        headers=headers,
    )
    assert prev_res.status_code == 200
    prev_data = prev_res.json()
    assert "proposed_command" in prev_data

    # 2. Execute test without user confirmation (should be rejected)
    exec_res = client.post(
        f"/api/v1/projects/{proj.id}/debugger/tests/execute",
        headers=headers,
        json={"command": "pytest", "user_confirmed": False},
    )
    assert exec_res.status_code == 200
    assert exec_res.json()["status"] == "REJECTED"


def test_debugger_history(client, db):
    u_id, token = _register_user(client, "hist_tester")
    proj, _ = _create_mock_project(db, u_id)
    headers = {"Authorization": f"Bearer {token}"}

    # Run static analysis
    client.post(
        f"/api/v1/projects/{proj.id}/debugger/analyze",
        headers=headers,
        json={"severity_threshold": "LOW"},
    )

    # Check history
    hist_res = client.get(f"/api/v1/projects/{proj.id}/debugger/history", headers=headers)
    assert hist_res.status_code == 200
    hist = hist_res.json()
    assert len(hist["sessions"]) >= 1
