# Room Booking API

[!\[CI](https://github.com/Bounsert/room-booking-api/actions/workflows/ci.yml/badge.svg)](https://github.com/OWNER/REPO/actions/workflows/ci.yml)

REST API for booking meeting rooms in a coworking space.

**Python 3.12 · FastAPI · SQLAlchemy 2.0 · PostgreSQL · Alembic · JWT · pytest · mypy · Ruff · Docker · GitHub Actions**

Live demo: `https://YOUR-SERVICE.onrender.com/docs`

## Quick start

```bash
cp .env.example .env
docker compose up --build
docker compose exec api python -m app.scripts.create\_admin admin@example.com
```

API: http://localhost:8000 · Swagger UI: http://localhost:8000/docs

```bash
docker compose exec api pytest -v
docker compose exec api ruff check .
docker compose exec api ruff format --check .
docker compose exec api mypy
```

The database port is published on `127.0.0.1` only. Never publish it publicly.

## API overview

|Area|Endpoints|
|-|-|
|Auth|`POST /auth/register` · `POST /auth/login` · `POST /auth/refresh` · `POST /auth/logout` · `GET /auth/me`|
|Rooms|`GET /rooms` (filters: `min\_capacity`, `equipment`, `q`) · `GET /rooms/available?start=\&end=\&min\_capacity=` · `GET /rooms/{id}` · admin: `POST`, `PATCH`, `DELETE`|
|Bookings|`POST /bookings` · `GET /bookings` (filters: `room\_id`, `status`, `starts\_after`, `starts\_before`) · `GET /bookings/{id}` · `POST /bookings/{id}/cancel`|
|Ops|`GET /health` · `GET /health/ready`|

All routes live under `/api/v1`. List endpoints accept `limit` (1-100) and `offset` and return
`{"items": \[...], "total": N, "limit": N, "offset": N}`. Datetimes must include a timezone offset.

Every error has one shape:

```json
{"error": {"code": "conflict", "message": "The room is already booked for this time interval", "details": null}}
```

## Design decisions

**Overlap protection in the database.** `bookings` has
`EXCLUDE USING gist (room\_id WITH =, tstzrange(start\_time, end\_time, '\[)') WITH \&\&) WHERE (status = 'active')`.
A `SELECT` followed by an `INSERT` leaves a race window; the constraint is atomic. The service catches
`ExclusionViolation` and returns `409`. `tests/services/test\_booking\_concurrency.py` fires 8 parallel
bookings for the same slot and asserts exactly one succeeds. Intervals are half-open, so 10:00-11:00 and
11:00-12:00 do not conflict. Cancelled bookings are ignored by the constraint, which frees the slot.

**Layers.** Routers handle HTTP, services hold business rules, models describe tables. Services do not import FastAPI.

**Authentication.**

* Passwords are hashed with argon2id.
* Access tokens are short-lived JWTs (15 min) with pinned algorithm and required `exp`/`sub`.
* Refresh tokens are random opaque strings stored as SHA-256 hashes, rotated on every use.
Presenting an already-used refresh token revokes the whole token family (theft detection).
Rotation is claimed with a conditional `UPDATE`, so concurrent use of one token cannot succeed twice.
* Wrong password and unknown email produce the same response, and a dummy hash is verified to even out timing.
* The role can never be set by the client; another user's booking returns `404`.

**Rate limiting.** A fixed-window counter per client IP on `register` (5/min), `login` (10/min) and `refresh` (30/min),
answering `429` with `Retry-After`. The counter lives in PostgreSQL (`INSERT ... ON CONFLICT DO UPDATE ... RETURNING`),
so it is atomic and shared across instances without extra infrastructure. At higher scale Redis would replace it.
Behind a reverse proxy set `FORWARDED\_ALLOW\_IPS` so the real client IP is used.

**Observability.** Each request gets an `X-Request-ID` (an incoming one is reused only if it matches a safe pattern).
Logs are JSON on stdout, include the request id on every line, and each request produces one summary line
(method, path, status, duration, client IP). Set `LOG\_JSON=false` for readable local logs.

**Tooling.** Ruff for lint and format, mypy for types, pytest against a real PostgreSQL with the real migrations.
CI runs lint, type check and tests, then builds the Docker image.

## Deployment

### Render (Blueprint)

1. Push the repository to GitHub.
2. In Render: New → Blueprint → select the repository. `render.yaml` provisions the web service and PostgreSQL
and generates `JWT\_SECRET`.
3. Migrations run on every container start (`alembic upgrade head`).
4. Create the first admin from the service shell: `python -m app.scripts.create\_admin you@example.com`.
5. Put the public URL into the "Live demo" line above.

### VPS with Docker Compose

1. Install Docker, clone the repository, create `.env` with strong unique secrets.
2. `docker compose -f docker-compose.prod.yml up -d --build`
3. Create the admin: `docker compose -f docker-compose.prod.yml exec api python -m app.scripts.create\_admin you@example.com`
4. Terminate HTTPS with a reverse proxy, e.g. Caddy:

```
api.example.com {
    reverse\_proxy 127.0.0.1:8000
}
```

## Roadmap

* Email-based account lockout and password reset
* Redis-backed rate limiting and caching
* Metrics endpoint (Prometheus) and tracing
* Recurring bookings and notifications

