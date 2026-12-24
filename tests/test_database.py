from pathlib import Path

from local_launcher.database import Database


def test_database_initializes_default_workspace(tmp_path: Path) -> None:
    db = Database(tmp_path / "app.sqlite3")
    workspaces = db.workspaces()
    assert len(workspaces) == 1
    assert workspaces[0]["name"] == "Default Workspace"


def test_workspace_model_profile_and_session_persistence(tmp_path: Path) -> None:
    db = Database(tmp_path / "app.sqlite3")
    workspace_id = db.create_workspace("Research")
    model_path = tmp_path / "tiny.gguf"
    model_path.write_bytes(b"not-parsed-by-database-layer")
    model_id = db.create_model("Tiny model", model_path, {"architecture": "test"}, workspace_id)
    assert db.models(workspace_id)[0]["id"] == model_id

    runtime_id = db.register_runtime({
        "name": "Test CPU", "backend": "cpu", "managed": False,
        "root_path": str(tmp_path), "server_path": "", "cli_path": "",
        "version": "fixture", "status": "READY", "manifest": {},
    })
    profile_id = db.save_profile(workspace_id, model_id, runtime_id, "Default", "server", {"ctx": 1024})
    db.save_profile(workspace_id, model_id, runtime_id, "Default", "server", {"ctx": 2048})
    profile = next(item for item in db.profiles() if item["id"] == profile_id)
    assert profile["revision"] == 2
    assert profile["config"]["ctx"] == 2048

    session_id = "00000000-0000-4000-8000-000000000001"
    returned = db.create_session({
        "id": session_id, "workspace_id": workspace_id, "model_id": model_id,
        "runtime_id": runtime_id, "mode": "server", "pid": 12345,
        "host": "127.0.0.1", "port": 9090, "command": ["llama-server"],
        "config": {"ctx": 2048}, "log_path": str(tmp_path / "session.log"),
    })
    assert returned == session_id
    db.update_session(session_id, "RUNNING")
    session = next(item for item in db.sessions() if item["id"] == session_id)
    assert session["status"] == "RUNNING"
    assert session["pid"] == 12345


def test_backup_is_a_consistent_sqlite_database(tmp_path: Path) -> None:
    db = Database(tmp_path / "source.sqlite3")
    destination = tmp_path / "backup.sqlite3"
    db.backup(destination)
    copy = Database(destination)
    assert copy.workspaces()
