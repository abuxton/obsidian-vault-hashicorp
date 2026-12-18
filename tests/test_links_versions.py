from hcbrain.links import Linker, Target, load_redirects, note_path_for, url_for
from hcbrain.versions import latest_version, sort_versions


# -- versions ---------------------------------------------------------------
def test_latest_semver():
    dirs = ["global", "v1.9.x", "v1.10.x", "v1.21.x", "v2.x"]
    assert latest_version(dirs) == "v2.x"


def test_latest_skips_prerelease():
    assert latest_version(["v1.14.x", "v1.15.x (beta)", "v1.13.x"]) == "v1.14.x"


def test_all_prerelease_takes_newest():
    assert latest_version(["v0.4.x (beta)", "v0.5.x (beta)"]) == "v0.5.x (beta)"


def test_tfe_semver_beats_date_versions():
    dirs = ["releases", "v202501-1", "v202410-1", "1.0.x", "1.1.x", "2.1.x"]
    assert latest_version(dirs) == "2.1.x"
    assert sort_versions(dirs)[-1] == "v202410-1"


# -- urls and note paths ----------------------------------------------------
def test_url_and_note_paths():
    assert url_for("docs/secrets/kv/index.mdx", "vault") == "/vault/docs/secrets/kv"
    assert note_path_for("docs/secrets/kv/index.mdx", "vault") == "vault/docs/secrets/kv/kv"
    assert url_for("docs/secrets/kv/kv-v2.mdx", "vault") == "/vault/docs/secrets/kv/kv-v2"
    assert note_path_for("index.mdx", "hcp") == "hcp/hcp"


def test_redirects_jsonc():
    text = """[
      // comment with "quotes"
      { "source": "/vault/docs/old", "destination": "/vault/docs/new", "permanent": true },
      { "source": "/vault/docs/:slug*", "destination": "/x", "permanent": true }, /* block */
    ]"""
    assert load_redirects(text) == {"/vault/docs/old": "/vault/docs/new"}


# -- link rewriting ---------------------------------------------------------
def _linker():
    kv = Target("vault/docs/secrets/kv/kv", {"kv-version-2": "KV version 2"})
    index = {"/vault/docs/secrets/kv": kv, "/vault/docs/concepts/policies": Target("vault/docs/concepts/policies", {})}
    return Linker(index, {"/vault/docs/old-kv": "/vault/docs/secrets/kv"}, "https://developer.hashicorp.com",
                  {"vault"}, {"vault": {"v2.x"}}), kv


def test_internal_link_becomes_wikilink():
    linker, _ = _linker()
    other = Target("vault/docs/x", {})
    out = linker.rewrite_links("See [KV](/vault/docs/secrets/kv#kv-version-2).", "/vault/docs/x", other)
    assert out == "See [[vault/docs/secrets/kv/kv#KV version 2|KV]]."


def test_redirect_and_full_url_and_pinned_version():
    linker, kv = _linker()
    assert "[[vault/docs/secrets/kv/kv|a]]" in linker.rewrite_links("[a](/vault/docs/old-kv)", "/p", kv)
    assert "[[vault/docs/concepts/policies|b]]" in linker.rewrite_links(
        "[b](https://developer.hashicorp.com/vault/docs/concepts/policies)", "/p", kv)
    assert "[[vault/docs/concepts/policies|c]]" in linker.rewrite_links(
        "[c](/vault/docs/v2.x/concepts/policies)", "/p", kv)


def test_unknown_internal_link_becomes_absolute():
    linker, kv = _linker()
    out = linker.rewrite_links("[d](/vault/docs/v1.20.x/foo)", "/p", kv)
    assert out == "[d](https://developer.hashicorp.com/vault/docs/v1.20.x/foo)"


def test_relative_and_anchor_links():
    linker, kv = _linker()
    out = linker.rewrite_links("[e](./policies) [f](#kv-version-2)", "/vault/docs/concepts/x", kv)
    assert "[[vault/docs/concepts/policies|e]]" in out
    out = linker.rewrite_links("[f](#kv-version-2)", "/vault/docs/secrets/kv", kv)
    assert out == "[[#KV version 2|f]]"


def test_table_links_escape_pipe():
    linker, kv = _linker()
    out = linker.rewrite_links("| [KV](/vault/docs/secrets/kv) | x |", "/p", kv)
    assert "[[vault/docs/secrets/kv/kv\\|KV]]" in out


def test_external_links_untouched():
    linker, kv = _linker()
    src = "[g](https://example.com/a) ![img](/img/x.png)"
    assert linker.rewrite_links(src, "/p", kv) == src
