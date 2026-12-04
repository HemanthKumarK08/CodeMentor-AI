import io
import os
import shutil
import tempfile
import time
import zipfile
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.project import Project
from app.models.repository_file import RepositoryFile
from app.models.repository_symbol import RepositorySymbol
from app.models.code_chunk import CodeChunk
from app.indexing.indexing_service import IndexingService
from app.indexing.chroma_service import ChromaService


def test_indexing_pipeline_execution_and_incremental(db: Session):
    # Create test user directly in DB
    ts = int(time.time() * 1000)
    user = User(
        email=f"tester_pipeline_{ts}@demo.com",
        hashed_password="hashed_pw",
        full_name="Pipeline Tester",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    # Create temporary source vault
    temp_dir = tempfile.mkdtemp(prefix="codementor_test_vault_")
    source_dir = os.path.join(temp_dir, "source")
    os.makedirs(source_dir, exist_ok=True)

    py_path = os.path.join(source_dir, "main.py")
    with open(py_path, "w", encoding="utf-8") as f:
        f.write("def calculate_total(items):\n    return sum(items)\n\nclass Store:\n    pass\n")

    sql_path = os.path.join(source_dir, "schema.sql")
    with open(sql_path, "w", encoding="utf-8") as f:
        f.write("CREATE TABLE items (id INT PRIMARY KEY, name VARCHAR(50));\n")

    project = Project(
        user_id=user.id,
        name="test-indexing-service",
        source_type="ZIP",
        local_path=source_dir,
        total_files=2,
        total_lines=6,
        status="READY",
    )
    db.add(project)
    db.commit()
    db.refresh(project)

    rf1 = RepositoryFile(
        project_id=project.id,
        file_path="main.py",
        file_name="main.py",
        file_extension=".py",
        language="python",
        file_size_bytes=len(open(py_path).read()),
        line_count=5,
        sha256_hash="hash_py_initial",
        is_indexed=False,
    )
    rf2 = RepositoryFile(
        project_id=project.id,
        file_path="schema.sql",
        file_name="schema.sql",
        file_extension=".sql",
        language="sql",
        file_size_bytes=len(open(sql_path).read()),
        line_count=1,
        sha256_hash="hash_sql_initial",
        is_indexed=False,
    )
    db.add_all([rf1, rf2])
    db.commit()

    service = IndexingService(db=db)

    # 1. First-time Indexing
    job = service.create_indexing_job(project, user.id)
    res = service.run_indexing_pipeline(project.id, user.id, job.id)

    assert res["status"] == "COMPLETED"
    assert res["processed_files"] == 2
    assert res["skipped_files"] == 0
    assert res["total_symbols"] >= 2
    assert res["total_chunks"] >= 2

    # Verify project record updated
    db.refresh(project)
    assert project.is_indexed is True
    assert project.total_symbols >= 2
    assert project.total_chunks >= 2

    # 2. Second-time Indexing without modifications: MUST skip unchanged files
    job2 = service.create_indexing_job(project, user.id)
    res2 = service.run_indexing_pipeline(project.id, user.id, job2.id)

    assert res2["status"] == "COMPLETED"
    assert res2["processed_files"] == 0
    assert res2["skipped_files"] == 2

    # 3. Modify a file: modify main.py content and sha256_hash
    rf = db.query(RepositoryFile).filter(
        RepositoryFile.project_id == project.id,
        RepositoryFile.file_path == "main.py",
    ).first()
    rf.sha256_hash = "hash_py_modified"
    db.commit()

    job3 = service.create_indexing_job(project, user.id)
    res3 = service.run_indexing_pipeline(project.id, user.id, job3.id)

    assert res3["processed_files"] == 1  # Only modified file re-processed
    assert res3["skipped_files"] == 1    # SQL file remained skipped

    # Cleanup
    shutil.rmtree(temp_dir, ignore_errors=True)
    ChromaService().delete_project_collection(project.id)


def test_indexing_api_endpoints_and_isolation(client: TestClient, db: Session):
    ts = int(time.time() * 1000)
    email_a = f"user_a_{ts}@demo.com"
    email_b = f"user_b_{ts}@demo.com"

    # Register User A
    res_reg_a = client.post(
        "/api/v1/auth/register",
        json={"email": email_a, "password": "SecurePassword#2026!", "full_name": "User Alpha"},
    )
    token_a = res_reg_a.json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # User A uploads a project with files
    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w") as zf:
        zf.writestr("main.py", "def compute():\n    return 42\n")
        zf.writestr("schema.sql", "CREATE TABLE users (id INT PRIMARY KEY);\n")
    zip_buf.seek(0)

    upload_resp = client.post(
        "/api/v1/projects/import/zip",
        headers=headers_a,
        files={"file": ("project_alpha.zip", zip_buf, "application/zip")},
        data={"name": "Alpha Project"},
    )
    assert upload_resp.status_code == 202
    project_id = upload_resp.json()["id"]

    # Trigger indexing via API
    index_resp = client.post(
        f"/api/v1/projects/{project_id}/index",
        headers=headers_a,
    )
    assert index_resp.status_code == 202
    job_id = index_resp.json()["id"]

    # Wait or trigger indexing service directly on same DB transaction
    project = db.query(Project).filter(Project.id == project_id).first()
    service = IndexingService(db=db)
    service.run_indexing_pipeline(project_id, project.user_id, job_id)

    # Get Indexing Status
    status_resp = client.get(
        f"/api/v1/projects/{project_id}/index/status",
        headers=headers_a,
    )
    assert status_resp.status_code == 200
    assert status_resp.json()["status"] == "COMPLETED"

    # Get Indexing Stats
    stats_resp = client.get(
        f"/api/v1/projects/{project_id}/index/stats",
        headers=headers_a,
    )
    assert stats_resp.status_code == 200
    stats = stats_resp.json()
    assert stats["is_indexed"] is True
    assert stats["total_symbols"] >= 2
    assert stats["total_chunks"] >= 2

    # List Extracted Symbols
    sym_resp = client.get(
        f"/api/v1/projects/{project_id}/symbols",
        headers=headers_a,
    )
    assert sym_resp.status_code == 200
    sym_data = sym_resp.json()
    assert sym_data["total"] >= 2
    sym_id = sym_data["symbols"][0]["id"]

    # Get Symbol Detail
    detail_resp = client.get(
        f"/api/v1/projects/{project_id}/symbols/{sym_id}",
        headers=headers_a,
    )
    assert detail_resp.status_code == 200
    assert detail_resp.json()["source_snippet"] is not None

    # Multi-tenant Isolation: Register User B
    res_reg_b = client.post(
        "/api/v1/auth/register",
        json={"email": email_b, "password": "SecurePassword#2026!", "full_name": "User Beta"},
    )
    token_b = res_reg_b.json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # User B cannot trigger indexing on User A's project
    res_b_index = client.post(f"/api/v1/projects/{project_id}/index", headers=headers_b)
    assert res_b_index.status_code == 404

    # User B cannot read User A's symbols
    res_b_sym = client.get(f"/api/v1/projects/{project_id}/symbols", headers=headers_b)
    assert res_b_sym.status_code == 404

    # User B cannot delete User A's index
    res_b_del = client.delete(f"/api/v1/projects/{project_id}/index", headers=headers_b)
    assert res_b_del.status_code == 404

    # User A can delete their index
    del_resp = client.delete(f"/api/v1/projects/{project_id}/index", headers=headers_a)
    assert del_resp.status_code == 204
