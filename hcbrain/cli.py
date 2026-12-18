"""Orchestrator: fetch upstream docs and (re)build the brain.

    python -m hcbrain sync              # fetch + build everything
    python -m hcbrain sync -p vault     # only Vault (partial build)
    python -m hcbrain fetch             # update the upstream cache only
    python -m hcbrain build --offline   # rebuild from the cache, no network
    python -m hcbrain status            # show what would be imported
    python -m hcbrain open              # explain how brain/ would be opened in Obsidian
    python -m hcbrain open -y           # register brain/ with Obsidian and open it
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

from .build import Builder
from .certifications import load_cert_config, load_guides
from .config import DEFAULT_CONFIG, REPO_ROOT, load_config
from .upstream import Upstream

log = logging.getLogger("hcbrain")


def _args(argv: list[str] | None) -> argparse.Namespace:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("-c", "--config", type=Path, default=DEFAULT_CONFIG, help="products config (YAML)")
    common.add_argument("--cache", type=Path, default=REPO_ROOT / ".cache" / "web-unified-docs",
                        help="where to keep the upstream clone")
    common.add_argument("-o", "--out", type=Path, default=REPO_ROOT / "brain", help="Obsidian vault folder")
    common.add_argument("-p", "--products", default="",
                        help="comma-separated product slugs to import (default: all)")
    common.add_argument("--ref", default=None, help="upstream branch to use (default from config)")
    common.add_argument("--offline", action="store_true", help="use the cached clone, do not fetch")
    common.add_argument("-v", "--verbose", action="store_true")

    ap = argparse.ArgumentParser(prog="hcbrain", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("sync", parents=[common], help="fetch upstream and build the brain")
    sub.add_parser("fetch", parents=[common], help="fetch upstream only")
    sub.add_parser("build", parents=[common], help="build the brain from the cached upstream")
    sub.add_parser("status", parents=[common], help="show sources, latest versions and unknown upstream folders")
    op = sub.add_parser("open", help="open the brain in Obsidian (explains only; add -y to act)")
    op.add_argument("-y", "--yes", action="store_true",
                    help="really register the vault in Obsidian's settings and open it")
    op.add_argument("-o", "--out", type=Path, default=REPO_ROOT / "brain", help="Obsidian vault folder")
    op.add_argument("--restart", action="store_true",
                    help="quit a running Obsidian so it picks up the new vault (macOS)")
    op.add_argument("-v", "--verbose", action="store_true")
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(levelname)-7s %(message)s")
    if args.cmd == "open":
        from .obsidian import explain, open_vault
        if not args.yes:
            print(explain(args.out, restart=args.restart))
            return 0
        return open_vault(args.out, restart=args.restart)
    config = load_config(args.config)
    only = {p.strip() for p in args.products.split(",") if p.strip()} or None
    if only:
        unknown = only - set(config.products)
        if unknown:
            log.error("Unknown product(s): %s. Known: %s", ", ".join(sorted(unknown)),
                      ", ".join(sorted(config.products)))
            return 2

    up = Upstream(args.cache, config)
    offline = args.offline or args.cmd == "build"
    up.ensure_clone(ref=args.ref, offline=offline)
    sources = config.enabled_sources(only)
    resolved = up.resolve(sources)

    if args.cmd == "status":
        print(f"upstream {config.repo} @ {up.commit()[:12]} ({up.commit_date()})")
        for r in resolved:
            print(f"  {r.source.product:<28} {r.source.id:<28} {r.version or 'unversioned'}")
        extra = up.unknown_sources()
        if extra:
            print("upstream folders not in config/products.yaml: " + ", ".join(extra))
        return 0

    started = time.time()
    up.checkout(resolved)
    if args.cmd == "fetch":
        log.info("Upstream cache ready at %s (%s)", args.cache, up.commit()[:12])
        return 0

    for name in up.unknown_sources():
        log.warning("Upstream folder content/%s is not in %s", name, args.config.name)

    builder = Builder(config, args.cache, args.out, ref_for_assets=args.ref or config.ref)
    builder.load(resolved)
    guides, cert_warnings = load_guides(
        config.site, args.cache.parent / "certifications", load_cert_config(), offline=offline
    )
    builder.guides = [g for g in guides if not only or g.product in only]
    builder.warnings += [f"certifications: {w}" for w in cert_warnings]
    stats = builder.write(resolved, up.commit(), up.commit_date())
    removed = builder.cleanup({s.product for s in sources} if only else None)
    log.info("Wrote %d notes (%d files touched, %d stale removed) in %.0fs",
             stats["notes"], len(builder.written), removed, time.time() - started)
    log.info("Links: %s", stats["links"])
    if builder.warnings:
        log.warning("%d warnings; see %s", len(builder.warnings), args.out / "_meta" / "build-report.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
