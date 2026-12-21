# Contributing

Thanks for helping. The one rule that matters most: **never edit generated
notes in `vaults/` by hand**. Everything there is overwritten on the next build;
hand-written vault files live in `config/vault/` and are copied into every vault. Fix the importer or the
config instead.

## Set up

Install [uv](https://docs.astral.sh/uv/) (`brew install uv`), then:

```sh
make setup                 # uv sync: Python 3.12, docsbrain, pytest, ruff in .venv
make check                 # lint + config tests (what CI runs), no network
make sync PRODUCTS=vault   # real build of one product
```

Add a dependency with `uv add <pkg>` (or `uv add --dev <pkg>` for tooling) and
commit the updated `uv.lock`.

## Repository layout

```
config/brain.yaml      brain name, upstream, licence, adapter options (certification
                       study guides), groups, products and their upstream sources
config/taxonomy.yaml   types, edition rules, collections (validated designs),
                       colours and related products (the organiser)
tests/                 checks that the config loads and hangs together (no network)
config/vault/           hand-written files copied into every vault (AGENTS.md, .obsidian/app.json etc.)
vaults/                 the generated Obsidian vaults: one per product plus hashicorp-hub/
docs/                  usage and design docs
```

The importer is [docsbrain](https://github.com/abuxton/obsidian-vault-docsbrain), installed by uv from a
tagged release (see `[tool.uv.sources]` in `pyproject.toml`). Converter, link
and hub changes go there, with their unit tests; this repository only pins the
version. To try a local docsbrain checkout, point the source at it:

```sh
uv add --editable ../obsidian-vault-docsbrain   # undo with: git checkout pyproject.toml uv.lock && uv sync
```

## Workflow

1. Create a branch.
2. Make the change. Converter or link bugs are fixed in docsbrain, with a
   unit test there; then bump the pinned tag here.
3. Run `make check`.
4. Run a real build for an affected product, for example
   `make sync PRODUCTS=terraform`, and look at:
   - `vaults/hashicorp-<product>/_meta/build-report.md`: warnings and unresolved links should not
     grow without a reason;
   - a few changed notes in Obsidian.
5. Open a pull request describing what changed in the output (before/after
   snippet if the rendering changed).

## Adding a product or source

`make status` lists upstream folders that the config does not
cover. To add one:

1. If it is a new product, add it under `products:` in `config/brain.yaml` (slug = the URL prefix on
   developer.hashicorp.com) and put it in a `groups:` entry.
2. Add a `sources:` entry:
   - `id`: the folder name under upstream `content/`;
   - `versioned`: `true` if that folder contains version folders;
   - `content_dir`: the folder (inside the version folder) that maps to the
     product's URL root, see upstream `productConfig.mjs` (`contentDir`);
   - `editions`: `community`, `enterprise` and/or `hcp`;
   - `label`: how hubs name it.
3. Run `make sync PRODUCTS=<slug>` and check the hub and build report.

## Converter conventions

| Upstream | Obsidian |
| --- | --- |
| `@include 'x.mdx'`, `{{global}}/x.mdx` | partial inlined |
| `<!-- BEGIN: TFC:only -->` etc. | kept only for the source `adapter.options.directive_tags` maps the tag to, else removed |
| `<Note>`, `<Tip>`, `<Warning>`, `<Highlight>` | `> [!note]`, `> [!tip]`, `> [!warning]`, `> [!info]` |
| `<Tabs>` / `<Tab heading="X">` | one `> [!example] X` callout per tab |
| `<EnterpriseAlert />` | `> [!info] Enterprise` (inline: "(Enterprise)"), plus `edition/enterprise` tag (`adapter.options.badges`) |
| other components | wrapper removed, content kept |
| `<PLACEHOLDER>` in prose | escaped so Obsidian shows it |
| fenced and inline code | never modified |
| `/product/...` links | wikilink if the page is in the brain, else absolute URL |
| `/img/...` images | raw.githubusercontent.com URL of the upstream file |

## Style

- Python 3.11+ (uv pins 3.12 via `.python-version`).
- `ruff` for linting the tests (`make lint`), line length 120.
- Keep config comments current: they are the documentation for each setting.
