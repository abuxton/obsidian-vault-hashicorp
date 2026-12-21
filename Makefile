# Front door for people and agents. Everything runs through uv
# (https://docs.astral.sh/uv/), which installs the right Python and
# dependencies on first use. Run `make help` for the list.
UV ?= uv
PRODUCTS ?=
VAULT ?=
ARGS = $(if $(PRODUCTS),--products $(PRODUCTS),) $(if $(VAULT),--vault $(VAULT),)
OPEN_FLAGS = $(if $(or $(Y),$(YES)),--yes,) $(if $(or $(RESTART),$(R)),--restart,)

.DEFAULT_GOAL := help

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-10s %s\n", $$1, $$2}'

setup: ## Install Python and dependencies (uv sync)
	$(UV) sync

sync: ## Fetch upstream and rebuild every product vault and the hub (VAULT=vault for one)
	$(UV) run docsbrain sync $(ARGS)

fetch: ## Update the cached upstream clone only
	$(UV) run docsbrain fetch $(ARGS)

build: ## Rebuild the vaults from the cached upstream, no network
	$(UV) run docsbrain build $(ARGS)

status: ## Show which upstream versions would be imported
	$(UV) run docsbrain status

open: ## Open the hub vault in Obsidian. Alone it only explains; Y=1 does it; RESTART=1 quits a running Obsidian (macOS)
	@$(UV) run --quiet docsbrain open --vault hub $(OPEN_FLAGS)

open-%: ## Open one product vault, e.g. make open-vault Y=1 (same flags as open)
	@$(UV) run --quiet docsbrain open --vault $* $(OPEN_FLAGS)

plugins: ## Explain the suggested Obsidian plugins (Extended Graph for the hub's logo nodes); Y=1 installs them
	@$(UV) run --quiet docsbrain plugins $(if $(or $(Y),$(YES)),--yes,)

test: ## Run unit tests
	$(UV) run pytest -q

lint: ## Lint and check formatting
	$(UV) run ruff check tests

check: lint test ## Lint and test (what CI runs)

clean: ## Remove the upstream cache and the virtualenv
	rm -rf .cache .venv .pytest_cache .ruff_cache

.PHONY: help setup sync fetch build status open plugins test lint check clean
