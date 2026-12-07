# Meeple Library

Meeple Library is a small fullstack application that manages asmodee's shared board game library. It lets a team browse the catalog, edit games, lend copies and see who borrowed what.

**Stack:** PostgreSQL, FastAPI, SQLAlchemy, Alembic, Vue 3, Tailwind CSS, nginx and Docker Compose.

---

## Quick start

Requirements: **Git and Docker** only.

```bash
git clone https://github.com/aviTD27/meeple-library.git
cd meeple-library
docker compose up --build
```

This single command starts the database, applies the migrations, starts the API, builds the frontend and serves it. No other setup step is needed.

| What | URL |
| --- | --- |
| Frontend | http://localhost:8080 |
| API (example: list of games) | http://localhost:8000/api/games |
| API health check | http://localhost:8000/api/health |
| API documentation (Swagger) | http://localhost:8000/docs |

## Import the seed file

```bash
docker compose exec backend python -m app.importer seed/library.txt
```

Expected report: **games 9 accepted and 5 rejected, loans 5 accepted and 4 rejected**, followed by each rejected record with the line where it starts and the reason. Running the import twice creates no duplicates.

## Run the tests

```bash
docker compose exec backend python -m pytest -v
```

The suite contains 25 tests. They run against a separate database, `meeple_test`, which is created automatically on the first run, so they never touch the application data.

---

## Data persistence and reset

| Action | Command | Effect |
| --- | --- | --- |
| Stop the stack | `docker compose down` | Containers are removed, **data is kept** |
| Full reset | `docker compose down -v` | Containers **and data** are removed |
| SQL console | `docker compose exec db psql -U meeple` | Opens PostgreSQL inside its container |

- Data is stored in the Docker named volume **`pgdata`**, outside the database container. It survives restarts and rebuilds.
- The database port is not published on the host. Only the backend needs it, through Docker's internal network (`db:5432`). This also avoids conflicts with a PostgreSQL already installed on the machine.
- The schema is never created by hand: the backend runs `alembic upgrade head` every time it starts.

**Compared with Java Spring Boot**, which is the stack I work with: the named volume plays the role of the persistent storage behind a Spring Boot datasource; `DATABASE_URL` replaces `spring.datasource.url`, `username` and `password`; and running Alembic on startup is the same idea as Spring Boot applying Liquibase changelogs when the application starts.

## Configuration

All settings come from environment variables. A `.env` file at the project root can override them. It is never committed: it is listed in both `.gitignore` and `.dockerignore`.

| Variable | Default (local development) | Used by |
| --- | --- | --- |
| `POSTGRES_USER` | `meeple` | database, backend |
| `POSTGRES_PASSWORD` | `meeple` | database, backend |
| `POSTGRES_DB` | `meeple` | database, backend |

- `docker-compose.yml` reads these variables with defaults (`${POSTGRES_PASSWORD:-meeple}`), so the stack starts with one command right after cloning.
- Compose builds `DATABASE_URL` from the same variables, and the backend reads it through a typed `Settings` class (`pydantic-settings`).
- The defaults are local development credentials for a database that is not exposed. Real credentials belong in `.env` or a secrets manager, never in the repository.
- PostgreSQL applies these values only when its volume is first created. After changing them, run `docker compose down -v`.

**Compared with Spring Boot:** the `Settings` class works like a `@ConfigurationProperties` class, and `${VAR:-default}` works like `${DB_PASSWORD:dev}` in `application.properties`.

## Migrations

| Revision | Content |
| --- | --- |
| `0001` | `game` and `loan` tables, with every rule from Part 2 as a named CHECK constraint |
| `0002` | CR-1: `member` table, `loan.member_id`, and the backfill that links existing loans |

```bash
docker compose exec backend alembic downgrade -1   # roll back CR-1
docker compose exec backend alembic upgrade head   # apply it again
```

Each revision has an `upgrade()` and a `downgrade()`. I compared Alembic revisions with Liquibase changesets, which I used before: one versioned change per file, a table that records what was applied (`alembic_version`, like `DATABASECHANGELOG`), and a rollback for each change.

---

## API overview

| Method and path | Purpose | Success |
| --- | --- | --- |
| `GET /api/games?q=&category=&players=&available=&page=&page_size=` | List games with filters and pagination, sorted by title | 200 `{items, total, page, page_size}` |
| `GET /api/games/{id}` | One game, with `copies_available` and its active loans | 200 |
| `PATCH /api/games/{id}` | Partial update of the editable fields | 200 |
| `POST /api/games/{id}/loans` | Lend a copy: `{borrower_name, due_at?}` or `{member_id, due_at?}` | 201 |
| `POST /api/loans/{id}/return` | Return a loan | 200 |
| `GET /api/health` | Health check | 200 |

