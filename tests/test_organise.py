from hcbrain.certifications import html_to_markdown
from hcbrain.links import Linker, Target
from hcbrain.organise import Organiser, classify, hvd_product, lighten, load_taxonomy

TAX = load_taxonomy()


def test_classify_types():
    assert classify("/vault/api-docs/secret/kv", TAX) == "api"
    assert classify("/terraform/cloud-docs/api-docs/runs", TAX) == "api"
    assert classify("/vault/docs/commands/kv", TAX) == "cli"
    assert classify("/terraform/cli/commands/plan", TAX) == "cli"
    assert classify("/terraform/plugin/framework/resources", TAX) == "client"
    assert classify("/vault/docs/agent-and-proxy/agent", TAX) == "client"
    assert classify("/consul/docs/release-notes/v1-20", TAX) == "release-notes"
    assert classify("/vault/docs/secrets/kv", TAX) == "guides"


def test_product_slug_never_decides_type():
    # "/cli" would match if the product were included in the path tested
    assert classify("/hcp/docs/vault", TAX) == "guides"


def test_editions_from_url_and_badges():
    org = Organiser(TAX, {"vault": None, "terraform": None})
    assert org.note_fields("/vault/docs/secrets/kv", ["community", "enterprise"])["edition"] == ["community"]
    assert org.note_fields("/vault/docs/sync", ["community", "enterprise"], True)["edition"] == [
        "community", "enterprise"]
    assert org.note_fields("/vault/docs/enterprise/namespaces", ["community", "enterprise"])["edition"] == [
        "community", "enterprise"]
    assert "hcp" in org.note_fields("/vault/cloud/get-started", [])["edition"]


def test_hvd_product():
    products = {"vault", "vault-radar", "terraform"}
    assert hvd_product("/validated-designs/vault/installation-guide/vms", products) == "vault"
    assert hvd_product("/validated-designs/vault-radar/intro", products) == "vault-radar"
    assert hvd_product("/validated-designs/terraform-operating-guides-scaling/x", products) == "terraform"
    assert hvd_product("/vault/docs/x", products) is None


def test_collect_tutorials():
    org = Organiser(TAX, {})
    org.collect_tutorials("See [KV tutorial](https://developer.hashicorp.com/vault/tutorials/secrets/kv).", "a")
    org.collect_tutorials("[here](https://developer.hashicorp.com/vault/tutorials/secrets/kv)", "b")
    tut = org.tutorials["https://developer.hashicorp.com/vault/tutorials/secrets/kv"]
    assert tut.title == "KV tutorial" and tut.cited_by == {"a", "b"} and tut.collection == "secrets"


def test_css_and_graph_colours(tmp_path):
    org = Organiser(TAX, {})
    org.write_obsidian(tmp_path)
    css = (tmp_path / ".obsidian/snippets/hcbrain.css").read_text()
    assert 'data-path="vault"' in css and 'href="#type/api"' in css
    graph = (tmp_path / ".obsidian/graph.json").read_text()
    assert "tag:#product/vault" in graph


HTML = """<h1>Exam content list</h1>
<p class="mdx-p">Intro <a href="/vault/docs/v1.16.x/auth">auth docs</a>.</p>
<h2 class="mdx-headings">Objectives <a class="permalink" href="#o"><svg></svg></a></h2>
<div><table><thead><tr><th></th><th>Objective</th><th>Docs</th></tr></thead>
<tbody><tr><td>1a</td><td>Explain auth</td><td><ul class="mdx-lists"><li><a href="/a">A</a></li>
<li><a href="/b">B</a></li></ul></td></tr></tbody></table></div>
<ul class="mdx-lists"><li><p>Item one</p></li></ul>"""


def test_html_to_markdown():
    md = html_to_markdown(HTML)
    assert "Intro [auth docs](/vault/docs/v1.16.x/auth)." in md
    assert "## Objectives" in md and "permalink" not in md
    assert "| 1a | Explain auth | [A](/a); [B](/b) |" in md
    assert "- Item one" in md


def test_follow_old_versions_for_guides():
    t = Target("vault/docs/auth/auth", {})
    linker = Linker({"/vault/docs/auth": t}, {}, "https://developer.hashicorp.com", {"vault"})
    assert linker.rewrite_links("[x](/vault/docs/v1.16.x/auth)", "/p", None).startswith("[x](https://")
    assert linker.rewrite_links("[x](/vault/docs/v1.16.x/auth)", "/p", None, follow_old_versions=True) == \
        "[[vault/docs/auth/auth|x]]"


def test_lighten():
    assert lighten("#000000", 0.5) == "#808080"
    assert lighten("#FFCF25", 0) == "#FFCF25"
    assert lighten("#7B42BC", 1) == "#FFFFFF"


def test_hvd_notes_get_lighter_product_colour_first(tmp_path):
    import json

    org = Organiser(TAX, {})
    org.write_obsidian(tmp_path)
    groups = json.loads((tmp_path / ".obsidian/graph.json").read_text())["colorGroups"]
    queries = [g["query"] for g in groups]
    assert queries.index("tag:#hvd/vault") < queries.index("tag:#product/validated-designs")
    vault_hvd = next(g for g in groups if g["query"] == "tag:#hvd/vault")["color"]["rgb"]
    assert vault_hvd == int(TAX.hvd_color("vault")[1:], 16)
    assert TAX.hvd_color("vault") != TAX.product_colors["vault"]
    css = (tmp_path / ".obsidian/snippets/hcbrain.css").read_text()
    assert css.index('data-path^="validated-designs/vault"]') < css.index('data-path^="validated-designs/vault-radar"]')


def test_graph_shows_tags_by_default_but_respects_user_change(tmp_path):
    import json

    org = Organiser(TAX, {})
    graph_path = tmp_path / ".obsidian/graph.json"
    graph_path.parent.mkdir(parents=True)
    graph_path.write_text(json.dumps({"showTags": False, "scale": 2}))  # vault built before this change
    org.write_obsidian(tmp_path)
    graph = json.loads(graph_path.read_text())
    assert graph["showTags"] is True and graph["scale"] == 2
    graph["showTags"] = False  # user turns tags off in Obsidian
    graph_path.write_text(json.dumps(graph))
    org.write_obsidian(tmp_path)
    assert json.loads(graph_path.read_text())["showTags"] is False
