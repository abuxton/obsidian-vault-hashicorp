# Agent guide for this repository

This repo builds an Obsidian vault (`brain/`) from hashicorp/web-unified-docs.

- **Using the docs?** Read `brain/AGENTS.md`; it describes the vault layout and
  note properties. Search `brain/_meta/index.jsonl` to find pages.
- **Setting the brain up for a user?** Follow `llms.txt` (clone, `make setup`,
  `make sync`, install Obsidian, `make open`).
- **Changing the importer?** Read `CONTRIBUTING.md` and `docs/DESIGN.md`.

Tooling: use `make` (see `make help`); it wraps uv. `make setup` once, then
`make sync`, `make check`. Do not use pip directly.

Rules:

1. Never hand-edit generated files in `brain/`. Only `brain/AGENTS.md`,
   `brain/.obsidian/app.json` and `core-plugins.json` are hand-written (graph
   colours and the CSS snippet are generated). Change `config/` and rebuild;
   importer changes belong in docsbrain (https://github.com/abuxton/obsidian-vault-docsbrain).
2. Config changes must keep `make check` green (`tests/test_config.py`).
3. Run `make check` before committing, and a real build of an affected
   product (`make sync PRODUCTS=<slug>`), then check
   `brain/_meta/build-report.md`.
4. Do not run upstream's JavaScript; the importer only reads upstream files.
