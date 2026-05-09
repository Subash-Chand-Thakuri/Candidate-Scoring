# Candidate Scoring and Review Dashboard

Take-home assignment solution for **TechKraft Inc.** (Full-Stack Engineer, Mid).

## Stack

- Backend: FastAPI + SQLAlchemy + SQLite + JWT auth
- Frontend: React + Vite
- Runtime: Docker Compose

## Run Locally (without Docker)

### Backend

```bash
cd backend
cp .env.example .env
uv sync
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend

```bash
cd frontend
cp .env.example .env
npm install
npm run dev -- --host 0.0.0.0 --port 5173
```

## Run with Docker Compose

```bash
cp .env.example .env
docker compose up --build
```

Services:

- Frontend: `http://localhost:5173`
- Backend: `http://localhost:8000`
- Backend docs: `http://localhost:8000/docs`
- DynamoDB Local container port mapping: `localhost:8001` -> container `8000`

## Default Admin

- Email: `admin@techkraft.local`
- Password: `admin123`

This user is auto-seeded on backend startup.

## API Endpoints

- `POST /auth/register` (role is hardcoded to `reviewer`)
- `POST /auth/login`
- `GET /candidates` (filters: `status`, `role_applied`, `skill`, `keyword`, `offset`, `limit`)
- `GET /candidates/{id}`
- `POST /candidates/{id}/scores`
- `POST /candidates/{id}/summary` (mock 2-second async delay)
- `PATCH /candidates/{id}/internal-notes` (admin only)
- `DELETE /candidates/{id}` (soft delete -> status archived + deleted_at)

## Example curl Commands

```bash
# Register reviewer
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"reviewer1@test.local","password":"reviewer123"}'
```

```bash
# Login admin
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@techkraft.local","password":"admin123"}'
```

```bash
# List candidates with filters and pagination
curl "http://localhost:8000/candidates?status=new&role_applied=Full%20Stack%20Engineer&keyword=alice&offset=0&limit=20" \
  -H "Authorization: Bearer <TOKEN>"
```

```bash
# Submit score
curl -X POST http://localhost:8000/candidates/1/scores \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"category":"technical","score":4,"note":"Strong fundamentals"}'
```

```bash
# Trigger AI summary generation
curl -X POST http://localhost:8000/candidates/1/summary \
  -H "Authorization: Bearer <TOKEN>"
```

## Testing

Run backend tests:

```bash
cd backend
uv run pytest -q
```

Included tests:

- API flow test (create candidate + fetch detail)
- Auth/RBAC test (reviewer cannot see another reviewer scores)

## Debugging Signal

Given snippet:

```python
def search_candidates(status: str, keyword: str, page: int, page_size: int):
    all_candidates = db.execute("SELECT * FROM candidates").fetchall()
    filtered = [c for c in all_candidates if c["status"] == status]
    offset = (page - 1) * page_size
    return filtered[offset : offset + page_size]
```

### Issue

Filtering and pagination are done in Python after loading the full table (`SELECT *`), causing full scans and large memory transfer.

### Why it matters at scale

With larger datasets this becomes slow, memory-heavy, and expensive. It also breaks DB-level optimizations (indexes, query planner) and can return inconsistent pages under concurrent writes.

### Correct approach

Push filtering and pagination down to SQL with indexed fields, e.g. `WHERE status = ? AND ... LIMIT ? OFFSET ?`. This lets the database use indexes and return only needed rows.

## ADR (Architecture Decision Record)

### 1) FastAPI + SQLAlchemy + SQLite

- Context: Need a fast, simple backend that can be delivered in the assignment time-box.
- Decision: Use FastAPI for API ergonomics and SQLAlchemy ORM on SQLite for local persistence.
- Trade-off: SQLite is not horizontally scalable by itself; for production this can migrate to Postgres with minimal ORM changes.

### 2) JWT auth with role claim + DB user lookup

- Context: Reviewer/admin RBAC required and registration must not allow role spoofing.
- Decision: Registration hardcodes role to reviewer; role is also stored in DB and checked per request.
- Trade-off: Stateless JWTs are simple, but token revocation is limited without additional token blacklist/session infrastructure.

### 3) Soft delete for candidates

- Context: Assignment explicitly requires no hard delete.
- Decision: `DELETE /candidates/{id}` updates `status="archived"` and sets `deleted_at`.
- Trade-off: Queries must consistently filter `deleted_at IS NULL`, and retention policies need explicit cleanup jobs later.

## Learning Reflection

I implemented a compact full-stack RBAC flow with end-to-end Docker orchestration under a strict time limit, which forced careful prioritization of core requirements over extra abstractions. If given more time, I would add SSE streaming for live score updates and split frontend state management into smaller modules with React Query for cleaner async state handling.
