import struct
import zlib

from tests.conftest import API


def tiny_png() -> bytes:
    """Build a valid 1x1 PNG image in memory (no file needed)."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    header = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(b"\x00\xff\x00\x00")) + chunk(b"IEND", b"")


def test_product_crud(client, admin_headers, product):
    pid = product["id"]
    assert product["sku"] == "CAKE-TRUF-500"

    updated = client.put(f"{API}/admin/products/{pid}", json={"price": 650}, headers=admin_headers)
    assert updated.status_code == 200 and updated.json()["price"] == 650

    listing = client.get(f"{API}/admin/products", headers=admin_headers).json()
    assert listing["total"] == 1

    assert client.delete(f"{API}/admin/products/{pid}", headers=admin_headers).status_code == 204
    assert client.get(f"{API}/products/{pid}").status_code == 404


def test_product_validation(client, admin_headers, category, product):
    base = {"name": "Cake", "description": "Nice cake", "price": 100, "sku": "SKU-1",
            "category_id": category["id"], "stock_quantity": 5}
    assert client.post(f"{API}/admin/products", json={**base, "price": -5}, headers=admin_headers).status_code == 422
    assert client.post(f"{API}/admin/products", json={**base, "sku": "CAKE-TRUF-500"}, headers=admin_headers).status_code == 409
    fake_cat = {**base, "category_id": "64b7f0f0f0f0f0f0f0f0f0f0"}
    assert client.post(f"{API}/admin/products", json=fake_cat, headers=admin_headers).status_code == 404
    assert client.get(f"{API}/products/not-an-id").status_code == 400


def test_category_with_products_cannot_be_deleted(client, admin_headers, category, product):
    response = client.delete(f"{API}/categories/{category['id']}", headers=admin_headers)
    assert response.status_code == 409


def test_public_listing_search_filter_pagination(client, admin_headers, category, product):
    for i, price in enumerate([150, 300, 900]):
        client.post(
            f"{API}/admin/products",
            json={"name": f"Cookie Box {i}", "description": "Butter cookies", "price": price,
                  "sku": f"COOK-{i}", "category_id": category["id"], "stock_quantity": 5},
            headers=admin_headers,
        )
    # Hidden product must not appear publicly
    client.put(f"{API}/admin/products/{product['id']}", json={"is_active": False}, headers=admin_headers)

    all_public = client.get(f"{API}/products").json()
    assert all_public["total"] == 3

    assert client.get(f"{API}/products", params={"search": "cookie"}).json()["total"] == 3
    assert client.get(f"{API}/products", params={"min_price": 200, "max_price": 1000}).json()["total"] == 2
    assert client.get(f"{API}/products", params={"category_id": category["id"]}).json()["total"] == 3

    page = client.get(f"{API}/products", params={"page": 2, "page_size": 2}).json()
    assert len(page["items"]) == 1 and page["total_pages"] == 2

    cheapest = client.get(f"{API}/products", params={"sort_by": "price_asc"}).json()["items"][0]
    assert cheapest["price"] == 150


def test_image_upload_serve_and_delete(client, admin_headers, product):
    pid = product["id"]
    response = client.post(
        f"{API}/admin/products/{pid}/images",
        files=[("files", ("cake.png", tiny_png(), "image/png"))],
        headers=admin_headers,
    )
    assert response.status_code == 200, response.text
    image_url = response.json()["images"][0]
    assert image_url.startswith("/uploads/products/")

    assert client.get(image_url).status_code == 200  # served as a static file

    filename = image_url.rsplit("/", 1)[1]
    deleted = client.delete(f"{API}/admin/products/{pid}/images/{filename}", headers=admin_headers)
    assert deleted.status_code == 200 and deleted.json()["images"] == []
    assert client.get(image_url).status_code == 404


def test_image_upload_rejects_non_images(client, admin_headers, product):
    pid = product["id"]
    fake = client.post(
        f"{API}/admin/products/{pid}/images",
        files=[("files", ("evil.png", b"not really an image", "image/png"))],
        headers=admin_headers,
    )
    assert fake.status_code == 400
    wrong_ext = client.post(
        f"{API}/admin/products/{pid}/images",
        files=[("files", ("script.exe", tiny_png(), "image/png"))],
        headers=admin_headers,
    )
    assert wrong_ext.status_code == 400
