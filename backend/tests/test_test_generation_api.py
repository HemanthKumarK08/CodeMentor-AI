import uuid
import tempfile
import os
import pytest
from app.models.project import Project
from app.models.repository_file import RepositoryFile
from app.models.repository_symbol import RepositorySymbol
from app.test_generation.test_safety_validator import TestSafetyValidator


def _register_user(client, email_prefix: str = "test_gen_user"):
    unique_email = f"{email_prefix}_{uuid.uuid4().hex[:8]}@example.com"
    payload = {
        "email": unique_email,
        "password": "SecurePassword123!",
        "full_name": "Test Gen Tester",
    }
    res = client.post("/api/v1/auth/register", json=payload)
    assert res.status_code == 201
    data = res.json()
    return data["user"]["id"], data["access_token"]


def _create_mock_project(db, user_id: int):
    proj_id = str(uuid.uuid4())
    tmp_path = tempfile.mkdtemp(prefix="test_gen_")
    src_dir = os.path.join(tmp_path, "src", "main", "java")
    os.makedirs(src_dir, exist_ok=True)
    game_file = os.path.join(src_dir, "GamePanel.java")
    with open(game_file, "w") as f:
        f.write(
            "package game;\n"
            "public class GamePanel {\n"
            "    public int calculateScore(int speed, int time) {\n"
            "        if (speed < 0 || time < 0) return 0;\n"
            "        return speed * time;\n"
            "    }\n"
            "}\n"
        )

    pom_file = os.path.join(tmp_path, "pom.xml")
    with open(pom_file, "w") as f:
        f.write("<project><dependencies><dependency><groupId>org.junit.jupiter</groupId><artifactId>junit-jupiter</artifactId></dependency></dependencies></project>")

    project = Project(
        id=proj_id,
        user_id=user_id,
        name="Game Scoring Engine",
        source_type="ZIP",
        local_path=tmp_path,
        total_files=2,
        total_lines=14,
        status="READY",
        is_indexed=True,
    )
    db.add(project)
    db.flush()

    repo_file = RepositoryFile(
        project_id=proj_id,
        file_path="src/main/java/GamePanel.java",
        file_name="GamePanel.java",
        file_extension=".java",
        language="Java",
        file_size_bytes=150,
        line_count=7,
        sha256_hash="f5581b092ce2f0064b9f25cf1215727e1519acaf1ba96796c1b2cbd79a3a6df6",
        parse_status="PARSED",
    )
    db.add(repo_file)
    db.flush()

    repo_symbol = RepositorySymbol(
        project_id=proj_id,
        repository_file_id=repo_file.id,
        symbol_name="calculateScore",
        symbol_type="method",
        language="java",
        start_line=3,
        end_line=6,
        symbol_hash=uuid.uuid4().hex,
    )
    db.add(repo_symbol)
    db.commit()

    return project


