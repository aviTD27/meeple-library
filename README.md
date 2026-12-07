# Meeple Library

A small fullstack app to manage asmodee's shared board game library: browse the catalog, edit games, lend copies and track who borrowed what.

Stack: PostgreSQL · FastAPI · SQLAlchemy · Alembic · Vue 3 · Tailwind CSS · nginx · Docker Compose.

## Quick start

Requirements: Git and Docker only.

```bash
git clone https://github.com/aviTD27/meeple-library.git
cd meeple-library
docker compose up --build
```

| What | URL |
| --- | --- |
| Frontend | http://localhost:8080 |
| API | http://localhost:8000/api |
| API documentation (Swagger) | http://localhost:8000/docs |

The backend applies the database migrations automatically when it starts.

## Import the seed file

```bash
docker compose exec backend python -m app.importer seed/library.txt
```

Expected report: games 9 accepted / 5 rejected, loans 5 accepted / 4 rejected, then each rejected record with its line and reason. Running it twice creates no duplicates.

## Run the tests

```bash
docker compose exec backend python -m pytest -v
```

The tests use a separate database (`meeple_test`), created automatically.

## Data persistence and reset

- Data lives in the Docker volume `pgdata`.
- `docker compose down` keeps the data; `docker compose down -v` deletes it.
- SQL console: `docker compose exec db psql -U meeple`

## Configuration

Database credentials come from environment variables, with local development defaults (`meeple` / `meeple` / `meeple`). A `.env` file at the project root (never committed) can override `POSTGRES_USER`, `POSTGRES_PASSWORD` and `POSTGRES_DB`. PostgreSQL applies them only when its volume is first created, so run `docker compose down -v` after changing them.