"""Organise the brain: types, editions, colours, cross-references, learning guides.

Runs inside every build (see :mod:`hcbrain.build`), driven by
``config/taxonomy.yaml``, so the organisation is regenerated with the content
and never maintained by hand.

What it adds:

* a ``type`` for every note (api, cli, client, install, ...) with a
  ``type/<id>`` tag, and extra ``edition/*`` tags from the URL;
* ``related`` links on Validated Design notes to the product they cover;
* per product: a "by type" hub, a "Learning guides" hub listing every tutorial
  the docs link to (with the notes that cite it), and extra sections on the
  product hub (types, validated designs, learning guides, related products);
* cross-product hubs: one per type (all API references, all CLIs...), one per
  edition, and a learning-guides index;
* Obsidian colours: graph colour groups per product, and a CSS snippet that
  colours product folders, tags and hub links.
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .config import REPO_ROOT

DEFAULT_TAXONOMY = REPO_ROOT / "config" / "taxonomy.yaml"
# Graph settings the brain starts with. Bump the version to re-apply them once
# to existing vaults; users' later changes in Obsidian are kept otherwise.
GRAPH_DEFAULTS = {"showTags": True, "hideUnresolved": True}
GRAPH_DEFAULTS_VERSION = 2
TUTORIAL_LINK_RE = re.compile(
    r"\[(?P<text>[^\]\n]*)\]\((?P<url>https://developer\.hashicorp\.com/(?P<product>[a-z0-9-]+)/tutorials(?:/[^)\s#?]*)?)[^)]*\)"
)


@dataclass
class TypeRule:
    id: str
    title: str
    regex: re.Pattern


@dataclass
class Taxonomy:
    types: list[TypeRule]
    editions: dict[str, re.Pattern]
    product_colors: dict[str, str]
    type_colors: dict[str, str]
    edition_colors: dict[str, str]
    related: dict[str, list[str]]
    hvd_lighten: float = 0.45

    def hvd_color(self, product: str) -> str | None:
        """The product's colour a shade lighter, for Validated Designs about it."""
        base = self.product_colors.get(product)
        return lighten(base, self.hvd_lighten) if base else None

    def type_title(self, type_id: str) -> str:
        return next((t.title for t in self.types if t.id == type_id), type_id)


def load_taxonomy(path: Path = DEFAULT_TAXONOMY) -> Taxonomy:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    colors = raw.get("colors", {})
    return Taxonomy(
        types=[TypeRule(t["id"], t["title"], re.compile(t["match"])) for t in raw["types"]],
        editions={k: re.compile(v) for k, v in raw.get("editions", {}).items()},
        product_colors=colors.get("products", {}),
        type_colors=colors.get("types", {}),
        edition_colors=colors.get("editions", {}),
        related={k: list(v) for k, v in raw.get("related", {}).items()},
        hvd_lighten=float(colors.get("hvd_lighten", 0.45)),
    )


def lighten(hex_color: str, amount: float) -> str:
    """Mix a ``#RRGGBB`` colour with white; ``amount`` 0 keeps it, 1 is white."""
    h = hex_color.lstrip("#")
    rgb = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{round(c + (255 - c) * amount):02X}" for c in rgb)


def classify(url_path: str, taxonomy: Taxonomy) -> str:
    """Type id for a site path such as ``/vault/api-docs/secret/kv``."""
    # Match below the product so a product slug never decides the type.
    below = "/" + url_path.strip("/").partition("/")[2]
    for rule in taxonomy.types:
        if rule.regex.search(below):
            return rule.id
    return taxonomy.types[-1].id


def url_editions(url_path: str, taxonomy: Taxonomy) -> list[str]:
    return [e for e, rx in taxonomy.editions.items() if rx.search(url_path)]


def hvd_product(url_path: str, products: set[str]) -> str | None:
    """Product a Validated Design page is about (``/validated-designs/vault/...``)."""
    parts = url_path.strip("/").split("/")
    if len(parts) >= 2 and parts[0] == "validated-designs":
        head = parts[1]
        for slug in sorted(products, key=len, reverse=True):
            if head == slug or head.startswith(slug + "-"):
                return slug
    return None


@dataclass
class Tutorial:
    url: str
    product: str
    titles: Counter = field(default_factory=Counter)
    cited_by: set[str] = field(default_factory=set)  # note paths

    @property
    def title(self) -> str:
        if self.titles:
            return self.titles.most_common(1)[0][0]
        return self.url.rstrip("/").rsplit("/", 1)[-1].replace("-", " ").capitalize()

    @property
    def collection(self) -> str:
        parts = self.url.split("/tutorials", 1)[1].strip("/").split("/")
        return parts[0] if parts and parts[0] else "(all tutorials)"


