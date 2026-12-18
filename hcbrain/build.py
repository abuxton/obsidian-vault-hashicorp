"""Build the Obsidian brain from a checked-out upstream."""

from __future__ import annotations

import json
import logging
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from itertools import product as cartesian
from pathlib import Path
from urllib.parse import quote

import yaml

from .config import Config, Product
from .links import (
    HTML_SRC_RE,
    IMAGE_RE,
    Linker,
    Target,
    load_redirects,
    note_path_for,
    url_for,
)
from .mdx import Doc, PageContext, convert
from .upstream import ResolvedSource

log = logging.getLogger(__name__)

RAW_BASE = "https://raw.githubusercontent.com/hashicorp/web-unified-docs/{ref}/"
HUBS_DIR = "_hubs"
META_DIR = "_meta"
MANIFEST = f"{META_DIR}/manifest.txt"
SKIP_FILES = {"README.md", "AGENTS.md", "CLAUDE.md", "SETUP.md", "CONTRIBUTING.md"}


@dataclass
class Page:
    rs: ResolvedSource
    file: Path
    rel: str  # path relative to content_root
    url: str
    note: str
    doc: Doc

    @property
    def section(self) -> str:
        parts = self.url.strip("/").split("/")
        return parts[1] if len(parts) > 1 else ""


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def _safe_name(text: str) -> str:
    return re.sub(r'[\\/:*?"<>|#^\[\]]', "-", text).strip()


def _yaml(data: dict) -> str:
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=10_000).strip()


def _wikilink(note: str, alias: str | None = None) -> str:
    return f"[[{note}|{alias}]]" if alias else f"[[{note}]]"


def collect_files(rs: ResolvedSource) -> list[tuple[Path, str]]:
    root = rs.content_root
    if not root.is_dir():
        log.warning("%s: content dir %s missing", rs.source.id, root)
        return []
    out = []
    for f in sorted(root.rglob("*")):
        if f.suffix not in (".mdx", ".md") or not f.is_file():
            continue
        rel = f.relative_to(root).as_posix()
        parts = rel.split("/")
        if "partials" in parts or parts[0] in ("templates",) or f.name.startswith(("_", ".")):
            continue
        if f.name in SKIP_FILES or any(part.startswith(".") for part in parts):
            continue
        out.append((f, rel))
    return out


