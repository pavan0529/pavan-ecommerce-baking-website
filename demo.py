"""
Live demo of the shop. Run the server first, then this file:
    Terminal 1:  uvicorn app.main:app --reload
    Terminal 2:  python demo.py

Every line below calls the API with call(), which sends the request and prints
the result. New names are used each run, so you can run it again and again.
"""

import base64
import time

import httpx

from app.core.config import settings

SERVER = "http://127.0.0.1:8000"
API = SERVER + "/api/v1"
RUN = str(int(time.time()))[-6:]  # unique number so names never clash
PNG = base64.b64decode(  # a tiny valid 1x1 picture, so no image file is needed
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC"
)


def call(step, method, path, show=None, rejected=False, **kwargs):
    """Send one request, print the result, return the JSON answer.
    rejected=True is for requests that SHOULD fail (we print the error message)."""
    url = SERVER + path if path == "/health" else API + path
    r = httpx.request(method, url, timeout=10, **kwargs)
    data = r.json() if r.content else {}
    ok = r.status_code >= 400 if rejected else r.status_code < 400
    print(f"[{'OK  ' if ok else 'FAIL'}] {r.status_code}  {step}{' (correctly rejected)' if rejected else ''}")
    note = data.get("detail") if rejected else show(data) if show else None
    if note:
        print(f"         -> {note}")
    return data


def login(username, password):
    """Log in and return the header that carries the JWT token."""
    data = call(f"Log in {username}", "POST", "/auth/login", data={"username": username, "password": password})
    return {"Authorization": f"Bearer {data['access_token']}"}


def register(name, password, **extra):
    body = {"email": f"{name}@example.com", "username": name, "password": password, **extra}
    return call(f"Register {name}", "POST", "/auth/register", json=body,
                show=lambda d: f"is_admin={d['is_admin']}, password in response? {'hashed_password' in d}")


def main():
    print(f"\n=== {settings.APP_NAME} - live demo ===")
    try:
        call("GET /health", "GET", "/health", show=lambda d: f"database={d['database']}")
    except httpx.ConnectError:
        return print("Server is not running. Start it first: uvicorn app.main:app --reload")

    print("\n--- 1. Register and log in ---")
    admin_name, customer_name, other_name = f"admin{RUN}", f"pavan{RUN}", f"priya{RUN}"
    register(admin_name, "AdminPass123", admin_key=settings.ADMIN_REGISTRATION_KEY)
    register(customer_name, "StrongPass123", full_name="Pavan Sai Teja")
    register(other_name, "StrongPass123")
    admin = login(admin_name, "AdminPass123")
    customer = login(customer_name, "StrongPass123")
    other = login(other_name, "StrongPass123")

    print("\n--- 2. Security checks ---")
    call("Register the same email again", "POST", "/auth/register", rejected=True,
         json={"email": f"{customer_name}@example.com", "username": "newname", "password": "StrongPass123"})
    call("Log in with a wrong password", "POST", "/auth/login", rejected=True,
         data={"username": customer_name, "password": "Wrong999"})
    call("Customer opens an admin page", "GET", "/admin/products", rejected=True, headers=customer)

    print("\n--- 3. Admin adds a product ---")
    category = call("Create category", "POST", "/categories", headers=admin, show=lambda d: d["name"],
                    json={"name": f"Cakes {RUN}", "description": "Freshly baked cakes"})
    product = call("Create product", "POST", "/admin/products", headers=admin,
                   show=lambda d: f"price={d['price']}, stock={d['stock_quantity']}",
                   json={"name": f"Chocolate Truffle Cake {RUN}", "description": "Rich dark chocolate cake",
                         "price": 650, "sku": f"CAKE-{RUN}", "category_id": category["id"], "stock_quantity": 20})
    images = f"/admin/products/{product['id']}/images"
    call("Upload product image", "POST", images, headers=admin, show=lambda d: d["images"][0],
         files=[("files", ("cake.png", PNG, "image/png"))])
    call("Upload a fake image", "POST", images, headers=admin, rejected=True,
         files=[("files", ("virus.png", b"not a real image", "image/png"))])

    print("\n--- 4. Public browsing (no login) ---")
    call("Search products under 1000", "GET", "/products", params={"search": product["name"], "max_price": 1000},
         show=lambda d: f"found {[p['name'] for p in d['items']]}")

    print("\n--- 5. Shopping cart ---")
    call("Add 2 cakes to cart", "POST", "/cart/add", headers=customer, json={"product_id": product["id"], "quantity": 2},
         show=lambda d: f"subtotal={d['subtotal']}, tax={d['tax']}, total={d['total']}")
    call("Add 50 cakes (more than stock)", "POST", "/cart/add", headers=customer, rejected=True,
         json={"product_id": product["id"], "quantity": 50})

    print("\n--- 6. Place an order ---")
    address = {"full_name": "Pavan Sai Teja", "phone": "9876543210", "address_line1": "12 MG Road",
               "city": "Hyderabad", "state": "Telangana", "postal_code": "500001", "country": "India"}
    order = call("Place order", "POST", "/orders", headers=customer, json={"shipping_address": address},
                 show=lambda d: f"status={d['status']}, total={d['total_amount']}")
    call("Check stock after order", "GET", f"/products/{product['id']}",
         show=lambda d: f"stock is now {d['stock_quantity']} (was 20)")
    call("Another customer opens this order", "GET", f"/orders/{order['id']}", headers=other, rejected=True)

    print("\n--- 7. Admin delivers the order ---")
    for new_status in ("confirmed", "shipped", "delivered"):
        call(f"Change status to {new_status}", "PATCH", f"/admin/orders/{order['id']}/status",
             headers=admin, json={"status": new_status})
    call("Sales analytics", "GET", "/admin/orders/analytics", headers=admin,
         show=lambda d: f"total sales {d['total_sales']}, {d['total_orders']} order(s)")

    print("\n--- 8. Review and rating ---")
    review = call("Customer writes a 5-star review", "POST", f"/products/{product['id']}/reviews",
                  headers=customer, json={"rating": 5, "comment": "Best cake ever!"})
    call("Another customer votes it helpful", "POST", f"/reviews/{review['id']}/vote", headers=other,
         json={"helpful": True}, show=lambda d: f"helpful votes={d['helpful_count']}")
    call("Product rating", "GET", f"/products/{product['id']}",
         show=lambda d: f"average rating {d['average_rating']} from {d['review_count']} review(s)")

    print(f"\n=== Demo finished. Try it yourself at {SERVER}/docs ===\n")


if __name__ == "__main__":
    main()
