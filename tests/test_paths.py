from pathlib import Path

from local_launcher.paths import AppPaths


def test_paths_use_xdg_environment(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    paths = AppPaths.discover()
    paths.ensure()
    assert paths.database == tmp_path / "data/local-launcher-linux/database/local-launcher.sqlite3"
    assert paths.runtimes.is_dir()
    assert paths.logs.is_dir()
