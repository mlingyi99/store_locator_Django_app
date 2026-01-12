# Store Locator Service (Django + DRF)

Production-ready Store Locator API with public search and authenticated admin management.

## Stack
- Django 4.2 + Django REST Framework
- PostgreSQL (recommended; uses `psycopg`), SQLite for quick local dev
- JWT (access/refresh) + RBAC
- geopy for distance
- Redis (optional) or in-memory cache
- CSV processing: Python built-in `csv` module

## Setup
1. Create a virtualenv and install deps:
   ```bash
   pip install -r requirements.txt
   ```
2. Configure environment variables:
   ```bash
   copy .env.example .env
   ```
3. Run migrations:
   ```bash
   python manage.py makemigrations
   python manage.py migrate
   ```
4. Seed roles and permissions:
   ```bash
   python manage.py seed_roles
   ```
5. Seed demo users (admin/marketer/viewer):
   ```bash
   python manage.py seed_users
   ```
   Default password: `TestPassword123!`
6. Create a superuser (optional for Django admin):
   ```bash
   python manage.py createsuperuser
   ```
7. Start server:
   ```bash
   python manage.py runserver
   ```

## Environment
See `.env.example`. Postgres is recommended. SQLite will be used if DB settings are not provided.

## Authentication Flow
- `POST /api/auth/login` -> access + refresh tokens
- `POST /api/auth/refresh` -> new access token
- `POST /api/auth/logout` -> revoke refresh token

Tokens are JWT (HS256). Access tokens expire in 15 minutes, refresh tokens in 7 days.

## RBAC
Roles are seeded by `python manage.py seed_roles`:
- admin: full access
- marketer: manage stores + import
- viewer: read-only stores

Permissions are stored in `roles`, `permissions`, and `role_permissions` tables.

## Public Search
`POST /api/stores/search`
- Inputs (one of):
  - `address`: full address string
  - `postal_code`: ZIP
  - `latitude` + `longitude`
- Query params (or JSON body):
  - `radius_miles` (default 10, max 100)
  - `services[]` (AND)
  - `store_types[]` (OR)
  - `open_now` (true/false)

Response includes store details, `distance_miles`, `is_open_now`, and metadata.

## API Docs
- OpenAPI schema: `GET /api/schema/`
- Swagger UI: `GET /api/docs/`

## Admin Store APIs (Authenticated)
- `POST /api/admin/stores` (create)
- `GET /api/admin/stores` (list, pagination via `page`, `page_size`)
- `GET /api/admin/stores/{store_id}`
- `PATCH /api/admin/stores/{store_id}` (limited fields)
- `DELETE /api/admin/stores/{store_id}` (soft delete -> status=inactive)

### PATCH Allowed Fields
- `name`, `phone`, `services`, `status`, `hours_*` (or nested `hours` object)

## CSV Import
`POST /api/admin/stores/import`
- Upload `file` (CSV)
- Validates headers/rows, upserts by `store_id`
- Transactional: any error rolls back

CLI import option:
```bash
python manage.py import_stores path/to/stores_50.csv
python manage.py import_stores path/to/stores_1000.csv
```

## Distance Calculation
Bounding box pre-filter + geopy `great_circle` (Haversine-style) for exact miles.

## Rate Limiting
Public search is limited to:
- 10 requests per minute per IP
- 100 requests per hour per IP

## Health Check
`GET /api/health`

## Testing
Run all tests:
```bash
python manage.py test
```

Generate coverage report:
```bash
coverage run manage.py test
coverage report -m
coverage html
```

## Database Schema (Summary)
- `stores`: core store fields + hours + geo
- `services`: service codes
- `store_services`: many-to-many between stores and services
- `users`: custom user (email login)
- `roles`, `permissions`, `role_permissions`: RBAC
- `refresh_tokens`: persisted refresh token hashes

## Architecture Overview
- Django + DRF app with two domains: `accounts` and `stores`
- Public search uses geocoding + bounding box filter + distance sort
- Admin APIs protected by JWT + RBAC
- Cache for geocoding (30 days) and optional search cache (10 min)

## Sample Response
Search (truncated):
```json
{
  "count": 1,
  "results": [
    {
      "store_id": "S0001",
      "name": "Boston Downtown Store",
      "distance_miles": 1.23,
      "is_open_now": true
    }
  ]
}
```

## Deployment
Not deployed yet. For production:
- Use PostgreSQL + Redis
- Set env vars from `.env.example`
- Run `python manage.py migrate` and `python manage.py import_stores`
- Serve via Gunicorn/uWSGI behind HTTPS

## Postman Demo Hints
Postman collection is included at `postman_collection.json`. Set variables:
- `base_url` (example: `http://127.0.0.1:8000`)
- `access_token`
- `refresh_token`

1. Login:
   ```http
   POST /api/auth/login
   {"email": "admin@test.com", "password": "TestPassword123!"}
   ```
2. Use access token as `Authorization: Bearer <token>` for admin endpoints.
3. Search example:
   ```http
   POST /api/stores/search?radius_miles=10&services=pharmacy&store_types=regular
   {"postal_code": "02114"}
   ```

## Notes
- `open_now` uses server-local time (no timezone data in dataset).
- Geocoding uses Nominatim by default and is cached for 30 days.

## CSV Column Order (Required)
See `project_description.pdf` for the exact header format.
