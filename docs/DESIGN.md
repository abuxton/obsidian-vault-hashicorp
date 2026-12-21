# Design

## Goals

- One vault covering every HashiCorp product and edition (Community,
  Enterprise, HCP), latest version only.
- Useful to people in Obsidian and to agents reading files.
- Regenerated from upstream by one command; no hand-maintained content.
- The repository holds only the importer and organising tools; generated
  notes are built locally and never committed.
- Curated structure: hubs, groups, tags, properties and cross-links.

## Tooling

The importer is [docsbrain](https://github.com/abuxton/obsidian-vault-docsbrain), a generic toolkit with one adapter
per docs layout. This brain uses its `mdx` adapter. This repository holds
`config/brain.yaml` and `config/taxonomy.yaml`, which say what to import and
how to organise it, plus the hand-written guide files. Earlier versions carried
their own copy of the importer; the vault it builds is the same, except that
navigation hubs no longer collide with product hubs and `/img` links resolve.

## Upstream facts the importer relies on

From [hashicorp/web-unified-docs](https://github.com/hashicorp/web-unified-docs):

- Content lives in `content/<source>/<version>/<content_dir>/...` for
  versioned sources and `content/<source>/<content_dir>/...` otherwise. There are
  ~84k `.mdx` files because every version is kept.
- `productConfig.mjs` lists each source's `contentDir`, `productSlug` and
  whether it is versioned. `config/brain.yaml` mirrors what we need.
- `scripts/prebuild/gather-version-metadata.mjs` decides the latest version;
  the docsbrain mdx adapter ports it (newest stable wins, semver above Terraform
  Enterprise date versions).
- Navigation is in `data/<section>-nav-data.json` per source.
- Partials use `@include` and resolve against `<content_dir root>/partials`, or
  `content/global/partials` with `{{global}}`/`@global`.
- Shared Terraform pages use `<!-- BEGIN: TFC:only -->` and
  `<!-- BEGIN: TFEnterprise:only -->`; Vault uses version directives such as
  `<!-- BEGIN: Vault:>=v1.21.x -->`. Which source each tag belongs to is
  `adapter.options.directive_tags` in `config/brain.yaml`; docsbrain knows none.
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

## Organiser

The docsbrain organiser runs inside every build, driven by
`config/taxonomy.yaml`:

- **Types.** The first regex that matches a page's URL below the product slug
  gives its `type` (api, cli, client, install, configuration, concepts,
  security, integrations, operations, reference, release-notes, guides) and a
  `type/<id>` tag.
- **Editions.** Sources set the base edition. For sources that document both
  Community and Enterprise (Vault, Consul, Nomad, Boundary) `edition/enterprise`
  marks only Enterprise-specific pages: an Enterprise badge or `/enterprise/` in
  the URL. `/cloud/` and `/cloud-docs/` pages get `edition/hcp`.
- **Cross-references.** Validated Design pages get `related` (their product hub)
  and an `hvd/<product>` tag; product hubs list them. Product hubs link their
  related products, their "by type" hub, their certification guides and a
  learning-guides index of every tutorial the docs link to (with citing notes).
- **Hubs across products.** `_hubs/All - <type>`, `_hubs/All - <edition>`,
  `_hubs/All - Validated designs by product`, `_hubs/All - Learning guides`,
  `_hubs/All - Certifications`, all linked from Home.
- **Colours.** Graph colour groups per product (hubs in white). Validated
  Design notes about a product use that product's colour a shade lighter
  (the `hvd` collection's `lighten` in the taxonomy), so HVD material stands out by product. A CSS
  snippet colouring product folders and `product/`, `type/` and `edition/`
  tags. Written into `.obsidian/` by merging, so other graph settings you change
  in Obsidian survive a rebuild. The graph starts with tags shown
  (`showTags`); these defaults are applied once, so switching them off sticks.

## Certification study guides

The mdx adapter's certification importer imports only the certification study material, as
agreed: from developer.hashicorp.com/certifications it follows each
certification to its tutorial collection and imports pages whose slug matches
`study` or `review` (`adapter.certifications` in `config/brain.yaml`). The article HTML is
converted to Markdown, links to docs become wikilinks (links pinned to an older
docs version go to the latest note), and every docs note a guide links to gets a
`study_guides` property pointing back. Pages are cached in
`.cache/hashicorp-brain/certifications`, so offline builds reuse the last copy. All other
tutorials remain external links.

## Known gaps

- Older Terraform Enterprise release notes (`content/terraform-enterprise/releases`
  and dated versions) sit outside the latest version folder and are not imported.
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
3. Map exam objectives (for example "Vault Associate 1e") onto the docs notes
   they cite, as properties.
