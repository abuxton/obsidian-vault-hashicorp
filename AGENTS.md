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
   colours and the CSS snippet are generated). Change `hcbrain/` or `config/`
   and rebuild.
2. Converter or link changes need a unit test in `tests/` (no network).
3. Run `make check` before committing, and a real build of an affected
   product (`make sync PRODUCTS=<slug>`), then check
   `brain/_meta/build-report.md`.
4. Do not run upstream's JavaScript; the importer only reads upstream files.