Filters: `q` searches the title without case sensitivity, `players=3` keeps games that 3 people can play, and `available=true` keeps games with at least one free copy.

**One error format for every refused request:**

```json
{
  "code": "copies_below_active_loans",
  "message": "2 copies are on loan, so copies owned cannot go below 2.",
  "errors": [{ "field": "copies_owned", "message": "2 copies are on loan, so copies owned cannot go below 2." }]
}
```

`errors[].field` tells the frontend which input to show the message under. `errors` is empty when the problem is not tied to a field.

| Situation | Status | `code` |
| --- | --- | --- |
| Invalid input, SKU change, due date rules | 422 | `validation_error` |
| Game or loan not found | 404 | `not_found` |
| No copy available | 409 | `no_copy_available` |
| Copies owned below active loans | 409 | `copies_below_active_loans` |
| Loan already returned | 409 | `loan_already_returned` |

**Compared with Spring Boot:** routers play the role of `@RestController` classes, services the role of `@Service` classes, and the error handlers the role of a `@ControllerAdvice`. A 422 means the request itself is invalid; a 409 means the request is valid but the current data does not allow it.

## Project structure

```
backend/
  app/
    main.py            application, routers and error handlers
    config.py          typed settings from environment variables
    db.py              engine, session factory, get_db
    models.py          Game, Member, Loan
    schemas.py         request and response models, validation rules
    errors.py          ApiError and the shared JSON error format
    clock.py           "today" in one place, frozen in tests
    services/          business rules (games, loans, members)
    routers/           thin HTTP layer
    importer/          seed parser (no database) and loader with report
  alembic/versions/    0001 initial schema, 0002 members (CR-1)
  tests/
frontend/
  src/api/             typed API client
  src/views/           CatalogView, GameDetailView
  nginx.conf           serves the build and forwards /api to the backend
seed/library.txt
docker-compose.yml
```

The layers follow the structure I know from Spring Boot:

| This project | Spring Boot equivalent |
| --- | --- |
| `routers/` | `@RestController` |
| `services/` | `@Service` |
| `schemas.py` | DTOs with Bean Validation |
| `models.py` | `@Entity` classes (JPA) |
| `db.py` | `DataSource`, `EntityManager` |
| `config.py` | `@ConfigurationProperties` |
| `alembic/versions/` | Liquibase changelogs |
| `tests/` with pytest fixtures | JUnit with `@BeforeEach` and MockMvc |

---

## Tool choices

The brief required FastAPI, Alembic, Vue 3, Tailwind CSS and Docker. I chose every other tool.

| Tool | Role in the project | Why I chose it over the alternatives |
| --- | --- | --- |
| FastAPI | HTTP API | Required by the brief. It validates requests through Pydantic and generates the OpenAPI documentation. |
| Alembic | Schema migrations | Required by the brief. I write migrations by hand because autogenerate does not detect CHECK constraints or data migrations. It maps closely to Liquibase, which I have used before. |
| Vue 3 + TypeScript | Frontend | Vue is required. I added TypeScript to catch payload mismatches with the API at build time. |
| Tailwind CSS v4 (`@tailwindcss/vite`) | Styling | Required by the brief. I already used Tailwind for my personal portfolio. Version 4 needs no config file. |
| Docker Compose | Runtime | Required by the brief. I already used Docker Compose in a previous project. One command starts the three services in order, with a healthcheck on the database. |
| PostgreSQL 16 (`postgres:16-alpine`) | Database | Row locks (`SELECT ... FOR UPDATE`) for safe lending, CHECK constraints, `DISTINCT ON` for the CR-1 backfill, and transactional DDL so a failed migration is fully rolled back. SQLite has no row level locks and MySQL has no transactional DDL. |
| `python:3.12-slim` | Backend base image | Small official image with a current stable Python. |
| Uvicorn | ASGI server | Standard server for FastAPI. One process is enough here. |
| SQLAlchemy 2 (sync ORM) | Data access | Built by the authors of Alembic, with typed `Mapped[...]` models close to JPA entities. Sync code is simpler to read and test, and FastAPI runs sync routes in a thread pool. |
| psycopg 3 (`psycopg[binary]`) | PostgreSQL driver | Maintained driver supported by SQLAlchemy 2, the equivalent of the PostgreSQL JDBC driver. |
| Pydantic v2 | Validation and DTOs | Ships with FastAPI. The same `GameCreate` schema validates API input and imported records, so the rules live in one place. |
| pydantic-settings (with python-dotenv) | Configuration | One typed `Settings` class reads environment variables and an optional `.env` file. A wrong value stops the application at startup instead of failing later. |
| pytest + httpx | Tests | Fixtures keep the setup short (test database, clean tables, frozen date). httpx is required by FastAPI's `TestClient`. |
| pip + pinned `requirements.txt` | Python dependencies | Simplest option for a reviewer, with exact versions, like fixed versions in a `pom.xml`. |
| `node:26-alpine` | Frontend build image | Current LTS Node, used only in the build stage. |
| Vite (scaffolded with `create-vue`) | Frontend build and dev server | Official Vue tooling, with a dev proxy for `/api`. `vue-tsc` type checks the code during the build. |
| Vue Router 5 | Routing | Filters and the page number live in the URL, so a filtered view survives a reload and can be shared. |
| Native `fetch` | HTTP client | A small `api/client.ts` is enough, so there is no need for axios. |
| No state library (no Pinia) | State | All state is server state loaded per page. A store would add code without value. |
| `nginx:alpine` | Serves the built frontend | Serves the static files and forwards `/api` to the backend, so the browser sees one origin and there is no CORS. |

