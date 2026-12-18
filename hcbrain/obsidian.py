"""Open the brain in the Obsidian desktop app.

Obsidian's `obsidian://open?path=...` URI only works for folders it already
knows as vaults, and there is no official command to add one. Obsidian keeps
its vault list in `obsidian.json` in its config folder, so `hcbrain open`
registers the brain there (only when Obsidian is not running, because Obsidian
rewrites that file when it quits) and then opens `Home.md` through the URI.

Without `-y` it changes nothing and only explains what it would do, so nobody
edits Obsidian's settings or quits the app by accident.
"""

from __future__ import annotations

import json
import logging
import os
import secrets
import shutil
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

log = logging.getLogger("hcbrain")

INSTALL_HINTS = {
    "darwin": "brew install --cask obsidian",
    "linux": "flatpak install -y flathub md.obsidian.Obsidian   (or the AppImage/.deb from https://obsidian.md/download)",
    "win32": "winget install --id Obsidian.Obsidian -e",
}


def platform_key() -> str:
    if sys.platform.startswith("linux"):
        return "linux"
    return sys.platform


def config_dirs(home: Path | None = None) -> list[Path]:
    """Candidate Obsidian config folders for this platform, most likely first."""
    home = home or Path.home()
    plat = platform_key()
    if plat == "darwin":
        return [home / "Library" / "Application Support" / "obsidian"]
    if plat == "win32":
        appdata = os.environ.get("APPDATA")
        return [Path(appdata) / "obsidian"] if appdata else [home / "AppData" / "Roaming" / "obsidian"]
    xdg = os.environ.get("XDG_CONFIG_HOME")
    return [
        (Path(xdg) if xdg else home / ".config") / "obsidian",
        home / ".var" / "app" / "md.obsidian.Obsidian" / "config" / "obsidian",  # Flatpak
        home / "snap" / "obsidian" / "current" / ".config" / "obsidian",  # Snap
    ]


def find_config(home: Path | None = None) -> Path:
    """Path to obsidian.json: the first existing one, else the default location."""
    dirs = config_dirs(home)
    for d in dirs:
        if (d / "obsidian.json").exists():
            return d / "obsidian.json"
    for d in dirs:
        if d.is_dir():
            return d / "obsidian.json"
    return dirs[0] / "obsidian.json"


def is_installed() -> bool:
    plat = platform_key()
    if plat == "darwin":
        return any(p.exists() for p in (Path("/Applications/Obsidian.app"),
                                         Path.home() / "Applications" / "Obsidian.app"))
    if plat == "win32":
        local = os.environ.get("LOCALAPPDATA", "")
        return bool(local) and (Path(local) / "Programs" / "obsidian" / "Obsidian.exe").exists()
    if shutil.which("obsidian"):
        return True
    if shutil.which("flatpak"):
        r = subprocess.run(["flatpak", "info", "md.obsidian.Obsidian"], capture_output=True, check=False)
        if r.returncode == 0:
            return True
    return any(d.is_dir() for d in config_dirs())  # e.g. an AppImage that has run once


def is_running() -> bool:
    plat = platform_key()
    if plat == "win32":
        r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Obsidian.exe"], capture_output=True, text=True, check=False)
        return "Obsidian.exe" in r.stdout
    if not shutil.which("pgrep"):
        return False
    pattern = ["-x", "Obsidian"] if plat == "darwin" else ["-ix", "obsidian"]
    return subprocess.run(["pgrep", *pattern], capture_output=True, check=False).returncode == 0


def registered(config: Path, vault: Path) -> bool:
    if not config.exists():
        return False
    data = json.loads(config.read_text(encoding="utf-8") or "{}")
    target = str(vault.resolve())
    return any(v.get("path") == target for v in data.get("vaults", {}).values())


