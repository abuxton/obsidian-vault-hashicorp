"""Fetch hashicorp/web-unified-docs efficiently.

Upstream keeps every version of every product (~84k .mdx files). We only need
the latest version of each, so we:

1. make a blobless, shallow clone with no checkout;
2. list version folders from the git tree (no file contents needed);
3. set a sparse checkout covering only the latest version folders, the
   per-product ``global`` partials and the top-level ``content/global``;
4. check out, which downloads just those blobs.
"""

from __future__ import annotations

import logging
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .config import Config, Source
from .versions import latest_version

log = logging.getLogger(__name__)


@dataclass
class ResolvedSource:
    """A source with its upstream location worked out."""

    source: Source
    version: str | None  # None for unversioned sources
    root: Path  # content/<id>/<version>  (or content/<id>)

    @property
    def content_root(self) -> Path:
        return self.root / self.source.content_dir

    @property
    def partials_dir(self) -> Path:
        # Upstream resolves partials against the *first* segment of the
        # content dir (e.g. sentinel: content/sentinel -> content/partials).
        return self.root / self.source.content_dir.split("/")[0] / "partials"

    @property
    def data_dir(self) -> Path:
        return self.root / "data"

    @property
    def img_dir(self) -> Path:
        return self.root / "img"

    @property
    def redirects_file(self) -> Path:
        return self.root / "redirects.jsonc"


def _git(args: list[str], cwd: Path | None = None) -> str:
    log.debug("git %s", " ".join(args))
    res = subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    )
    return res.stdout


class Upstream:
    def __init__(self, cache_dir: Path, config: Config):
        self.dir = cache_dir
        self.config = config

    # -- fetching --------------------------------------------------------
    def ensure_clone(self, ref: str | None = None, offline: bool = False) -> None:
        ref = ref or self.config.ref
        if not (self.dir / ".git").exists():
            if offline:
                raise SystemExit(f"No upstream cache at {self.dir}; run without --offline first")
            self.dir.parent.mkdir(parents=True, exist_ok=True)
            log.info("Cloning %s (blobless, shallow) into %s", self.config.repo, self.dir)
            _git([
                "clone", "--filter=blob:none", "--no-checkout", "--depth", "1",
                "--branch", ref, self.config.repo, str(self.dir),
            ])
        elif not offline:
            log.info("Fetching %s from upstream", ref)
            _git(["fetch", "--depth", "1", "--filter=blob:none", "origin", ref], cwd=self.dir)
            _git(["update-ref", "HEAD", "FETCH_HEAD"], cwd=self.dir)

    def commit(self) -> str:
        return _git(["rev-parse", "HEAD"], cwd=self.dir).strip()

    def commit_date(self) -> str:
        return _git(["log", "-1", "--format=%cI", "HEAD"], cwd=self.dir).strip()

    def list_dirs(self, tree_path: str) -> list[str]:
        out = _git(["ls-tree", "-d", "--name-only", "HEAD", tree_path.rstrip("/") + "/"], cwd=self.dir)
        return [line.rsplit("/", 1)[-1] for line in out.splitlines() if line]

    def resolve(self, sources: list[Source]) -> list[ResolvedSource]:
        resolved = []
        for src in sources:
            base = f"content/{src.id}"
            if src.versioned:
                dirs = self.list_dirs(base)
                if not dirs:
                    log.warning("Source %s not found upstream; skipping", src.id)
                    continue
                version = latest_version(dirs)
                if version is None:
                    log.warning("No version folders for %s; skipping", src.id)
                    continue
                resolved.append(ResolvedSource(src, version, self.dir / base / version))
            else:
                if not self.list_dirs(base):
                    log.warning("Source %s not found upstream; skipping", src.id)
                    continue
                resolved.append(ResolvedSource(src, None, self.dir / base))
        return resolved

    def checkout(self, resolved: list[ResolvedSource]) -> None:
        patterns = ["/content/global/"]
        for r in resolved:
            rel = r.root.relative_to(self.dir).as_posix()
            patterns.append(f"/{rel}/")
            if r.source.versioned:
                patterns.append(f"/content/{r.source.id}/global/")
        log.info("Sparse checkout of %d upstream folders", len(patterns))
        _git(["sparse-checkout", "set", "--no-cone", *patterns], cwd=self.dir)
        _git(["reset", "--hard", "--quiet", "HEAD"], cwd=self.dir)

    def unknown_sources(self) -> list[str]:
        """Upstream content folders that config/products.yaml does not mention."""
        known = {s.id for s in self.config.sources} | {"global"}
        return sorted(set(self.list_dirs("content")) - known)
