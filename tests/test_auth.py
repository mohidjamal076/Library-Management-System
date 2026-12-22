def test_admin_login_success(client):
    resp = client.post("/auth/login", json={"username": "admin", "password": "admin123"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["token_type"] == "bearer"
    assert isinstance(body["access_token"], str) and len(body["access_token"]) > 20
    assert body["user"]["username"] == "admin"
    assert body["user"]["role"] == "admin"


def test_staff_login_success(client):
    resp = client.post("/auth/login", json={"username": "staff", "password": "staff123"})
    assert resp.status_code == 200
    assert resp.json()["user"]["role"] == "staff"


def test_login_invalid_credentials(client):
    wrong_pw = client.post("/auth/login", json={"username": "admin", "password": "wrong"})
    assert wrong_pw.status_code == 401

    unknown_user = client.post("/auth/login", json={"username": "nobody", "password": "password123"})
    assert unknown_user.status_code == 401


def test_protected_endpoint_requires_token(client):
    assert client.get("/books").status_code == 401
    assert client.get("/members").status_code == 401
    assert client.get("/reports/dashboard").status_code == 401


def test_invalid_bearer_token_rejected(client):
    resp = client.get("/books", headers={"Authorization": "Bearer not-a-valid-jwt"})
    assert resp.status_code == 401


def test_admin_can_register_new_user(client, admin_headers):
    payload = {
        "username": "librarian2",
        "full_name": "Second Librarian",
        "password": "securepassword",
        "role": "staff",
    }
    resp = client.post("/auth/register", json=payload, headers=admin_headers)
    assert resp.status_code == 201
    assert resp.json()["username"] == "librarian2"
    assert resp.json()["role"] == "staff"

    login_resp = client.post("/auth/login", json={"username": "librarian2", "password": "securepassword"})
    assert login_resp.status_code == 200


def test_duplicate_username_rejected(client, admin_headers):
    payload = {
        "username": "staff",
        "full_name": "Duplicate Staff",
        "password": "securepassword",
        "role": "staff",
    }
    resp = client.post("/auth/register", json=payload, headers=admin_headers)
    assert resp.status_code == 400


def test_staff_cannot_register_user(client, staff_headers):
    payload = {
        "username": "newadmin",
        "full_name": "Unauthorized Admin",
        "password": "securepassword",
        "role": "admin",
    }
    resp = client.post("/auth/register", json=payload, headers=staff_headers)
    assert resp.status_code == 403
