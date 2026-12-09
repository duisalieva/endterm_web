# Perfume Atlas — Web Application Development End-term

**Perfume Atlas** is a complete, database-driven perfume collection and retail price comparison application. Guests discover fragrances and compare public price offers; registered users manage **their own** perfumes, optional public listings, stores, price offers and account settings.

> **Sample-data disclaimer:** The preloaded Sample Atelier / Demo Fragrance House catalog and sample store prices are **fictional educational data**, not live market quotations. Price offers added by users are manual. No scraping or retailer API is required.

## Screens and features

| Public (without login) | Authenticated |
|---|---|
| Browse the Explore catalog | All public browsing features |
| Search by brand or fragrance name | View and filter a **private** collection |
| Filter by brand and bottle volume | Create, edit, publish/unpublish and delete perfumes |
| Sort by price, name or brand | Add, edit, remove and compare price offers |
| Paginate results; preserve query parameters | Add/manage your own stores; shared stores are read-only |
| View public product details and store links | Profile, change username/password and server-side logout |

The **lowest price** only compares *available offers matching the perfume's bottle volume*; the API does not accidentally compare a 30 ml bottle against a 100 ml bottle.

## Tech stack

- **Frontend:** React 19, React Router 6, Vite, CSS
- **Backend:** Python 3.12, Flask 3, Flask-JWT-Extended, parameterized SQL via psycopg2
- **Database:** PostgreSQL 17
- **Deployment:** 3 services in Docker Compose: `frontend`, `backend`, `sabog_docker_db`
- **Documentation/tests:** API_DOCUMENTATION.md, Postman Collection, dependency-free structural tests

### Database relationships

```text
users (1) ─── (1) user_profiles
users (1) ─── (N) postgres_sabog_table / perfumes (owner_id)
users (1) ─── (N) retailers (created_by)
perfumes (1) ─── (N) price_offers (N) ─── (1) retailers
users (1) ─── (N) revoked_tokens
```

`price_offers` is also the **many-to-many association** between perfumes and retailers, with additional attributes such as price, bottle size, availability, source link and timestamp.

No ORM is required because parameterized psycopg2 SQL is an equivalent database access mechanism.

## Start with Docker Compose

Requirements: **Docker Desktop** (includes Docker Compose), ports **5173** and **5051** available.

```bash
# 1. In the project directory:
cp .env.example .env

# 2. Open .env in an editor and replace POSTGRES_PASSWORD and JWT_SECRET_KEY
python3 -c "import secrets; print(secrets.token_hex(32))"
# Paste the generated value as JWT_SECRET_KEY.

# 3. Build and start all three services
# If another project already uses 5051/5173, stop it first (without deleting its volumes).
docker compose -p perfume-endterm up -d --build

# 4. Inspect status
docker compose -p perfume-endterm ps
```

- **Frontend:** http://localhost:5173
- **Backend health:** http://localhost:5051/api/health
- **Guest catalog:** http://localhost:5173/?search=amber&sort=price_asc&page=1
- **Swagger:** not required; use `API_DOCUMENTATION.md` and `postman/Perfume_Atlas_Endterm.postman_collection.json`.

**Do not commit `.env` or expose secrets.** `.env.example` contains placeholders, not real credentials. PostgreSQL persists in a named Docker volume. Do **not** run `docker compose down -v` unless you intentionally want to delete that volume.

### Reusing a prior HW4/HW5 PostgreSQL volume

This project performs **additive migrations**: `init_db()` uses `CREATE TABLE IF NOT EXISTS` and `ALTER TABLE ADD COLUMN IF NOT EXISTS`; it does **not** drop existing tables or records. Keep the existing `POSTGRES_*` settings if using the same volume. Back up before changing important data:

```bash
docker compose -p perfume-endterm exec -T sabog_docker_db \
  pg_dump -U perfume_user -d postgres_sabog_db > perfume_backup.sql
```

**Ownership migration note:** To avoid publishing or transferring someone else's pre-existing data, older perfume rows (created before `owner_id` existed) start with `owner_id=NULL` and `is_public=FALSE`. They remain in PostgreSQL, but are not automatically added to the first account that signs up. If you own one of those records, the *local operator* can explicitly assign it using:

```bash
# After registering an account using the frontend:
docker compose -p perfume-endterm exec backend python claim_legacy.py --list
docker compose -p perfume-endterm exec backend python claim_legacy.py --username YOUR_USERNAME --perfume-id 1
```

This is a one-time admin-only shell operation (not an unauthenticated API). It refuses to claim a record already owned by someone else.

### Demo data and accounts

At application startup `init_db()` and `seed_db()` create an illustrative public catalog (12 Sample Atelier fragrances, 10 Sample Store entries and 24 sample offers) **idempotently**. Existing legacy HW5 demo items are also made public. No user credentials are seeded or published. **Register your own account** in the frontend and sign in.

