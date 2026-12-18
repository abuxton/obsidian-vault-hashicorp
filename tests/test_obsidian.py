import json
from pathlib import Path

from hcbrain import obsidian


def test_register_creates_config_and_is_idempotent(tmp_path: Path):
    config = tmp_path / "obsidian" / "obsidian.json"
    vault = tmp_path / "brain"
    vault.mkdir()
    assert not obsidian.registered(config, vault)
    assert obsidian.register(config, vault) is True
    assert obsidian.registered(config, vault)
    assert obsidian.register(config, vault) is False
    vaults = json.loads(config.read_text())["vaults"]
    assert len(vaults) == 1
    (vault_id, entry), = vaults.items()
    assert len(vault_id) == 16 and entry["path"] == str(vault.resolve()) and entry["ts"] > 0


def test_register_keeps_existing_vaults_and_settings(tmp_path: Path):
    config = tmp_path / "obsidian.json"
    config.write_text(json.dumps({"vaults": {"abc": {"path": "/x", "ts": 1, "open": True}}, "frame": "hidden"}))
    vault = tmp_path / "brain"
    vault.mkdir()
    obsidian.register(config, vault)
    data = json.loads(config.read_text())
    assert data["frame"] == "hidden"
    assert data["vaults"]["abc"] == {"path": "/x", "ts": 1, "open": True}
    assert len(data["vaults"]) == 2


def test_open_uri_targets_home_note(tmp_path: Path):
    vault = tmp_path / "my brain"
    vault.mkdir()
    assert obsidian.open_uri(vault).endswith("my%20brain")
    (vault / "Home.md").write_text("# Home")
    uri = obsidian.open_uri(vault)
    assert uri.startswith("obsidian://open?path=%2F")
    assert uri.endswith("my%20brain%2FHome.md")


def test_open_vault_needs_a_built_brain(tmp_path: Path):
    assert obsidian.open_vault(tmp_path) == 2


def test_open_without_yes_changes_nothing(tmp_path: Path, monkeypatch, capsys):
    from hcbrain import cli

    vault = tmp_path / "brain"
    vault.mkdir()
    (vault / "Home.md").write_text("# Home")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    monkeypatch.setenv("APPDATA", str(tmp_path / "cfg"))
    monkeypatch.setattr(obsidian, "launch", lambda uri: (_ for _ in ()).throw(AssertionError("launched")))
    monkeypatch.setattr(obsidian, "quit_obsidian", lambda: (_ for _ in ()).throw(AssertionError("quit")))
    assert cli.main(["open", "-o", str(vault)]) == 0
    out = capsys.readouterr().out
    assert "Nothing has been changed" in out and "-y" in out
    assert not list(tmp_path.rglob("obsidian.json"))
