"""Load and validate config/products.yaml."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = REPO_ROOT / "config" / "products.yaml"


@dataclass
class Source:
    id: str
    product: str
    versioned: bool
    content_dir: str
    editions: list[str]
    label: str
    enabled: bool = True


@dataclass
class Product:
    slug: str
    title: str
    description: str = ""
    group: str = ""
    sources: list[Source] = field(default_factory=list)


@dataclass
class Group:
    id: str
    title: str
    products: list[str]


@dataclass
class Config:
    repo: str
    ref: str
    site: str
    groups: list[Group]
    products: dict[str, Product]
    sources: list[Source]

    def enabled_sources(self, only_products: set[str] | None = None) -> list[Source]:
        return [
            s
            for s in self.sources
            if s.enabled and (not only_products or s.product in only_products)
        ]


def load_config(path: Path = DEFAULT_CONFIG) -> Config:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    up = raw["upstream"]
    groups = [Group(g["id"], g["title"], list(g["products"])) for g in raw.get("groups", [])]
    products = {
        slug: Product(slug=slug, title=p["title"], description=p.get("description", ""))
        for slug, p in raw["products"].items()
    }
    for g in groups:
        for slug in g.products:
            if slug not in products:
                raise ValueError(f"group {g.id!r} names unknown product {slug!r}")
            products[slug].group = g.id
    sources = []
    seen = set()
    for s in raw["sources"]:
        src = Source(
            id=s["id"],
            product=s["product"],
            versioned=bool(s["versioned"]),
            content_dir=s["content_dir"].strip("/"),
            editions=list(s.get("editions", [])),
            label=s.get("label", s["id"]),
            enabled=bool(s.get("enabled", True)),
        )
        if src.id in seen:
            raise ValueError(f"duplicate source id {src.id!r}")
        if src.product not in products:
            raise ValueError(f"source {src.id!r} names unknown product {src.product!r}")
        seen.add(src.id)
        sources.append(src)
        products[src.product].sources.append(src)
    return Config(
        repo=up["repo"],
        ref=up.get("ref", "main"),
        site=up.get("site", "https://developer.hashicorp.com").rstrip("/"),
        groups=groups,
        products=products,
        sources=sources,
    )
