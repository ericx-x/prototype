# Prototype Auth

![Python](https://img.shields.io/badge/python-3.14-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.162-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%2B-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/docker-compose-2496ED?logo=docker&logoColor=white)
![Status](https://img.shields.io/badge/status-prototype-orange)

A container-first authentication and user-management API with role-based access
control. Built with **FastAPI**, **SQLAlchemy 2**, **PostgreSQL** and **Alembic**.

The service exposes JSON endpoints for signing in, refreshing tokens, changing
passwords, and managing users. It is intentionally small and opinionated so it
can serve as a foundation for a larger RBAC system.

---

## Table of contents

- [What it does](#what-it-does)
- [Why it is useful](#why-it-is-useful)
- [Quick start](#quick-start)
- [Usage examples](#usage-examples)
- [API overview](#api-overview)
- [Roles and permissions](#roles-and-permissions)
- [Configuration](#configuration)
- [Project layout](#project-layout)
- [Database and migrations](#database-and-migrations)
- [Development](#development)
- [Troubleshooting](#troubleshooting)
- [Support](#support)
- [Contributing](#contributing)
- [Maintainer](#maintainer)
- [License](#license)

---

## What it does

`prototype-auth` is a REST API that manages users and issues JWTs:

- Users are stored in PostgreSQL with a unique, case-insensitive email.
- Passwords are hashed with **Argon2id** (via `pwdlib`); plaintext is never stored.
- Login returns a short-lived **access token** and a longer-lived **refresh token**.
- Access is governed by roles (`user`, `admin`) and per-endpoint rules.
- Administrators manage the user lifecycle; users can inspect and edit their own
  profile and rotate their own password.
- Schema changes are versioned with **Alembic** and applied automatically when
  the container starts.

## Why it is useful

| Capability | Detail |
| --- | --- |
| Secure defaults | Argon2id hashing, uniform 401s, no account enumeration through timing |
| Stateless auth | JWT access tokens (15 min) plus refresh tokens (7 days) |
| Instant revocation | `token_version` invalidates every token when a password changes |
| RBAC | `user` / `admin` roles enforced server-side, not from token claims |
| Case-insensitive identity | PostgreSQL `citext` email column with a unique index |
| Duplicate-safe | Email uniqueness guaranteed at the database level, races return `409` |
| Rate limiting | Per-IP windows on login, refresh and password change |
| Soft delete | Deactivated users stay in the table for auditing |
| Container-first | Non-root image, healthchecked database, hot reload via Compose watch |
| Self-documenting | OpenAPI/Swagger served at `/docs` |

## Quick start

### Prerequisites

- [Docker](https://docs.docker.com/get-docker/) with Compose v2
- `make` (optional, but all examples use it)

### Run it

```bash
git clone https://github.com/ericx-x/prototype.git
cd prototype

cp .env.example .env   # then edit secrets if you like
make dr                # docker compose up --build --watch
```

The API is available at <http://localhost:8000>, interactive docs at
<http://localhost:8000/docs>.

Create the bootstrap administrator from the values in `.env`:

```bash
make seed
```

Default credentials from `.env.example`:

```text
email:    admin@example.com
password: change-me-please
```

> Change `POSTGRES_PASSWORD`, `ADMIN_PASSWORD` and `SECRET_KEY` in `.env`
> before exposing this service to anything other than your machine.

Stop the stack with `make down` (the database volume is kept). Use
`docker compose down -v` only when you want to wipe all data.

## Usage examples

All examples assume `http://localhost:8000` and a shell with `jq`.

### Log in

```bash
TOKENS=$(curl -s -X POST http://localhost:8000/auth/login \
  -H 'content-type: application/json' \
  -d '{"email":"admin@example.com","password":"change-me-please"}')

ACCESS=$(echo "$TOKENS" | jq -r .access_token)
REFRESH=$(echo "$TOKENS" | jq -r .refresh_token)
```

The response contains `access_token`, `refresh_token`, `expires_in` (seconds)
and `refresh_expires_in` (seconds).

### Inspect the current user

```bash
curl -s http://localhost:8000/auth/me \
  -H "Authorization: Bearer $ACCESS" | jq
```

### Create a user (admin only)

```bash
curl -s -X POST http://localhost:8000/users \
  -H "Authorization: Bearer $ACCESS" \
  -H 'content-type: application/json' \
  -d '{"name":"Bob","email":"bob@example.com","password":"bobsecret123","role":"user"}' | jq
```

### List users (admin only)

```bash
curl -s "http://localhost:8000/users?limit=20&offset=0" \
  -H "Authorization: Bearer $ACCESS" | jq
```

### Refresh the access token

```bash
curl -s -X POST http://localhost:8000/auth/refresh \
  -H 'content-type: application/json' \
  -d "{\"refresh_token\":\"$REFRESH\"}" | jq
```

### Change your own password

```bash
curl -s -X PATCH http://localhost:8000/auth/password \
  -H "Authorization: Bearer $ACCESS" \
  -H 'content-type: application/json' \
  -d '{"current_password":"change-me-please","new_password":"a-new-secret"}' | jq
```

This returns a fresh token pair; every previously issued token is rejected.

### Update and deactivate a user (admin)

```bash
curl -s -X PATCH http://localhost:8000/users/<user-id> \
  -H "Authorization: Bearer $ACCESS" \
  -H 'content-type: application/json' \
  -d '{"is_active":false}' | jq

curl -s -X DELETE http://localhost:8000/users/<user-id> \
  -H "Authorization: Bearer $ACCESS" -o /dev/null -w '%{http_code}\n'
```

## API overview

| Method | Path | Access | Purpose |
| --- | --- | --- | --- |
| `POST` | `/auth/login` | Public | Exchange email/password for a token pair |
| `POST` | `/auth/refresh` | Public | Exchange a refresh token for a new token pair |
| `GET` | `/auth/me` | Authenticated | Return the current user |
| `PATCH` | `/auth/password` | Authenticated | Change own password, rotate tokens |
| `POST` | `/users` | Admin | Create a user |
| `GET` | `/users` | Admin | List users (`limit`, `offset`) |
| `GET` | `/users/{user_id}` | Admin or self | Read a user |
| `PATCH` | `/users/{user_id}` | Admin or self | Update a user |
| `DELETE` | `/users/{user_id}` | Admin | Soft-delete a user (never self) |

Authenticated requests use `Authorization: Bearer <access_token>`.
The full request/response schema is generated from the code and served at
`/docs` (Swagger UI) and `/openapi.json`.

## Roles and permissions

- **`user`** — can read and update their own profile, and change their own
  password. Cannot list users, create users, delete users, or change roles.
- **`admin`** — full user management. Admins cannot change their own role or
  activation status, which prevents locking the last administrator out.

Role checks always use the role stored in PostgreSQL, never the `role` claim in
the token, so a role change takes effect on the next request.

## Configuration

Configuration is read from environment variables, loaded from `.env` by
Compose. Copy `.env.example` to `.env` to get started.

| Variable | Default | Description |
| --- | --- | --- |
| `SERVER_PORT` | `8000` | Host port published for the API |
| `POSTGRES_USER` | `root` | Database user |
| `POSTGRES_PASSWORD` | `postgres` | Database password |
| `POSTGRES_DB` | `postgres` | Database name |
| `ADMIN_NAME` | `Admin` | Name used by `make seed` |
| `ADMIN_EMAIL` | `admin@example.com` | Email used by `make seed` |
| `ADMIN_PASSWORD` | `change-me-please` | Password used by `make seed` |
| `SECRET_KEY` | `dev-insecure-change-me` | JWT signing key — override in any real deployment |
| `JWT_ALGORITHM` | `HS256` | JWT signing algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `15` | Access token lifetime |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | Refresh token lifetime |
| `LOGIN_RATE_LIMIT` | `10` | Attempts allowed per client IP per window |
| `LOGIN_RATE_WINDOW_SECONDS` | `60` | Rate-limit window length |

`.env` is git-ignored. Never commit real secrets.

## Project layout

```text
.
├── main.py                  # FastAPI app, lifespan, router wiring
├── compose.yaml             # app + postgres, watch mode, named volume
├── Dockerfile               # python:3.14-slim, uv, non-root user
├── docker/entrypoint.sh     # runs migrations, then starts the server
├── alembic.ini
├── migrations/              # versioned schema migrations
├── scripts/seed_admin.py    # idempotent bootstrap admin
├── src/
│   ├── core/                # config, JWT/password security, deps, rate limiting
│   ├── db/                  # engine and session factory
│   ├── models/              # SQLAlchemy models
│   ├── schemas/             # Pydantic request/response models
│   ├── routes/              # auth and users routers
│   └── services/            # business logic
└── Makefile                 # developer shortcuts
```

### Make targets

| Target | Action |
| --- | --- |
| `make dr` | Build and run with Compose watch |
| `make down` | Stop containers, keep the database volume |
| `make db` | Build images |
| `make migrate` | Apply pending migrations |
| `make revision m="message"` | Autogenerate a migration |
| `make seed` | Create the bootstrap admin |
| `make e-app` / `make e-db` | Open a shell in a container |

## Database and migrations

The container entrypoint runs `alembic upgrade head` once before starting the
API, so a fresh `docker compose up --build` always produces the current schema.
The database lives in the named volume `pg-data`, mounted at `/db_data`
(`PGDATA=/db_data`).

Create a migration after changing a model:

```bash
make revision m="describe the change"
make migrate
```

Always review autogenerated migrations before committing them. `alembic check`
reports drift between the models and the database.

## Development

The supported workflow is Docker:

```bash
make dr        # hot reload via Compose watch
make e-app     # shell inside the container
```

Static checks use [ruff](https://docs.astral.sh/ruff/):

```bash
uv run ruff check .
uv run ruff format .
```

There is no automated test suite yet; endpoints were verified manually against
the running stack. Contributions adding tests are welcome.

## Troubleshooting

- **Port already in use** — change `SERVER_PORT` in `.env`.
- **Database is empty after `down`** — data lives in the `pg-data` volume; use
  `docker compose down -v` to reset it deliberately.
- **Login returns `429`** — the per-IP limiter is active; wait for the
  `Retry-After` seconds or raise `LOGIN_RATE_LIMIT`.
- **Tokens stop working after a password change** — expected: `token_version`
  invalidated all previously issued tokens. Log in again or use the pair
  returned by `PATCH /auth/password`.
- **Migrations fail on boot** — check `docker compose logs app`; a schema that
  was modified outside Alembic may need a manual baseline.

## Support

- API reference: <http://localhost:8000/docs> when the stack is running.
- Bug reports and questions: <https://github.com/ericx-x/prototype/issues>.

## Contributing

1. Create a branch for your change (for example `feat/…` or `fix/…`).
2. Keep commits small and use Conventional Commit messages.
3. Run `uv run ruff check .` and `uv run ruff format .` before opening a PR.
4. Add a migration with `make revision m="…"` for any model change.
5. Describe the change and how you verified it in the pull request.

## Maintainer

Maintained by [x_x](https://github.com/ericx-x).

