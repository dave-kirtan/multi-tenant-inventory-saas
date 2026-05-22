# GridStock - Multi-Tenant Inventory SaaS

GridStock is a production-style multi-tenant inventory management platform built to demonstrate backend architecture for SaaS systems. It uses FastAPI, PostgreSQL schema isolation, JWT authentication, role-based access control, Celery background jobs, and a React admin dashboard.

The project models a B2B inventory platform where each organization manages its own suppliers, products, stock levels, users, reports, and alerts without exposing data across tenants.

## Highlights

- Schema-per-tenant PostgreSQL isolation using tenant-specific schemas and `search_path`
- JWT authentication with tenant and role claims
- Role-based access control for `SUPER_ADMIN`, `ADMIN`, `MANAGER`, and `VIEWER`
- Tenant onboarding that creates a PostgreSQL schema and applies tenant migrations
- Async FastAPI backend with SQLAlchemy async sessions and Pydantic schemas
- Inventory, supplier, product, user, and tenant management APIs
- Celery workers for reports, bulk imports, and low-stock checks
- Redis-backed task queue and result polling
- React + TypeScript admin dashboard with protected routes and API client interceptors
- Request logging, security headers, request-size limits, rate limiting, and centralized error handling

## Tech Stack

**Backend**

- Python 3.10+
- FastAPI
- SQLAlchemy async
- PostgreSQL
- Alembic
- Pydantic v2
- Celery
- Redis
- SlowAPI

**Frontend**

- React 18
- TypeScript
- Vite
- TanStack Router
- TanStack Query
- Axios
- Tailwind CSS
- Lucide React

## Architecture

```text
Frontend
  React + Vite dashboard
        |
        | /api proxy
        v
FastAPI API
  auth, tenants, users, suppliers, products, inventory, tasks
        |
        | public schema
        v
PostgreSQL
  public.tenants
  public.users
  public.error_logs

  tenant_acme.suppliers
  tenant_acme.products
  tenant_acme.inventory

  tenant_globex.suppliers
  tenant_globex.products
  tenant_globex.inventory

Celery + Redis
  reports
  low-stock alerts
  bulk imports
```

## Multi-Tenancy Model

The platform uses **schema-per-tenant isolation**.

- Global platform data lives in the `public` schema.
- Each tenant receives a dedicated PostgreSQL schema such as `tenant_acme`.
- Authenticated users are resolved from `public.users`.
- Tenant-scoped API routes use a database dependency that sets `search_path` to the current user's tenant schema.
- Business tables such as suppliers, products, and inventory are queried through that tenant-scoped session.

This keeps tenant isolation centralized in backend dependencies instead of relying on repeated filters inside route handlers.

## Implemented Modules

| Area | What is implemented |
| --- | --- |
| Authentication | Signup, login, current-user lookup, logout/token blocklist |
| Tenants | Create, list, update, activate, deactivate, delete tenants |
| Users | Tenant user management, role changes, activation/deactivation, password changes |
| Suppliers | CRUD and active/inactive supplier states |
| Products | CRUD, SKU lookup, category listing, price updates |
| Inventory | Stock records, low-stock queries, adjustments, reservations, summaries |
| Tasks | Task status polling, report generation, low-stock checks, bulk imports |
| Migrations | Alembic for public schema, custom migration runner for tenant schemas |
| Observability | Request IDs, structured error responses, persistent error logs |
| Security | JWT, RBAC, rate limiting, security headers, request body limits |

## Repository Structure

```text
.
├── backend/
│   ├── app/
│   │   ├── core/          # config, auth, db, middleware, celery, errors
│   │   ├── models/        # SQLAlchemy models
│   │   ├── routes/        # FastAPI routers
│   │   ├── schemas/       # Pydantic request/response schemas
│   │   ├── services/      # business logic
│   │   ├── scripts/       # bootstrap and tenant migrations
│   │   ├── tasks/         # Celery background jobs
│   │   └── utils/         # DB/error utilities
│   ├── migrations/        # Alembic public-schema migrations
│   ├── Dockerfile
│   ├── docker-compose.yml
│   ├── pyproject.toml
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/           # typed API wrappers
│   │   ├── components/    # layout and UI components
│   │   ├── hooks/         # auth and theme hooks
│   │   ├── lib/           # API client and shared types
│   │   ├── pages/         # application pages
│   │   └── routes/        # TanStack Router routes
│   ├── package.json
│   └── vite.config.ts
└── README.md
```

## Setup

### Prerequisites

- Python 3.10+
- Node.js 18+
- PostgreSQL 15+
- Redis

### 1. Clone the repository

