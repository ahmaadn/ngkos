set windows-shell := ["powershell.exe", "-NoLogo", "-Command"]

cli_dir := "apps/cli"
api_dir := "apps/api"
spec_dir := "packages/api-spec"
web_dir := "apps/web"

default:
    @just --list

sync:
    uv --directory {{cli_dir}} sync
    npm --prefix {{spec_dir}} install
    npm --prefix {{web_dir}} install

cli *args:
    uv --directory {{cli_dir}} run ngkos {{args}}

tui:
    uv --directory {{cli_dir}} run ngkos tui

seed-demo *args:
    uv --directory {{cli_dir}} run python tools/seed_demo.py --reset {{args}}

tui-demo: seed-demo
    uv --directory {{cli_dir}} run ngkos --db .tmp/demo.db tui

api:
    Set-Location {{api_dir}}; go run ./cmd/api

api-test:
    Set-Location {{api_dir}}; go test -v ./...

api-vet:
    Set-Location {{api_dir}}; go vet ./...

api-build:
    Set-Location {{api_dir}}; go build -ldflags '-s -w' -o bin/ngkos-api.exe ./cmd/api

api-migrate *args:
    Set-Location {{api_dir}}; go run ./cmd/migrate {{args}}

api-migrate-up:
    Set-Location {{api_dir}}; go run ./cmd/migrate up

api-migrate-up-seed:
    Set-Location {{api_dir}}; go run ./cmd/migrate up -seed

api-migrate-down:
    Set-Location {{api_dir}}; go run ./cmd/migrate down

api-migrate-down-to version="0":
    Set-Location {{api_dir}}; go run ./cmd/migrate down-to {{version}}

api-migrate-status:
    Set-Location {{api_dir}}; go run ./cmd/migrate status

api-migrate-version:
    Set-Location {{api_dir}}; go run ./cmd/migrate version

api-migrate-seed:
    Set-Location {{api_dir}}; go run ./cmd/migrate seed

test:
    uv --directory {{cli_dir}} run pytest
    Set-Location {{api_dir}}; go test ./...

lint:
    uv --directory {{cli_dir}} run ruff check .
    uv --directory {{cli_dir}} run ruff format --check .
    uv --directory {{cli_dir}} run pyright
    npm --prefix {{spec_dir}} run lint
    npm --prefix {{web_dir}} run lint
    npm --prefix {{web_dir}} run format:check
    Set-Location {{api_dir}}; go vet ./...
    Set-Location {{api_dir}}; $unformatted = gofmt -l .; if ($unformatted) { $unformatted; exit 1 }

fmt:
    uv --directory {{cli_dir}} run ruff format .
    uv --directory {{cli_dir}} run ruff check --fix .
    npm --prefix {{web_dir}} run format
    npm --prefix {{web_dir}} run lint:fix
    Set-Location {{api_dir}}; gofmt -s -w .

hooks-install:
    uv --directory {{cli_dir}} run pre-commit install

hooks:
    uv --directory {{cli_dir}} run pre-commit run --all-files

build-cli *args:
    uv --directory {{cli_dir}} run python tools/build.py {{args}}

swagger:
    npm --prefix {{spec_dir}} run swagger

api-bundle:
    npm --prefix {{spec_dir}} run bundle

web:
    npm --prefix {{web_dir}} run dev

web-preview:
    npm --prefix {{web_dir}} run preview

build-web:
    npm --prefix {{web_dir}} run build

clean:
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue {{cli_dir}}/dist, {{cli_dir}}/build, {{cli_dir}}/*.build, {{cli_dir}}/*.dist, {{web_dir}}/dist
    Get-ChildItem {{cli_dir}} -Recurse -Directory -Include __pycache__, .pytest_cache, .ruff_cache | Remove-Item -Recurse -Force
