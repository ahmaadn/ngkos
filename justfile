set windows-shell := ["powershell.exe", "-NoLogo", "-Command"]

cli_dir := "apps/cli"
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

test:
    uv --directory {{cli_dir}} run pytest

lint:
    uv --directory {{cli_dir}} run ruff check .
    uv --directory {{cli_dir}} run ruff format --check .
    uv --directory {{cli_dir}} run pyright
    npm --prefix {{spec_dir}} run lint
    npm --prefix {{web_dir}} run lint
    npm --prefix {{web_dir}} run format:check

fmt:
    uv --directory {{cli_dir}} run ruff format .
    uv --directory {{cli_dir}} run ruff check --fix .
    npm --prefix {{web_dir}} run format
    npm --prefix {{web_dir}} run lint:fix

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
