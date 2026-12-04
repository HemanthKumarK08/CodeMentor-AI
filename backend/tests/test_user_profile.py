import uuid
import pytest
from app.core.security import hash_password, verify_password


def test_get_user_profile_authenticated(client):
    """1. Retrieve authenticated user's profile."""
    email = f"profile_{uuid.uuid4().hex[:8]}@example.com"
    password = "ProfilePassword123!"
    reg_res = client.post("/api/v1/auth/register", json={
        "email": email,
        "password": password,
        "full_name": "Profile Developer",
    })
    assert reg_res.status_code == 201
    token = reg_res.json()["access_token"]

    # Test /api/v1/users/me
    headers = {"Authorization": f"Bearer {token}"}
    res = client.get("/api/v1/users/me", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["email"] == email
    assert data["full_name"] == "Profile Developer"
    assert data["is_active"] is True
    assert "id" in data
    assert "role" in data
    assert "hashed_password" not in data

    # Test route compatibility /api/users/me
    res_direct = client.get("/api/users/me", headers=headers)
    assert res_direct.status_code == 200
    assert res_direct.json()["email"] == email


def test_update_user_name(client):
    """2. Update user's name."""
    email = f"name_{uuid.uuid4().hex[:8]}@example.com"
    password = "NamePassword123!"
    reg_res = client.post("/api/v1/auth/register", json={
        "email": email,
        "password": password,
        "full_name": "Original Name",
    })
    token = reg_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    res = client.put("/api/v1/users/me", headers=headers, json={
        "full_name": "Updated Name",
    })
    assert res.status_code == 200
    assert res.json()["full_name"] == "Updated Name"

    # Verify persistence on subsequent GET
    get_res = client.get("/api/v1/users/me", headers=headers)
    assert get_res.json()["full_name"] == "Updated Name"


def test_update_permitted_profile_fields(client):
    """3. Update permitted profile fields (both name and email)."""
    email = f"perm_{uuid.uuid4().hex[:8]}@example.com"
    new_email = f"perm_new_{uuid.uuid4().hex[:8]}@example.com"
    password = "PermPassword123!"
    reg_res = client.post("/api/v1/auth/register", json={
        "email": email,
        "password": password,
        "full_name": "Initial Name",
    })
    token = reg_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    res = client.put("/api/v1/users/me", headers=headers, json={
        "email": new_email,
        "full_name": "Brand New Name",
    })
    assert res.status_code == 200
    assert res.json()["email"] == new_email
    assert res.json()["full_name"] == "Brand New Name"


def test_reject_unauthenticated_requests(client):
    """4. Reject unauthenticated requests."""
    res_get = client.get("/api/v1/users/me")
    assert res_get.status_code == 401

    res_put = client.put("/api/v1/users/me", json={"full_name": "Hacker"})
    assert res_put.status_code == 401

    res_pwd = client.put("/api/v1/users/me/password", json={
        "current_password": "Old",
        "new_password": "New",
        "confirm_password": "New",
    })
    assert res_pwd.status_code == 401


def test_reject_cross_user_update(client):
    """5. Reject attempts to update another user's profile (user isolated by token)."""
    # Create User 1
    u1_res = client.post("/api/v1/auth/register", json={
        "email": f"u1_{uuid.uuid4().hex[:8]}@example.com",
        "password": "Password123!",
        "full_name": "User One",
    })
    u1_token = u1_res.json()["access_token"]

    # Create User 2
    u2_res = client.post("/api/v1/auth/register", json={
        "email": f"u2_{uuid.uuid4().hex[:8]}@example.com",
        "password": "Password123!",
        "full_name": "User Two",
    })
    u2_token = u2_res.json()["access_token"]

    # User 1 updates profile with User 1's token
    headers_u1 = {"Authorization": f"Bearer {u1_token}"}
    client.put("/api/v1/users/me", headers=headers_u1, json={"full_name": "User One Modified"})

    # Check User 2 profile with User 2's token - must be unchanged
    headers_u2 = {"Authorization": f"Bearer {u2_token}"}
    u2_get = client.get("/api/v1/users/me", headers=headers_u2)
    assert u2_get.json()["full_name"] == "User Two"


def test_reject_role_modification(client):
    """6. Reject role modification (mass-assignment prevention)."""
    reg_res = client.post("/api/v1/auth/register", json={
        "email": f"role_{uuid.uuid4().hex[:8]}@example.com",
        "password": "Password123!",
        "full_name": "Role Test",
    })
    token = reg_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Attempt to supply 'role' field
    res = client.put("/api/v1/users/me", headers=headers, json={
        "full_name": "Role Test",
        "role": "SuperAdmin",
    })
    assert res.status_code == 422


def test_reject_status_modification(client):
    """7. Reject account status modification."""
    reg_res = client.post("/api/v1/auth/register", json={
        "email": f"status_{uuid.uuid4().hex[:8]}@example.com",
        "password": "Password123!",
        "full_name": "Status Test",
    })
    token = reg_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Attempt to supply 'is_active' or 'status'
    res = client.put("/api/v1/users/me", headers=headers, json={
        "is_active": False,
    })
    assert res.status_code == 422


def test_reject_duplicate_email(client):
    """8. Reject duplicate email addresses where email editing is supported."""
    email_a = f"dup_a_{uuid.uuid4().hex[:8]}@example.com"
    email_b = f"dup_b_{uuid.uuid4().hex[:8]}@example.com"
    client.post("/api/v1/auth/register", json={
        "email": email_a,
        "password": "Password123!",
        "full_name": "User A",
    })
    reg_b = client.post("/api/v1/auth/register", json={
        "email": email_b,
        "password": "Password123!",
        "full_name": "User B",
    })
    token_b = reg_b.json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # User B tries to change email to User A's email
    res = client.put("/api/v1/users/me", headers=headers_b, json={
        "email": email_a,
    })
    assert res.status_code == 400
    assert "already exists" in res.json()["error"]["message"].lower()


def test_change_password_success_and_login_verification(client):
    """
    9. Successfully change password with correct current password.
    12. Verify updated password works for login.
    13. Verify previous password no longer works.
    """
    email = f"pwd_{uuid.uuid4().hex[:8]}@example.com"
    old_password = "OldSecurePassword123!"
    new_password = "NewSecurePassword456@"

    reg_res = client.post("/api/v1/auth/register", json={
        "email": email,
        "password": old_password,
        "full_name": "Pwd User",
    })
    token = reg_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Change password
    res = client.put("/api/v1/users/me/password", headers=headers, json={
        "current_password": old_password,
        "new_password": new_password,
        "confirm_password": new_password,
    })
    assert res.status_code == 200
    assert res.json()["success"] is True

    # 13. Verify old password no longer works
    old_login = client.post("/api/v1/auth/login", json={
        "email": email,
        "password": old_password,
    })
    assert old_login.status_code == 401

    # 12. Verify new password works for login
    new_login = client.post("/api/v1/auth/login", json={
        "email": email,
        "password": new_password,
    })
    assert new_login.status_code == 200
    assert "access_token" in new_login.json()


def test_reject_incorrect_current_password(client):
    """10. Reject an incorrect current password."""
    email = f"wrong_cur_{uuid.uuid4().hex[:8]}@example.com"
    actual_pwd = "ActualPassword123!"

    reg_res = client.post("/api/v1/auth/register", json={
        "email": email,
        "password": actual_pwd,
        "full_name": "Wrong Current User",
    })
    token = reg_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    res = client.put("/api/v1/users/me/password", headers=headers, json={
        "current_password": "IncorrectPassword999!",
        "new_password": "ValidNewPassword123!",
        "confirm_password": "ValidNewPassword123!",
    })
    assert res.status_code == 400
    assert "incorrect" in res.json()["error"]["message"].lower()


def test_reject_mismatched_password_confirmation(client):
    """11. Reject mismatched password confirmation."""
    email = f"mismatch_{uuid.uuid4().hex[:8]}@example.com"
    pwd = "ActualPassword123!"

    reg_res = client.post("/api/v1/auth/register", json={
        "email": email,
        "password": pwd,
        "full_name": "Mismatch User",
    })
    token = reg_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    res = client.put("/api/v1/users/me/password", headers=headers, json={
        "current_password": pwd,
        "new_password": "ValidNewPassword123!",
        "confirm_password": "DifferentPassword456!",
    })
    assert res.status_code == 422


def test_password_hashes_never_returned(client):
    """14. Verify password hashes are never returned."""
    email = f"hash_check_{uuid.uuid4().hex[:8]}@example.com"
    pwd = "ActualPassword123!"

    reg_res = client.post("/api/v1/auth/register", json={
        "email": email,
        "password": pwd,
        "full_name": "Hash Check User",
    })
    token = reg_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    get_res = client.get("/api/v1/users/me", headers=headers)
    user_data = get_res.json()
    assert "hashed_password" not in user_data
    assert "password_hash" not in user_data
    assert "password" not in user_data

    put_res = client.put("/api/v1/users/me", headers=headers, json={"full_name": "New Name"})
    put_data = put_res.json()
    assert "hashed_password" not in put_data
    assert "password_hash" not in put_data
    assert "password" not in put_data
