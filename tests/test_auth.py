from tests.conftest import API


def test_register_returns_user_without_password(client):
    response = client.post(
        f"{API}/auth/register",
        json={"email": "Pavan@Example.com", "username": "pavan", "password": "StrongPass123"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "pavan@example.com"  # stored lower-case
    assert body["is_admin"] is False
    assert "password" not in body and "hashed_password" not in body


def test_duplicate_email_and_username_rejected(client):
    data = {"email": "a@example.com", "username": "userone", "password": "StrongPass123"}
    assert client.post(f"{API}/auth/register", json=data).status_code == 201
    assert client.post(f"{API}/auth/register", json=data).status_code == 409
    data2 = {**data, "email": "b@example.com"}
    assert client.post(f"{API}/auth/register", json=data2).status_code == 409


def test_invalid_email_and_short_password_rejected(client):
    bad = {"email": "not-an-email", "username": "user2", "password": "short"}
    assert client.post(f"{API}/auth/register", json=bad).status_code == 422


def test_login_with_email_or_username_and_me(client):
    client.post(
        f"{API}/auth/register",
        json={"email": "c@example.com", "username": "userthree", "password": "StrongPass123"},
    )
    for identifier in ("userthree", "c@example.com"):
        response = client.post(
            f"{API}/auth/login", data={"username": identifier, "password": "StrongPass123"}
        )
        assert response.status_code == 200
        token = response.json()["access_token"]
        me = client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 200
        assert me.json()["username"] == "userthree"


def test_wrong_password_returns_401(client, customer_headers):
    response = client.post(f"{API}/auth/login", data={"username": "customer", "password": "Wrong12345"})
    assert response.status_code == 401


def test_me_requires_valid_token(client):
    assert client.get(f"{API}/auth/me").status_code == 401
    bad = client.get(f"{API}/auth/me", headers={"Authorization": "Bearer invalid.token.here"})
    assert bad.status_code == 401


def test_admin_registration_needs_correct_key(client):
    data = {"email": "x@example.com", "username": "wannabe", "password": "StrongPass123", "admin_key": "wrong"}
    assert client.post(f"{API}/auth/register", json=data).status_code == 403


def test_customer_cannot_access_admin_routes(client, customer_headers):
    assert client.get(f"{API}/admin/products", headers=customer_headers).status_code == 403
    assert client.get(f"{API}/admin/orders", headers=customer_headers).status_code == 403
    assert client.get(f"{API}/users", headers=customer_headers).status_code == 403


def test_admin_can_access_admin_routes(client, admin_headers):
    assert client.get(f"{API}/admin/products", headers=admin_headers).status_code == 200
    assert client.get(f"{API}/users", headers=admin_headers).status_code == 200
