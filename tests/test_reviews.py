from tests.conftest import API, register_and_login
from tests.test_cart_orders import ADDRESS


def buy_and_deliver(client, headers, admin_headers, product_id):
    client.post(f"{API}/cart/add", json={"product_id": product_id, "quantity": 1}, headers=headers)
    order_id = client.post(f"{API}/orders", json={"shipping_address": ADDRESS}, headers=headers).json()["id"]
    for step in ("confirmed", "shipped", "delivered"):
        client.patch(f"{API}/admin/orders/{order_id}/status", json={"status": step}, headers=admin_headers)


def test_only_buyers_can_review(client, customer_headers, product):
    response = client.post(f"{API}/products/{product['id']}/reviews", json={"rating": 5}, headers=customer_headers)
    assert response.status_code == 403


def test_full_review_workflow_and_average(client, customer_headers, admin_headers, product):
    pid = product["id"]
    buy_and_deliver(client, customer_headers, admin_headers, pid)
    second = register_and_login(client, "secondbuyer")
    buy_and_deliver(client, second, admin_headers, pid)

    assert client.post(f"{API}/products/{pid}/reviews", json={"rating": 6}, headers=customer_headers).status_code == 422

    r1 = client.post(f"{API}/products/{pid}/reviews", json={"rating": 5, "comment": "Amazing"}, headers=customer_headers)
    assert r1.status_code == 201
    assert client.post(f"{API}/products/{pid}/reviews", json={"rating": 4}, headers=customer_headers).status_code == 409
    client.post(f"{API}/products/{pid}/reviews", json={"rating": 2}, headers=second)

    listing = client.get(f"{API}/products/{pid}/reviews", params={"sort_by": "highest"}).json()
    assert listing["review_count"] == 2 and listing["average_rating"] == 3.5
    assert listing["items"][0]["rating"] == 5

    review_id = r1.json()["id"]
    assert client.put(f"{API}/reviews/{review_id}", json={"rating": 1}, headers=second).status_code == 403
    assert client.put(f"{API}/reviews/{review_id}", json={"rating": 4}, headers=customer_headers).status_code == 200
    assert client.get(f"{API}/products/{pid}").json()["average_rating"] == 3.0

    # Admin moderation: delete someone else's review
    assert client.delete(f"{API}/reviews/{review_id}", headers=admin_headers).status_code == 204
    assert client.get(f"{API}/products/{pid}").json()["review_count"] == 1


def test_helpful_voting(client, customer_headers, admin_headers, product):
    pid = product["id"]
    buy_and_deliver(client, customer_headers, admin_headers, pid)
    review_id = client.post(
        f"{API}/products/{pid}/reviews", json={"rating": 5}, headers=customer_headers
    ).json()["id"]
    url = f"{API}/reviews/{review_id}/vote"

    # Authors cannot vote on their own review
    assert client.post(url, json={"helpful": True}, headers=customer_headers).status_code == 400

    voter = register_and_login(client, "voter")
    voted = client.post(url, json={"helpful": True}, headers=voter).json()
    assert voted["helpful_count"] == 1 and voted["unhelpful_count"] == 0

    # Voting twice does not double count; switching moves the vote
    assert client.post(url, json={"helpful": True}, headers=voter).json()["helpful_count"] == 1
    switched = client.post(url, json={"helpful": False}, headers=voter).json()
    assert switched["helpful_count"] == 0 and switched["unhelpful_count"] == 1

    listing = client.get(f"{API}/products/{pid}/reviews", params={"sort_by": "most_helpful"})
    assert listing.status_code == 200
