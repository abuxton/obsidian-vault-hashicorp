# Design

## Goals

- One vault covering every HashiCorp product and edition (Community,
  Enterprise, HCP), latest version only.
- Useful to people in Obsidian and to agents reading files.
- Regenerated from upstream by one command; no hand-maintained content.
- The repository holds only the importer and organising tools; generated
  notes are built locally and never committed.
- Curated structure: hubs, groups, tags, properties and cross-links.

## Upstream facts the importer relies on

From [hashicorp/web-unified-docs](https://github.com/hashicorp/web-unified-docs):

- Content lives in `content/<source>/<version>/<content_dir>/...` for
  versioned sources and `content/<source>/<content_dir>/...` otherwise. There are
  ~84k `.mdx` files because every version is kept.
- `productConfig.mjs` lists each source's `contentDir`, `productSlug` and
  whether it is versioned. `config/products.yaml` mirrors what we need.
- `scripts/prebuild/gather-version-metadata.mjs` decides the latest version;
  `hcbrain/versions.py` ports it (newest stable wins, semver above Terraform
  Enterprise date versions).
- Navigation is in `data/<section>-nav-data.json` per source.
- Partials use `@include` and resolve against `<content_dir root>/partials`, or
  `content/global/partials` with `{{global}}`/`@global`.
- Shared Terraform pages use `<!-- BEGIN: TFC:only -->` and
  `<!-- BEGIN: TFEnterprise:only -->`; Vault uses version directives such as
  `<!-- BEGIN: Vault:>=v1.21.x -->`.
- Redirects are in `redirects.jsonc` per source.

## Vault shape

- **Note path = site URL.** `/vault/docs/secrets/kv` lives at
  `vault/docs/secrets/kv/kv.md`. This makes link rewriting exact, makes it easy
  for agents to go from a URL to a file, and keeps folders meaningful in the
  file explorer. Index pages use the Folder Notes convention
  (`folder/folder.md`).
- **Hubs in `_hubs/`.** Kept apart from page notes so names never collide
  with real pages. Product hub -> navigation hubs -> pages, and every page has
  an `up` property pointing to its navigation hub.
- **Properties over prose.** Product, source, edition, section and version are
  properties and tags, so Bases, Dataview and agents can filter without
  parsing text.
- **Callouts for components.** Obsidian has no tabs or alert components;
  callouts render well and survive as plain Markdown for agents.
- **External links stay external.** Tutorials, older versions and other sites
  keep absolute links, so nothing points at a missing note.
- **Images by URL.** Images point at raw.githubusercontent.com instead of being
  copied, keeping the vault small (~60 MB of Markdown for ~6,000 notes).
- **Deterministic output.** No build timestamps in notes; unchanged pages are
  not rewritten, so diffs show only real doc changes.

## Known gaps

- Terraform Enterprise release notes (`content/terraform-enterprise/releases`)
  sit outside version folders and are not imported yet.
- A few generated reference pages (for example the Vault Secrets Operator API
  reference) are built upstream at deploy time and are not in the repo; links
  to them stay external.
- Validated Designs and Well-Architected Framework URLs are inferred from their
  navigation data; spot-check them against the site.
- Edition tagging is per source plus Enterprise badges on the page. Finer
  tagging (for example `TFC:only` blocks inside shared pages) is a possible
  improvement.
- Interactive components without a Markdown equivalent (for example
  `<Selector>` widgets) are unwrapped to their text.

## Next steps

1. Tooling to organise the generated vault (curation on top of the import).
2. Agent extras: per-product summary notes, and an MCP-friendly search index
   built from `_meta/index.jsonl`.
3. Import Terraform Enterprise release notes and other non-versioned extras.
