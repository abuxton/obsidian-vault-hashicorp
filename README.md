# HashiCorp docs brain (Obsidian vault)

[![CI](https://img.shields.io/github/actions/workflow/status/abuxton/obsidian-vault-hashicorp/ci.yml?branch=main&label=CI)](https://github.com/abuxton/obsidian-vault-hashicorp/actions/workflows/ci.yml)
[![License](https://img.shields.io/github/license/abuxton/obsidian-vault-hashicorp)](https://github.com/abuxton/obsidian-vault-hashicorp/blob/main/LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org)
[![Built with docsbrain](https://img.shields.io/badge/built_with-docsbrain_v0.1.1-blue)](https://github.com/abuxton/obsidian-vault-docsbrain)
[![Obsidian](https://img.shields.io/badge/Obsidian-vault-7C3AED?logo=obsidian&logoColor=white)](https://obsidian.md)

An [Obsidian](https://obsidian.md) vault built from
[hashicorp/web-unified-docs](https://github.com/hashicorp/web-unified-docs), the
source of <https://developer.hashicorp.com>. It is meant to be a reusable "brain"
for both people browsing in Obsidian and AI agents that need grounded,
linkable HashiCorp documentation.

- **All products**: Terraform (CLI, HCP Terraform, Enterprise, CDKTF, plugin
  SDKs, MCP server...), Vault, Consul, Nomad, Packer, Vagrant, Boundary,
  Sentinel, Vault Radar, HCP, Validated Designs and the Well-Architected
  Framework.
- **All editions**: Community, Enterprise and HCP, tagged on every note.
- **Latest version only**, chosen the same way developer.hashicorp.com does.
- **Fully generated**: a single orchestrator command rebuilds the vault from
  upstream. Nothing is maintained by hand except the importer and a few guide
  files.
- **Curated structure**: a Home note, product hubs, navigation hubs that mirror
  the site's sidebars, groups, tags, properties, and wikilinks between pages.
- **Organised and colourised**: every note gets a type (API, CLI, clients and
  SDKs, install, configuration, concepts, security, integrations, operations,
  reference, release notes), refined editions (Community, Enterprise, HCP),
  cross-product hubs per type and edition, Validated Designs linked to their
  products, and product colours in the graph, file explorer and tags.
- **Certification study guides**: the learning paths and exam content lists for
  each HashiCorp certification are imported from developer.hashicorp.com, with
  every resource linked to the matching docs note (and back). Other tutorials
  stay as external links, indexed per product.

![Obsidian graph view of the HashiCorp docs brain, with tags shown](docs/images/graph.png)

_Graph of notes generated from [hashicorp/web-unified-docs](https://github.com/hashicorp/web-unified-docs), © HashiCorp, Inc., licensed under the [Business Source License 1.1](https://github.com/hashicorp/web-unified-docs/blob/main/LICENSE)._

## Quick start

**Using an AI agent?** Point it at [llms.txt](llms.txt). It has the full setup
for any agent: clone, `make setup`, `make sync`, install Obsidian and open the
vault. For example, tell your agent:

```text
Fetch https://raw.githubusercontent.com/abuxton/obsidian-vault-hashicorp/main/llms.txt and follow it to set up the HashiCorp docs brain.
```

or read it yourself with
`curl -fsSL https://raw.githubusercontent.com/abuxton/obsidian-vault-hashicorp/main/llms.txt`.

By hand:

Requirements: git, make and [uv](https://docs.astral.sh/uv/)
(`brew install uv`, or `curl -LsSf https://astral.sh/uv/install.sh | sh`).
uv installs the right Python and dependencies for you.

```sh
git clone https://github.com/abuxton/obsidian-vault-hashicorp.git
cd obsidian-vault-hashicorp
make setup                       # uv sync: Python 3.12 + dependencies in .venv

# Fetch upstream and build everything (about 30 seconds, ~6,000 notes)
make sync

# Or just one product vault while you try it out
make sync VAULT=vault
```

`make help` lists every target. Without make, use `uv run docsbrain sync`.

Then run `make open` to see what opening the vaults will change, and
`make open Y=1` to register the hub and every product vault with Obsidian and
open the hub at **Home** (install Obsidian first, for example
`brew install --cask obsidian`). `make open-vault Y=1` opens the HashiCorp Vault
product vault instead. You can also open a folder by hand with Obsidian's
"Open folder as vault", but links between vaults only work for vaults Obsidian
knows.

## What you get

One Obsidian vault per product, plus a hub. "Vault" below means an Obsidian
vault; HashiCorp Vault is the product in `vaults/hashicorp-vault/`.

```
vaults/
├── hashicorp-hub/                start here: one note (and logo) per product vault
├── hashicorp-terraform/          one Obsidian vault per product:
│   ├── Home.md                   this product, cross-product hubs, other vaults
│   ├── AGENTS.md                 how the vault is laid out (for agents and people)
│   ├── _hubs/                    product, navigation, type, edition, certification hubs
│   ├── terraform/...             one note per docs page, path = site URL
│   └── _meta/                    index.jsonl, build.json, build-report.md
├── hashicorp-vault/ hashicorp-consul/ ...
```

A link from one product to another (for example a Terraform page that links to a
Vault page) opens the other product's vault at that page.

Each note keeps the upstream title and description and adds properties
(`product`, `source`, `section`, `type`, `edition`, `version`, `url`, `up`,
`related`, `study_guides`, `tags`).
See [config/vault/AGENTS.md](config/vault/AGENTS.md) (copied into every vault) for the full schema.

## Documentation

- [Usage](docs/USAGE.md): commands, options, partial builds, working offline,
  using the brain with agents.
- [Design](docs/DESIGN.md): how the importer works and why the vault is shaped
  the way it is.
- [Contributing](CONTRIBUTING.md): developing the importer, tests, adding
  products.

## Suggested Obsidian plugins

The vault works with core Obsidian only. These community plugins make it nicer:

| Plugin | Why |
| --- | --- |
| [Folder Notes](https://github.com/LostPaul/obsidian-folder-notes) | Index pages are stored as `folder/folder.md`, so clicking a folder opens its overview |
| [Front Matter Title](https://github.com/snezhig/obsidian-front-matter-title) | Show the `title` property instead of the file name in the explorer and graph |
| [Dataview](https://github.com/blacksmithgu/obsidian-dataview) | Query notes by `product`, `edition`, `section` (for example "all HCP pages") |
| [Breadcrumbs](https://github.com/SkepticMystic/breadcrumbs) | Uses the `up` property to show Home > product > section trails |
| [Omnisearch](https://github.com/scambier/obsidian-omnisearch) | Fast full-text search across ~6,000 notes |

Colours come from a CSS snippet (`.obsidian/snippets/hashicorp-brain.css`) and graph
colour groups that every build writes from `config/taxonomy.yaml`. The snippet
is switched on automatically; if not, enable it under Settings > Appearance >
CSS snippets.

### Graph layout

Every vault's graph uses a spread-out "galaxy" layout (strong repel, loose
links, small nodes, labels that fade in on zoom), and the hub uses big, well
spaced logo nodes. Both are set under `graph:` in `config/brain.yaml`
(`obsidian.graph` and `hub.graph`) and applied on the next `make sync`. Reload
the vault afterwards; changes you make in Obsidian's graph settings stick until
those config values change.

### Product logos in the graph

Each product vault's note in the hub vault, and each product hub, carries its
product logomark (`image:` property, files in `_assets/logos/`), so the hub
vault's graph is one logo per product. The logos come from HashiCorp's
[product logo pack](https://www.hashicorp.com/en/brand/hcp-product-logos),
downloaded into `.cache/` at build time and never committed; they are used
unmodified, so check HashiCorp's [trademark policy](https://www.hashicorp.com/trademark-policy)
before sharing a built vault. Sentinel, HCP, Validated Designs and the
Well-Architected Framework have no logomark in the pack and stay coloured dots.

The core graph cannot draw images, so the logos need the
[Extended Graph](https://github.com/ElsaTam/obsidian-extended-graph) plugin.
`make plugins` explains what it would install and `make plugins Y=1` installs
it into the hub vault with images switched on. It stays out of the product
vaults, whose graphs are too big for it. Turn on community plugins once in
Obsidian if it asks, then reload the vault. To undo, disable or delete the
plugin in Settings > Community plugins.

The core **Bases** plugin is enabled and can build tables from the same
properties without any community plugin.

## What this repository holds

This repository holds the configuration for the vault (`config/`), the
hand-written guide files and the make targets. The importer itself is
[docsbrain](https://github.com/abuxton/obsidian-vault-docsbrain), a separate MIT-licensed toolkit that uv installs as a
dependency; its `mdx` adapter reads the web-unified-docs layout. The generated notes are never committed: `vaults/` is git-ignored and the
hand-written guide files live in `config/vault/`, and everyone builds the vault locally with
`make sync`. The certification study guides are fetched from
developer.hashicorp.com at build time (cached in `.cache/hashicorp-brain/certifications`).

## Licence

The tooling in this repository (config, Makefile and guide files) and the
docsbrain importer is released under the [MIT License](LICENSE).

The vault it builds is not. Its notes are derived from
hashicorp/web-unified-docs and developer.hashicorp.com, which HashiCorp
licenses under the
[Business Source License 1.1](https://github.com/hashicorp/web-unified-docs/blob/main/LICENSE).
That is why the generated notes are built locally and never committed here.
If you share a built vault, follow HashiCorp's licence terms.

## Status

This is the first cut of the importer. Known gaps are tracked in
[docs/DESIGN.md](docs/DESIGN.md#known-gaps).
