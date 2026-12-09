CLI := uv --directory apps/cli

.DEFAULT_GOAL := help
.PHONY: help sync cli tui seed-demo tui-demo test lint fmt hooks-install hooks build-cli clean

help:
	@grep -E '^[a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

sync:
	$(CLI) sync

cli:
	$(CLI) run ngkos $(ARGS)

tui:
	$(CLI) run ngkos tui

seed-demo:
	$(CLI) run python tools/seed_demo.py --reset $(ARGS)

tui-demo: seed-demo
	$(CLI) run ngkos --db .tmp/demo.db tui

test:
	$(CLI) run pytest

lint:
	$(CLI) run ruff check .
	$(CLI) run ruff format --check .
	$(CLI) run pyright

fmt:
	$(CLI) run ruff format .
	$(CLI) run ruff check --fix .

hooks-install:
	$(CLI) run pre-commit install

hooks:
	$(CLI) run pre-commit run --all-files

build-cli:
	$(CLI) run python tools/build.py $(ARGS)

clean:
	rm -rf apps/cli/dist apps/cli/build apps/cli/*.build apps/cli/*.dist
	find apps/cli -type d \( -name __pycache__ -o -name .pytest_cache -o -name .ruff_cache \) -prune -exec rm -rf {} +
