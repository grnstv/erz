# Municipal Task Control Backend

Django 6 backend for assigning and controlling field work for municipal service teams: janitors, technicians, supervisors, and dispatchers.

## Architecture

- `apps.accounts` owns users and hashed API tokens.
- `apps.operations` owns the task domain: service areas, worker profiles, work orders, comments, attachments, and event audit.
- `apps.api` is the async REST boundary. Views are `async def`; database writes that need transactions are executed through synchronous service functions via `sync_to_async(thread_sensitive=True)`, matching Django's async guidance.
- Read logic is kept in selectors, write logic in services.

## Setup

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[asgi]"
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

For ASGI deployment:

```bash
uvicorn municipal_tasks.asgi:application --host 0.0.0.0 --port 8000
```

## REST Contract

All protected endpoints accept:

```http
Authorization: Bearer <api-token>
Content-Type: application/json
```

Core endpoints:

- `GET /api/v1/health/`
- `GET /api/v1/schema/`
- `POST /api/v1/auth/token/`
- `GET /api/v1/auth/me/`
- `GET|POST /api/v1/areas/`
- `GET|PATCH /api/v1/areas/{id}/`
- `GET|POST /api/v1/workers/`
- `GET|POST /api/v1/work-orders/`
- `GET|PATCH /api/v1/work-orders/{id}/`
- `POST /api/v1/work-orders/{id}/assign/`
- `POST /api/v1/work-orders/{id}/transition/`
- `GET|POST /api/v1/work-orders/{id}/comments/`
- `GET /api/v1/reports/summary/`

Example login:

```bash
curl -X POST http://localhost:8000/api/v1/auth/token/ \
  -H "Content-Type: application/json" \
  -d '{"username": "dispatcher", "password": "secret"}'
```

Example work order creation:

```bash
curl -X POST http://localhost:8000/api/v1/work-orders/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Clean entrance yard",
    "description": "Remove trash near building 12",
    "category": "cleaning",
    "priority": "normal",
    "area_id": "00000000-0000-0000-0000-000000000000",
    "due_at": "2026-06-25T09:00:00+03:00"
  }'
```

## Tests

```bash
python manage.py test
```

