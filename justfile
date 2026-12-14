set windows-shell := ["powershell.exe", "-NoLogo", "-Command"]

cli_dir  := "apps/cli"
api_dir  := "apps/api"
web_dir  := "apps/web"
spec_dir := "packages/api-spec"

default:
    @just --list

# Run API, web, and Swagger together
dev:
    npx --yes concurrently@9 --kill-others-on-fail -n api,web,spec -c blue,green,magenta "just api" "just web" "just swagger"

# Install all dependencies and git hooks
sync:
    uv --directory {{cli_dir}} sync
    npm --prefix {{spec_dir}} install
    npm --prefix {{web_dir}} install
    uv --directory {{cli_dir}} run pre-commit install

# Run the CLI, e.g. just cli add 15000 makan
cli *args:
    uv --directory {{cli_dir}} run ngkos {{args}}

# Open the TUI
tui:
    uv --directory {{cli_dir}} run ngkos tui

# Recreate the demo database
seed-demo *args:
    uv --directory {{cli_dir}} run python tools/seed_demo.py --reset {{args}}

# Open the TUI on the demo database
tui-demo: seed-demo
    uv --directory {{cli_dir}} run ngkos --db .tmp/demo.db tui

# Run the Go API
api:
    go -C {{api_dir}} run ./cmd/api

# Run the web dev server
web:
    npm --prefix {{web_dir}} run dev

# Run Swagger UI for the OpenAPI spec
swagger:
    npm --prefix {{spec_dir}} run swagger

# Bundle the OpenAPI spec into a single file
api-bundle:
    npm --prefix {{spec_dir}} run bundle

# Run migrations, e.g. just migrate up | down | down-to 3 | status | version | seed | "up -seed"
migrate *args:
    go -C {{api_dir}} run ./cmd/migrate {{args}}

# Run all tests (CLI and API)
test:
    uv --directory {{cli_dir}} run pytest
    go -C {{api_dir}} test ./...

# Run all linters and format checks
lint:
    uv --directory {{cli_dir}} run ruff check .
    uv --directory {{cli_dir}} run ruff format --check .
    uv --directory {{cli_dir}} run pyright
    npm --prefix {{spec_dir}} run lint
    npm --prefix {{web_dir}} run lint
    npm --prefix {{web_dir}} run format:check
    go -C {{api_dir}} vet ./...
    $unformatted = gofmt -l {{api_dir}}; if ($unformatted) { $unformatted; exit 1 }

# Format all code
fmt:
    uv --directory {{cli_dir}} run ruff format .
    uv --directory {{cli_dir}} run ruff check --fix .
    npm --prefix {{web_dir}} run format
    npm --prefix {{web_dir}} run lint:fix
    gofmt -s -w {{api_dir}}

# Run pre-commit on all files
hooks:
    uv --directory {{cli_dir}} run pre-commit run --all-files

# Build the CLI executable (Nuitka), e.g. just build-cli --onefile
build-cli *args:
    uv --directory {{cli_dir}} run python tools/build.py {{args}}

# Build the API binary
build-api:
    go -C {{api_dir}} build -ldflags '-s -w' -o bin/ngkos-api.exe ./cmd/api

# Build the web app
build-web:
    npm --prefix {{web_dir}} run build

# Remove build artifacts and caches
clean:
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue {{cli_dir}}/dist, {{cli_dir}}/build, {{cli_dir}}/*.build, {{cli_dir}}/*.dist, {{web_dir}}/dist, {{api_dir}}/bin
    Get-ChildItem {{cli_dir}} -Recurse -Directory -Include __pycache__, .pytest_cache, .ruff_cache | Remove-Item -Recurse -Force
