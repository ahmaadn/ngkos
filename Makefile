CLI := uv --directory apps/cli
API := $(MAKE) -C apps/api
SPEC := npm --prefix packages/api-spec
WEB := npm --prefix apps/web

.DEFAULT_GOAL := help

.PHONY: help sync cli tui seed-demo tui-demo api api-test api-vet api-build api-migrate-up api-migrate-up-seed api-migrate-down api-migrate-down-to api-migrate-status api-migrate-version api-migrate-seed test lint fmt hooks-install hooks build-cli swagger api-bundle web web-preview build-web clean

help:
	@grep -E '^[a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

sync:
	$(CLI) sync
	$(SPEC) install
	$(WEB) install

cli:
	$(CLI) run ngkos $(ARGS)

tui:
	$(CLI) run ngkos tui

seed-demo:
	$(CLI) run python tools/seed_demo.py --reset $(ARGS)

tui-demo: seed-demo
	$(CLI) run ngkos --db .tmp/demo.db tui

api:
	$(API) run

api-test:
	$(API) test

api-vet:
	$(API) vet

api-build:
	$(API) build

api-migrate-up:
	$(API) migrate-up

api-migrate-up-seed:
	$(API) migrate-up-seed

api-migrate-down:
	$(API) migrate-down

api-migrate-down-to:
	$(API) migrate-down-to VERSION=$(or $(VERSION),0)

api-migrate-status:
	$(API) migrate-status

api-migrate-version:
	$(API) migrate-version

api-migrate-seed:
	$(API) migrate-seed

test:
	$(CLI) run pytest
	$(API) test

lint:
	$(CLI) run ruff check .
	$(CLI) run ruff format --check .
	$(CLI) run pyright
	$(SPEC) run lint
	$(WEB) run lint
	$(WEB) run format:check
	$(API) vet
	@unformatted="$$(gofmt -l apps/api)"; if [ -n "$$unformatted" ]; then echo "$$unformatted"; exit 1; fi

fmt:
	$(CLI) run ruff format .
	$(CLI) run ruff check --fix .
	$(WEB) run format
	$(WEB) run lint:fix
	$(API) fmt

hooks-install:
	$(CLI) run pre-commit install

hooks:
	$(CLI) run pre-commit run --all-files

build-cli:
	$(CLI) run python tools/build.py $(ARGS)

swagger:
	$(SPEC) run swagger

api-bundle:
	$(SPEC) run bundle

web:
	$(WEB) run dev

web-preview:
	$(WEB) run preview

build-web:
	$(WEB) run build

clean:
	rm -rf apps/cli/dist apps/cli/build apps/cli/*.build apps/cli/*.dist apps/web/dist
	find apps/cli -type d \( -name __pycache__ -o -name .pytest_cache -o -name .ruff_cache \) -prune -exec rm -rf {} +
