# Pavan E-commerce Baking Website – Backend

A REST API backend for a baking e-commerce website (similar to Theobroma), built with **FastAPI** and **MongoDB**.
It supports two kinds of users, **customers** and **admins**. Features include JWT authentication, product and category management, product image uploads, product search, a shopping cart, orders with inventory tracking, and product reviews.

---

## Features

| Module | What it does |
|---|---|
| Authentication | Register, log in with email or username, JWT access tokens, bcrypt password hashing, `/auth/me` |
| Roles | Customer and admin roles; admin registration protected by a secret key; admin-only routes return `403` for customers |
| Categories | Public listing; admin create / update / delete (delete blocked while products use the category) |
| Admin products | Create, list (including inactive), update, delete; unique SKU; price and stock validation |
| Product images | Multiple JPG / PNG / WEBP images per product; type, content and size checks; random filenames; served at `/uploads/...`; delete |
| Public products | Active products only; search by name or description; category and price filters; sorting; pagination |
| Cart | Add, view, update quantity, remove, clear; stock checks; subtotal, tax and total |
| Orders | Place an order from the cart, with atomic stock reduction and rollback on failure; cart cleared afterwards; order history and details; cancel while pending or confirmed (stock restored) |
| Admin orders | List with filters (status, customer, date range), status workflow `pending → confirmed → shipped → delivered`, sales analytics |
| Reviews | 1–5 star rating; only buyers with a **delivered** order may review; one review per product; edit and delete own review; admin moderation; average rating stored on the product; pagination and sorting |
| Quality | Pydantic validation, consistent HTTP status codes, global error handler, logging, MongoDB indexes, 27 automated tests |

## Tech Stack

- Python 3.11+, FastAPI, Uvicorn
- MongoDB with **Motor** (async driver)
- JWT (`python-jose`), bcrypt (`passlib`)
- Pydantic v2, `python-decouple` for configuration
- `python-multipart` for file uploads, local filesystem for image storage
- pytest + FastAPI TestClient

## Project Structure

```
pavan-ecommerce-baking-website/
├── app/
│   ├── main.py                 # App creation, CORS, routers, static files, startup/shutdown
│   ├── core/
│   │   ├── config.py           # Settings loaded from .env
│   │   └── security.py         # bcrypt hashing, JWT create/decode
│   ├── models/                 # What is stored in MongoDB (collections, document builders, enums)
│   ├── schemas/                # Pydantic request/response schemas
│   ├── api/
│   │   ├── deps.py             # get_current_user / get_current_admin dependencies
│   │   └── v1/
│   │       ├── router.py       # Registers all endpoint routers under /api/v1
│   │       └── endpoints/      # auth, users, categories, admin_products, products, cart, orders, admin_orders, reviews
│   ├── database/
│   │   ├── connection.py       # Motor client lifecycle
│   │   └── indexes.py          # Unique and performance indexes
│   ├── services/               # Business logic (stock checks, orders, ratings, ...)
│   └── utils/                  # ObjectId helpers, image file handling
├── scripts/
│   ├── check_db.py             # MongoDB connectivity check
│   └── create_indexes.py       # Create indexes without starting the server
├── tests/                      # pytest suite (uses a separate test database)
├── uploads/products/           # Uploaded product images
├── requirements.txt
├── pytest.ini
├── .env.example
└── README.md
```

## Setup (Windows / PowerShell)

**Requirements:** Python 3.11+, MongoDB Community Server running on `localhost:27017`, Git.

```powershell
git clone https://github.com/<your-username>/baking-ecommerce-backend.git
cd baking-ecommerce-backend

python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt

copy .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"   # paste the result into SECRET_KEY in .env
```

### Environment variables (`.env`)

| Variable | Example | Purpose |
|---|---|---|
| `APP_NAME` | Pavan E-commerce Baking Website | Shown in Swagger |
| `DEBUG` | True | Debug-level logging |
| `MONGODB_URL` | mongodb://localhost:27017 | MongoDB connection string |
| `DATABASE_NAME` | pavan_baking_db | Database name |
| `SECRET_KEY` | *(random 64-char hex)* | Signs JWT tokens. **Required, keep it secret.** |
| `ALGORITHM` | HS256 | JWT algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | 60 | Token lifetime |
| `ADMIN_REGISTRATION_KEY` | *(your secret)* | Required in `admin_key` to register an admin. **Required.** |
| `CORS_ORIGINS` | http://localhost:3000,http://127.0.0.1:3000 | Allowed frontend origins |
| `UPLOAD_DIR` | uploads/products | Image storage folder |
| `MAX_IMAGE_SIZE_MB` | 5 | Max size per image |
| `TAX_RATE` | 0.05 | Tax added to cart and orders (5%) |

### Run

```powershell
python -m scripts.check_db          # optional: confirm MongoDB is reachable
uvicorn app.main:app --reload
```

- API root: http://127.0.0.1:8000/
- Health check: http://127.0.0.1:8000/health
- Swagger UI: http://127.0.0.1:8000/docs
- ReDoc: http://127.0.0.1:8000/redoc

Indexes are created automatically at startup. `python -m scripts.create_indexes` does the same without starting the server.

## Using the API

### Authentication in Swagger
1. `POST /api/v1/auth/register` to create an account.
   To create an **admin**, add `"admin_key": "<ADMIN_REGISTRATION_KEY>"` to the body.
