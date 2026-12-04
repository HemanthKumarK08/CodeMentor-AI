import uuid
import tempfile
import os
import pytest
from app.models.project import Project
from app.models.repository_file import RepositoryFile
from app.models.repository_symbol import RepositorySymbol


def _register_user(client, email_prefix: str = "doc_user"):
    unique_email = f"{email_prefix}_{uuid.uuid4().hex[:8]}@example.com"
    payload = {
        "email": unique_email,
        "password": "SecurePassword123!",
        "full_name": "Doc Tester",
    }
    res = client.post("/api/v1/auth/register", json=payload)
    assert res.status_code == 201
    data = res.json()
    return data["user"]["id"], data["access_token"]


def _create_mock_project(db, user_id: int):
    proj_id = str(uuid.uuid4())
    tmp_path = tempfile.mkdtemp(prefix="doc_test_")
    src_dir = os.path.join(tmp_path, "src", "game")
    os.makedirs(src_dir, exist_ok=True)
    game_file = os.path.join(src_dir, "GamePanel.java")
    with open(game_file, "w") as f:
        f.write(
            "package game;\n"
            "public class GamePanel {\n"
            "    private int score = 0;\n"
            "    public void start() {\n"
            "        System.out.println(\"Game Started\");\n"
            "    }\n"
            "}\n"
        )

    pom_file = os.path.join(tmp_path, "pom.xml")
    with open(pom_file, "w") as f:
        f.write("<project><modelVersion>4.0.0</modelVersion><groupId>com.game</groupId><artifactId>racing</artifactId><version>1.0.0</version></project>")

    project = Project(
        id=proj_id,
        user_id=user_id,
        name="Car Racing Game",
        source_type="ZIP",
        local_path=tmp_path,
        total_files=2,
        total_lines=15,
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
        file_size_bytes=140,
        line_count=8,
        sha256_hash="f5581b092ce2f0064b9f25cf1215727e1519acaf1ba96796c1b2cbd79a3a6df6",
        parse_status="PARSED",
    )
    db.add(repo_file)
    db.flush()

    repo_symbol = RepositorySymbol(
        project_id=proj_id,
        repository_file_id=repo_file.id,
        symbol_name="GamePanel",
        symbol_type="class",
        language="java",
        start_line=2,
        end_line=7,
        symbol_hash=uuid.uuid4().hex,
    )
    db.add(repo_symbol)
    db.commit()

    return project


def test_generate_readme_documentation(client, db):
    user_id, token = _register_user(client, "doc_readme")
    proj = _create_mock_project(db, user_id)
    headers = {"Authorization": f"Bearer {token}"}

    payload = {
        "doc_type": "README",
        "options": {
            "include_mermaid": True,
            "include_setup": True,
            "include_citations": True,
            "detail_level": "standard",
        },
    }

    res = client.post(f"/api/v1/projects/{proj.id}/documentation/generate", json=payload, headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert data["doc_type"] == "README"
    assert data["version"] == 1
    assert "Car Racing Game" in data["title"]
    assert len(data["content_markdown"]) > 100
    assert data["confidence_score"] >= 0.7
    assert isinstance(data["citations"], list)
    assert isinstance(data["warnings"], list)


def test_documentation_version_increment(client, db):
    user_id, token = _register_user(client, "doc_ver")
    proj = _create_mock_project(db, user_id)
    headers = {"Authorization": f"Bearer {token}"}

    # Generate v1
    res1 = client.post(
        f"/api/v1/projects/{proj.id}/documentation/generate",
        json={"doc_type": "ARCHITECTURE"},
        headers=headers,
    )
    assert res1.status_code == 200
    assert res1.json()["version"] == 1

    # Generate v2
    res2 = client.post(
        f"/api/v1/projects/{proj.id}/documentation/generate",
        json={"doc_type": "ARCHITECTURE"},
        headers=headers,
    )
    assert res2.status_code == 200
    assert res2.json()["version"] == 2

    # Query versions
    res_vers = client.get(
        f"/api/v1/projects/{proj.id}/documentation/{res2.json()['id']}/versions?doc_type=ARCHITECTURE",
        headers=headers,
    )
    assert res_vers.status_code == 200
    vers_data = res_vers.json()
    assert len(vers_data) == 2
    assert vers_data[0]["version"] == 2
    assert vers_data[1]["version"] == 1


def test_documentation_export_markdown_and_html(client, db):
    user_id, token = _register_user(client, "doc_exp")
    proj = _create_mock_project(db, user_id)
    headers = {"Authorization": f"Bearer {token}"}

    gen_res = client.post(
        f"/api/v1/projects/{proj.id}/documentation/generate",
        json={"doc_type": "CODE", "target_file": "src/game/GamePanel.java"},
        headers=headers,
    )
    assert gen_res.status_code == 200
    doc_id = gen_res.json()["id"]

    # Export Markdown
    md_res = client.get(
        f"/api/v1/projects/{proj.id}/documentation/{doc_id}/export?format=markdown",
        headers=headers,
    )
    assert md_res.status_code == 200
    md_data = md_res.json()
    assert md_data["format"] == "markdown"
    assert md_data["filename"].endswith(".md")
    assert len(md_data["content"]) > 50
    assert "GamePanel" in md_data["content"]

    # Export HTML
    html_res = client.get(
        f"/api/v1/projects/{proj.id}/documentation/{doc_id}/export?format=html",
        headers=headers,
    )
    assert html_res.status_code == 200
    html_data = html_res.json()
    assert html_data["format"] == "html"
    assert html_data["filename"].endswith(".html")
    assert "<!DOCTYPE html>" in html_data["content"]
    assert "<title>" in html_data["content"]


def test_documentation_bola_protection(client, db):
    user_a, token_a = _register_user(client, "user_a")
    user_b, token_b = _register_user(client, "user_b")
    proj_a = _create_mock_project(db, user_a)

    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # User A creates doc
    gen_res = client.post(
        f"/api/v1/projects/{proj_a.id}/documentation/generate",
        json={"doc_type": "README"},
        headers=headers_a,
    )
    assert gen_res.status_code == 200
    doc_id = gen_res.json()["id"]

    # User B attempts to access User A's doc
    res_b = client.get(
        f"/api/v1/projects/{proj_a.id}/documentation/{doc_id}",
        headers=headers_b,
    )
    assert res_b.status_code == 403

    # User B attempts to delete User A's doc
    del_b = client.delete(
        f"/api/v1/projects/{proj_a.id}/documentation/{doc_id}",
        headers=headers_b,
    )
    assert del_b.status_code == 403


def test_delete_documentation(client, db):
    user_id, token = _register_user(client, "doc_del")
    proj = _create_mock_project(db, user_id)
    headers = {"Authorization": f"Bearer {token}"}

    gen_res = client.post(
        f"/api/v1/projects/{proj.id}/documentation/generate",
        json={"doc_type": "DATABASE"},
        headers=headers,
    )
    assert gen_res.status_code == 200
    doc_id = gen_res.json()["id"]

    # Delete
    del_res = client.delete(
        f"/api/v1/projects/{proj.id}/documentation/{doc_id}",
        headers=headers,
    )
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "DELETED"

    # Verify not found
    get_res = client.get(
        f"/api/v1/projects/{proj.id}/documentation/{doc_id}",
        headers=headers,
    )
    assert get_res.status_code == 404
