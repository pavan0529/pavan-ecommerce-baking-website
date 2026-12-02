from tests.conftest import API, register_and_login

ADDRESS = {
    "full_name": "Pavan Sai Teja",
    "phone": "9876543210",
    "address_line1": "12 MG Road",
    "city": "Hyderabad",
    "state": "Telangana",
    "postal_code": "500001",
    "country": "India",
}


def test_cart_add_update_remove_and_totals(client, customer_headers, product):
    cart = client.post(f"{API}/cart/add", json={"product_id": product["id"], "quantity": 2}, headers=customer_headers)
    assert cart.status_code == 200
    body = cart.json()
    assert body["total_items"] == 2
    assert body["subtotal"] == 1200 and body["tax"] == 60 and body["total"] == 1260

    item_id = body["items"][0]["id"]
    updated = client.put(f"{API}/cart/update", json={"item_id": item_id, "quantity": 3}, headers=customer_headers)
    assert updated.json()["total_items"] == 3

    removed = client.delete(f"{API}/cart/remove/{item_id}", headers=customer_headers)
    assert removed.json()["items"] == []


def test_cart_stock_check(client, customer_headers, product):
    too_many = client.post(f"{API}/cart/add", json={"product_id": product["id"], "quantity": 11}, headers=customer_headers)
    assert too_many.status_code == 400
    assert "in stock" in too_many.json()["detail"]


def test_users_cannot_touch_each_others_cart(client, customer_headers, product):
    cart = client.post(f"{API}/cart/add", json={"product_id": product["id"], "quantity": 1}, headers=customer_headers).json()
    item_id = cart["items"][0]["id"]
    other = register_and_login(client, "otheruser")
    assert client.delete(f"{API}/cart/remove/{item_id}", headers=other).status_code == 404
    assert client.get(f"{API}/cart", headers=other).json()["items"] == []


def test_place_order_reduces_stock_and_clears_cart(client, customer_headers, admin_headers, product):
    client.post(f"{API}/cart/add", json={"product_id": product["id"], "quantity": 3}, headers=customer_headers)
    order = client.post(f"{API}/orders", json={"shipping_address": ADDRESS}, headers=customer_headers)
    assert order.status_code == 201, order.text
    body = order.json()
    assert body["status"] == "pending"
    assert body["total_amount"] == 1890  # 1800 + 5% tax
    assert body["order_items"][0]["name"] == "Chocolate Truffle Cake"

    stock = client.get(f"{API}/products/{product['id']}").json()["stock_quantity"]
    assert stock == 7
    assert client.get(f"{API}/cart", headers=customer_headers).json()["items"] == []

    history = client.get(f"{API}/orders", headers=customer_headers).json()
    assert history["total"] == 1
    detail = client.get(f"{API}/orders/{body['id']}", headers=customer_headers)
    assert detail.status_code == 200


def test_empty_cart_cannot_order(client, customer_headers):
    response = client.post(f"{API}/orders", json={"shipping_address": ADDRESS}, headers=customer_headers)
    assert response.status_code == 400


def test_order_fails_if_stock_ran_out(client, customer_headers, admin_headers, product):
    client.post(f"{API}/cart/add", json={"product_id": product["id"], "quantity": 5}, headers=customer_headers)
    client.put(f"{API}/admin/products/{product['id']}", json={"stock_quantity": 2}, headers=admin_headers)
    response = client.post(f"{API}/orders", json={"shipping_address": ADDRESS}, headers=customer_headers)
    assert response.status_code == 400
    assert client.get(f"{API}/products/{product['id']}").json()["stock_quantity"] == 2


def test_cancel_restores_stock_and_other_users_blocked(client, customer_headers, product):
    client.post(f"{API}/cart/add", json={"product_id": product["id"], "quantity": 4}, headers=customer_headers)
    order_id = client.post(f"{API}/orders", json={"shipping_address": ADDRESS}, headers=customer_headers).json()["id"]

    other = register_and_login(client, "snooper")
    assert client.get(f"{API}/orders/{order_id}", headers=other).status_code == 404

    cancelled = client.post(f"{API}/orders/{order_id}/cancel", headers=customer_headers)
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "cancelled"
    assert client.get(f"{API}/products/{product['id']}").json()["stock_quantity"] == 10
    assert client.post(f"{API}/orders/{order_id}/cancel", headers=customer_headers).status_code == 400


def test_admin_status_flow_filters_and_analytics(client, customer_headers, admin_headers, product):
    client.post(f"{API}/cart/add", json={"product_id": product["id"], "quantity": 1}, headers=customer_headers)
    order_id = client.post(f"{API}/orders", json={"shipping_address": ADDRESS}, headers=customer_headers).json()["id"]

    url = f"{API}/admin/orders/{order_id}/status"
    assert client.patch(url, json={"status": "delivered"}, headers=admin_headers).status_code == 400
    for step in ("confirmed", "shipped", "delivered"):
        response = client.patch(url, json={"status": step}, headers=admin_headers)
        assert response.status_code == 200 and response.json()["status"] == step

    delivered = client.get(f"{API}/admin/orders", params={"status": "delivered"}, headers=admin_headers).json()
    assert delivered["total"] == 1

    stats = client.get(f"{API}/admin/orders/analytics", headers=admin_headers).json()
    assert stats["total_orders"] == 1 and stats["total_sales"] == 630
    assert stats["orders_by_status"]["delivered"] == 1
