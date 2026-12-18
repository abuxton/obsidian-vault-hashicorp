"""Map developer.hashicorp.com URLs to notes and rewrite links.

Every page gets a site URL, ``/<product>/<path under content_dir>`` (index
files drop their ``/index``). Internal links that point at a page we imported
become Obsidian wikilinks; everything else becomes an absolute link to
developer.hashicorp.com so nothing is left dangling.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import PurePosixPath
from urllib.parse import quote, urljoin

LINK_RE = re.compile(
    r"(?<![!\\])\[(?P<text>(?:[^\[\]\n]|\[[^\[\]\n]*\])*)\]"
    r"\((?P<url><[^>\n]*>|[^()\s]*(?:\([^()\s]*\)[^()\s]*)*)(?:\s+\"(?P<title>[^\"]*)\")?\)"
)
IMAGE_RE = re.compile(r"!\[(?P<alt>[^\]\n]*)\]\((?P<url>[^)\s]+)(?:\s+\"[^\"]*\")?\)")
HTML_SRC_RE = re.compile(r"""(?P<attr>\b(?:src|href))=(?P<q>["'])(?P<url>/[^"']*)(?P=q)""")
VERSION_SEGMENT_RE = re.compile(r"^(v?\d+\.(?:\d+|x)(?:\.(?:\d+|x))?|v\d{6}-\d+)$", re.IGNORECASE)
SITE_HOSTS = ("https://developer.hashicorp.com", "http://developer.hashicorp.com")


def url_for(rel_path: str, product: str) -> str:
    """Site URL for a file path relative to the source's content_dir."""
    p = PurePosixPath(rel_path)
    parts = list(p.with_suffix("").parts)
    if parts and parts[-1] == "index":
        parts.pop()
    return "/" + "/".join([product, *parts])


def note_path_for(rel_path: str, product: str) -> str:
    """Vault-relative note path (no .md) for a file under content_dir.

    ``docs/secrets/kv/index.mdx`` becomes ``vault/docs/secrets/kv/kv`` so the
    folder note sits inside its folder (Folder Notes plugin convention).
    """
    p = PurePosixPath(rel_path)
    parts = list(p.with_suffix("").parts)
    if parts and parts[-1] == "index":
        parts.pop()
        name = parts[-1] if parts else product
        parts.append(name)
    return "/".join([product, *parts])


def parse_jsonc(text: str):
    """Parse JSON with // and /* */ comments and trailing commas."""
    out = []
    i, n = 0, len(text)
    in_str = False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if c == '"':
                in_str = False
            i += 1
            continue
        if c == '"':
            in_str = True
            out.append(c)
            i += 1
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j == -1 else j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j == -1 else j + 2
        else:
            out.append(c)
            i += 1
    cleaned = re.sub(r",(\s*[\]}])", r"\1", "".join(out))
    return json.loads(cleaned) if cleaned.strip() else []


def load_redirects(text: str) -> dict[str, str]:
    """Literal (non-pattern) redirects only."""
    out = {}
    try:
        entries = parse_jsonc(text)
    except json.JSONDecodeError:
        return out
    for e in entries if isinstance(entries, list) else []:
        src, dst = e.get("source"), e.get("destination")
        if not isinstance(src, str) or not isinstance(dst, str):
            continue
        if any(ch in src for ch in ":*(?"):
            continue
        out[src.rstrip("/") or "/"] = dst
    return out


def wiki_target_text(heading: str) -> str:
    return re.sub(r"[#|\[\]^]", " ", heading).strip()


@dataclass
class Target:
    note: str  # vault-relative path without .md
    headings: dict[str, str]


class Linker:
    def __init__(
        self,
        index: dict[str, Target],
        redirects: dict[str, str],
        site: str,
        products: set[str] | None = None,
        latest_versions: dict[str, set[str]] | None = None,
    ):
        self.index = index
        # product -> version folder names we imported; links pinned to one of
        # these (e.g. /vault/docs/v2.x/foo) can point at the latest note.
        self.latest_versions = latest_versions or {}
        self.products_seen = set(products or ())
        self.redirects = redirects
        self.site = site.rstrip("/")
        self.stats = {"wikilinks": 0, "external": 0, "unresolved_internal": 0}
        self.unresolved: dict[str, int] = {}

    # -- resolution ------------------------------------------------------
    def resolve_path(self, path: str) -> Target | None:
        path = path.rstrip("/") or "/"
        for _ in range(6):
            if path in self.index:
                return self.index[path]
            nxt = self.redirects.get(path)
            if not nxt or nxt.startswith("http"):
                return None
            path = nxt.split("#")[0].split("?")[0].rstrip("/") or "/"
        return None

    def site_path(self, url: str, page_url: str) -> str | None:
        """Return a site-absolute path for internal URLs, else None."""
        for host in SITE_HOSTS:
            if url.startswith(host):
                return url[len(host):] or "/"
        if re.match(r"^[a-z][a-z0-9+.-]*:", url, re.IGNORECASE) or url.startswith("//"):
            return None  # other scheme / host
        if url.startswith("/"):
            return url
        if url.startswith("#"):
            return page_url + url
        return urljoin(page_url, url)

    # -- rewriting -------------------------------------------------------
    def rewrite_links(self, body: str, page_url: str, self_target: Target | None,
                      follow_old_versions: bool = False) -> str:
        """Rewrite every link in ``body``.

        ``follow_old_versions`` sends links pinned to an older version
        (``/terraform/intro/v1.12.x/use-cases``) to the latest note when one
        exists. Docs keep those links external on purpose; study guides use it.
        """
        lines = body.split("\n")
        return "\n".join(self._rewrite_line(line, page_url, self_target, follow_old_versions) for line in lines)

    def _rewrite_line(self, line: str, page_url: str, self_target: Target | None,
                      follow_old_versions: bool = False) -> str:
        in_table = line.lstrip().startswith("|")

        def repl(m: re.Match) -> str:
            text = m.group("text")
            url = m.group("url").strip("<>")
            if not url:
                return m.group(0)
            spath = self.site_path(url, page_url)
            if spath is None:
                return m.group(0)
            path, _, anchor = spath.partition("#")
            path = path.split("?")[0]
            if path.startswith(("/img/", "/public/")):
                return m.group(0)
            target = None
            segments = [s for s in path.split("/") if s]
            current = self.latest_versions.get(segments[0], set()) if segments else set()
            if any(s in current for s in segments[1:]):
                segments = [segments[0], *(s for s in segments[1:] if s not in current)]
                path = "/" + "/".join(segments)
            if not any(VERSION_SEGMENT_RE.match(s) for s in segments):
                target = self.resolve_path(path)
            elif follow_old_versions:
                target = self.resolve_path("/" + "/".join(s for s in segments if not VERSION_SEGMENT_RE.match(s)))
            if target is None:
                if segments and not path.startswith(("/img", "/api/")):
                    self.stats["external"] += 1
                    if segments[0] in self.products_seen and "tutorials" not in segments:
                        self.stats["unresolved_internal"] += 1
                        self.unresolved[path] = self.unresolved.get(path, 0) + 1
                ext = self.site + quote(path, safe="/-_.~%") + (f"#{anchor}" if anchor else "")
                title = f' "{m.group("title")}"' if m.group("title") else ""
                return f"[{text}]({ext}{title})"
            self.stats["wikilinks"] += 1
            heading = target.headings.get(anchor, "") if anchor else ""
            dest = "" if target is self_target else target.note
            if heading:
                dest += "#" + wiki_target_text(heading)
            elif not dest:
                dest = target.note
            alias = text.replace("|", "-").replace("]]", "] ]") if text else ""
            sep = "\\|" if in_table else "|"
            return f"[[{dest}{sep}{alias}]]" if alias else f"[[{dest}]]"

        return LINK_RE.sub(repl, line)