## How I approached a new stack in 4 hours

My daily stack is Java Spring Boot and React. To work fast and still understand every file, I compared each Python and Vue concept with its Spring Boot or React equivalent before writing it:

| Here | What I compared it with |
| --- | --- |
| FastAPI router with `Depends(get_db)` | `@RestController` with constructor injection |
| Pydantic model with `Field(...)` and validators | DTO with Bean Validation (`@NotBlank`, `@Size`, `@Min`) |
| SQLAlchemy model with `Mapped[...]` | JPA `@Entity` |
| Session (`db.add`, `db.get`) | `EntityManager` / `JpaRepository` |
| Alembic revision | Liquibase changeset |
| `pydantic-settings` | `@ConfigurationProperties` |
| pytest fixture | JUnit `@BeforeEach` and Spring test context |
| `requirements.txt` | `pom.xml` dependencies |
| Vue `ref`, `computed`, `watch` | React `useState`, `useMemo`, `useEffect` |
| `useRoute().query` | React Router `useSearchParams` |

---

## Assumptions

- The rule "due date in the future and at most 60 days ahead" applies to **new** loans. Historical loans from the seed file are imported as they are.
- The borrow date of a new loan is the **server's today**. Clients cannot backdate a loan.
- "Today" and "overdue" use the `Europe/Paris` time zone, since the library is used in Paris.
- If a SKU appears twice in the seed file, the later record is rejected, even if the first one was invalid.
- An imported loan identical to an existing one (same game, same borrower ignoring case, same borrow date) is treated as already imported.
- A loan record without a `returned` key is treated as active.
- CR-1 keeps `loan.borrower_name` as the name typed when borrowing. This makes the rollback lossless and keeps v1 clients working. In responses, `borrower_name` is that typed name and the new `member` field gives the canonical member.

## Design decisions and trade-offs

- **Rules enforced twice:** Pydantic returns a clear error per field, and PostgreSQL CHECK constraints guarantee the data even if a bug skips the API.
- **`copies_available` is computed**, never stored, so it can never drift from the real loans.
- **Category is a `varchar` with a CHECK constraint**, not a native enum, so adding a category later is a one line migration.
- **Row lock when lending and when changing `copies_owned`,** which prevents two loans on the last copy.
- **Seed import:** each record runs in its own savepoint, so one bad record never blocks the others. Games are upserted by SKU, so the import can run twice safely.
- **CR-1 follows the expand and contract approach:** this release adds the new structure and keeps the old column. Dropping `borrower_name` would be a later migration, once no v1 client remains.
- **Test dependencies are installed in the backend image** so the tests run with one command. A production image would leave them out.
- **Development workflow:** one branch per phase (Docker setup, database and import, API and tests, frontend, CR-1, documentation), each merged into `main` through a pull request with a merge commit, so the history shows every phase. Commit messages describe one change each. The `v1` tag marks the version before CR-1.

## What I skipped and would do with more time

- Stretch goals: create games, a loans view (active, overdue, returned), and borrower name suggestions from members.
- Frontend tests (Vitest for the API client, Playwright for the lend flow).
- An automated concurrency test with two parallel lend requests on the last copy.
- Declaring the 404 and 409 responses in the OpenAPI schema (Swagger shows them as "Undocumented").
- The "contract" migration that drops `loan.borrower_name`.
- A production backend image without development dependencies, running as a non root user.
- Resolving the `httpx` deprecation warning from Starlette's test client.
- Unknown routes (for example `/api` alone) still return FastAPI's default `{"detail": ...}` body. A handler for `HTTPException` would give them the same error format as the rest of the API.

## Tests: what I covered and what I left out