## How to test end-to-end

1. Open `/` as a **guest**; search `amber`, choose `price_asc`, filter a volume and switch pages. Refresh — URL and results should remain consistent.
2. Open a sample item to inspect the public offers; then go to `/perfumes` as a guest and confirm redirection to login.
3. Sign up a **new** account and log in. Go to **My Collection** and create a perfume; observe it's private by default.
4. Edit it and tick **Share publicly**. It should now appear in Explore, but remaining_ml and username stay private.
5. On **Price offers**, create a store if desired, add two offers for the same volume, and verify the cheapest visible offer. Update or delete one offer.
6. Edit and delete the perfume; the associated price offers should be removed by FK cascade.
7. Open Profile, edit username, change password; old tokens should return 401. Login with the new password.
8. Click Logout; retry the previous token in Postman. It should now return 401, while another device session is not forcibly invalidated by ordinary logout.
9. Repeat the private-object test with two accounts: user B must receive 403 when trying to update user A's perfume.

### Postman collection

Import `postman/Perfume_Atlas_Endterm.postman_collection.json`. Collection variable `baseUrl` defaults to `http://localhost:5051`. The included **Collection Runner** scenario creates randomized, temporary accounts and records, tests filtering, authentication, CRUD, object permissions, logout and cleans up its own test records. It does not require a published demo login/password. Review and run the requests **in order**. Some requests intentionally expect 400/401/403/404/409.

### Python structural checks

```bash
python3 -m unittest discover -s tests -v
```

These are useful contract checks, **not substitutes** for integration tests with three Docker services and a real PostgreSQL instance.

## API summary

| Domain | Main endpoints |
|---|---|
| Public | `GET /api/health`, `/api/catalog`, `/api/catalog/{id}`, `/api/catalog/{id}/offers`, `/api/retailers`, `/api/retailers/{id}`, `/api/retailers/{id}/offers` |
| Auth | `POST /api/auth/signup`, `/api/auth/login`, `/api/auth/logout`; `GET /api/auth/me`; `PUT /api/auth/me`; `PATCH /api/auth/username`, `/api/auth/password`; profile CRUD |
| Personal perfumes | `GET/POST /api/perfumes`, `GET/PUT/PATCH/DELETE /api/perfumes/{id}`, `GET /api/perfumes/{id}/offers`, `/cheapest` |
| Store maintenance | `POST /api/retailers`, `PUT/PATCH/DELETE /api/retailers/{id}` (creator only) |
| Price maintenance | `GET/POST /api/price-offers`, `GET/PUT/PATCH/DELETE /api/price-offers/{id}` (perfume owner only) |

Both `/api/catalog` and `/api/perfumes` support `search`, `brand`, `volume_ml`, `sort`, `page` and `page_size`. Personal collection additionally supports `status` and `low_stock`. Collection responses have `results` and `pagination`; empty search results return **200 + empty array**. See [API_DOCUMENTATION.md](API_DOCUMENTATION.md).

## Authorization and security

1. Signup hashes passwords; login verifies hashes and issues a **4-hour access JWT**.
2. Protected requests require `Authorization: Bearer <token>`; identity is derived from the verified JWT, **never** from a user_id supplied by the client.
3. Object-level authorization checks `perfumes.owner_id` or `retailers.created_by`. A user cannot modify somebody else's records (`403`). Seeded shared retailers are read-only.
4. `POST /api/auth/logout` revokes only the current JWT by storing its `jti` server-side; changing the password increments `token_version` and invalidates **all previously issued** tokens.
5. The frontend uses `sessionStorage` for the access token for this educational project. In production prefer a hardened HTTPS authentication scheme with carefully configured HttpOnly cookies and CSRF protection where appropriate.
6. Public catalog responses do not expose private user profiles, owner IDs or bottle remaining amounts. All writes are authenticated except signup/login.
7. API validation, DB constraints and SQL parameters are used together; unexpected server errors return a generic message.

## Repository structure

```text
app.py                      Flask endpoints + filters + owner permissions
auth_routes.py              Signup, login, server-side JWT logout, profile
claim_legacy.py             Explicit local import of pre-existing unowned rows
db.py                       psycopg2 + additive PostgreSQL schema
seed.py                     Idempotent fictional public catalog
compose.yaml                frontend / backend / PostgreSQL
Dockerfile / requirements.txt
frontend/
  src/api/                   HTTP client and independent auth/catalog/perfume/store/offer services
  src/components/            Route guards, shared Filters and Pagination
  src/pages/                 Explore, CatalogItem, Login, Signup, Profile, Perfumes, PriceOffers, Stores
postman/                    Exported complete end-term collection
tests/                      Structural/contract checks
API_DOCUMENTATION.md        Full API contract and examples
```

**Submission:** upload the full project, Postman Collection and API docs to GitHub and press **Turn in** in the assignment UI before the deadline.
