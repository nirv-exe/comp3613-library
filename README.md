
# StackRoom — COMP 3613 Library Workshops

A library workshop booking system developed by One in a Krillion for COMP 3613 Software Engineering II, built on [uwidcit/faststart](https://github.com/uwidcit/faststart) (`96ccfce`).

FastStart provides the SSR shell, JWT cookie auth, SQLModel, `manage.py`, and Render/Docker wiring. The library scenario adds domain models/services for rooms, workshop bookings, same-slot conflict resolution, and a JSON API under `/api` (see `/docs`).

## Features

- Role-based access for lecturers, coordinators and administrators.
- Workshop booking submission, approval, rejection and cancellation.
- Room capacity enforcement and booking validation.
- First-Come-First-Served conflict resolution and authorised Larger-Cohort Overrides with mandatory justification, implemented using the Strategy design pattern.
- Booking confirmations and conflict decision history.
- Administrator room and capacity management.
- Role-specific dashboards and responsive user interfaces.

## Quick start

```text
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
# Only copy if .env does not already exist
cp .env.example .env   # Windows: Copy-Item .env.example .env
python manage.py init --no-drop
python manage.py run
```

Before initialising the database, ensure `.env` is configured for local development with the appropriate `DATABASE_URI`, `SECRET_KEY`, `ENV`, `APP_PORT`, and `CONFIG_PASSWORD` values. The defaults are provided in `.env.example`. Replace the example secret key and leave `CONFIG_PASSWORD` empty to disable the operations console.

Do not overwrite an existing `.env` file or commit it to the repository.

Use `python manage.py init --no-drop` to initialise the database without dropping existing tables. Running `python manage.py init` without `--no-drop` can delete existing records and should only be used when intentionally resetting a disposable local database.

Open http://127.0.0.1:5000 — SSR auth shell; scenario JSON under `/api` and OpenAPI at `/docs`.

## Development seed data

The local development seed creates demo users, rooms, and a sample booking.

These demo users are not created in production and must never be used as production accounts. Public registration creates regular users only; it does not grant administrator or coordinator roles.

| Role | Email | Password |
| --- | --- | --- |
| Lecturer | lecturer1@example.com | lect-dev |
| Lecturer | lecturer2@example.com | lect-dev |
| Coordinator | coord@example.com | coord-dev |
| Administrator | admin@example.com | admin-dev |

JSON login: `POST /api/auth/login` with `{"email":"lecturer1@example.com","password":"lect-dev"}`. The response includes a bearer access token; send it as `Authorization: Bearer <access_token>` when creating, cancelling, or overriding bookings. The API derives the caller's identity from the signed token, not from a user ID supplied by the client.

## Administrator room management

Log in as an administrator using `POST /api/auth/login`. Send the returned access token as `Authorization: Bearer <access_token>` for:

- `GET /api/admin/rooms` — list room configurations and effective capacities.
- `GET /api/admin/rooms/{room_id}` — view one room.
- `PATCH /api/admin/rooms/{room_id}` — update a room name and/or capacity.

Capacity must be a positive integer. Set it to `null` to use the default capacity of 30. The public `GET /api/rooms` endpoint remains available for room browsing.

## Student brief

See [`ASSIGNMENT.md`](ASSIGNMENT.md) and [`docs/ACCEPTANCE.md`](docs/ACCEPTANCE.md).

## Tests

```bash
python -m pytest tests -q
```

## Test coverage

Install `pytest-cov` and generate a coverage report:

```bash
python -m pip install pytest-cov
python -m pytest tests --cov=app --cov-report=term-missing -q
```

To generate an HTML coverage report:

```bash
python -m pytest tests --cov=app --cov-report=html -q
```

Open `htmlcov/index.html` to view the report.


## Postman testing

The inherited FastStarter Postman collection is available in `postman/FastStarter.postman_collection.json`.

Start the application locally and use `http://127.0.0.1:5000` as the base URL. Refer to `/docs` for library API endpoints and request schemas.

Authenticate using the local demo accounts and include the returned bearer token when accessing protected endpoints.

Test booking submission, validation, capacity restrictions, conflict resolution, coordinator overrides, approval, rejection, cancellation and confirmation handling.

Use a disposable local database when testing operations that modify records.

## Deployment

The application is deployed on Render using PostgreSQL. Deployment configuration is provided in `render.yaml`.

- Application: https://library-0jf2.onrender.com/
- API documentation: https://library-0jf2.onrender.com/docs
- Health check: https://library-0jf2.onrender.com/health
