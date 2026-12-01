"""
Shared pytest setup.

- Uses a SEPARATE database (pavan_baking_test_db) so tests never touch real data.
- Every test starts with an empty database.
- Fixtures create a customer, an admin, a category and a product on demand.
"""

import os

# Must be set BEFORE the app is imported (environment variables override .env)
os.environ["DATABASE_NAME"] = "pavan_baking_test_db"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.database.connection import get_database  # noqa: E402
from app.main import app  # noqa: E402

API = "/api/v1"


@pytest.fixture(scope="session")
def client():
    """One app instance (and one DB connection) for the whole test run."""
    with TestClient(app) as test_client:
        yield test_client
        # Teardown: drop the whole test database at the end
        test_client.portal.call(_drop_database)


async def _drop_database():
    db = get_database()
    await db.client.drop_database(db.name)


async def _clear_collections():
    db = get_database()
    for name in await db.list_collection_names():
        await db[name].delete_many({})


@pytest.fixture(autouse=True)
def clean_db(client):
    """Empty every collection before each test (indexes are kept)."""
    client.portal.call(_clear_collections)
    yield


def register_and_login(client, username: str, admin: bool = False) -> dict:
    payload = {
        "email": f"{username}@example.com",
        "username": username,
        "password": "StrongPass123",
        "full_name": username.title(),
    }
    if admin:
        payload["admin_key"] = settings.ADMIN_REGISTRATION_KEY
    response = client.post(f"{API}/auth/register", json=payload)
    assert response.status_code == 201, response.text
    token = client.post(
        f"{API}/auth/login", data={"username": username, "password": "StrongPass123"}
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def customer_headers(client):
    return register_and_login(client, "customer")


@pytest.fixture
def admin_headers(client):
    return register_and_login(client, "admin", admin=True)


@pytest.fixture
def category(client, admin_headers):
    response = client.post(
        f"{API}/categories", json={"name": "Cakes", "description": "All cakes"}, headers=admin_headers
    )
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def product(client, admin_headers, category):
    response = client.post(
        f"{API}/admin/products",
        json={
            "name": "Chocolate Truffle Cake",
            "description": "Rich dark chocolate cake, 500g",
            "price": 600,
            "sku": "CAKE-TRUF-500",
            "category_id": category["id"],
            "stock_quantity": 10,
        },
        headers=admin_headers,
    )
    assert response.status_code == 201, response.text
    return response.json()
