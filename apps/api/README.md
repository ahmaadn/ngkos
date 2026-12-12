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
│   ├── 00003_user_schema.sql       # Goose v3 schema (users, books, book_id relations, views)
│   ├── 00004_auth_schema.sql       # Goose v4 schema (web_sessions, api_tokens, password_reset_tokens, login_attempts)
│   ├── migrations.go               # Embedded Goose provider & seed helpers
│   ├── migrations_test.go
│   └── seeds/
│       └── seed.sql                # Default user, book, accounts & categories seed data
├── internal/
│   ├── app/
│   │   ├── app.go                  # Dependency injection / wiring container
│   │   └── app_test.go             # Container & HTTP integration tests
│   ├── config/
│   │   ├── config.go               # Environment & optional .env loader
│   │   └── config_test.go
│   ├── database/
│   │   ├── database.go             # DB & Syncer interface and Open entrypoint
│   │   ├── errors.go               # ErrNotFound, ErrConflict, ErrForeignKey
│   │   ├── store.go                # Store helpers, Goose migrate, & error mapping
│   │   ├── sync.go                 # AutoSyncer (startup pull, write push, periodic sync, shutdown flush)
│   │   ├── turso.go                # TursoDB implementation (local & Turso Cloud sync)
│   │   └── database_test.go
│   ├── http/
│   │   ├── httpx/
│   │   │   ├── response.go         # JSON & ErrorResponse helpers
│   │   │   ├── response_test.go
│   │   │   ├── validate.go         # Shared validator/v10 & path param helpers
│   │   │   └── validate_test.go
│   │   ├── middleware/
│   │   │   └── middleware.go       # Recover, RequestID, slog Logger, CORS
│   │   └── router/
│   │       └── router.go           # /api/v1 ServeMux module route registration
│   └── modules/
│       ├── categories/
│       │   ├── handler.go          # Category CRUD HTTP handlers & route registration
│       │   ├── model.go            # Category entities, DTOs, & validation tags
│       │   ├── repository.go       # Category Repository interface & SQL implementation
│       │   ├── repository_test.go
│       │   ├── service.go          # Category business logic & validation orchestration
│       │   ├── validation.go       # validator/v10 request/query validation
│       │   └── validation_test.go
│       └── health/
│           ├── handler.go          # GET /api/v1/health handler & route registration
│           ├── model.go            # Health Status payload
│           ├── repository.go       # Pinger interface
│           └── service.go          # Health check service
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

## Database Configuration (`.env`)

Database menggunakan **Turso** (`turso.tech/database/tursogo`, tanpa CGO):

```env
# Lokal saja (mode default):
DB_MODE=local
DB_PATH=./data/ngkos.db
DB_SYNC_ENABLED=false

# Direct remote ke Turso Cloud (tanpa DB lokal, cocok untuk Vercel/serverless):
# DB_MODE=remote
# TURSO_DATABASE_URL=libsql://your-db-name.turso.io
# TURSO_AUTH_TOKEN=your-turso-auth-token

# Atau local-first + auto-sync ke Turso Cloud:
# DB_MODE=sync
# DB_SYNC_ENABLED=true
# TURSO_DATABASE_URL=libsql://your-db-name.turso.io
# TURSO_AUTH_TOKEN=your-turso-auth-token
# DB_SYNC_INTERVAL=30s
# DB_SYNC_TIMEOUT=10s
# DB_SYNC_PUSH_ON_WRITE=true
```

Saat `DB_SYNC_ENABLED=true`, API server otomatis melakukan `Pull` saat startup, `Push` setelah `DB_AUTO_MIGRATE`, `Push` setelah request tulis (`POST`/`PUT`/`PATCH`/`DELETE`), sinkronisasi periodik setiap `DB_SYNC_INTERVAL`, serta flush `Push` terakhir saat shutdown.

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

Skema database dari `apps/cli/src/ngkos_cli/storage/sqlite/schema.py` dikelola via **Goose** (`github.com/pressly/goose/v3`) di `apps/api/migrations/` (tanpa ORM, SQL murni). Saat `DB_AUTO_MIGRATE=true`, `apps/api` otomatis menjalankan migrasi Goose saat startup.

Menjalankan migrasi secara manual menggunakan `.env` (dari `apps/api` atau via `just` dari root repo):

```bash
# Dari apps/api:
go run ./cmd/migrate status       # hanya cek status (default jika tanpa argumen)
go run ./cmd/migrate up           # terapkan semua migrasi pending
go run ./cmd/migrate up -seed     # terapkan migrasi + seed data awal
go run ./cmd/migrate seed         # jalankan seed data secara idempoten
go run ./cmd/migrate down         # rollback 1 versi terakhir
go run ./cmd/migrate down-to 0    # rollback semua migrasi ke versi 0
go run ./cmd/migrate version      # tampilkan versi skema aktif

# Atau via just dari root repository:
just api-migrate                  # sama dengan status
just api-migrate-up               # sama dengan up
just api-migrate-up-seed          # sama dengan up -seed
just api-migrate-status
just api-migrate-down
just api-migrate-down-to 0
```

### Migrasi berdasarkan `DB_MODE`

1. **Mode `local` (`DB_MODE=local`)**
   - Migrasi diterapkan langsung ke file database lokal (`DB_PATH`, default `./data/ngkos.db`).
   - Pastikan di `.env`: `DB_MODE=local`, lalu jalankan `just api-migrate-up` (atau aktifkan `DB_AUTO_MIGRATE=true` saat menjalankan server).

2. **Mode `remote` (`DB_MODE=remote` — Turso Cloud langsung / Vercel)**
   - Migrasi dieksekusi langsung ke Turso Cloud (`TURSO_DATABASE_URL` + `TURSO_AUTH_TOKEN`) melalui HTTP tanpa menyentuh file DB lokal.
   - Pastikan di `.env` (atau env CI/terminal):
     ```env
     DB_MODE=remote
     TURSO_DATABASE_URL=libsql://your-db-name.turso.io
     TURSO_AUTH_TOKEN=your-turso-auth-token
     ```
     lalu jalankan `just api-migrate-up` (atau `go run ./cmd/migrate up`).
   - Untuk deploy serverless di **Vercel**, set `DB_AUTO_MIGRATE=false` di environment Vercel dan jalankan migrasi dari lokal/CI sebelum deploy agar cold start cepat dan tidak terjadi race antar instance.

3. **Mode `sync` (`DB_MODE=sync` / `DB_SYNC_ENABLED=true`)**
   - `cmd/migrate` otomatis melakukan `Pull()` dari Turso Cloud sebelum menjalankan perintah dan `Push()` ke Turso Cloud setelah migrasi/seed selesai.

> **Catatan Turso Cloud Sync (`DB_MODE=sync`)**:
> - Hindari `DROP TABLE` + `ALTER TABLE ... RENAME TO` pada tabel yang sudah tersinkronisasi di migrasi `-- +goose Up` karena dapat memicu error saat `TursoSyncDb.Push()`. Gunakan `ALTER TABLE ... ADD COLUMN` untuk migrasi skema tambahan.
> - Jika `Push()` pernah gagal di tengah migrasi, pastikan state remote sudah bersih, hapus cache replica lokal (`apps/api/data/ngkos.db*`), lalu jalankan ulang `go run ./cmd/migrate up`.