class Builder:
    def __init__(self, config: Config, upstream_dir: Path, out_dir: Path, ref_for_assets: str = "main"):
        self.config = config
        self.up_dir = upstream_dir
        self.out = out_dir
        self.asset_ref = ref_for_assets
        self.pages: list[Page] = []
        self.index: dict[str, Page] = {}
        self.written: list[str] = []
        self.warnings: list[str] = []

    # -- phase 1: convert -------------------------------------------------
    def load(self, resolved: list[ResolvedSource]) -> None:
        global_partials = self.up_dir / "content" / "global" / "partials"
        for rs in resolved:
            product = self.config.products[rs.source.product]
            ctx = PageContext(
                source_id=rs.source.id,
                product=product.slug,
                version=rs.version,
                partials_dir=rs.partials_dir,
                global_partials_dir=global_partials,
                content_root=rs.content_root,
                upstream_content_dir=self.up_dir / "content",
            )
            files = collect_files(rs)
            log.info("%-28s %-12s %5d pages", rs.source.id, rs.version or "(unversioned)", len(files))
            for f, rel in files:
                try:
                    doc = convert(f.read_text(encoding="utf-8"), ctx, product.title)
                except Exception as exc:  # noqa: BLE001 - keep going; report at the end
                    self.warnings.append(f"{rs.source.id}/{rel}: conversion failed: {exc}")
                    continue
                for w in doc.warnings:
                    self.warnings.append(f"{rs.source.id}/{rel}: {w}")
                page = Page(rs, f, rel, url_for(rel, product.slug), note_path_for(rel, product.slug), doc)
                if page.url in self.index:
                    self.warnings.append(
                        f"duplicate URL {page.url}: {rs.source.id}/{rel} ignored "
                        f"(kept {self.index[page.url].rs.source.id}/{self.index[page.url].rel})"
                    )
                    continue
                self.index[page.url] = page
                self.pages.append(page)

    # -- phase 2: write ---------------------------------------------------
    def write(self, resolved: list[ResolvedSource], upstream_commit: str, upstream_date: str) -> dict:
        redirects: dict[str, str] = {}
        for rs in resolved:
            if rs.redirects_file.is_file():
                redirects.update(load_redirects(rs.redirects_file.read_text(encoding="utf-8")))
        targets = {url: Target(p.note, p.doc.headings) for url, p in self.index.items()}
        latest: dict[str, set[str]] = defaultdict(set)
        for rs in resolved:
            if rs.version:
                latest[rs.source.product].add(re.sub(r"\s*\(.*\)$", "", rs.version))
        linker = Linker(targets, redirects, self.config.site, set(self.config.products), latest)

        hub_names = self._hub_names(resolved)
        for page in self.pages:
            body = linker.rewrite_links(page.doc.body, page.url, targets[page.url])
            body = self._rewrite_images(body, page)
            text = self._note_text(page, body, hub_names)
            self._write(page.note + ".md", text)

        hubs = self._write_hubs(resolved, hub_names)
        self._write_home(hubs)
        stats = self._write_meta(resolved, upstream_commit, upstream_date, linker)
        return stats

    def _write(self, rel: str, text: str) -> None:
        path = self.out / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            path.write_text(text, encoding="utf-8")
        self.written.append(rel)

    # -- notes -----------------------------------------------------------
    def _rewrite_images(self, body: str, page: Page) -> str:
        def asset_url(url: str) -> str | None:
            if not url.startswith(("/img/", "/public/")):
                return None
            rel = url.split("?")[0].split("#")[0].lstrip("/")
            for cand in (page.rs.root / rel, page.rs.root / "public" / rel):
                if cand.is_file():
                    path = cand.relative_to(self.up_dir).as_posix()
                    return RAW_BASE.format(ref=self.asset_ref) + quote(path)
            return self.config.site + quote(url, safe="/-_.~%")

        def md(m: re.Match) -> str:
            new = asset_url(m.group("url"))
            return f"![{m.group('alt')}]({new})" if new else m.group(0)

        def html(m: re.Match) -> str:
            new = asset_url(m.group("url"))
            if not new:
                return m.group(0)
            return f"{m.group('attr')}={m.group('q')}{new}{m.group('q')}"

        return HTML_SRC_RE.sub(html, IMAGE_RE.sub(md, body))

    def _note_text(self, page: Page, body: str, hub_names: dict) -> str:
        src = page.rs.source
        product = self.config.products[src.product]
        fm = page.doc.frontmatter
        editions = list(src.editions)
        if page.doc.enterprise and "enterprise" not in editions:
            editions.append("enterprise")
        tags = [f"product/{product.slug}", *(f"edition/{e}" for e in editions)]
        if page.section:
            tags.append(f"section/{product.slug}/{page.section}")
        if product.group:
            tags.append(f"group/{product.group}")
        hub = self._hub_for(page, hub_names)
        data = {
            "title": page.doc.title or page.url.rsplit("/", 1)[-1],
            "description": str(fm.get("description") or "").strip() or None,
            "product": product.slug,
            "source": src.id,
            "section": page.section or None,
            "edition": editions or None,
            "version": page.rs.version or None,
            "url": self.config.site + page.url,
            "upstream_path": page.file.relative_to(self.up_dir).as_posix(),
            "last_modified": str(fm["last_modified"]) if fm.get("last_modified") else None,
            "up": f"[[{hub}]]" if hub else None,
            "tags": tags,
            "aliases": [page.doc.title] if page.doc.title else None,
        }
        data = {k: v for k, v in data.items() if v is not None}
        footer = f"\n---\n\nSource: <{self.config.site + page.url}>\n"
        return f"---\n{_yaml(data)}\n---\n\n{page.doc.render(body).rstrip()}\n{footer}"

    # -- hubs ------------------------------------------------------------
    def _hub_names(self, resolved: list[ResolvedSource]) -> dict:
        """Name every hub and work out the URL prefix each nav file covers."""
        names: dict = {}
        self.nav_plan: list[tuple[ResolvedSource, str, list, str, str]] = []
        for slug, product in self.config.products.items():
            names[("product", slug)] = f"{HUBS_DIR}/{_safe_name(product.title)}"
        for rs in resolved:
            product = self.config.products[rs.source.product]
            sections = self._nav_files(rs)
            for section, nav_file in sections.items():
                try:
                    nav = json.loads(nav_file.read_text(encoding="utf-8"))
                except json.JSONDecodeError as exc:
                    self.warnings.append(f"{nav_file}: bad nav JSON: {exc}")
                    continue
                label = rs.source.label
                name = label if len(sections) == 1 else f"{label} - {section}"
                if not name.lower().startswith(product.title.lower()):
                    name = f"{product.title} - {name}"
                hub = f"{HUBS_DIR}/{_safe_name(name)}"
                names[(rs.source.id, section)] = hub
                base = self._nav_base(product.slug, section, nav)
                self.nav_plan.append((rs, section, nav, base, hub))
        return names

    def _hub_for(self, page: Page, names: dict) -> str:
        best, best_len = names[("product", page.rs.source.product)], -1
        for rs, _section, _nav, base, hub in self.nav_plan:
            if rs.source.id != page.rs.source.id:
                continue
            if (page.url == base or page.url.startswith(base + "/")) and len(base) > best_len:
                best, best_len = hub, len(base)
        return best

    @staticmethod
    def _nav_files(rs: ResolvedSource) -> dict[str, Path]:
        if not rs.data_dir.is_dir():
            return {}
        return {
            f.name[: -len("-nav-data.json")]: f
            for f in sorted(rs.data_dir.glob("*-nav-data.json"))
        }

    def _nav_base(self, product: str, nav_name: str, nav: list) -> str:
        """Work out the URL prefix a nav file's relative paths hang off."""
        parts = nav_name.split("-")
        paths = [p for p in _iter_nav_paths(nav)][:40]
        best, best_hits = f"/{product}/{nav_name}", -1
        root_hits = sum(1 for p in paths if (f"/{product}" + ("/" + p if p else "")) in self.index)
        for seps in cartesian(["-", "/"], repeat=max(len(parts) - 1, 0)):
            name = parts[0] + "".join(s + p for s, p in zip(seps, parts[1:]))
            base = f"/{product}/{name}"
            hits = sum(1 for p in paths if (base + ("/" + p if p else "")) in self.index)
            if hits > best_hits:
                best, best_hits = base, hits
        if root_hits > best_hits:
            return f"/{product}"
        return best

    def _render_nav(self, items: list, base: str, used: set[str], depth: int = 0) -> list[str]:
        lines: list[str] = []
        indent = "  " * depth
        for item in items:
            if item.get("divider"):
                continue
            if "heading" in item:
                if depth == 0:
                    lines.append(f"\n### {item['heading']}\n")
                else:
                    lines.append(f"{indent}- **{item['heading']}**")
                continue
            title = str(item.get("title", "")).strip() or "Untitled"
            if "routes" in item:
                lines.append(f"{indent}- {title}")
                lines.extend(self._render_nav(item["routes"], base, used, depth + 1))
            elif "path" in item:
                url = base + ("/" + item["path"] if item["path"] else "")
                page = self.index.get(url.rstrip("/"))
                if page:
                    used.add(page.url)
                    lines.append(f"{indent}- {_wikilink(page.note, title)}")
                else:
                    lines.append(f"{indent}- [{title}]({self.config.site}{url})")
            elif "href" in item:
                href = item["href"]
                page = self.index.get(href.split("#")[0].split("?")[0].rstrip("/")) if href.startswith("/") else None
                if page:
                    used.add(page.url)
                    lines.append(f"{indent}- {_wikilink(page.note, title)}")
                else:
                    full = href if href.startswith("http") else self.config.site + href
                    lines.append(f"{indent}- [{title}]({full}) ↗")
        return lines

    def _write_hubs(self, resolved: list[ResolvedSource], names: dict) -> dict[str, dict]:
        """Write one hub per nav file and one hub per product. Returns product info for Home."""
        per_product: dict[str, dict] = defaultdict(lambda: {"sections": [], "pages": 0, "sources": []})
        for page in self.pages:
            per_product[page.rs.source.product]["pages"] += 1
        used_urls: set[str] = set()
        for rs in resolved:
            src = rs.source
            product = self.config.products[src.product]
            per_product[product.slug]["sources"].append(rs)
        for rs, section, nav, base, hub in self.nav_plan:
            src = rs.source
            product = self.config.products[src.product]
            lines = self._render_nav(nav, base, used_urls)
            title = hub.split("/", 1)[1]
            landing = self.index.get(base)
            fm = {
                "title": title,
                "type": "hub",
                "product": product.slug,
                "source": src.id,
                "section": base.split("/", 2)[2] if base.count("/") >= 2 else section,
                "edition": src.editions or None,
                "version": rs.version or None,
                "url": self.config.site + base,
                "up": f"[[{names[('product', product.slug)]}]]",
                "tags": ["hub", f"product/{product.slug}", *(f"edition/{e}" for e in src.editions)],
            }
            fm = {k: v for k, v in fm.items() if v is not None}
            intro = [f"# {title}", ""]
            intro.append(f"Navigation for **{src.label}** ({rs.version or 'unversioned'}), "
                         f"mirrored from [{base}]({self.config.site}{base}).")
            if landing:
                intro.append(f"\nStart here: {_wikilink(landing.note, landing.doc.title or 'Overview')}")
            text = f"---\n{_yaml(fm)}\n---\n\n" + "\n".join(intro) + "\n\n" + "\n".join(lines).strip() + "\n"
            self._write(hub + ".md", text)
            per_product[product.slug]["sections"].append((hub, src.label, section, rs))

        # product hubs
        for slug, info in per_product.items():
            product = self.config.products[slug]
            orphans = [p for p in self.pages if p.rs.source.product == slug and p.url not in used_urls]
            self._write(names[("product", slug)] + ".md",
                        self._product_hub(product, info, orphans))
        return per_product

    def _product_hub(self, product: Product, info: dict, orphans: list[Page]) -> str:
        editions = sorted({e for rs in info["sources"] for e in rs.source.editions})
        group = next((g for g in self.config.groups if g.id == product.group), None)
        fm = {
            "title": product.title,
            "type": "product-hub",
            "product": product.slug,
            "group": product.group or None,
            "edition": editions or None,
            "url": f"{self.config.site}/{product.slug}",
            "up": "[[Home]]",
            "tags": ["hub", f"product/{product.slug}", *([f"group/{product.group}"] if product.group else [])],
        }
        fm = {k: v for k, v in fm.items() if v is not None}
        out = [f"# {product.title}", "", product.description, ""]
        if group:
            out.append(f"Group: **{group.title}** · [[Home]]\n")
        out.append("## Sources and editions\n")
        out.append("| Source | Edition | Version | Pages |")
        out.append("| --- | --- | --- | --- |")
        counts = defaultdict(int)
        for p in self.pages:
            counts[p.rs.source.id] += 1
        for rs in info["sources"]:
            out.append(f"| {rs.source.label} | {', '.join(rs.source.editions) or '-'} | "
                       f"{rs.version or 'unversioned'} | {counts[rs.source.id]} |")
        out.append("\n## Navigation hubs\n")
        for hub, label, section, rs in info["sections"]:
            out.append(f"- {_wikilink(hub, hub.split('/', 1)[1])}")
        if orphans:
            out.append(f"\n## Pages not in any navigation ({len(orphans)})\n")
            out.append("Upstream publishes these pages but no nav file links to them.\n")
            for p in sorted(orphans, key=lambda p: p.url):
                out.append(f"- {_wikilink(p.note, p.doc.title or p.url)} `{p.url}`")
        out.append("\n## Find notes\n")
        out.append(f"- Tag: #product/{product.slug}")
        for e in editions:
            out.append(f"- Tag: #edition/{e}")
        return f"---\n{_yaml(fm)}\n---\n\n" + "\n".join(out).rstrip() + "\n"

    def _write_home(self, per_product: dict) -> None:
        out = [
            "---",
            _yaml({"title": "HashiCorp docs brain", "type": "home", "tags": ["hub"]}),
            "---",
            "",
            "# HashiCorp docs brain",
            "",
            ("Generated from [hashicorp/web-unified-docs](https://github.com/hashicorp/web-unified-docs), "
            "latest version of each product. Do not edit generated notes by hand; rebuild instead. "
            "See [[AGENTS]] for how this vault is laid out."),
            "",
        ]
        for g in self.config.groups:
            built = [s for s in g.products if s in per_product]
            if not built:
                continue
            out.append(f"## {g.title}\n")
            for slug in built:
                p = self.config.products[slug]
                out.append(f"- **{_wikilink(f'{HUBS_DIR}/{_safe_name(p.title)}', p.title)}**: {p.description} "
                           f"({per_product[slug]['pages']} notes)")
            out.append("")
        out += [
            "## By edition\n",
            "- Community (self-managed, free): #edition/community",
            "- Enterprise (self-managed, licensed): #edition/enterprise",
            "- HCP (HashiCorp-managed SaaS): #edition/hcp",
            "",
        ]
        self._write("Home.md", "\n".join(out))

    # -- meta --------------------------------------------------------------
    def _write_meta(self, resolved, commit: str, commit_date: str, linker: Linker) -> dict:
        rows = []
        for p in sorted(self.pages, key=lambda p: p.note):
            fm = p.doc.frontmatter
            rows.append(json.dumps({
                "note": p.note + ".md",
                "title": p.doc.title,
                "description": str(fm.get("description") or "").strip(),
                "product": p.rs.source.product,
                "source": p.rs.source.id,
                "edition": p.rs.source.editions,
                "url": self.config.site + p.url,
            }, ensure_ascii=False))
        self._write(f"{META_DIR}/index.jsonl", "\n".join(rows) + "\n")
        stats = {
            "upstream_repo": self.config.repo,
            "upstream_commit": commit,
            "upstream_commit_date": commit_date,
            "built_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
            "sources": {rs.source.id: rs.version or "unversioned" for rs in resolved},
            "notes": len(self.pages),
            "links": linker.stats,
            "warnings": len(self.warnings),
        }
        self._write(f"{META_DIR}/build.json", json.dumps(stats, indent=2) + "\n")
        top_unresolved = sorted(linker.unresolved.items(), key=lambda kv: -kv[1])[:200]
        report = ["# Build report", "", "```json", json.dumps(stats, indent=2), "```", ""]
        if top_unresolved:
            report += ["## Most-linked pages not in the brain", "",
                       "Internal links that fell back to developer.hashicorp.com (path: count).", ""]
            report += [f"- `{u}`: {n}" for u, n in top_unresolved]
            report.append("")
        if self.warnings:
            report += ["## Warnings", ""] + [f"- {w}" for w in self.warnings[:2000]] + [""]
        self._write(f"{META_DIR}/build-report.md", "\n".join(report))
        return stats

    # -- cleanup -----------------------------------------------------------
    def cleanup(self, rebuilt_products: set[str] | None) -> int:
        """Delete files we generated last time that this build did not produce.

        With ``rebuilt_products`` set (a partial build), only files inside those
        products' folders are considered, so other products are left alone.
        """
        manifest = self.out / MANIFEST
        old = set(manifest.read_text().split()) if manifest.is_file() else set()
        new = set(self.written)
        removed = 0
        for rel in sorted(old - new):
            top = rel.split("/", 1)[0]
            if rebuilt_products and top not in rebuilt_products and top not in (HUBS_DIR,):
                new.add(rel)  # keep tracking files from products we did not rebuild
                continue
            if rebuilt_products and top == HUBS_DIR:
                new.add(rel)
                continue
            path = self.out / rel
            if path.is_file():
                path.unlink()
                removed += 1
        # remove empty folders left behind
        for d in sorted((p for p in self.out.rglob("*") if p.is_dir()), key=lambda p: -len(p.parts)):
            if d.name.startswith(".") or any(part.startswith(".") for part in d.relative_to(self.out).parts):
                continue
            if not any(d.iterdir()):
                d.rmdir()
        manifest.parent.mkdir(parents=True, exist_ok=True)
        manifest.write_text("\n".join(sorted(new | {MANIFEST})) + "\n")
        return removed


def _iter_nav_paths(items: list):
    for item in items:
        if "path" in item:
            yield item["path"]
        if "routes" in item:
            yield from _iter_nav_paths(item["routes"])
