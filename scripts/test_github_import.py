"""
CodeMentor AI — Public GitHub Repository Import Smoke Test & Security Verification
Phase 9.2 Verification Closure - Item 3
"""
import sys
import os
import time
import uuid
import requests

BASE_URL = "http://127.0.0.1:8000/api/v1"
TEST_REPO_URL = "https://github.com/octocat/Hello-World.git"
TEST_BRANCH = "master"

def main():
    print("=" * 80)
    print("PUBLIC GITHUB REPOSITORY IMPORT SMOKE TEST & SECURITY VERIFICATION")
    print(f"Target Repo: {TEST_REPO_URL} (branch: {TEST_BRANCH})")
    print("=" * 80)

    run_id = uuid.uuid4().hex[:8]
    test_user_email = f"github_smoke_{run_id}@example.com"
    test_user_password = os.getenv("TEST_USER_PASSWORD", "EphemeralTestPass999!xyz")

    # 1. Register Dedicated User
    print(f"\n[1/7] Registering dedicated test user: {test_user_email}...")
    reg_resp = requests.post(f"{BASE_URL}/auth/register", json={
        "email": test_user_email,
        "password": test_user_password,
        "full_name": "GitHub Smoke Tester"
    })
    assert reg_resp.status_code == 201, f"Registration failed: {reg_resp.text}"
    reg_data = reg_resp.json()
    user_id = reg_data.get("user", {}).get("id") or reg_data.get("id")
    token = reg_data.get("access_token")

    if not token:
        login_resp = requests.post(f"{BASE_URL}/auth/login", json={
            "email": test_user_email,
            "password": test_user_password
        })
        assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
        token = login_resp.json()["access_token"]
        if not user_id:
            user_id = login_resp.json().get("user", {}).get("id")

    headers = {"Authorization": f"Bearer {token}"}
    if not user_id:
        me_resp = requests.get(f"{BASE_URL}/users/me", headers=headers)
        user_id = me_resp.json()["id"]
    print(f" -> Authenticated with Bearer JWT (User ID: {user_id})")

    # 2. Submit Public GitHub Import
    print(f"\n[2/7] Submitting GitHub import for {TEST_REPO_URL}...")
    import_payload = {
        "repo_url": TEST_REPO_URL,
        "name": f"Hello-World-Smoke-{run_id}",
        "branch": TEST_BRANCH,
        "description": "Public GitHub import verification smoke test"
    }
    t0 = time.time()
    import_resp = requests.post(f"{BASE_URL}/projects/import/github", json=import_payload, headers=headers)
    assert import_resp.status_code == 202, f"Import submission failed ({import_resp.status_code}): {import_resp.text}"
    project = import_resp.json()
    project_id = project["id"]
    print(f" -> Import accepted (HTTP 202). Project ID: {project_id}")

    # 3. Poll until READY
    print("\n[3/7] Polling project ingestion status...")
    status_data = None
    for attempt in range(30):
        time.sleep(1.0)
        st_resp = requests.get(f"{BASE_URL}/projects/{project_id}/status", headers=headers)
        if st_resp.status_code == 200:
            status_data = st_resp.json()
            st = status_data.get("status")
            stage = status_data.get("status_stage")
            pct = status_data.get("progress_percentage", 0)
            print(f" -> Poll {attempt+1}: status={st}, stage='{stage}', progress={pct}%")
            if st == "READY":
                break
            if st == "FAILED":
                raise RuntimeError(f"GitHub import failed: {status_data.get('error')}")

    assert status_data and status_data["status"] == "READY", f"Project never reached READY state: {status_data}"
    duration = time.time() - t0
    print(f" -> Clone & ingestion completed in {duration:.2f}s!")

    # 4. Verify Project Metadata & Ownership
    print("\n[4/7] Verifying project details & commit metadata...")
    proj_resp = requests.get(f"{BASE_URL}/projects/{project_id}", headers=headers)
    assert proj_resp.status_code == 200, f"Project fetch failed: {proj_resp.text}"
    proj_data = proj_resp.json()
    print(f" -> Name: {proj_data['name']}")
    print(f" -> Source Type: {proj_data['source_type']}")
    print(f" -> Default Branch: {proj_data.get('default_branch')}")
    print(f" -> Commit Hash: {proj_data.get('commit_hash')}")
    print(f" -> Total Files: {proj_data.get('total_files')}")
    assert proj_data["source_type"] == "GITHUB"
    assert proj_data["user_id"] == user_id
    assert proj_data.get("commit_hash") is not None
    assert len(proj_data.get("commit_hash", "")) == 40, "Valid 40-char SHA-1 commit hash expected"

    # 5. Verify File Tree & Monaco Content Retrieval
    print("\n[5/7] Verifying file tree and Monaco source retrieval...")
    tree_resp = requests.get(f"{BASE_URL}/projects/{project_id}/files/tree", headers=headers)
    assert tree_resp.status_code == 200, f"File tree failed: {tree_resp.text}"
    tree = tree_resp.json()
    children = tree.get("children", []) if isinstance(tree, dict) else tree
    readme_node = next((n for n in children if "README" in n.get("path", "") or n.get("name") == "README"), None)
    assert readme_node is not None, "README file must exist in file tree"
    print(f" -> Located file: {readme_node['path']} ({readme_node.get('size_bytes', readme_node.get('size'))} bytes)")

    content_resp = requests.get(f"{BASE_URL}/projects/{project_id}/files/content?path={readme_node['path']}", headers=headers)
    assert content_resp.status_code == 200, f"File content read failed: {content_resp.text}"
    content_data = content_resp.json()
    content_text = content_data.get("content", "")
    print(f" -> Retrieved content: '{content_text.strip()}'")
    assert "Hello World" in content_text, f"Unexpected README content: {content_text}"

    # 6. Check Local Vault Sandbox (.git removed, secure permissions)
    print("\n[6/7] Verifying local storage vault isolation and .git removal...")
    from app.database.session import engine
    from sqlalchemy import text
    with engine.connect() as conn:
        row = conn.execute(text("SELECT local_path FROM projects WHERE id = :pid"), {"pid": project_id}).fetchone()
        vault_path = row[0]
        assert os.path.exists(vault_path), f"Vault path does not exist on disk: {vault_path}"
        dot_git = os.path.join(vault_path, ".git")
        assert not os.path.exists(dot_git), f"Security violation: .git directory was not purged: {dot_git}"
        print(f" -> Vault path confirmed on disk: {vault_path}")
        print(f" -> .git directory successfully purged.")

    # 7. Clean up
    print("\n[7/7] Cleaning up temporary smoke test project and user...")
    del_resp = requests.delete(f"{BASE_URL}/projects/{project_id}", headers=headers)
    assert del_resp.status_code == 200, f"Project deletion failed: {del_resp.text}"
    print(f" -> Project {project_id} deleted with status 200")

    with engine.connect() as conn:
        conn.execute(text("DELETE FROM users WHERE id = :uid"), {"uid": user_id})
        conn.commit()
    print(f" -> Test user {user_id} removed from database")

    print("\n" + "=" * 80)
    print("PUBLIC GITHUB IMPORT SMOKE TEST & SECURITY VERIFICATION: ALL 7 STEPS PASSED")
    print("=" * 80)

if __name__ == "__main__":
    main()
