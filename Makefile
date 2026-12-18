# Common tasks. Run `make help` for the list.
PYTHON ?= python3
PRODUCTS ?=
ARGS = $(if $(PRODUCTS),--products $(PRODUCTS),)

.DEFAULT_GOAL := help

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-10s %s\n", $$1, $$2}'

install: ## Install Python dependencies (into the active environment)
	$(PYTHON) -m pip install -e '.[dev]'

sync: ## Fetch upstream and rebuild the brain (PRODUCTS=vault,terraform to limit)
	$(PYTHON) -m hcbrain sync $(ARGS)

fetch: ## Update the cached upstream clone only
	$(PYTHON) -m hcbrain fetch $(ARGS)

build: ## Rebuild the brain from the cached upstream, no network
	$(PYTHON) -m hcbrain build $(ARGS)

status: ## Show which upstream versions would be imported
	$(PYTHON) -m hcbrain status

test: ## Run unit tests
	$(PYTHON) -m pytest -q

lint: ## Lint the importer
	$(PYTHON) -m ruff check hcbrain tests

clean: ## Remove the upstream cache
	rm -rf .cache

.PHONY: help install sync fetch build status test lint clean