def register(config: Path, vault: Path) -> bool:
    """Add `vault` to Obsidian's vault list. Returns False if it was already there."""
    data = json.loads(config.read_text(encoding="utf-8") or "{}") if config.exists() else {}
    vaults = data.setdefault("vaults", {})
    target = str(vault.resolve())
    if any(v.get("path") == target for v in vaults.values()):
        return False
    vault_id = secrets.token_hex(8)
    while vault_id in vaults:
        vault_id = secrets.token_hex(8)
    vaults[vault_id] = {"path": target, "ts": int(time.time() * 1000)}
    config.parent.mkdir(parents=True, exist_ok=True)
    tmp = config.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    tmp.replace(config)
    return True


def open_uri(vault: Path) -> str:
    """The URI that opens the vault at its Home note (or the folder itself)."""
    home = vault.resolve() / "Home.md"
    target = home if home.exists() else vault.resolve()
    return "obsidian://open?path=" + urllib.parse.quote(str(target), safe="")


def launch(uri: str) -> None:
    plat = platform_key()
    if plat == "darwin":
        subprocess.run(["open", uri], check=True)
    elif plat == "win32":
        os.startfile(uri)  # type: ignore[attr-defined]
    else:
        subprocess.run(["xdg-open", uri], check=True)


def quit_obsidian() -> bool:
    """Ask Obsidian to quit (macOS only). Returns True once it has stopped."""
    if platform_key() != "darwin":
        return False
    subprocess.run(["osascript", "-e", 'quit app "Obsidian"'], capture_output=True, check=False)
    for _ in range(20):
        if not is_running():
            return True
        time.sleep(0.5)
    return False


def explain(vault: Path, restart: bool = False) -> str:
    """What `hcbrain open -y` would do on this machine, without doing it."""
    config = find_config()
    target = vault.resolve()
    built = (vault / "Home.md").exists()
    installed = is_installed()
    known = registered(config, vault)
    running = is_running()
    hint = INSTALL_HINTS.get(platform_key(), "download it from https://obsidian.md/download")
    lines = [
        "hcbrain open: open the brain as a vault in the Obsidian desktop app.",
        "",
        "Nothing has been changed. With -y (make open Y=1) this command will:",
    ]
    step = 1
    if not known:
        if running:
            if restart:
                lines.append(f"  {step}. Quit the running Obsidian app (macOS only), because Obsidian only reads its"
                             " vault list at start-up.")
            else:
                lines.append(f"  {step}. Stop, because Obsidian is running. Quit Obsidian first, or add --restart"
                             " (make open Y=1 RESTART=1) to let this command quit it on macOS.")
            step += 1
        lines.append(f"  {step}. Add {target} to Obsidian's vault list in {config}"
                     " (existing vaults and settings are kept).")
        step += 1
    lines.append(f"  {step}. Open {open_uri(vault)}")
    lines += [
        "",
        "Current state:",
        f"  brain built:          {'yes' if built else 'no (run make sync first)'}",
        f"  Obsidian installed:   {'yes' if installed else 'no (install: ' + hint + ')'}",
        f"  already a vault:      {'yes' if known else 'no'}",
        f"  Obsidian running:     {'yes' if running else 'no'}",
        "",
        "Run again with -y to go ahead: make open Y=1, or uv run hcbrain open -y",
    ]
    return "\n".join(lines)


def open_vault(vault: Path, restart: bool = False) -> int:
    """Register the brain with Obsidian if needed and open it. Returns an exit code."""
    if not (vault / "Home.md").exists():
        log.error("%s has no Home.md yet. Build it first: make sync", vault)
        return 2
    if not is_installed():
        hint = INSTALL_HINTS.get(platform_key(), "download it from https://obsidian.md/download")
        log.error("Obsidian is not installed. Install it with: %s", hint)
        return 3
    config = find_config()
    uri = open_uri(vault)
    if not registered(config, vault):
        if is_running():
            if not restart:
                log.error("Obsidian is running, and it only picks up a new vault after a restart. "
                          "Quit Obsidian and run this again, or add --restart (macOS) to quit it for you.")
                return 4
            if not quit_obsidian():
                log.error("Could not quit Obsidian. Quit it yourself and run this again.")
                return 4
        register(config, vault)
        log.info("Registered %s as an Obsidian vault (%s)", vault.resolve(), config)
    log.info("Opening %s", uri)
    launch(uri)
    return 0
