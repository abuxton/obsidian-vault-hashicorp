"""Checks that this brain's configuration loads and hangs together.

The importer itself is tested in docsbrain; these tests only cover the files
in config/, so a typo is caught before a build.
"""

from pathlib import Path

from docsbrain.adapters import get_adapter
from docsbrain.adapters.mdx.certifications import load_cert_config
from docsbrain.core.config import load_config
from docsbrain.core.organise import load_taxonomy

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "brain.yaml"


def test_config_loads():
    config = load_config(CONFIG)
    assert config.name == "hashicorp-brain"
    assert config.adapter == "mdx"
    assert get_adapter(config.adapter)
    assert config.license.name == "BUSL-1.1"
    assert config.enabled_products(), "no products enabled"


def test_every_product_has_a_group_and_colour():
    config = load_config(CONFIG)
    for product in config.products.values():
        assert product.group, f"{product.slug} has no group"
        assert product.color.startswith("#"), f"{product.slug} has no colour"


def test_taxonomy_names_known_products():
    config = load_config(CONFIG)
    taxonomy = load_taxonomy(config.taxonomy_path)
    known = set(config.products)
    assert taxonomy.types
    for collection in taxonomy.collections:
        assert collection.exclude <= known, f"{collection.id} excludes unknown products"
    for edition in taxonomy.editions:
        assert edition.products <= known, f"{edition.id} names unknown products"
    for slug, related in taxonomy.related.items():
        assert slug in known, f"related lists unknown product {slug}"
        assert set(related) <= known, f"{slug} relates to unknown products"


def test_certifications_config():
    config = load_config(CONFIG)
    certs = load_cert_config(config.adapter_options.get("certifications", {}))
    assert certs is not None


def test_product_logos_and_graph_plugin():
    config = load_config(CONFIG)
    assert config.images and config.images.archive.startswith("https://")
    with_logo = {p.slug for p in config.products.values() if p.image}
    assert {"terraform", "vault", "consul", "nomad", "packer", "vagrant", "boundary"} <= with_logo
    for slug in with_logo:
        assert config.products[slug].image.endswith(".svg"), slug
    plugin = next(p for p in config.plugins if p.id == "extended-graph")
    assert plugin.settings["imageProperties"] == [config.images.property]


def test_one_vault_per_product_and_a_hub():
    config = load_config(CONFIG)
    in_vaults = {s for v in config.vaults.values() for s in v.products}
    assert in_vaults == {p.slug for p in config.enabled_products()}, "every product needs a vault"
    folders = [v.folder for v in config.vaults.values()]
    assert config.hub and config.hub.folder not in folders
    assert len(set(folders)) == len(folders)
    assert config.template and (config.template / "AGENTS.md").is_file()
    plugin = next(p for p in config.plugins if p.id == "extended-graph")
    assert plugin.hub_only


def test_mdx_directives_and_enterprise_badge():
    """HashiCorp-specific MDX rules live here, not in docsbrain."""
    from docsbrain.adapters.mdx.mdx import load_badges

    config = load_config(CONFIG)
    sources = {s["id"] for p in config.products.values() for s in p.options.get("sources", [])}
    tags = config.adapter_options["directive_tags"]
    assert set(tags) == {"TFC", "TFEnterprise", "Vault"}
    assert set(tags.values()) <= sources, "directive tag points at an unknown source"
    badge = load_badges(config.adapter_options["badges"])["EnterpriseAlert"]
    assert (badge.edition, badge.label, badge.shared_with) == ("enterprise", "Enterprise", "community")


def test_graph_layout():
    config = load_config(CONFIG)
    assert config.graph["repelStrength"] > 10 and config.graph["linkStrength"] < 1
    assert config.hub.graph["nodeSizeMultiplier"] > 1
