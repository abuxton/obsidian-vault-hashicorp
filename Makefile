# Front door for people and agents. Everything runs through uv
# (https://docs.astral.sh/uv/), which installs the right Python and
# dependencies on first use. Run `make help` for the list.
UV ?= uv
PRODUCTS ?=
ARGS = $(if $(PRODUCTS),--products $(PRODUCTS),)

.DEFAULT_GOAL := help

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-10s %s\n", $$1, $$2}'

setup: ## Install Python and dependencies (uv sync)
	$(UV) sync

sync: ## Fetch upstream and rebuild the brain (PRODUCTS=vault,terraform to limit)
	$(UV) run hcbrain sync $(ARGS)

fetch: ## Update the cached upstream clone only
	$(UV) run hcbrain fetch $(ARGS)

build: ## Rebuild the brain from the cached upstream, no network
	$(UV) run hcbrain build $(ARGS)

status: ## Show which upstream versions would be imported
	$(UV) run hcbrain status

open: ## Open brain/ in Obsidian. Alone it only explains; Y=1 does it; add RESTART=1 to quit a running Obsidian (macOS)
	@$(UV) run --quiet hcbrain open $(if $(or $(Y),$(YES)),--yes,) $(if $(or $(RESTART),$(R)),--restart,)

test: ## Run unit tests
	$(UV) run pytest -q

lint: ## Lint and check formatting
	$(UV) run ruff check hcbrain tests

check: lint test ## Lint and test (what CI runs)

clean: ## Remove the upstream cache and the virtualenv
	rm -rf .cache .venv

.PHONY: help setup sync fetch build status open test lint check clean
