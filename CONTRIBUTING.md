# Contributing

Thanks for helping. The one rule that matters most: **never edit generated
notes in `brain/` by hand**. Everything there except `brain/AGENTS.md` and
`brain/.obsidian/` is overwritten on the next build. Fix the importer or the
config instead.

## Set up

Install [uv](https://docs.astral.sh/uv/) (`brew install uv`), then:

```sh
make setup                 # uv sync: Python 3.12, PyYAML, pytest, ruff in .venv
make check                 # lint + unit tests (what CI runs), no network
make sync PRODUCTS=vault   # real build of one product
```

Add a dependency with `uv add <pkg>` (or `uv add --dev <pkg>` for tooling) and
commit the updated `uv.lock`.

## Repository layout

```
config/products.yaml   products, groups and upstream sources (edit this to change coverage)
config/taxonomy.yaml   types, edition rules, colours and related products (the organiser)
config/certifications.yaml  which certification study guides are imported
hcbrain/
  cli.py               orchestrator: sync / fetch / build / status
  upstream.py          blobless + sparse git clone of web-unified-docs
  versions.py          "latest version" rules, ported from upstream
  mdx.py               MDX -> Obsidian Markdown (partials, directives, components)
  links.py             URL <-> note mapping, redirects, link rewriting
  build.py             writes notes, hubs, Home and _meta, cleans stale files
  organise.py          types, editions, cross-references, colours (.obsidian config)
  certifications.py    fetches certification study guides from developer.hashicorp.com
tests/                 pytest unit tests (no network)
brain/                 the Obsidian vault (generated, plus AGENTS.md and .obsidian/app.json etc.)
docs/                  usage and design docs
```

## Workflow

1. Create a branch.
2. Make the change, with a unit test in `tests/` for converter or link changes.
   Tests use tiny inline MDX snippets; copy the shape of an upstream snippet
   that misbehaves, not the whole page.
3. Run `make check`.
4. Run a real build for an affected product, for example
   `make sync PRODUCTS=terraform`, and look at:
   - `brain/_meta/build-report.md`: warnings and unresolved links should not
     grow without a reason;
   - a few changed notes in Obsidian.
5. Open a pull request describing what changed in the output (before/after
   snippet if the rendering changed).

## Adding a product or source

`make status` lists upstream folders that the config does not
cover. To add one:

1. If it is a new product, add it under `products:` (slug = the URL prefix on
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
| `<!-- BEGIN: TFC:only -->` etc. | kept only for the matching source, else removed |
| `<Note>`, `<Tip>`, `<Warning>`, `<Highlight>` | `> [!note]`, `> [!tip]`, `> [!warning]`, `> [!info]` |
| `<Tabs>` / `<Tab heading="X">` | one `> [!example] X` callout per tab |
| `<EnterpriseAlert />` | `> [!info] Enterprise` (inline: "(Enterprise)"), plus `edition/enterprise` tag |
| other components | wrapper removed, content kept |
| `<PLACEHOLDER>` in prose | escaped so Obsidian shows it |
| fenced and inline code | never modified |
| `/product/...` links | wikilink if the page is in the brain, else absolute URL |
| `/img/...` images | raw.githubusercontent.com URL of the upstream file |

## Style

- Python 3.10+ (uv pins 3.12 via `.python-version`), standard library plus
  PyYAML only for the importer.
- `ruff` for linting (`make lint`), line length 120.
- Keep the importer deterministic: same upstream commit, same output bytes.
