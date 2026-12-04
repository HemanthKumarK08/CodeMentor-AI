import os
import uuid
import tempfile
import pytest
from app.models.project import Project
from app.models.repository_file import RepositoryFile


def _register_user(client, prefix: str = "api_cons"):
    unique_email = f"{prefix}_{uuid.uuid4().hex[:8]}@example.com"
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": unique_email,
            "password": "SecurePassword123!",
            "full_name": "API Consistency Tester",
        },
    )
    assert res.status_code == 201
    data = res.json()
    return data["user"]["id"], data["access_token"]


def _create_mock_project(db, user_id: int):
    proj_id = str(uuid.uuid4())
    tmp_path = tempfile.mkdtemp(prefix="api_test_")
    src_file = os.path.join(tmp_path, "App.java")
    with open(src_file, "w") as f:
        f.write(
            "public class App {\n"
            "    public void run(String x) {\n"
            "        if (x.equals(\"run\")) {\n"
            "            System.out.println(x);\n"
            "        }\n"
            "    }\n"
            "}\n"
        )

    project = Project(
        id=proj_id,
        user_id=user_id,
        name="Consistency Test Project",
        source_type="ZIP",
        local_path=tmp_path,
        total_files=1,
        total_lines=7,
        status="READY",
        is_indexed=True,
    )
    db.add(project)
    db.commit()
    return project, tmp_path


def test_validate_patch_endpoint(client, db):
    u_id, token = _register_user(client, "val_patch")
    proj, tmp_dir = _create_mock_project(db, u_id)
    headers = {"Authorization": f"Bearer {token}"}

    # Generate a patch
    gen_res = client.post(
        f"/api/v1/projects/{proj.id}/debugger/fixes/generate",
        headers=headers,
        json={
            "file_path": "App.java",
            "line_number": 3,
            "error_context": "Potential NullPointerException on x.equals",
        },
    )
    assert gen_res.status_code == 200
    patch_id = gen_res.json()["id"]

    # Validate patch endpoint
    val_res = client.post(
        f"/api/v1/projects/{proj.id}/debugger/fixes/{patch_id}/validate",
        headers=headers,
    )
    assert val_res.status_code == 200
    val_data = val_res.json()
    assert val_data["patch_id"] == patch_id
    assert val_data["is_valid"] is True
    assert val_data["validation_status"] == "VALID"
    assert "syntax and boundaries verified" in val_data["reason"].lower()


def test_reject_patch_endpoint(client, db):
    u_id, token = _register_user(client, "rej_patch")
    proj, _ = _create_mock_project(db, u_id)
    headers = {"Authorization": f"Bearer {token}"}

    gen_res = client.post(
        f"/api/v1/projects/{proj.id}/debugger/fixes/generate",
        headers=headers,
        json={
            "file_path": "App.java",
            "line_number": 3,
            "error_context": "Potential NPE",
        },
    )
    patch_id = gen_res.json()["id"]

    rej_res = client.post(
        f"/api/v1/projects/{proj.id}/debugger/fixes/{patch_id}/reject",
        headers=headers,
    )
    assert rej_res.status_code == 200
    assert rej_res.json()["status"] == "REJECTED"


def test_preview_and_execute_tests_schema_and_safe_disabled(client, db):
    u_id, token = _register_user(client, "test_schema")
    proj, _ = _create_mock_project(db, u_id)
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Preview
    prev_res = client.post(
        f"/api/v1/projects/{proj.id}/debugger/tests/preview",
        headers=headers,
    )
    assert prev_res.status_code == 200
    prev_data = prev_res.json()
    assert "sandbox_available" in prev_data
    assert "sandbox_type" in prev_data
    assert "manual_execution_instructions" in prev_data
    assert "network_policy" in prev_data
    assert "filesystem_policy" in prev_data

    # 2. Execute with confirmation on host where docker is absent
    exec_res = client.post(
        f"/api/v1/projects/{proj.id}/debugger/tests/execute",
        headers=headers,
        json={"command": "pytest", "user_confirmed": True},
    )
    assert exec_res.status_code == 200
    exec_data = exec_res.json()
    assert exec_data["status"] == "EXECUTION_DISABLED"
    assert exec_data["sandbox_available"] is False
    assert "Direct execution on the host machine is strictly blocked" in exec_data["error_output"]


def test_command_injection_rejected_by_api(client, db):
    u_id, token = _register_user(client, "inj_api")
    proj, _ = _create_mock_project(db, u_id)
    headers = {"Authorization": f"Bearer {token}"}

    exec_res = client.post(
        f"/api/v1/projects/{proj.id}/debugger/tests/execute",
        headers=headers,
        json={"command": "pytest; cat /etc/passwd", "user_confirmed": True},
    )
    assert exec_res.status_code == 400
    res_data = exec_res.json()
    err_msg = res_data.get("detail") or res_data.get("error", {}).get("message", "")
    assert "disallowed shell metacharacters" in err_msg.lower()
