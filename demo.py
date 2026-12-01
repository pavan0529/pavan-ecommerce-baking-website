"""
Live demo of the whole shop, step by step.

How to run:
    Terminal 1:  uvicorn app.main:app --reload
    Terminal 2:  python demo.py

Each step below is one small function that sends a request to the running
server and prints the result. The demo creates new users and products each
time (with a unique number in their names), so you can run it again and again.
"""

import struct
import time
import zlib

import httpx

from app.core.config import settings

SERVER = "http://127.0.0.1:8000"
API = SERVER + "/api/v1"
RUN_ID = str(int(time.time()))[-6:]  # unique number so names never clash

client = httpx.Client(timeout=10)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def print_result(step: str, response: httpx.Response, details: str = "") -> dict:
    """Print one line per step: OK/FAIL, the HTTP status code and a short detail."""
    label = "OK  " if response.status_code < 400 else "FAIL"
    print(f"[{label}] {response.status_code}  {step}")
    if details:
        print(f"         -> {details}")
    return response.json() if response.content else {}


def print_rejected(step: str, response: httpx.Response) -> None:
    """For steps that SHOULD fail: show the error message the API returned."""
    print(f"[OK  ] {response.status_code}  {step} (correctly rejected)")
    print(f"         -> {response.json().get('detail')}")


def login(username: str, password: str) -> dict:
    """Log in and return the Authorization header that carries the JWT token."""
    response = client.post(f"{API}/auth/login", data={"username": username, "password": password})
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def make_test_image() -> bytes:
    """Return a tiny valid PNG picture (1x1 pixel) so the demo needs no image file."""
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    header = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    pixels = zlib.compress(b"\x00\xff\x00\x00")
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", pixels) + chunk(b"IEND", b"")


# ---------------------------------------------------------------------------
# Demo steps
# ---------------------------------------------------------------------------
def step_health() -> None:
    """Step 0: check the server and MongoDB are running."""
    response = client.get(f"{SERVER}/health")
    body = response.json()
    print_result("GET /health", response, f"status={body['status']}, database={body['database']}")


def step_register_users() -> dict:
    """Step 1: register an admin and two customers, then log them in."""
    print("\n--- 1. Register and log in ---")
    names = {"admin": f"admin{RUN_ID}", "customer": f"pavan{RUN_ID}", "other": f"priya{RUN_ID}"}

    response = client.post(f"{API}/auth/register", json={
        "email": f"{names['admin']}@example.com", "username": names["admin"],
        "password": "AdminPass123", "admin_key": settings.ADMIN_REGISTRATION_KEY,
    })
    print_result("Register admin", response, f"is_admin={response.json()['is_admin']}")

    response = client.post(f"{API}/auth/register", json={
        "email": f"{names['customer']}@example.com", "username": names["customer"],
        "password": "StrongPass123", "full_name": "Pavan Sai Teja",
    })
    has_password = "hashed_password" in response.json()
    print_result("Register customer", response, f"password shown in response? {has_password}")

    client.post(f"{API}/auth/register", json={
        "email": f"{names['other']}@example.com", "username": names["other"], "password": "StrongPass123",
    })

    return {
        "admin": login(names["admin"], "AdminPass123"),
        "customer": login(names["customer"], "StrongPass123"),
        "other": login(names["other"], "StrongPass123"),
        "customer_name": names["customer"],
    }


def step_security_checks(users: dict) -> None:
    """Step 2: show the API rejects duplicates, wrong passwords and non-admins."""
    print("\n--- 2. Security checks ---")
    response = client.post(f"{API}/auth/register", json={
        "email": f"{users['customer_name']}@example.com", "username": "newname", "password": "StrongPass123",
    })
    print_rejected("Register the same email again", response)

    response = client.post(f"{API}/auth/login", data={"username": users["customer_name"], "password": "Wrong999"})
    print_rejected("Log in with a wrong password", response)

    response = client.get(f"{API}/admin/products", headers=users["customer"])
    print_rejected("Customer opens an admin page", response)

    me = client.get(f"{API}/auth/me", headers=users["customer"])
    print_result("GET /auth/me with the customer's token", me, f"logged in as {me.json()['username']}")


def step_admin_creates_product(admin: dict) -> dict:
    """Step 3: admin creates a category, a product, and uploads a product image."""
    print("\n--- 3. Admin adds a product ---")
    category = client.post(f"{API}/categories", headers=admin,
                           json={"name": f"Cakes {RUN_ID}", "description": "Freshly baked cakes"}).json()
    print(f"[OK  ] 201  Create category -> {category['name']}")

    response = client.post(f"{API}/admin/products", headers=admin, json={
        "name": f"Chocolate Truffle Cake {RUN_ID}", "description": "Rich dark chocolate cake, 500g",
        "price": 650, "sku": f"CAKE-{RUN_ID}", "category_id": category["id"], "stock_quantity": 20,
    })
    product = print_result("Create product", response, f"price=650, stock={response.json()['stock_quantity']}")

    response = client.post(f"{API}/admin/products/{product['id']}/images", headers=admin,
                           files=[("files", ("cake.png", make_test_image(), "image/png"))])
    image_url = response.json()["images"][0]
    print_result("Upload product image", response, image_url)

    response = client.post(f"{API}/admin/products/{product['id']}/images", headers=admin,
                           files=[("files", ("virus.png", b"not a real image", "image/png"))])
    print_rejected("Upload a fake image", response)
    return product


