from __future__ import annotations
import json
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def new_id() -> str:
    return str(uuid.uuid4())

class Database:
    SCHEMA_VERSION = 6

    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=8.0)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 8000")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        with self.connect() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript("""
            CREATE TABLE IF NOT EXISTS schema_migrations(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS workspaces(
              id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
              created_at TEXT NOT NULL, updated_at TEXT NOT NULL, archived_at TEXT);
            CREATE TABLE IF NOT EXISTS models(
              id TEXT PRIMARY KEY, label TEXT NOT NULL, primary_path TEXT NOT NULL UNIQUE,
              file_size INTEGER NOT NULL, mtime_ns INTEGER NOT NULL, architecture TEXT NOT NULL DEFAULT '',
              quantization TEXT NOT NULL DEFAULT '', context_length INTEGER, metadata_json TEXT NOT NULL DEFAULT '{}',
              created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS workspace_models(
              id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
              model_id TEXT NOT NULL REFERENCES models(id) ON DELETE RESTRICT, created_at TEXT NOT NULL,
              UNIQUE(workspace_id, model_id));
            CREATE TABLE IF NOT EXISTS runtimes(
              id TEXT PRIMARY KEY, name TEXT NOT NULL, backend TEXT NOT NULL, managed INTEGER NOT NULL,
              root_path TEXT NOT NULL, server_path TEXT NOT NULL DEFAULT '', cli_path TEXT NOT NULL DEFAULT '',
              bench_path TEXT NOT NULL DEFAULT '', version TEXT NOT NULL DEFAULT '',
              source_commit TEXT NOT NULL DEFAULT '', status TEXT NOT NULL,
              manifest_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS config_profiles(
              id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
              model_id TEXT NOT NULL REFERENCES models(id) ON DELETE CASCADE,
              runtime_id TEXT REFERENCES runtimes(id) ON DELETE SET NULL, name TEXT NOT NULL,
              mode TEXT NOT NULL, config_json TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1,
              created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS config_revisions(
              id TEXT PRIMARY KEY, profile_id TEXT NOT NULL REFERENCES config_profiles(id) ON DELETE CASCADE,
              revision INTEGER NOT NULL, config_json TEXT NOT NULL, created_at TEXT NOT NULL,
              UNIQUE(profile_id, revision));
            CREATE TABLE IF NOT EXISTS sessions(
              id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE RESTRICT,
              model_id TEXT NOT NULL REFERENCES models(id) ON DELETE RESTRICT,
              runtime_id TEXT REFERENCES runtimes(id) ON DELETE SET NULL, mode TEXT NOT NULL,
              status TEXT NOT NULL, pid INTEGER, host TEXT NOT NULL DEFAULT '', port INTEGER,
              command_json TEXT NOT NULL, config_json TEXT NOT NULL, started_at TEXT NOT NULL,
              ended_at TEXT, exit_code INTEGER, log_path TEXT NOT NULL DEFAULT '');
            CREATE TABLE IF NOT EXISTS events(
              id TEXT PRIMARY KEY, timestamp TEXT NOT NULL, level TEXT NOT NULL, category TEXT NOT NULL,
              message TEXT NOT NULL, details_json TEXT NOT NULL DEFAULT '{}',
              session_id TEXT REFERENCES sessions(id) ON DELETE SET NULL);
            CREATE TABLE IF NOT EXISTS benchmark_runs(
              id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL REFERENCES workspaces(id) ON DELETE RESTRICT,
              model_id TEXT NOT NULL REFERENCES models(id) ON DELETE RESTRICT,
              runtime_id TEXT REFERENCES runtimes(id) ON DELETE SET NULL, kind TEXT NOT NULL,
              status TEXT NOT NULL, started_at TEXT NOT NULL, ended_at TEXT,
              config_json TEXT NOT NULL, result_json TEXT NOT NULL DEFAULT '{}', output_path TEXT NOT NULL DEFAULT '');
            CREATE TABLE IF NOT EXISTS settings(
              key TEXT PRIMARY KEY, value_json TEXT NOT NULL, updated_at TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS idx_sessions_started ON sessions(started_at DESC);
            CREATE INDEX IF NOT EXISTS idx_sessions_status ON sessions(status);
            CREATE INDEX IF NOT EXISTS idx_events_timestamp ON events(timestamp DESC);
            CREATE INDEX IF NOT EXISTS idx_benchmarks_started ON benchmark_runs(started_at DESC);
            """)
            row = db.execute("SELECT version FROM schema_migrations ORDER BY version DESC LIMIT 1").fetchone()
            if row is None:
                db.execute("INSERT INTO schema_migrations VALUES(?,?)", (1, utc_now()))
                row_version = 1
            else:
                row_version = int(row["version"])
            if row_version > self.SCHEMA_VERSION:
                raise RuntimeError("Database schema is newer than this application.")
            if row_version < 2:
                # Migration 2 preserves the current profile as its first immutable revision.
                profiles = db.execute(
                    "SELECT id, revision, config_json, created_at FROM config_profiles"
                ).fetchall()
                for profile in profiles:
                    db.execute(
                        """INSERT OR IGNORE INTO config_revisions
                        (id, profile_id, revision, config_json, created_at) VALUES(?,?,?,?,?)""",
                        (new_id(), profile["id"], profile["revision"],
                         profile["config_json"], profile["created_at"]),
                    )
                db.execute("INSERT INTO schema_migrations VALUES(?,?)", (2, utc_now()))
                row_version = 2
            if row_version < 3:
                db.execute(
                    """CREATE TABLE IF NOT EXISTS telemetry_samples(
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
                    captured_at TEXT NOT NULL,
                    measurements_json TEXT NOT NULL)"""
                )
                db.execute(
                    "CREATE INDEX IF NOT EXISTS idx_telemetry_session_captured "
                    "ON telemetry_samples(session_id,captured_at DESC)"
                )
                db.execute("INSERT INTO schema_migrations VALUES(?,?)", (3, utc_now()))
            if row_version < 4:
                db.execute("""
                    CREATE TABLE IF NOT EXISTS model_assets(
                      id TEXT PRIMARY KEY,
                      model_id TEXT NOT NULL REFERENCES models(id) ON DELETE CASCADE,
                      asset_type TEXT NOT NULL,
                      file_path TEXT NOT NULL UNIQUE,
                      file_size INTEGER NOT NULL,
                      mtime_ns INTEGER NOT NULL,
                      created_at TEXT NOT NULL,
                      UNIQUE(model_id, file_path)
                    )
                """)
                db.execute("CREATE INDEX IF NOT EXISTS idx_model_assets_model ON model_assets(model_id)")
                legacy_models = db.execute(
                    "SELECT id,primary_path,file_size,mtime_ns,created_at FROM models"
                ).fetchall()
                for model in legacy_models:
                    db.execute(
                        """INSERT OR IGNORE INTO model_assets
                        (id,model_id,asset_type,file_path,file_size,mtime_ns,created_at)
                        VALUES(?,?,?,?,?,?,?)""",
                        (new_id(), model["id"], "primary", model["primary_path"],
                         model["file_size"], model["mtime_ns"], model["created_at"]),
                    )
                db.execute("INSERT INTO schema_migrations VALUES(?,?)", (4, utc_now()))
                row_version = 4
            if row_version < 5:
                workspace_model_columns = {
                    row["name"] for row in db.execute("PRAGMA table_info(workspace_models)")
                }
                if "label_override" not in workspace_model_columns:
                    db.execute(
                        "ALTER TABLE workspace_models ADD COLUMN label_override TEXT NOT NULL DEFAULT ''"
                    )
                if "notes" not in workspace_model_columns:
                    db.execute(
                        "ALTER TABLE workspace_models ADD COLUMN notes TEXT NOT NULL DEFAULT ''"
                    )
                if "tags_json" not in workspace_model_columns:
                    db.execute(
                        "ALTER TABLE workspace_models ADD COLUMN tags_json TEXT NOT NULL DEFAULT '[]'"
                    )
                db.execute("INSERT INTO schema_migrations VALUES(?,?)", (5, utc_now()))
                row_version = 5
            if row_version < 6:
                asset_columns = {
                    row["name"] for row in db.execute("PRAGMA table_info(model_assets)")
                }
                if "label" not in asset_columns:
                    db.execute(
                        "ALTER TABLE model_assets ADD COLUMN label TEXT NOT NULL DEFAULT ''"
                    )
                if "metadata_json" not in asset_columns:
                    db.execute(
                        "ALTER TABLE model_assets ADD COLUMN metadata_json TEXT NOT NULL DEFAULT '{}'"
                    )
                empty_labels = db.execute(
                    "SELECT id,file_path FROM model_assets WHERE label=''"
                ).fetchall()
                for asset in empty_labels:
                    db.execute(
                        "UPDATE model_assets SET label=? WHERE id=?",
                        (Path(asset["file_path"]).stem, asset["id"]),
                    )
                db.execute("INSERT INTO schema_migrations VALUES(?,?)", (6, utc_now()))
                row_version = 6
            count = db.execute("SELECT COUNT(*) n FROM workspaces WHERE archived_at IS NULL").fetchone()["n"]
            if count == 0:
                now = utc_now()
                db.execute("INSERT INTO workspaces(id,name,description,created_at,updated_at) VALUES(?,?,?,?,?)",
                           (new_id(), "Default Workspace", "Your local AI workspace.", now, now))

    def query(self, sql: str, parameters: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        with self.connect() as db:
            return [dict(row) for row in db.execute(sql, parameters).fetchall()]

    def execute(self, sql: str, parameters: tuple[Any, ...] = ()) -> None:
        with self.connect() as db:
            db.execute(sql, parameters)

    def create_workspace(self, name: str, description: str = "") -> str:
        ident, now = new_id(), utc_now()
        self.execute("INSERT INTO workspaces(id,name,description,created_at,updated_at) VALUES(?,?,?,?,?)",
                     (ident, name.strip(), description.strip(), now, now))
        self.event("INFO", "workspace", f"Created workspace: {name}")
        return ident

    def workspaces(self) -> list[dict[str, Any]]:
        return self.query("SELECT * FROM workspaces WHERE archived_at IS NULL ORDER BY name COLLATE NOCASE")

    def rename_workspace(self, workspace_id: str, name: str) -> None:
        if not name.strip():
            raise ValueError("Workspace name cannot be empty.")
        self.execute(
            "UPDATE workspaces SET name=?,updated_at=? WHERE id=? AND archived_at IS NULL",
            (name.strip(), utc_now(), workspace_id),
        )
        self.event("INFO", "workspace", f"Renamed workspace to: {name.strip()}")

    def archive_workspace(self, workspace_id: str) -> None:
        active = self.query("SELECT COUNT(*) AS n FROM workspaces WHERE archived_at IS NULL")
        if active and int(active[0]["n"]) <= 1:
            raise ValueError("At least one active workspace must remain.")
        running = self.query(
            "SELECT COUNT(*) AS n FROM sessions WHERE workspace_id=? AND status IN ('STARTING','RUNNING','STOPPING','STARTUP_TIMEOUT','RECOVERY_REQUIRED')",
            (workspace_id,),
        )
        if running and int(running[0]["n"]) > 0:
            raise ValueError("Stop active sessions in this workspace before archiving it.")
        self.execute(
            "UPDATE workspaces SET archived_at=?,updated_at=? WHERE id=? AND archived_at IS NULL",
            (utc_now(), utc_now(), workspace_id),
        )
        self.event("INFO", "workspace", "Archived workspace", {"workspace_id": workspace_id})

    def archived_workspaces(self) -> list[dict[str, Any]]:
        return self.query("SELECT * FROM workspaces WHERE archived_at IS NOT NULL ORDER BY archived_at DESC")

    def delete_archived_workspace(self, workspace_id: str) -> None:
        rows = self.query(
            "SELECT name,archived_at FROM workspaces WHERE id=?", (workspace_id,)
        )
        if not rows or not rows[0]["archived_at"]:
            raise ValueError("Only an archived workspace can be permanently deleted.")
        sessions = self.query(
            "SELECT COUNT(*) AS n FROM sessions WHERE workspace_id=?", (workspace_id,)
        )
        benchmarks = self.query(
            "SELECT COUNT(*) AS n FROM benchmark_runs WHERE workspace_id=?", (workspace_id,)
        )
        if int(sessions[0]["n"]) or int(benchmarks[0]["n"]):
            raise ValueError(
                "This workspace has session or benchmark history. Archive it instead; "
                "historical records are intentionally retained."
            )
        self.execute("DELETE FROM workspaces WHERE id=?", (workspace_id,))
        self.event(
            "WARN", "workspace", "Permanently deleted archived workspace",
            {"workspace_id": workspace_id, "name": rows[0]["name"]},
        )

    def restore_workspace(self, workspace_id: str) -> None:
        self.execute(
            "UPDATE workspaces SET archived_at=NULL,updated_at=? WHERE id=? AND archived_at IS NOT NULL",
            (utc_now(), workspace_id),
        )
        self.event("INFO", "workspace", "Restored archived workspace",
                   {"workspace_id": workspace_id})

    def unlink_model(self, workspace_id: str, model_id: str) -> None:
        self.execute(
            "DELETE FROM workspace_models WHERE workspace_id=? AND model_id=?",
            (workspace_id, model_id),
        )
        self.event("INFO", "model", "Unlinked model from workspace",
                   {"workspace_id": workspace_id, "model_id": model_id})

    def create_model(self, label: str, path: Path, metadata: dict[str, Any], workspace_id: str) -> str:
        resolved = self._readable_file(path)
        stat = resolved.stat()
        found = self.query("SELECT id FROM models WHERE primary_path=?", (str(resolved),))
        existing_asset = self.query(
            "SELECT model_id,asset_type FROM model_assets WHERE file_path=?", (str(resolved),)
        )
        if existing_asset and (
            not found
            or existing_asset[0]["model_id"] != found[0]["id"]
            or existing_asset[0]["asset_type"] != "primary"
        ):
            raise ValueError(
                "This file is already registered as a non-primary asset of another model."
            )
        if found:
            model_id = found[0]["id"]
        else:
            model_id = new_id()
            self.execute("""INSERT INTO models
              (id,label,primary_path,file_size,mtime_ns,architecture,quantization,context_length,metadata_json,created_at)
              VALUES(?,?,?,?,?,?,?,?,?,?)""",
              (model_id, label.strip() or resolved.stem, str(resolved), stat.st_size, stat.st_mtime_ns,
               str(metadata.get("architecture", "")), str(metadata.get("quantization", "")),
               metadata.get("context_length"), json.dumps(metadata, ensure_ascii=False), utc_now()))
        self.execute(
            "INSERT OR IGNORE INTO workspace_models(id,workspace_id,model_id,created_at) VALUES(?,?,?,?)",
            (new_id(), workspace_id, model_id, utc_now()),
        )
        self.add_model_asset(model_id, resolved, "primary", label or resolved.stem, metadata)
        self.event("INFO", "model", f"Registered model: {label or resolved.stem}",
                   {"path": str(resolved), "workspace_id": workspace_id})
        return model_id

    @staticmethod
    def _readable_file(path: Path) -> Path:
        resolved = path.expanduser().resolve(strict=True)
        if not resolved.is_file():
            raise ValueError(f"Asset is not a regular file: {resolved}")
        try:
            with resolved.open("rb"):
                pass
        except OSError as exc:
            raise ValueError(f"Asset is not readable: {resolved}: {exc}") from exc
        return resolved

    def add_model_asset(self, model_id: str, path: Path, asset_type: str,
                        label: str = "", metadata: dict[str, Any] | None = None) -> str:
        allowed = {"primary", "shard", "mmproj", "lora", "vocabulary", "auxiliary"}
        if asset_type not in allowed:
            raise ValueError(f"Unsupported model asset type: {asset_type}")
        resolved = self._readable_file(path)
        stat = resolved.stat()
        existing = self.query(
            "SELECT id,model_id FROM model_assets WHERE file_path=?", (str(resolved),)
        )
        if existing:
            if existing[0]["model_id"] != model_id:
                raise ValueError("This file is already registered as an asset of another model.")
            return existing[0]["id"]
        if asset_type == "primary":
            primary = self.query(
                "SELECT id FROM model_assets WHERE model_id=? AND asset_type='primary'", (model_id,)
            )
            if primary:
                raise ValueError("This model already has a primary GGUF asset.")
        ident = new_id()
        self.execute(
            """INSERT INTO model_assets
            (id,model_id,asset_type,file_path,file_size,mtime_ns,created_at,label,metadata_json)
            VALUES(?,?,?,?,?,?,?,?,?)""",
            (ident, model_id, asset_type, str(resolved), stat.st_size, stat.st_mtime_ns,
             utc_now(), label.strip() or resolved.stem,
             json.dumps(metadata or {}, ensure_ascii=False)),
        )
        self.event("INFO", "model", f"Added {asset_type} asset",
                   {"model_id": model_id, "path": str(resolved), "label": label or resolved.stem})
        return ident

    def update_model_asset(self, asset_id: str, label: str, metadata: dict[str, Any]) -> None:
        if not label.strip():
            raise ValueError("Asset label cannot be empty.")
        self.execute(
            "UPDATE model_assets SET label=?,metadata_json=? WHERE id=?",
            (label.strip(), json.dumps(metadata, ensure_ascii=False), asset_id),
        )
        self.event("INFO", "model", "Updated model asset metadata", {"asset_id": asset_id})

    def model_assets(self, model_id: str) -> list[dict[str, Any]]:
        rows = self.query(
            """SELECT * FROM model_assets WHERE model_id=?
            ORDER BY CASE asset_type WHEN 'primary' THEN 0 WHEN 'shard' THEN 1 ELSE 2 END,
            file_path COLLATE NOCASE""",
            (model_id,),
        )
        for row in rows:
            row["metadata"] = json.loads(row.pop("metadata_json"))
        return rows

    def remove_model_asset(self, asset_id: str) -> None:
        rows = self.query(
            "SELECT model_id,asset_type,file_path FROM model_assets WHERE id=?", (asset_id,)
        )
        if not rows:
            raise ValueError("Model asset no longer exists.")
        asset = rows[0]
        if asset["asset_type"] == "primary":
            raise ValueError(
                "The primary GGUF asset cannot be removed. Unlink the model instead."
            )
        self.execute("DELETE FROM model_assets WHERE id=?", (asset_id,))
        self.event("WARN", "model", "Removed model asset reference",
                   {"model_id": asset["model_id"], "path": asset["file_path"]})

    def update_workspace_model_metadata(self, workspace_id: str, model_id: str,
                                         label_override: str, notes: str,
                                         tags: list[str]) -> None:
        clean_tags = list(dict.fromkeys(
            tag.strip() for tag in tags if isinstance(tag, str) and tag.strip()
        ))
        self.execute(
            """UPDATE workspace_models
            SET label_override=?,notes=?,tags_json=?
            WHERE workspace_id=? AND model_id=?""",
            (label_override.strip(), notes.strip(),
             json.dumps(clean_tags, ensure_ascii=False), workspace_id, model_id),
        )
        self.event("INFO", "model", "Updated workspace model metadata",
                   {"workspace_id": workspace_id, "model_id": model_id})

    def models(self, workspace_id: str | None = None) -> list[dict[str, Any]]:
        select = """SELECT m.*,
            COALESCE((SELECT SUM(a.file_size) FROM model_assets a WHERE a.model_id=m.id),m.file_size)
                AS total_file_size,
            (SELECT COUNT(*) FROM model_assets a WHERE a.model_id=m.id) AS asset_count"""
        if workspace_id:
            return self.query(select + """,
                COALESCE(NULLIF(wm.label_override,''),m.label) AS display_label,
                wm.label_override,wm.notes,wm.tags_json
                FROM models m JOIN workspace_models wm ON wm.model_id=m.id
                WHERE wm.workspace_id=? ORDER BY display_label COLLATE NOCASE""", (workspace_id,))
        return self.query(select + " FROM models m ORDER BY m.label COLLATE NOCASE")

    def runtimes(self) -> list[dict[str, Any]]:
        return self.query("SELECT * FROM runtimes ORDER BY created_at DESC")

    def register_runtime(self, runtime: dict[str, Any]) -> str:
        ident = runtime.get("id") or new_id()
        self.execute("""INSERT OR REPLACE INTO runtimes
          (id,name,backend,managed,root_path,server_path,cli_path,bench_path,version,source_commit,status,manifest_json,created_at)
          VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
          (ident, runtime["name"], runtime["backend"], int(runtime["managed"]), runtime["root_path"],
           runtime.get("server_path", ""), runtime.get("cli_path", ""), runtime.get("bench_path", ""),
           runtime.get("version", ""), runtime.get("source_commit", ""), runtime.get("status", "READY"),
           json.dumps(runtime.get("manifest", {}), ensure_ascii=False), utc_now()))
        self.event("INFO", "runtime", f"Registered runtime: {runtime['name']}")
        return ident

    def mark_runtime_removed(self, runtime_id: str) -> None:
        rows = self.query("SELECT managed,root_path,manifest_json FROM runtimes WHERE id=?", (runtime_id,))
        if not rows:
            raise ValueError("Runtime does not exist.")
        active = self.query(
            """SELECT COUNT(*) AS n FROM sessions WHERE runtime_id=?
            AND status IN ('CREATED','VALIDATING','STARTING','LOADING_MODEL','RUNNING',
                           'STOPPING','STARTUP_TIMEOUT','RECOVERY_REQUIRED')""",
            (runtime_id,),
        )
        if active and int(active[0]["n"]) > 0:
            raise ValueError("Stop all sessions using this runtime before removing it.")
        manifest = json.loads(rows[0]["manifest_json"] or "{}")
        manifest["removed_at"] = utc_now()
        manifest["removed_root_path"] = rows[0]["root_path"]
        self.execute(
            """UPDATE runtimes SET status='REMOVED',root_path='',server_path='',cli_path='',
            bench_path='',manifest_json=? WHERE id=?""",
            (json.dumps(manifest, ensure_ascii=False), runtime_id),
        )
        self.event("WARN", "runtime", "Runtime marked as removed",
                   {"runtime_id": runtime_id, "managed": bool(rows[0]["managed"])})

    def save_profile(self, workspace_id: str, model_id: str, runtime_id: str | None,
                     name: str, mode: str, config: dict[str, Any]) -> str:
        serialized = json.dumps(config, ensure_ascii=False)
        now = utc_now()
        with self.connect() as db:
            found = db.execute(
                """SELECT id,revision FROM config_profiles
                WHERE workspace_id=? AND model_id=? AND name=? AND mode=?""",
                (workspace_id, model_id, name, mode),
            ).fetchone()
            if found:
                ident, revision = found["id"], int(found["revision"]) + 1
                db.execute(
                    """UPDATE config_profiles
                    SET runtime_id=?,config_json=?,revision=?,updated_at=? WHERE id=?""",
                    (runtime_id, serialized, revision, now, ident),
                )
            else:
                ident, revision = new_id(), 1
                db.execute(
                    """INSERT INTO config_profiles
                    (id,workspace_id,model_id,runtime_id,name,mode,config_json,revision,created_at,updated_at)
                    VALUES(?,?,?,?,?,?,?,1,?,?)""",
                    (ident, workspace_id, model_id, runtime_id, name, mode, serialized, now, now),
                )
            db.execute(
                """INSERT INTO config_revisions
                (id,profile_id,revision,config_json,created_at) VALUES(?,?,?,?,?)""",
                (new_id(), ident, revision, serialized, now),
            )
        self.event("INFO", "configuration", f"Saved profile revision {revision}: {name}")
        return ident

    def profile_revisions(self, profile_id: str) -> list[dict[str, Any]]:
        rows = self.query(
            "SELECT revision,config_json,created_at FROM config_revisions WHERE profile_id=? ORDER BY revision",
            (profile_id,),
        )
        for row in rows:
            row["config"] = json.loads(row.pop("config_json"))
        return rows

    def profiles(self) -> list[dict[str, Any]]:
        rows = self.query("SELECT * FROM config_profiles ORDER BY updated_at DESC")
        for row in rows:
            row["config"] = json.loads(row.pop("config_json"))
        return rows

    def create_session(self, data: dict[str, Any]) -> str:
        ident = data.get("id") or new_id()
        self.execute("""INSERT INTO sessions
          (id,workspace_id,model_id,runtime_id,mode,status,pid,host,port,command_json,config_json,started_at,log_path)
          VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
          (ident, data["workspace_id"], data["model_id"], data.get("runtime_id"), data["mode"],
           "STARTING", data.get("pid"), data.get("host", ""), data.get("port"),
           json.dumps(data["command"]), json.dumps(data["config"]), utc_now(), data.get("log_path", "")))
        self.event("INFO", "session", f"Starting {data['mode']} session", session_id=ident)
        return ident

    def update_session(self, ident: str, status: str, exit_code: int | None = None) -> None:
        ended = utc_now() if status in {"STOPPED", "FAILED", "CRASHED", "EXITED"} else None
        self.execute("""UPDATE sessions SET status=?,exit_code=COALESCE(?,exit_code),
          ended_at=COALESCE(?,ended_at) WHERE id=?""", (status, exit_code, ended, ident))
        self.event("INFO" if status in {"RUNNING", "STOPPED"} else "WARN",
                   "session", f"Session state: {status}", session_id=ident)

    def sessions(self, limit: int = 100) -> list[dict[str, Any]]:
        return self.query("SELECT * FROM sessions ORDER BY started_at DESC LIMIT ?", (limit,))

    def set_session_pid(self, session_id: str, pid: int) -> None:
        if pid <= 0:
            raise ValueError("A process ID must be positive.")
        self.execute("UPDATE sessions SET pid=? WHERE id=?", (pid, session_id))

    def active_sessions_for_runtime(self, runtime_id: str) -> list[dict[str, Any]]:
        return self.query(
            """SELECT id,status,pid,mode FROM sessions WHERE runtime_id=?
            AND status IN ('CREATED','VALIDATING','STARTING','LOADING_MODEL','RUNNING',
                           'STOPPING','STARTUP_TIMEOUT','RECOVERY_REQUIRED')
            ORDER BY started_at DESC""",
            (runtime_id,),
        )

    def event(self, level: str, category: str, message: str,
              details: dict[str, Any] | None = None, session_id: str | None = None) -> None:
        self.execute("""INSERT INTO events(id,timestamp,level,category,message,details_json,session_id)
          VALUES(?,?,?,?,?,?,?)""",
          (new_id(), utc_now(), level, category, message, json.dumps(details or {}, ensure_ascii=False), session_id))

    def events(self, limit: int = 300) -> list[dict[str, Any]]:
        return self.query("SELECT * FROM events ORDER BY timestamp DESC LIMIT ?", (limit,))

    def save_benchmark(self, data: dict[str, Any]) -> str:
        ident = new_id()
        self.execute("""INSERT INTO benchmark_runs
          (id,workspace_id,model_id,runtime_id,kind,status,started_at,ended_at,config_json,result_json,output_path)
          VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
          (ident, data["workspace_id"], data["model_id"], data.get("runtime_id"), data["kind"],
           data.get("status", "SUCCEEDED"), data["started_at"], utc_now(), json.dumps(data.get("config", {})),
           json.dumps(data.get("result", {})), data.get("output_path", "")))
        self.event("INFO", "benchmark", f"Saved {data['kind']} benchmark")
        return ident

    def benchmark_runs(self, limit: int = 100) -> list[dict[str, Any]]:
        rows = self.query(
            """SELECT br.*, w.name AS workspace_name, m.label AS model_label,
               r.name AS runtime_name
               FROM benchmark_runs br
               JOIN workspaces w ON w.id=br.workspace_id
               JOIN models m ON m.id=br.model_id
               LEFT JOIN runtimes r ON r.id=br.runtime_id
               ORDER BY br.started_at DESC LIMIT ?""",
            (limit,),
        )
        for row in rows:
            row["config"] = json.loads(row.pop("config_json"))
            row["result"] = json.loads(row.pop("result_json"))
        return rows

    def save_telemetry(self, session_id: str, measurements: dict[str, Any]) -> str:
        ident = new_id()
        self.execute(
            """INSERT INTO telemetry_samples(id,session_id,captured_at,measurements_json)
            VALUES(?,?,?,?)""",
            (ident, session_id, utc_now(), json.dumps(measurements, ensure_ascii=False)),
        )
        return ident

    def telemetry_history(self, session_id: str, limit: int = 50) -> list[dict[str, Any]]:
        rows = self.query(
            """SELECT id,session_id,captured_at,measurements_json
            FROM telemetry_samples WHERE session_id=?
            ORDER BY captured_at DESC LIMIT ?""",
            (session_id, limit),
        )
        for row in rows:
            row["measurements"] = json.loads(row.pop("measurements_json"))
        return rows

    def setting(self, key: str, default: Any = None) -> Any:
        rows = self.query("SELECT value_json FROM settings WHERE key=?", (key,))
        return json.loads(rows[0]["value_json"]) if rows else default

    def set_setting(self, key: str, value: Any) -> None:
        self.execute("""INSERT INTO settings(key,value_json,updated_at) VALUES(?,?,?)
          ON CONFLICT(key) DO UPDATE SET value_json=excluded.value_json,updated_at=excluded.updated_at""",
          (key, json.dumps(value), utc_now()))

    def backup(self, destination: Path) -> None:
        destination = destination.expanduser().resolve()
        if destination == self.path.resolve():
            raise ValueError("Choose a backup destination other than the active application database.")
        destination.parent.mkdir(parents=True, exist_ok=True)
        source, target = sqlite3.connect(self.path), sqlite3.connect(destination)
        try:
            source.backup(target)
            target.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        finally:
            target.close()
            source.close()

    def restore(self, source_path: Path) -> Path:
        """Validate a backup, preserve the current database, then restore and migrate it."""
        source_path = source_path.expanduser().resolve(strict=True)
        if not source_path.is_file():
            raise ValueError("The selected backup is not a regular file.")
        if source_path == self.path.resolve():
            raise ValueError("Choose a backup file other than the currently open database.")

        temp_path = self.path.with_name(f".{self.path.name}.restore-{new_id()}.tmp")
        recovery_path = self.path.with_name(
            f"{self.path.stem}.pre-restore-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{new_id()[:8]}.sqlite3"
        )
        source = sqlite3.connect(source_path)
        target = sqlite3.connect(temp_path)
        try:
            try:
                source.backup(target)
                integrity = target.execute("PRAGMA quick_check").fetchone()
                if not integrity or integrity[0] != "ok":
                    raise ValueError("The selected backup failed SQLite integrity validation.")
                tables = {
                    row[0] for row in target.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                }
                if "schema_migrations" not in tables:
                    raise ValueError("The selected file is not a Local Launcher database backup.")
                version_row = target.execute(
                    "SELECT MAX(version) FROM schema_migrations"
                ).fetchone()
                backup_version = int(version_row[0] or 0) if version_row else 0
                if backup_version < 1:
                    raise ValueError("The selected database has no valid schema version.")
                if backup_version > self.SCHEMA_VERSION:
                    raise ValueError(
                        "The selected backup was created by a newer application version. "
                        "Upgrade Local Launcher before restoring it."
                    )
            finally:
                target.close()
                source.close()
        except Exception:
            temp_path.unlink(missing_ok=True)
            raise

        self.backup(recovery_path)
        with self.connect() as current:
            current.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        for suffix in ("-wal", "-shm"):
            sidecar = Path(str(self.path) + suffix)
            if sidecar.exists():
                sidecar.unlink()
        os.replace(temp_path, self.path)
        try:
            self.initialize()
        except Exception:
            os.replace(recovery_path, self.path)
            self.initialize()
            raise
        self.event(
            "WARN", "database", "Restored database backup",
            {"source": str(source_path), "pre_restore_backup": str(recovery_path)},
        )
        return recovery_path
