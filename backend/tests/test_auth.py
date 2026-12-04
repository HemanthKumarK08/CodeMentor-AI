import uuid
from app.core.security import hash_password, verify_password


def test_password_hashing():
    raw_pass = "TestPassword123!"
    hashed = hash_password(raw_pass)
    assert hashed != raw_pass
    assert hashed.startswith("$argon2id$")
    assert verify_password(raw_pass, hashed) is True
    assert verify_password("WrongPassword!", hashed) is False


def test_user_registration_success(client):
    unique_email = f"dev_{uuid.uuid4().hex[:8]}@example.com"
    payload = {
        "email": unique_email,
        "password": "SecurePassword123!",
        "full_name": "Test Developer",
    }
    response = client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == unique_email
    assert data["user"]["full_name"] == "Test Developer"
    assert "codementor_refresh_token" in response.cookies


def test_duplicate_registration_rejected(client):
    unique_email = f"dev_{uuid.uuid4().hex[:8]}@example.com"
    payload = {
        "email": unique_email,
        "password": "SecurePassword123!",
        "full_name": "Original Developer",
    }
    res1 = client.post("/api/v1/auth/register", json=payload)
    assert res1.status_code == 201

    # Attempt duplicate registration with the same email
    res2 = client.post("/api/v1/auth/register", json=payload)
    assert res2.status_code == 400
    assert "already exists" in res2.json()["error"]["message"].lower()


def test_registration_weak_password_validation(client):
    payload = {
        "email": f"dev_{uuid.uuid4().hex[:8]}@example.com",
        "password": "weak",
        "full_name": "Weak Pass User",
    }
    response = client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 422


def test_user_login_success(client):
    unique_email = f"dev_{uuid.uuid4().hex[:8]}@example.com"
    password = "CorrectPassword123!"
    client.post("/api/v1/auth/register", json={
        "email": unique_email,
        "password": password,
        "full_name": "Login User",
    })

    login_res = client.post("/api/v1/auth/login", json={
        "email": unique_email,
        "password": password,
    })
    assert login_res.status_code == 200
    data = login_res.json()
    assert "access_token" in data
    assert data["user"]["email"] == unique_email


def test_user_login_invalid_credentials(client):
    login_res = client.post("/api/v1/auth/login", json={
        "email": "nonexistent_dev@example.com",
        "password": "RandomPassword123!",
    })
    assert login_res.status_code == 401
    assert "incorrect email or password" in login_res.json()["error"]["message"].lower()


def test_protected_profile_endpoint(client):
    unique_email = f"dev_{uuid.uuid4().hex[:8]}@example.com"
    reg_res = client.post("/api/v1/auth/register", json={
        "email": unique_email,
        "password": "ProfilePassword123!",
        "full_name": "Profile Owner",
    })
    token = reg_res.json()["access_token"]

    # Valid token
    me_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    assert me_res.json()["email"] == unique_email

    # No token
    unauth_res = client.get("/api/v1/auth/me")
    assert unauth_res.status_code == 401

    # Invalid token
    bad_res = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer bad_token"})
    assert bad_res.status_code == 401


def test_refresh_token_flow(client):
    unique_email = f"dev_{uuid.uuid4().hex[:8]}@example.com"
    reg_res = client.post("/api/v1/auth/register", json={
        "email": unique_email,
        "password": "RefreshPassword123!",
        "full_name": "Refresh Tester",
    })
    assert "codementor_refresh_token" in client.cookies

    # Call refresh endpoint with cookie present
    refresh_res = client.post("/api/v1/auth/refresh")
    assert refresh_res.status_code == 200
    data = refresh_res.json()
    assert "access_token" in data
    assert data["user"]["email"] == unique_email


def test_logout_flow(client):
    unique_email = f"dev_{uuid.uuid4().hex[:8]}@example.com"
    client.post("/api/v1/auth/register", json={
        "email": unique_email,
        "password": "LogoutPassword123!",
        "full_name": "Logout Tester",
    })

    logout_res = client.post("/api/v1/auth/logout")
    assert logout_res.status_code == 200
    assert logout_res.json()["success"] is True
