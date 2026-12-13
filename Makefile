CLI  := uv --directory apps/cli
API  := go -C apps/api
WEB  := npm --prefix apps/web
SPEC := npm --prefix packages/api-spec

.DEFAULT_GOAL := help
.PHONY: help dev sync cli tui seed-demo tui-demo api web swagger api-bundle migrate test lint fmt hooks build-cli build-api build-web clean

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

dev: ## Run API, web, and Swagger together
	npx --yes concurrently@9 --kill-others-on-fail -n api,web,spec -c blue,green,magenta "$(MAKE) api" "$(MAKE) web" "$(MAKE) swagger"

sync: ## Install all dependencies and git hooks
	$(CLI) sync
	$(SPEC) install
	$(WEB) install
	$(CLI) run pre-commit install

cli: ## Run the CLI, e.g. make cli ARGS="add 15000 makan"
	$(CLI) run ngkos $(ARGS)

tui: ## Open the TUI
	$(CLI) run ngkos tui

seed-demo: ## Recreate the demo database
	$(CLI) run python tools/seed_demo.py --reset $(ARGS)

tui-demo: seed-demo ## Open the TUI on the demo database
	$(CLI) run ngkos --db .tmp/demo.db tui

api: ## Run the Go API
	$(API) run ./cmd/api

web: ## Run the web dev server
	$(WEB) run dev

swagger: ## Run Swagger UI for the OpenAPI spec
	$(SPEC) run swagger

api-bundle: ## Bundle the OpenAPI spec into a single file
	$(SPEC) run bundle

migrate: ## Run migrations, e.g. make migrate ARGS="up -seed" (up|down|down-to 3|status|version|seed)
	$(API) run ./cmd/migrate $(ARGS)

test: ## Run all tests (CLI and API)
	$(CLI) run pytest
	$(API) test ./...

lint: ## Run all linters and format checks
	$(CLI) run ruff check .
	$(CLI) run ruff format --check .
	$(CLI) run pyright
	$(SPEC) run lint
	$(WEB) run lint
	$(WEB) run format:check
	$(API) vet ./...
	@unformatted="$$(gofmt -l apps/api)"; if [ -n "$$unformatted" ]; then echo "$$unformatted"; exit 1; fi

fmt: ## Format all code
	$(CLI) run ruff format .
	$(CLI) run ruff check --fix .
	$(WEB) run format
	$(WEB) run lint:fix
	gofmt -s -w apps/api

hooks: ## Run pre-commit on all files
	$(CLI) run pre-commit run --all-files

build-cli: ## Build the CLI executable, e.g. make build-cli ARGS="--onefile"
	$(CLI) run python tools/build.py $(ARGS)

build-api: ## Build the API binary
	$(API) build -ldflags '-s -w' -o bin/ngkos-api ./cmd/api

build-web: ## Build the web app
	$(WEB) run build

clean: ## Remove build artifacts and caches
	rm -rf apps/cli/dist apps/cli/build apps/cli/*.build apps/cli/*.dist apps/web/dist apps/api/bin
	find apps/cli -type d \( -name __pycache__ -o -name .pytest_cache -o -name .ruff_cache \) -prune -exec rm -rf {} +
