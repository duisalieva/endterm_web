# Perfume Atlas — REST API Documentation

**Base URL:** `http://localhost:5051/api`  
**Frontend:** `http://localhost:5173`  
**Format:** JSON requests/responses (except responses with no body).  
**Authentication:** `Authorization: Bearer <access_token>` for private/protected endpoints. JWT expires after 4 hours.  
**Sample data:** fictional; do not treat seeded prices as live market data.

## 1. Response conventions

Successful endpoints use `200 OK`, `201 Created`, or `204 No Content` when applicable. Errors are returned as `{ "error": "A readable explanation" }`:

| Status | Meaning |
|---|---|
| 400 | Invalid JSON, fields, query parameters or business constraints |
| 401 | Missing, expired, invalid or revoked JWT; invalid login credentials |
| 403 | Authenticated, but object belongs to another user or store is protected |
| 404 | Object does not exist or isn't publicly accessible |
| 409 | Conflicting name or duplicate price offer; dependent offers block store deletion |
| 500 | Unexpected server failure; details logged only server-side |

### Collection / pagination response

```json
{
  "results": [{ "id": 14, "brand": "Sample Atelier", "name": "Amber Library", "volume_ml": 100, "best_price_kzt": "29000.00" }],
  "pagination": { "page": 1, "page_size": 9, "total_items": 12, "total_pages": 2 }
}
```

A query with no matches returns `200 OK` with `"results": []` and `"total_items": 0` (not 404). `page` defaults to `1`; `page_size` to `9` (max 50).

### Query parameters

| Parameter | Purpose | Example |
|---|---|---|
| `search` | Case-insensitive match on perfume brand **or** name | `?search=amber` |
| `brand` | Case-insensitive partial match on brand | `?brand=atelier` |
| `volume_ml` | Exact positive integer bottle volume | `?volume_ml=100` |
| `sort` | Allowed sort key, see below | `?sort=price_asc` |
| `page` | Page number ≥ 1 | `?page=2` |
| `page_size` | Results per page (1–50) | `?page_size=6` |
| `status` | Private only: `owned`, `wishlist`, `want_to_test` | `?status=owned` |
| `low_stock` | Private only: `true/false`; `true` = owned and remaining ≤ 30 ml | `?low_stock=true` |

**Catalog sort values:** `name_asc` (default), `brand_asc`, `price_asc`, `price_desc`, `newest`.  
**Private collection:** these plus `volume_asc`, `volume_desc`; default `newest`.

Sorting is whitelisted (never arbitrary SQL), prices with no available exact-size offer are sorted last. Query parameters and routes are stored in the browser URL and survive refresh.

## 2. Complete endpoint reference

### Public endpoints — no JWT

| Method | URL | Purpose |
|---|---|---|
| GET | `/health` | Basic health check |
| GET | `/catalog` | Public, searchable, sortable, paginated perfume catalog |
| GET | `/catalog/{id}` | Public product metadata |
| GET | `/catalog/{id}/offers` | Public price offers for this visible catalog item |
| GET | `/retailers` | Shared retailer directory |
| GET | `/retailers/{id}` | Store details |
| GET | `/retailers/{id}/offers` | Store offers only for publicly shared perfumes |

Public catalog **never** returns `owner_id`, `remaining_ml`, private statuses or unshared perfumes. Users voluntarily publish their own perfumes via `is_public=true`. Sample entries are also public.

```http
GET /api/catalog?search=amber&volume_ml=100&sort=price_asc&page=1&page_size=6
```

### Authentication and user profile

| Method | URL | JWT? | Purpose |
|---|---|---|---|
| POST | `/auth/signup` | No | Register with unique username + password |
| POST | `/auth/login` | No | Verify password, return JWT + user data |
| POST | `/auth/logout` | Yes | Revoke only current access JWT |
| GET | `/auth/me` | Yes | Current user, excluding password hash |
| PUT | `/auth/me` | Yes | Replace editable username |
| PATCH | `/auth/username` | Yes | Change username |
| PATCH | `/auth/password` | Yes | Change password, invalidate all previous JWTs |
| DELETE | `/auth/me` | Yes | Delete own account/profile/owned perfumes |
| GET | `/profile` | Yes | View own profile |
| POST | `/profile` | Yes | Create profile if absent (normally created during signup) |
| PUT | `/profile` | Yes | Replace two profile fields |
| PATCH | `/profile` | Yes | Partial profile update |
| DELETE | `/profile` | Yes | Delete own profile |

**Signup body** (password ≥ 8 characters, username 3–50 ASCII letters/numbers/underscores):

```json
{ "username": "new_student", "password": "CHOOSE_YOUR_OWN_SECRET" }
```

**Login body:** same fields. Successful login returns:

```json
{
  "access_token": "<signed-JWT>",
  "user": { "id": 7, "username": "new_student", "display_name": "new_student", "favorite_fragrance_family": "", "created_at": "..." }
}
```

**Change password:**

```http
PATCH /api/auth/password
Authorization: Bearer <access_token>
Content-Type: application/json

{ "current_password": "<current>", "new_password": "<new unique password>" }
```

Changing the password increments `users.token_version` so all previously issued JWTs become unusable. Logout inserts the current token `jti` into `revoked_tokens`, leaving other device tokens active. Both use backend checks: deleting a token only in frontend is not treated as revocation.

### Personal perfume CRUD — JWT required