**Covered (25 tests):**
- **Parser** (no database): keys without case sensitivity, trimmed values, a title containing a colon, comments, and the `players` and `playtime` formats.
- **Import:** exact report counts and reasons, and no duplicates on a second run.
- **API:** filters, pagination, detail, the overdue flag, 404, title trimming, SKU change refused, min and max players, copies below active loans, default and invalid due dates, no free copy, and returning a loan twice.
- **CR-1:** a v1 payload still works and joins the existing member, and a **migration test** that starts from schema 0001 with v1 data, upgrades (members, earliest spelling, every loan linked), rolls back (all names intact) and upgrades again.

**Left out:** frontend tests, a real concurrency test, and load and security tests.

---

## Written questions

**1. Two people click Borrow on the last copy at the same moment.**

When someone lends a copy, the API opens one transaction and first locks the game row with `SELECT ... FOR UPDATE`. If a second person clicks Borrow at the same moment, their request waits until the first one is finished. Then it counts the active loans again, sees that no copy is left, and gets a 409 `no_copy_available` error instead of creating a second loan. The lock is held by PostgreSQL and not by the Python code, so it still works if several API instances run at the same time. With more time, I would add a test that sends two requests in parallel to prove it.

**2. Shipping CR-1 while the API keeps serving requests.**

I would split CR-1 into several small releases. First, add the `member` table and a nullable `member_id` column, and deploy code that writes both `member_id` and `borrower_name`, so the old and the new code can run side by side. Then fill `member_id` for the old loans in small batches, and make the column NOT NULL once every loan is linked. After that, release the code that reads only from members. Last, when no v1 client uses `borrower_name` anymore, drop that column in a separate migration. In this project, migration 0002 does the first steps at once because the data is small.

**3. How the frontend knows the API URL.**

The frontend never has the full API address in its code. It always calls the relative path `/api`. When I run it with `npm run dev`, the Vite proxy sends `/api` to the backend on port 8000. In Docker, nginx serves the built files and forwards `/api` to the backend container. This matters because Vite writes environment values into the JavaScript at build time, so a full URL would be frozen in the static files and I would have to rebuild to change it. A relative path avoids that, and it also avoids CORS because the browser only talks to one origin.

---

## How I used AI

**Tool:** Claude, as a planning partner and a step by step guide.

**1. Plan first, code second.** Before writing any code, I asked the AI for a full plan of the challenge: what each part of the brief means, which files to create, in which order, and how the work is scored.

**2. I checked the plan against my own understanding.** I went through the brief part by part and asked the AI to explain each one until I understood what it asked and why. I compared each layer with Java Spring Boot and React, as described in the section above. The AI also corrected me when I mapped something wrongly: I first thought `schemas.py` was the repository layer, while it is the DTO and validation layer.

**3. I merged the AI's plan with my own decisions.** The configuration, the migrations, the API design and the project structure come from that merged plan:
- I chose to do a practice run on a separate project first, then to rebuild this repository from scratch;
- I asked for every step to come with its purpose and its Spring Boot equivalent, and when instructions came without explanations, I asked to restart step by step;
- I added my own assumptions (time zone, duplicate SKUs, historical loans) and chose the non required tools;
- I organised the work as one branch and one pull request per phase, with small commits.

**4. I verified every step myself:** Swagger calls with valid and invalid input, the import report, the data in PostgreSQL (`psql`), the test suite, and the CR-1 upgrade and rollback on existing data.

**Where I corrected or questioned the AI:**
- **Database port:** the first setup used port 5432, which failed with "password authentication failed". I checked my machine and found two local PostgreSQL services on that port. In the final Compose file, the database port is not published at all.
- **The build approach:** the AI suggested building only once directly in this repository. I chose a practice run first, then a clean rebuild, so I understood every file before committing it.
- **Explanations, not just commands:** when I received commands without reasons, I asked for each step again with what it does, why, and the Spring Boot equivalent.
- **Checking claims:** the AI said the README was ready before it had actually created it. I asked for it and reviewed it before using it.
- **Credentials:** the first Compose file had the database password written directly in it. I asked for credentials to come from environment variables, read in the backend through `pydantic-settings`, with a `.env` file that is never committed.
- **Repository hygiene:** I noticed a `.github` folder created by a VS Code extension (telemetry scripts) and kept it out of the repository with `.gitignore`.

**What I learned by checking the real state instead of trusting a log line:**
- Migration 0002 first "ran successfully" while it was still the empty generated template. I found it by querying the database (`member` did not exist), reset the recorded version with `alembic stamp 0001`, then applied the real migration.
- After the migration, the application failed to start because `models.py` was still the v1 version. Migrations do not use the ORM models, so a migration can succeed while the application code is out of date.
- After a rebuild, a container was still running an older image. `docker compose ps` showed it, and `--force-recreate` fixed it.

## Time spent

About 4 hours for this repository, built from scratch and committed phase by phase. Before that, I did a guided practice run on a separate project to learn FastAPI, Alembic and Vue.