2. Click **Authorize**, enter your email or username and password, and click **Authorize**.
3. All protected endpoints now send your token automatically.

### Example requests (PowerShell)

```powershell
# Register
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/auth/register `
  -ContentType "application/json" `
  -Body '{"email":"pavan@example.com","username":"pavan","password":"StrongPass123"}'

# Log in (form data) and keep the token
$login = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/auth/login `
  -Body @{ username = "pavan"; password = "StrongPass123" }
$headers = @{ Authorization = "Bearer $($login.access_token)" }

# Current user
Invoke-RestMethod -Uri http://127.0.0.1:8000/api/v1/auth/me -Headers $headers

# Browse products with filters
Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/products?search=chocolate&min_price=100&max_price=1000&page=1&page_size=12"
```

### Endpoints

All endpoints are under `/api/v1`. 🔒 = needs login, 👑 = needs admin.

| Method | Path | Access | Description |
|---|---|---|---|
| POST | `/auth/register` | Public | Register (customer, or admin with `admin_key`) |
| POST | `/auth/login` | Public | Log in, returns a JWT |
| GET | `/auth/me` | 🔒 | Current user profile |
| PUT | `/users/me` | 🔒 | Update own name or password |
| GET | `/users` | 👑 | List users |
| PATCH | `/users/{user_id}/status` | 👑 | Activate or deactivate a user |
| GET | `/categories` | Public | List categories |
| GET | `/categories/{id}` | Public | Category details |
| POST / PUT / DELETE | `/categories`, `/categories/{id}` | 👑 | Manage categories |
| POST | `/admin/products` | 👑 | Create product |
| GET | `/admin/products` | 👑 | List all products (including inactive) |
| GET / PUT / DELETE | `/admin/products/{id}` | 👑 | Get, update, delete a product |
| POST | `/admin/products/{id}/images` | 👑 | Upload images (multipart) |
| DELETE | `/admin/products/{id}/images/{filename}` | 👑 | Delete an image |
| GET | `/products` | Public | Browse active products: `search`, `category_id`, `min_price`, `max_price`, `sort_by`, `page`, `page_size` |
| GET | `/products/{id}` | Public | Product details |
| GET | `/products/{id}/reviews` | Public | Reviews: `sort_by` (newest / oldest / highest / lowest), pagination |
| POST | `/products/{id}/reviews` | 🔒 | Add a review (delivered buyers only) |
| PUT | `/reviews/{id}` | 🔒 | Edit own review |
| DELETE | `/reviews/{id}` | 🔒 | Delete own review (admins: any review) |
| GET | `/cart` | 🔒 | View cart with totals |
| POST | `/cart/add` | 🔒 | Add product |
| PUT | `/cart/update` | 🔒 | Change quantity |
| DELETE | `/cart/remove/{item_id}` | 🔒 | Remove item |
| DELETE | `/cart/clear` | 🔒 | Empty cart |
| POST | `/orders` | 🔒 | Place order from cart |
| GET | `/orders` | 🔒 | Own order history |
| GET | `/orders/{id}` | 🔒 | Own order details |
| POST | `/orders/{id}/cancel` | 🔒 | Cancel (pending or confirmed only) |
| GET | `/admin/orders` | 👑 | All orders: filter by `status`, `user_id`, `start_date`, `end_date` |
| GET | `/admin/orders/analytics` | 👑 | Sales totals and order counts by status |
| GET | `/admin/orders/{id}` | 👑 | Any order's details |
| PATCH | `/admin/orders/{id}/status` | 👑 | Update status |

Outside `/api/v1`: `GET /`, `GET /health`, and static images at `GET /uploads/products/{filename}`.

### Common status codes
`200` OK · `201` Created · `204` Deleted · `400` Bad input / business rule failed · `401` Missing or invalid token · `403` Not allowed · `404` Not found · `409` Duplicate or conflict · `413` File too large · `422` Validation error · `503` Database unavailable (`/health`)

## Database

Database `pavan_baking_db` with these collections:

| Collection | Contents | Key indexes |
|---|---|---|
| `users` | Accounts (bcrypt-hashed passwords) | unique `email`, unique `username` |
| `categories` | Product categories | unique `name` |
| `products` | Products, image paths, rating summary | unique `sku`, `category_id`, `price`, `name` |
| `cart_items` | One document per product in a user's cart | unique `(user_id, product_id)` |
| `orders` | Orders with embedded items and shipping address | `(user_id, created_at)`, `status` |
| `reviews` | Ratings and comments | unique `(product_id, user_id)` |

You can browse the data with **MongoDB Compass** at `mongodb://localhost:27017`.

## Testing

MongoDB must be running. The tests use a separate database (`pavan_baking_test_db`), which is emptied before every test and dropped at the end, so your real data is never touched.

```powershell
pytest
```

The tests cover health, registration and login (success and failure), JWT protection, admin vs customer authorization, product CRUD and validation, image upload, serving and deletion, rejection of fake images, public search, filters and pagination, cart totals and stock checks, cart and order isolation between users, order placement (stock reduction, cart clearing), out-of-stock rollback, cancellation (stock restored), the admin status workflow, analytics, and the review purchase rule, average rating and moderation.