```bash
git clone <repo-url>
cd MultiTenant
```

### 2. Configure backend environment

Create `backend/.env`:

```env
APP_NAME=Grid Stock
ENV_STATE=development

DB_HOST=localhost
DB_PORT=5432
DB_NAME=inventory_store
DB_USER=postgres
DB_PASSWORD=postgres

SECRET_KEY=replace-with-a-long-random-secret
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

REDIS_URL=redis://localhost:6379/0

PLATFORM_TENANT_NAME=Platform Admin
SUPER_ADMIN_EMAIL=superadmin@example.com
SUPER_ADMIN_PASSWORD=SuperAdmin123!
SUPER_ADMIN_FULLNAME=Platform Super Admin

SMTP_SERVER=smtp.example.com
SMTP_PORT=587
SMTP_USER=example@example.com
SMTP_PASSWORD=replace-me
SMTP_FROM_EMAIL=example@example.com
SMTP_TO_EMAIL=alerts@example.com
```

### 3. Create the database

```bash
createdb inventory_store
```

Or create it manually in PostgreSQL using your preferred tool.

### 4. Install backend dependencies

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 5. Run migrations and bootstrap the platform admin

```bash
alembic upgrade head
python -m app.scripts.bootstrap
```

The bootstrap script creates:

- A platform tenant
- A `SUPER_ADMIN` user from the `SUPER_ADMIN_*` environment variables

### 6. Start the backend API

```bash
uvicorn app.main:app --reload --port 8000
```

API documentation:

- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
- Health check: `http://localhost:8000/health`

### 7. Start Redis

```bash
redis-server
```

### 8. Start Celery workers

From `backend/` with the virtual environment active:

```bash
celery -A app.core.celery_app worker -Q high,default,bulk --loglevel=info
```

Optional scheduled jobs:

```bash
celery -A app.core.celery_app beat --loglevel=info
```

### 9. Run the frontend

The frontend uses Vite's dev-server proxy to forward `/api` requests to the backend on port `8000`.

Run:

```bash
cd ../frontend
npm install
npm run dev
```

Frontend URL:

```text
http://localhost:3000
```

The Vite dev server proxies `/api` requests to `http://localhost:8000`.

## Common Workflow

1. Bootstrap the platform super admin.
2. Log in through `/api/auth/login` or the frontend login page.
3. Create a tenant as a super admin.
4. Register or create users under that tenant.
5. Log in as a tenant user.
6. Manage suppliers, products, inventory, reports, and users based on role permissions.

## Useful API Groups

| Group | Base path |
| --- | --- |
| Auth | `/api/auth` |
| Tenants | `/api/tenants` |
| Users | `/api/users` |
| Suppliers | `/api/suppliers` |
| Products | `/api/products` |
| Inventory | `/api/inventory` |
| Background tasks | `/api/tasks` |

## Tenant Migrations

Alembic manages public platform tables such as tenants, users, and error logs.

Tenant business tables are managed by the custom tenant migration runner:

```bash
python -m app.scripts.migrate_tenant --status
python -m app.scripts.migrate_tenant --all
python -m app.scripts.migrate_tenant tenant_acme
```

New tenants automatically receive all tenant migrations during tenant creation.

## Background Jobs

Celery tasks are organized by queue:

| Queue | Purpose |
| --- | --- |
| `high` | Low-stock checks and email alerts |
| `default` | Inventory report generation |
| `bulk` | Bulk product imports |

Task endpoints return a job ID immediately. The frontend can poll:

```text
GET /api/tasks/{job_id}/status
```

## Security Notes

- Passwords are hashed before storage.
- JWTs include user, tenant, role, issued-at, expiry, and token ID claims.
- Token revocation support is backed by Redis blocklist utilities.
- Protected endpoints use FastAPI dependencies for authentication and role checks.
- Tenant-specific routes receive tenant-scoped sessions instead of trusting frontend state.
- Middleware adds security headers, request IDs, and request-size limits.
- Rate limits are applied to auth and general API traffic.

## Portfolio Value

This project demonstrates:

- Backend architecture for multi-tenant SaaS products
- Data isolation strategies in PostgreSQL
- FastAPI dependency injection and async database access
- Authentication, authorization, and secure API design
- Background job orchestration with Celery and Redis
- Migration strategy for both shared and tenant-specific schemas
- Full-stack integration with a typed React frontend

## Current Limitations

- Automated tests are not included in the current repository snapshot.
- Docker files are present, but the local setup flow above is the clearest path for running the project.
- The frontend uses local storage for auth state, which is simple for a portfolio project but can be hardened further for production.
