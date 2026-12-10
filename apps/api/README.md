# ngkos API (`apps/api`)

Go HTTP API service for **ngkos**, built with the Go standard library (`net/http` Go 1.22+ `ServeMux`) and aligned with `packages/api-spec/openapi.yaml`.

## Project Layout

```text
apps/api/
├── cmd/
│   ├── api/
│   │   └── main.go                 # Server entrypoint & graceful shutdown
│   └── migrate/
│       └── main.go                 # Goose migration & seed CLI runner
├── migrations/
│   ├── 00001_initial_schema.sql    # Goose v1 schema (accounts, categories, recurring_bills, transactions, budgets, views)
│   ├── 00002_plans_schema.sql      # Goose v2 schema (plan_groups, plans, plan_links, views)
│   ├── migrations.go               # Embedded Goose provider & seed helpers
│   ├── migrations_test.go
│   └── seeds/
│       └── seed.sql                # Default accounts & categories seed data
├── internal/
│   ├── app/
│   │   ├── app.go                  # Dependency injection / wiring container
│   │   └── app_test.go             # Container & HTTP integration tests
│   ├── config/
│   │   ├── config.go               # Environment & optional .env loader
│   │   └── config_test.go
│   ├── database/
│   │   ├── database.go             # Multi-driver SQL connection (SQLite, Turso, PostgreSQL, MySQL)
│   │   └── database_test.go
│   ├── domain/
│   │   └── category.go             # Category entity & input types
│   ├── handler/
│   │   ├── category.go             # Category CRUD HTTP handlers
│   │   └── health.go               # GET /api/v1/health handler
│   ├── http/
│   │   ├── httpx/
│   │   │   ├── response.go         # JSON & ErrorResponse helpers
│   │   │   └── response_test.go
│   │   ├── middleware/
│   │   │   └── middleware.go       # Recover, RequestID, slog Logger, CORS
│   │   └── router/
│   │       └── router.go           # /api/v1 ServeMux route registration
│   └── repository/
│       ├── category.go             # CategoryRepository interface
│       ├── errors.go               # ErrNotFound, ErrConflict, ErrForeignKey
│       └── sqlstore/
│           ├── category_repo.go    # CategoryRepository SQL implementation
│           ├── category_repo_test.go
│           ├── schema.go           # Dialect-aware categories DDL migration
│           └── store.go            # Store helpers, rebind, error mapping
├── .env.example
├── .gitignore
├── Makefile
└── go.mod
```

## Endpoints

- `GET /api/v1/health`
- `GET /api/v1/categories?type=income|expense&active_only=true|false`
- `POST /api/v1/categories`
- `GET /api/v1/categories/{categoryId}`
- `PATCH /api/v1/categories/{categoryId}`
- `DELETE /api/v1/categories/{categoryId}`

## Database Selection (`.env`)

Pilih backend database melalui `DB_DRIVER` (`sqlite`, `turso`, `postgres`, atau `mysql`):

- **SQLite (default)**:
  ```env
  DB_DRIVER=sqlite
  DB_PATH=./data/ngkos.db
  ```
- **Turso (`turso.tech/database/tursogo`, tanpa CGO)**:
  ```env
  # Lokal saja:
  DB_DRIVER=turso
  DB_PATH=./data/ngkos.db

  # Atau local-first + sync ke Turso Cloud:
  # TURSO_DATABASE_URL=libsql://your-db-name.turso.io
  # TURSO_AUTH_TOKEN=your-turso-auth-token
  ```
- **PostgreSQL**:
  ```env
  DB_DRIVER=postgres
  DB_HOST=localhost
  DB_PORT=5432
  DB_USER=postgres
  DB_PASSWORD=postgres
  DB_NAME=ngkos
  DB_SSLMODE=disable
  ```
- **MySQL**:
  ```env
  DB_DRIVER=mysql
  DB_HOST=localhost
  DB_PORT=3306
  DB_USER=root
  DB_PASSWORD=secret
  DB_NAME=ngkos
  ```

Atau pakai `DB_DSN` (atau `DATABASE_URL`) untuk override langsung connection string.

## Quick Start

From `apps/api`:

```bash
go run ./cmd/api
```

Check health:

```bash
curl http://localhost:8000/api/v1/health
```

Run checks:

```bash
go test ./...
go vet ./...
```

## Database Migrations (Goose for Turso / SQLite)

Skema database dari `apps/cli/src/ngkos_cli/storage/sqlite/schema.py` dikelola via **Goose** (`github.com/pressly/goose/v3`) di `apps/api/migrations/` (tanpa ORM, SQL murni). Saat `DB_AUTO_MIGRATE=true`, `apps/api` otomatis menjalankan migrasi Goose untuk driver `turso` dan `sqlite`.

Menjalankan migrasi secara manual menggunakan `.env`:

```bash
go run ./cmd/migrate status
go run ./cmd/migrate up
go run ./cmd/migrate up -seed
go run ./cmd/migrate seed
go run ./cmd/migrate down
go run ./cmd/migrate down-to 0
go run ./cmd/migrate version
```