class Organiser:
    def __init__(self, taxonomy: Taxonomy, products: dict):
        self.tax = taxonomy
        self.products = products  # slug -> config.Product
        self.tutorials: dict[str, Tutorial] = {}

    # -- per note ---------------------------------------------------------
    def note_fields(self, url_path: str, editions: list[str], enterprise_badge: bool = False) -> dict:
        """Extra frontmatter for one note: type, editions, related product.

        Sources that document both editions (Vault, Consul, Nomad, Boundary)
        list ``[community, enterprise]``. There ``edition/enterprise`` only
        marks pages that are Enterprise-specific: an Enterprise badge on the
        page or ``/enterprise/`` in its URL.
        """
        type_id = classify(url_path, self.tax)
        eds = list(editions)
        if "community" in eds and "enterprise" in eds and not enterprise_badge:
            eds.remove("enterprise")
        for e in url_editions(url_path, self.tax):
            if e not in eds:
                eds.append(e)
        out = {"type": type_id, "edition": eds}
        about = hvd_product(url_path, set(self.products))
        if about:
            out["about_product"] = about
        return out

    def collect_tutorials(self, body: str, note: str) -> None:
        for m in TUTORIAL_LINK_RE.finditer(body):
            url = m.group("url").rstrip("/")
            tut = self.tutorials.setdefault(url, Tutorial(url, m.group("product")))
            text = m.group("text").strip().strip("`*_")
            if text and len(text) < 120 and text.lower() not in {"tutorial", "tutorials", "here", "this tutorial"}:
                tut.titles[text] += 1
            tut.cited_by.add(note)

    # -- obsidian config --------------------------------------------------
    def write_obsidian(self, out: Path) -> list[str]:
        """Merge colour settings into .obsidian; returns files written."""
        cfg = out / ".obsidian"
        cfg.mkdir(parents=True, exist_ok=True)
        written = []

        graph_path = cfg / "graph.json"
        graph = _read_json(graph_path)
        groups = [{"query": "tag:#hub", "color": _rgb("#FFFFFF")}]
        # Validated Designs first: Obsidian uses the first matching group, and
        # HVD notes should show their product's colour a shade lighter.
        groups += [
            {"query": f"tag:#hvd/{slug}", "color": _rgb(self.tax.hvd_color(slug))}
            for slug in self.tax.product_colors
            if slug not in ("validated-designs", "well-architected-framework")
        ]
        groups += [
            {"query": f"tag:#product/{slug}", "color": _rgb(color)}
            for slug, color in self.tax.product_colors.items()
        ]
        graph["colorGroups"] = groups
        # Defaults are applied once per GRAPH_DEFAULTS_VERSION (tracked in
        # .obsidian/hcbrain.json), so a setting changed later in Obsidian sticks.
        state_path = cfg / "hcbrain.json"
        state = _read_json(state_path)
        if state.get("graphDefaultsVersion", 0) < GRAPH_DEFAULTS_VERSION:
            graph.update(GRAPH_DEFAULTS)
            state["graphDefaultsVersion"] = GRAPH_DEFAULTS_VERSION
            state_path.write_text(json.dumps(state, indent=2) + "\n")
            written.append(".obsidian/hcbrain.json")
        graph_path.write_text(json.dumps(graph, indent=2) + "\n")
        written.append(".obsidian/graph.json")

        snippets = cfg / "snippets"
        snippets.mkdir(exist_ok=True)
        (snippets / "hcbrain.css").write_text(self.css())
        written.append(".obsidian/snippets/hcbrain.css")

        appearance_path = cfg / "appearance.json"
        appearance = _read_json(appearance_path)
        enabled = appearance.setdefault("enabledCssSnippets", [])
        if "hcbrain" not in enabled:
            enabled.append("hcbrain")
        appearance_path.write_text(json.dumps(appearance, indent=2) + "\n")
        written.append(".obsidian/appearance.json")
        return written

    def css(self) -> str:
        lines = [
            "/* Generated by hcbrain from config/taxonomy.yaml. Do not edit; rebuild instead. */",
            "",
            "/* Product folders in the file explorer */",
        ]
        for slug, color in self.tax.product_colors.items():
            lines += [
                f'.nav-folder-title[data-path="{slug}"], .nav-folder-title[data-path^="{slug}/"] {{',
                f"  color: {color};",
                "}",
                f'.nav-folder-title[data-path="{slug}"] {{ font-weight: 600; border-left: 3px solid {color}; }}',
            ]
        lines += ["", "/* Validated Designs: product colour a shade lighter (longer prefixes last so they win) */"]
        hvd = [s for s in self.tax.product_colors if s not in ("validated-designs", "well-architected-framework")]
        for slug in sorted(hvd, key=len):
            color = self.tax.hvd_color(slug)
            lines += [
                (f'.nav-folder-title[data-path^="validated-designs/{slug}"], '
                 f'.nav-file-title[data-path^="validated-designs/{slug}"] {{'),
                f"  color: {color};",
                "}",
                f'a.tag[href="#hvd/{slug}"], .multi-select-pill[data-tag="hvd/{slug}"] {{',
                f"  background-color: color-mix(in srgb, {color} 22%, transparent);",
                f"  color: {color};",
                f"  border: 1px solid color-mix(in srgb, {color} 55%, transparent);",
                "}",
            ]
        lines += ["", "/* Tags: products, types and editions */"]
        for prefix, colors in (
            ("product", self.tax.product_colors),
            ("type", self.tax.type_colors),
            ("edition", self.tax.edition_colors),
        ):
            for key, color in colors.items():
                lines += [
                    (f'a.tag[href="#{prefix}/{key}"], '
                     f'.multi-select-pill[data-tag="{prefix}/{key}"], '
                     f'.cm-hashtag[class*="cm-tag-{prefix}{key}"] {{'),
                    f"  background-color: color-mix(in srgb, {color} 22%, transparent);",
                    f"  color: {color};",
                    f"  border: 1px solid color-mix(in srgb, {color} 55%, transparent);",
                    "}",
                ]
        lines += ["", "/* Hub folder */",
                  '.nav-folder-title[data-path="_hubs"] { font-weight: 700; }', ""]
        return "\n".join(lines) + "\n"


def _rgb(hex_color: str) -> dict:
    return {"a": 1, "rgb": int(hex_color.lstrip("#"), 16)}


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def group_by(items, key):
    out = defaultdict(list)
    for item in items:
        out[key(item)].append(item)
    return out