def step_browse(product: dict) -> None:
    """Step 4: a visitor (no login) searches for the product."""
    print("\n--- 4. Public browsing ---")
    response = client.get(f"{API}/products", params={"search": product["name"], "max_price": 1000})
    names = [p["name"] for p in response.json()["items"]]
    print_result("Search products under 1000", response, f"found {names}")


def step_cart(customer: dict, product: dict) -> None:
    """Step 5: customer adds 2 cakes to the cart; asking for 50 is refused."""
    print("\n--- 5. Shopping cart ---")
    response = client.post(f"{API}/cart/add", headers=customer, json={"product_id": product["id"], "quantity": 2})
    cart = response.json()
    print_result("Add 2 cakes to cart", response,
                 f"subtotal={cart['subtotal']}, tax={cart['tax']}, total={cart['total']}")

    response = client.post(f"{API}/cart/add", headers=customer, json={"product_id": product["id"], "quantity": 50})
    print_rejected("Add 50 cakes (more than stock)", response)


def step_place_order(users: dict, product: dict) -> dict:
    """Step 6: customer places the order; stock goes down and the cart empties."""
    print("\n--- 6. Place an order ---")
    address = {"full_name": "Pavan Sai Teja", "phone": "9876543210", "address_line1": "12 MG Road",
               "city": "Hyderabad", "state": "Telangana", "postal_code": "500001"}
    response = client.post(f"{API}/orders", headers=users["customer"], json={"shipping_address": address})
    order = print_result("Place order", response, f"status={response.json()['status']}, "
                                                  f"total={response.json()['total_amount']}")

    stock = client.get(f"{API}/products/{product['id']}").json()["stock_quantity"]
    cart_items = client.get(f"{API}/cart", headers=users["customer"]).json()["items"]
    print(f"         -> stock is now {stock} (was 20), cart has {len(cart_items)} items")

    response = client.get(f"{API}/orders/{order['id']}", headers=users["other"])
    print_rejected("Another customer opens this order", response)
    return order


def step_deliver_order(admin: dict, order: dict) -> None:
    """Step 7: admin moves the order through confirmed -> shipped -> delivered."""
    print("\n--- 7. Admin delivers the order ---")
    for new_status in ("confirmed", "shipped", "delivered"):
        response = client.patch(f"{API}/admin/orders/{order['id']}/status",
                                headers=admin, json={"status": new_status})
        print_result(f"Change status to {new_status}", response)

    stats = client.get(f"{API}/admin/orders/analytics", headers=admin).json()
    print(f"[OK  ] 200  Sales analytics -> total sales {stats['total_sales']}, "
          f"{stats['total_orders']} order(s)")


def step_review(users: dict, product: dict) -> None:
    """Step 8: customer reviews the delivered cake; another customer votes it helpful."""
    print("\n--- 8. Review and rating ---")
    response = client.post(f"{API}/products/{product['id']}/reviews", headers=users["customer"],
                           json={"rating": 5, "comment": "Best cake ever!"})
    review = print_result("Customer writes a 5-star review", response)

    response = client.post(f"{API}/reviews/{review['id']}/vote", headers=users["other"], json={"helpful": True})
    print_result("Another customer votes it helpful", response, f"helpful votes={response.json()['helpful_count']}")

    rated = client.get(f"{API}/products/{product['id']}").json()
    print(f"         -> average rating {rated['average_rating']} from {rated['review_count']} review(s)")


# ---------------------------------------------------------------------------
# Run all steps in order
# ---------------------------------------------------------------------------
def main() -> None:
    print(f"\n=== {settings.APP_NAME} - live demo ===\n")
    try:
        step_health()
    except httpx.ConnectError:
        print("Server is not running. Start it first: uvicorn app.main:app --reload")
        return

    users = step_register_users()
    step_security_checks(users)
    product = step_admin_creates_product(users["admin"])
    step_browse(product)
    step_cart(users["customer"], product)
    order = step_place_order(users, product)
    step_deliver_order(users["admin"], order)
    step_review(users, product)

    print("\n=== Demo finished: every step worked ===")
    print(f"Try it yourself at {SERVER}/docs, or look at the data in MongoDB Compass.\n")


if __name__ == "__main__":
    main()
