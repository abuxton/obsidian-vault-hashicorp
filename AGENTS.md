# Agent guide for this repository

This repo builds one Obsidian vault per HashiCorp product (`vaults/hashicorp-<product>/`)
plus a hub vault (`vaults/hashicorp-hub/`) from hashicorp/web-unified-docs. "Vault"
means an Obsidian vault unless it says HashiCorp Vault (the product).

- **Using the docs?** Read `config/vault/AGENTS.md` (copied into every vault); it
  describes the vault layout and note properties. Search
  `vaults/*/_meta/index.jsonl` to find pages.
- **Setting the brain up for a user?** Follow `llms.txt` (clone, `make setup`,
  `make sync`, install Obsidian, `make open`).
- **Changing the importer?** Read `CONTRIBUTING.md` and `docs/DESIGN.md`.

Tooling: use `make` (see `make help`); it wraps uv. `make setup` once, then
`make sync`, `make check`. Do not use pip directly.

Rules:

1. Never hand-edit generated files in `vaults/`. Hand-written vault files live in
   `config/vault/` and are copied into every vault (graph colours, logos and the
   CSS snippet are generated). Change `config/` and rebuild;
   importer changes belong in docsbrain (https://github.com/abuxton/obsidian-vault-docsbrain).
2. Config changes must keep `make check` green (`tests/test_config.py`).
3. Run `make check` before committing, and a real build of an affected
   product vault (`make sync VAULT=<slug>`), then check
   `vaults/hashicorp-<slug>/_meta/build-report.md`.
4. Do not run upstream's JavaScript; the importer only reads upstream files.