| Method | URL | Purpose |
|---|---|---|
| GET | `/perfumes` | User-owned perfumes, filtered/ordered/paginated |
| POST | `/perfumes` | Create own perfume (private by default) |
| GET | `/perfumes/{id}` | Get own perfume (403 if someone else's) |
| PUT | `/perfumes/{id}` | Full replacement of editable fields |
| PATCH | `/perfumes/{id}` | Partial update |
| DELETE | `/perfumes/{id}` | Delete own perfume and its offers |
| GET | `/perfumes/{id}/offers` | Offers for own perfume, includes store names |
| GET | `/perfumes/{id}/cheapest?volume_ml=100` | Lowest available offer for exact bottle size |

**POST `/perfumes` example:**

```json
{
  "brand": "Frederic Malle",
  "name": "Musc Ravageur",
  "concentration": "EDP",
  "volume_ml": 100,
  "remaining_ml": 90,
  "status": "owned",
  "top_notes": "", "heart_notes": "", "base_notes": "",
  "fragrance_family": "Oriental",
  "is_public": false
}
```

Required: `brand`, `name`, `status`. `volume_ml` must be a positive integer if specified. `remaining_ml` only permitted when `status=owned`, must be 0 ≤ remaining ≤ volume. Optional text fields may be `null`. `is_public` is boolean, default `false`. `PUT` requires complete editable content; `PATCH` accepts only changed fields (e.g. `{ "is_public": true }`). Internal `owner_id` cannot be supplied or changed by the client.

Personal GET `/perfumes` and `/catalog` return paginated objects, **not bare JSON arrays**.

### Retailers — public read, creator-only write

| Method | URL | JWT? | Purpose |
|---|---|---|---|
| POST | `/retailers` | Yes | Add store; `created_by` set from JWT |
| PUT | `/retailers/{id}` | Yes | Replace store (creator only) |
| PATCH | `/retailers/{id}` | Yes | Partial store update (creator only) |
| DELETE | `/retailers/{id}` | Yes | Delete store if no linked offers (creator only) |

```json
{ "name": "My Test Store", "website_url": "https://example.com" }
```

Store names must be unique; URLs must start with http:// or https:// and must not contain embedded credentials. Shared/seeded stores with `created_by=null` are intentionally read-only to regular users. Delete a store's offers first or DB foreign-key RESTRICT returns 409.

### Price offers — JWT and perfume ownership required

| Method | URL | Purpose |
|---|---|---|
| GET | `/price-offers` | Current user's offers, optionally `?perfume_id=N` |
| POST | `/price-offers` | Create offer for own perfume |
| GET | `/price-offers/{id}` | Read offer for own perfume |
| PUT | `/price-offers/{id}` | Full edit of own offer |
| PATCH | `/price-offers/{id}` | Partial edit of own offer |
| DELETE | `/price-offers/{id}` | Delete own offer |

```json
{
  "perfume_id": 7,
  "retailer_id": 1,
  "volume_ml": 100,
  "price_kzt": "168000.00",
  "product_url": "https://example.com/product",
  "is_available": true
}
```

`perfume_id`, `retailer_id` and `volume_ml` are positive integers. `price_kzt` must be positive, finite, ≤ 9,999,999,999.99, with ≤ 2 decimal places. `is_available` is a boolean. Unique `(perfume_id, retailer_id, volume_ml)` prevents duplicates (409). `checked_at` refreshes on PUT/PATCH. **No price scraper is used**; costs are manually provided by authorized users or sample seed data.

## 3. How frontend uses the API

- React Router `/` & `/catalog/:id` are guest-accessible. `/perfumes`, `/perfumes/:id/offers`, `/stores`, `/profile` require a valid login.
- `frontend/src/api/client.js` centralizes network access, errors and bearer tokens. Domain APIs are split into `authService`, `catalogService`, `perfumeService`, `retailerService` and `offerService`, independent of UI components.
- Loading, form submission, success, empty results and errors have visible UI states. Invalid/expired/revoked token returns `401` and clears the session.
- URL `?search=…&brand=…&volume_ml=…&sort=…&page=…` is the source of truth in both Explore and My Collection; reload retains the same route and filters.

## 4. Permissions / IDOR protection example

User A creates a perfume; User B logs in with a valid different JWT and attempts:

```http
DELETE /api/perfumes/{user_A_perfume_id}
Authorization: Bearer <user_B_token>
```

Server checks verified token's `sub` against `postgres_sabog_table.owner_id` and returns `403 Forbidden`. A valid JWT **does not** imply permission to change another user's objects. Passing a different `user_id` in JSON will not change the identity (such fields are rejected).

## 5. Error handling and sample tests

| Scenario | Expected |
|---|---|
| Catalog query `?search=definitely_no_match` | 200, `results: []` |
| `?page=0` or unsupported `sort` | 400 |
| GET unknown public item | 404 |
| POST own perfume without JWT | 401 |
| User B edits user A's perfume | 403 |
| Invalid `remaining_ml > volume_ml` | 400 |
| Duplicate retailer name or offer key | 409 |
| Logout then reuse old token | 401 |
| Password change then use earlier token | 401 |

**Postman:** import `postman/Perfume_Atlas_Endterm.postman_collection.json`. Runner creates random test accounts, saves IDs and JWTs as collection variables and cleans up created objects. No published demo passwords or credentials are required.
