from __future__ import annotations
import os
from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class AppPaths:
    config: Path
    data: Path
    state: Path
    cache: Path
    database: Path
    runtimes: Path
    downloads: Path
    logs: Path
    backups: Path

    @classmethod
    def discover(cls) -> "AppPaths":
        home = Path.home()
        config = Path(os.environ.get("XDG_CONFIG_HOME", home / ".config")) / "local-launcher-linux"
        data = Path(os.environ.get("XDG_DATA_HOME", home / ".local/share")) / "local-launcher-linux"
        state = Path(os.environ.get("XDG_STATE_HOME", home / ".local/state")) / "local-launcher-linux"
        cache = Path(os.environ.get("XDG_CACHE_HOME", home / ".cache")) / "local-launcher-linux"
        return cls(config, data, state, cache, data / "database/local-launcher.sqlite3",
                   data / "runtimes", cache / "downloads", state / "logs", data / "backups")

    def ensure(self) -> None:
        for path in (self.config, self.data, self.state, self.cache, self.database.parent,
                     self.runtimes, self.downloads, self.logs, self.backups):
            path.mkdir(parents=True, exist_ok=True)
