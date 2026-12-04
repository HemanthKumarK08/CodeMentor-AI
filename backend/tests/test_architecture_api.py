import uuid
import tempfile
import os
from unittest.mock import patch
import pytest
from app.models.project import Project
from app.models.repository_file import RepositoryFile
from app.models.repository_symbol import RepositorySymbol
from app.models.user import User
from app.ai.provider_interface import LLMResponse


def _register_user(client, email_prefix: str = "dev"):
    unique_email = f"{email_prefix}_{uuid.uuid4().hex[:8]}@example.com"
    payload = {
        "email": unique_email,
        "password": "SecurePassword123!",
        "full_name": "Architecture Tester",
    }
    res = client.post("/api/v1/auth/register", json=payload)
    assert res.status_code == 201
    data = res.json()
    return data["user"]["id"], data["access_token"]


def _create_mock_project(db, user_id: int, project_name: str = "Test Java Repo"):
    proj_id = str(uuid.uuid4())
    tmp_path = tempfile.mkdtemp(prefix="arch_test_")
    # Write sample Java files
    src_dir = os.path.join(tmp_path, "src", "demo")
    os.makedirs(src_dir, exist_ok=True)
    with open(os.path.join(src_dir, "App.java"), "w") as f:
        f.write("package demo;\npublic class App {\n    public static void main(String[] args) {\n        run();\n    }\n    public static void run() {}\n}\n")

    project = Project(
        id=proj_id,
        user_id=user_id,
        name=project_name,
        source_type="ZIP",
        local_path=tmp_path,
        total_files=1,
        total_lines=8,
        status="READY",
        is_indexed=True,
    )
    db.add(project)
    db.flush()

    repo_file = RepositoryFile(
        project_id=proj_id,
        file_path="src/demo/App.java",
        file_name="App.java",
        file_extension=".java",
        language="Java",
        file_size_bytes=100,
        line_count=8,
        sha256_hash="dummyhash",
        is_indexed=True,
        parse_status="PARSED",
        symbol_count=3,
    )
    db.add(repo_file)
    db.flush()

    s1 = RepositorySymbol(
        project_id=proj_id,
        repository_file_id=repo_file.id,
        symbol_name="App",
        symbol_type="class",
        language="Java",
        start_line=2,
        end_line=7,
        symbol_hash="symhash1",
    )
    s2 = RepositorySymbol(
        project_id=proj_id,
        repository_file_id=repo_file.id,
        symbol_name="main",
        symbol_type="method",
        language="Java",
        parent_symbol="App",
        start_line=3,
        end_line=5,
        symbol_hash="symhash2",
    )
    s3 = RepositorySymbol(
        project_id=proj_id,
        repository_file_id=repo_file.id,
        symbol_name="run",
        symbol_type="method",
        language="Java",
        parent_symbol="App",
        start_line=6,
        end_line=6,
        symbol_hash="symhash3",
    )
    db.add_all([s1, s2, s3])
    db.commit()

    return project


def test_architecture_unauthenticated_rejected(client):
    res = client.get(f"/api/v1/projects/{uuid.uuid4()}/architecture/status")
    assert res.status_code == 401


def test_architecture_user_isolation(client, db):
    user_a_id, token_a = _register_user(client, "user_a")
    user_b_id, token_b = _register_user(client, "user_b")

    project_b = _create_mock_project(db, user_b_id, "Project B")

    # User A attempts to access Project B's architecture
    headers_a = {"Authorization": f"Bearer {token_a}"}
    res = client.get(f"/api/v1/projects/{project_b.id}/architecture/overview", headers=headers_a)
    assert res.status_code in (403, 404)


def test_architecture_analyze_and_status(client, db):
    user_id, token = _register_user(client, "owner")
    headers = {"Authorization": f"Bearer {token}"}
    project = _create_mock_project(db, user_id, "Analyzable Project")

    # 1. Trigger analysis
    res = client.post(
        f"/api/v1/projects/{project.id}/architecture/analyze",
        json={"force_reanalyze": True},
        headers=headers,
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "COMPLETED"
    assert "analysis_id" in data
    assert data["metrics"]["total_classes"] >= 1

    # 2. Check status
    res_status = client.get(f"/api/v1/projects/{project.id}/architecture/status", headers=headers)
    assert res_status.status_code == 200
    assert res_status.json()["status"] == "COMPLETED"


def test_architecture_overview_and_diagrams(client, db):
    user_id, token = _register_user(client, "diag_user")
    headers = {"Authorization": f"Bearer {token}"}
    project = _create_mock_project(db, user_id, "Diagram Project")

    # 1. Get overview
    res_ov = client.get(f"/api/v1/projects/{project.id}/architecture/overview", headers=headers)
    assert res_ov.status_code == 200
    ov_data = res_ov.json()
    assert "metrics" in ov_data
    assert "tiers" in ov_data

    # 2. Get class diagram
    res_cls = client.get(f"/api/v1/projects/{project.id}/architecture/diagrams/class_diagram", headers=headers)
    assert res_cls.status_code == 200
    diag = res_cls.json()
    assert diag["supported"] is True
    assert "class App" in diag["mermaid_source"]

    # 3. Get system architecture diagram
    res_sys = client.get(f"/api/v1/projects/{project.id}/architecture/diagrams/architecture_system", headers=headers)
    assert res_sys.status_code == 200
    sys_diag = res_sys.json()
    assert sys_diag["supported"] is True
    assert "graph TD" in sys_diag["mermaid_source"]


def test_architecture_explain_ai(client, db):
    user_id, token = _register_user(client, "ai_user")
    headers = {"Authorization": f"Bearer {token}"}
    project = _create_mock_project(db, user_id, "AI Project")

    mock_llm_resp = LLMResponse(
        content="Executive Summary: The application entry point is at App.main() which coordinates runtime components.",
        prompt_tokens=120,
        completion_tokens=60,
        model="gemini-3.8-flash",
        finish_reason="STOP",
    )

    with patch("app.services.architecture_service.GeminiClient") as mock_gemini_cls:
        mock_instance = mock_gemini_cls.return_value
        mock_instance.generate_response.return_value = mock_llm_resp

        res = client.post(
            f"/api/v1/projects/{project.id}/architecture/explain",
            json={"query": "Explain application entry point and flow."},
            headers=headers,
        )
        assert res.status_code == 200
        exp = res.json()
        assert "summary" in exp
        assert "explanation" in exp
        assert exp["confidence"] >= 0.8


def test_architecture_delete_cleanup(client, db):
    user_id, token = _register_user(client, "del_user")
    headers = {"Authorization": f"Bearer {token}"}
    project = _create_mock_project(db, user_id, "Deletable Project")

    # Analyze first
    client.post(f"/api/v1/projects/{project.id}/architecture/analyze", headers=headers)

    # Delete architecture cache
    res_del = client.delete(f"/api/v1/projects/{project.id}/architecture", headers=headers)
    assert res_del.status_code == 200
    assert res_del.json()["status"] == "DELETED"

    # Status should now be NOT_ANALYZED
    res_stat = client.get(f"/api/v1/projects/{project.id}/architecture/status", headers=headers)
    assert res_stat.status_code == 200
    assert res_stat.json()["status"] == "NOT_ANALYZED"

    # Original project record must still exist!
    res_proj = client.get(f"/api/v1/projects/{project.id}", headers=headers)
    assert res_proj.status_code == 200
