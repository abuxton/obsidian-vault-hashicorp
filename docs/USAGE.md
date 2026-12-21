# Usage

The orchestrator is the `docsbrain` command from [docsbrain](https://github.com/abuxton/obsidian-vault-docsbrain),
installed by [uv](https://docs.astral.sh/uv/) as a dependency of this repository. `make` is the front door:

```sh
make setup                           # once: uv sync (Python + dependencies)
make sync                            # fetch upstream and rebuild every vault in vaults/
make help                            # every target
```

For options make does not expose, call the command directly:

```sh
uv run docsbrain <command> [options]    # from the repository folder; it reads config/brain.yaml
```

## Commands

| Command | What it does |
| --- | --- |
| `sync` | Fetch the latest upstream, then build the brain. Use this normally. |
| `fetch` | Update the cached upstream clone only. |
| `build` | Rebuild from the cached clone without touching the network. |
| `open` | Open the hub vault (`make open`) or one product vault (`make open-<product>`) in the Obsidian app at Home. On its own it changes nothing: it prints what it would do on this machine. With `-y` (`make open Y=1`) it adds the hub and every built product vault to Obsidian's vault list (`obsidian.json`) and opens it. Obsidian must be closed the first time, because it only reads its vault list at start-up; `--restart` (`make open Y=1 RESTART=1`) quits it for you on macOS. |
| `status` | Print each source and the version that would be imported, and any upstream folders that `config/brain.yaml` does not cover. |

## Options

| Option | Default | Meaning |
| --- | --- | --- |
| `-p, --products vault,terraform` | all | Only import these product slugs. Other products already built are left alone. `make sync VAULT=<product>` builds one product vault. |
| `--vaults-dir PATH` | `vaults/` | Where the vaults are written. |
| `--cache PATH` | `.cache/` | Where upstream data lives (the clone is `.cache/web-unified-docs`, set by `upstream.clone_dir`). |
| `--offline` | off | Use the cached clone even for `sync`. |
| `-c, --config FILE` | `config/brain.yaml` | Products, sources and adapter options. |
| `-v, --verbose` | off | Debug logging, including every git command. |

Make targets accept `PRODUCTS=`: `make sync PRODUCTS=vault,consul`.

## What a run does

1. **Fetch.** A shallow, blobless clone of web-unified-docs (no file contents
   yet). Later runs fetch only the newest commit.
2. **Pick versions.** For each source in `config/brain.yaml`, list the
   version folders from git and choose the latest stable one, using the same
   rules as upstream's `gather-version-metadata.mjs`.
3. **Sparse checkout.** Download only those version folders plus shared
   partials. That is roughly 7% of the upstream repository.
4. **Convert.** Each `.mdx` page becomes a Markdown note: partials are inlined,
   edition-specific blocks are kept or dropped for the right product, JSX
   components become Obsidian callouts, and code blocks are left untouched.
5. **Link.** Site links become wikilinks when the target page is in the brain
   (following upstream redirects), and absolute developer.hashicorp.com links
   otherwise. Heading anchors map to Obsidian heading links.
6. **Hubs.** Navigation hubs are generated from upstream `*-nav-data.json`
   files, plus a hub per product and the Home note.
7. **Clean up.** Notes that disappeared upstream are deleted, using
   `_meta/manifest.txt` in each vault. Hand-written files are never touched.

After a run, read each vault's `_meta/build-report.md` for warnings (missing partials,
duplicate URLs) and the internal links that could not be resolved.

## Keeping the brain fresh

Run `make sync` whenever you want the latest docs. It is idempotent: files whose
content did not change are not rewritten, so timestamps only move for pages that
really changed. Generated notes are git-ignored and never committed.

## Using the brain with agents

- Point the agent at `config/vault/AGENTS.md` first; it explains the layout and the
  note properties.
- `vaults/*/_meta/index.jsonl` has one line per note (`note`, `title`,
  `description`, `product`, `source`, `edition`, `url`). It is the cheapest way
  to find the right page:

  ```sh
  grep -i 'kv' vaults/hashicorp-vault/_meta/index.jsonl
  ```

- Every note carries its canonical `url`, so answers can cite
  developer.hashicorp.com.
- Restrict by edition with the `edition` property or the `edition/*` tags.

## Troubleshooting

- **`git` errors on fetch**: delete `.cache/` (`rm -rf .cache`) and run `sync`
  again; the clone is disposable.
- **A product is missing**: run `make status`. If upstream added a
  new folder it is listed as not covered by the config; add a source for
  it (see [CONTRIBUTING.md](../CONTRIBUTING.md#adding-a-product-or-source)).
- **Obsidian shows raw HTML or odd blocks**: check the page's `upstream_path`
  and open an issue with the snippet; the converter is the `mdx` adapter in docsbrain.