def test_detect_framework(client, db):
    user_id, token = _register_user(client, "fw_detect")
    proj = _create_mock_project(db, user_id)
    headers = {"Authorization": f"Bearer {token}"}

    res = client.get(f"/api/v1/projects/{proj.id}/test-generation/framework", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["detected_framework"] == "junit5"
    assert data["build_tool"] == "maven"
    assert "mvn test" in data["recommended_command"]


def test_generate_test_suite_and_cases(client, db):
    user_id, token = _register_user(client, "suite_gen")
    proj = _create_mock_project(db, user_id)
    headers = {"Authorization": f"Bearer {token}"}

    payload = {
        "target_type": "FILE",
        "target_identifier": "src/main/java/GamePanel.java",
        "framework": "junit5",
        "categories": ["UNIT", "EDGE_CASE", "SECURITY"],
        "test_count": 5,
    }

    res = client.post(f"/api/v1/projects/{proj.id}/test-generation/generate", json=payload, headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert data["framework"] == "junit5"
    assert data["quality_score"] > 0
    assert len(data["test_cases"]) == 5

    tc0 = data["test_cases"][0]
    assert tc0["test_id"].startswith("TC")
    assert tc0["title"]
    assert tc0["category"] in ["UNIT", "EDGE_CASE", "SECURITY"]


def test_synthesize_test_script(client, db):
    user_id, token = _register_user(client, "script_gen")
    proj = _create_mock_project(db, user_id)
    headers = {"Authorization": f"Bearer {token}"}

    # Generate suite
    gen_res = client.post(
        f"/api/v1/projects/{proj.id}/test-generation/generate",
        json={"target_identifier": "src/main/java/GamePanel.java", "framework": "junit5"},
        headers=headers,
    )
    assert gen_res.status_code == 200
    suite_id = gen_res.json()["id"]

    # Synthesize script
    script_res = client.post(
        f"/api/v1/projects/{proj.id}/test-generation/suites/{suite_id}/scripts/generate",
        headers=headers,
    )
    assert script_res.status_code == 200
    script_data = script_res.json()

    assert script_data["filename"].endswith(".java")
    assert script_data["safety_status"] == "STATIC_CHECKS_PASSED"
    assert script_data["approval_status"] == "PENDING"
    assert "public class" in script_data["script_content"] or "@Test" in script_data["script_content"]


def test_static_safety_validator_rejects_dangerous_code():
    # 1. Prohibited subprocess
    bad_code1 = "import subprocess\nsubprocess.Popen(['rm', '-rf', '/'])\nassert True"
    is_safe, reason = TestSafetyValidator.validate_script_content(bad_code1)
    assert not is_safe
    assert "Subprocess execution is strictly forbidden" in reason

    # 2. Prohibited os.system
    bad_code2 = "import os\nos.system('echo compromised')\nassert True"
    is_safe, reason = TestSafetyValidator.validate_script_content(bad_code2)
    assert not is_safe
    assert "Direct OS shell execution is strictly forbidden" in reason

    # 3. Prohibited Java ProcessBuilder / Runtime.exec
    bad_code3 = "Runtime.getRuntime().exec(\"whoami\");"
    is_safe, reason = TestSafetyValidator.validate_script_content(bad_code3)
    assert not is_safe
    assert "Java process execution is strictly forbidden" in reason

    # 4. Prohibited Node.js child_process
    bad_code4 = "const cp = require('child_process'); cp.child_process.spawn('ls');"
    is_safe, reason = TestSafetyValidator.validate_script_content(bad_code4)
    assert not is_safe
    assert "Node.js child process execution is strictly forbidden" in reason

    # 5. Prohibited Dynamic eval/exec
    bad_code5 = "eval('malicious()');"
    is_safe, reason = TestSafetyValidator.validate_script_content(bad_code5)
    assert not is_safe
    assert "Dynamic code evaluation" in reason

    # 5. Safe code passes
    safe_code = "@Test\nvoid testValid() {\n    assertEquals(10, calc.calculateScore(2, 5));\n}"
    is_safe, reason = TestSafetyValidator.validate_script_content(safe_code)
    assert is_safe


def test_approve_and_write_script_safe_boundary(client, db):
    user_id, token = _register_user(client, "script_approve")
    proj = _create_mock_project(db, user_id)
    headers = {"Authorization": f"Bearer {token}"}

    # Generate suite and script
    gen_res = client.post(
        f"/api/v1/projects/{proj.id}/test-generation/generate",
        json={"target_identifier": "src/main/java/GamePanel.java", "framework": "junit5"},
        headers=headers,
    )
    suite_id = gen_res.json()["id"]

    script_res = client.post(
        f"/api/v1/projects/{proj.id}/test-generation/suites/{suite_id}/scripts/generate",
        headers=headers,
    )
    script_id = script_res.json()["id"]

    # Explicit approval
    app_res = client.post(
        f"/api/v1/projects/{proj.id}/test-generation/scripts/{script_id}/approve",
        json={"approved": True},
        headers=headers,
    )
    assert app_res.status_code == 200
    app_data = app_res.json()
    assert app_data["status"] == "APPROVED_WRITTEN"

    # Verify physical file written to disk inside project vault
    written_file = os.path.join(proj.local_path, app_data["destination_file"])
    assert os.path.exists(written_file)
    with open(written_file, "r") as f:
        content = f.read()
    assert len(content) > 20


def test_test_generation_bola_protection(client, db):
    user_a, token_a = _register_user(client, "user_tg_a")
    user_b, token_b = _register_user(client, "user_tg_b")
    proj_a = _create_mock_project(db, user_a)

    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    gen_res = client.post(
        f"/api/v1/projects/{proj_a.id}/test-generation/generate",
        json={"target_identifier": "src/main/java/GamePanel.java"},
        headers=headers_a,
    )
    suite_id = gen_res.json()["id"]

    # User B tries to view suite
    res_b = client.get(
        f"/api/v1/projects/{proj_a.id}/test-generation/suites/{suite_id}",
        headers=headers_b,
    )
    assert res_b.status_code == 403

    # User B tries to synthesize script
    res_b_syn = client.post(
        f"/api/v1/projects/{proj_a.id}/test-generation/suites/{suite_id}/scripts/generate",
        headers=headers_b,
    )
    assert res_b_syn.status_code == 403
