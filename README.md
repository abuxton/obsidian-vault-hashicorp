# HashiCorp docs brain (Obsidian vault)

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

## Quick start

Requirements: Python 3.10+ and git.

```sh
git clone https://github.com/abuxton/obsidian-vault-hashicorp.git
cd obsidian-vault-hashicorp
python3 -m pip install -r requirements.txt

# Fetch upstream and build everything (about 30 seconds, ~6,000 notes)
python3 -m hcbrain sync          # or: make sync, or: bin/hcbrain sync

# Or just a couple of products while you try it out
python3 -m hcbrain sync --products vault,terraform
```

Then open the `brain/` folder as a vault in Obsidian and start at **Home**.

## What you get

```
brain/
├── Home.md                       start here: products by group and edition
├── AGENTS.md                     how the vault is laid out (for agents and people)
├── _hubs/                        product hubs and navigation hubs
├── terraform/ vault/ consul/ ... one note per docs page, path = site URL
└── _meta/                        index.jsonl, build.json, build-report.md
```

Each note keeps the upstream title and description and adds properties
(`product`, `source`, `section`, `edition`, `version`, `url`, `up`, `tags`).
See [brain/AGENTS.md](brain/AGENTS.md) for the full schema.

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

The core **Bases** plugin is enabled and can build tables from the same
properties without any community plugin.

## Publishing and licence

The importer code in this repository is the project's own. The generated notes
are derived from hashicorp/web-unified-docs, which is licensed under the
[Business Source License 1.1](https://github.com/hashicorp/web-unified-docs/blob/main/LICENSE).
For now generated content is **not committed** (`brain/` is git-ignored apart
from the guide files); everyone builds locally. Committing the generated vault,
or publishing it from a scheduled GitHub Action, is a separate decision.

## Status

This is the first cut of the importer. Known gaps are tracked in
[docs/DESIGN.md](docs/DESIGN.md#known-gaps).
