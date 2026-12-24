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
    revisions = db.profile_revisions(profile_id)
    assert [revision["revision"] for revision in revisions] == [1, 2]
    assert revisions[0]["config"]["ctx"] == 1024
    assert revisions[1]["config"]["ctx"] == 2048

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



def test_profile_revisions_preserve_previous_configuration(tmp_path: Path) -> None:
    db = Database(tmp_path / "profiles.sqlite3")
    workspace_id = db.workspaces()[0]["id"]
    model_path = tmp_path / "revision.gguf"
    model_path.write_bytes(b"fixture")
    model_id = db.create_model("Revision fixture", model_path, {}, workspace_id)

    profile_id = db.save_profile(workspace_id, model_id, None, "Sampling", "cli", {"temperature": 0.5})
    db.save_profile(workspace_id, model_id, None, "Sampling", "cli", {"temperature": 0.9})

    revisions = db.profile_revisions(profile_id)
    assert len(revisions) == 2
    assert revisions[0]["config"]["temperature"] == 0.5
    assert revisions[1]["config"]["temperature"] == 0.9


def test_schema_v1_profile_is_preserved_by_v2_migration(tmp_path: Path) -> None:
    db_path = tmp_path / "legacy.sqlite3"
    db = Database(db_path)
    workspace_id = db.workspaces()[0]["id"]
    model_path = tmp_path / "legacy.gguf"
    model_path.write_bytes(b"fixture")
    model_id = db.create_model("Legacy fixture", model_path, {}, workspace_id)
    profile_id = db.save_profile(workspace_id, model_id, None, "Legacy", "server", {"ctx": 2048})

    # Simulate a v1 database whose profile had no immutable revision table.
    db.execute("DELETE FROM config_revisions")
    db.execute("DELETE FROM schema_migrations WHERE version>=2")
    Database(db_path)

    revisions = db.profile_revisions(profile_id)
    assert len(revisions) == 1
    assert revisions[0]["revision"] == 1
    assert revisions[0]["config"]["ctx"] == 2048



def test_workspace_rename_archive_and_last_workspace_guard(tmp_path: Path) -> None:
    db = Database(tmp_path / "workspace-lifecycle.sqlite3")
    first = db.workspaces()[0]
    second_id = db.create_workspace("Temporary")
    db.rename_workspace(second_id, "Research")
    renamed = next(item for item in db.workspaces() if item["id"] == second_id)
    assert renamed["name"] == "Research"

    db.archive_workspace(second_id)
    assert all(item["id"] != second_id for item in db.workspaces())
    archived = db.query("SELECT archived_at FROM workspaces WHERE id=?", (second_id,))
    assert archived[0]["archived_at"]
    assert db.archived_workspaces()[0]["id"] == second_id

    try:
        db.archive_workspace(first["id"])
    except ValueError as exc:
        assert "At least one active workspace" in str(exc)
    else:
        raise AssertionError("Archiving the last active workspace must be rejected")

    db.restore_workspace(second_id)
    assert any(item["id"] == second_id for item in db.workspaces())


def test_model_unlink_keeps_global_model_registration(tmp_path: Path) -> None:
    db = Database(tmp_path / "unlink.sqlite3")
    first_workspace = db.workspaces()[0]["id"]
    second_workspace = db.create_workspace("Second")
    model_path = tmp_path / "shared.gguf"
    model_path.write_bytes(b"fixture")
    model_id = db.create_model("Shared", model_path, {}, first_workspace)
    db.create_model("Shared", model_path, {}, second_workspace)

    db.unlink_model(first_workspace, model_id)
    assert db.models(first_workspace) == []
    assert db.models(second_workspace)[0]["id"] == model_id
    assert db.models()[0]["id"] == model_id
    assert model_path.is_file()


def test_benchmark_history_decodes_saved_snapshots(tmp_path: Path) -> None:
    db = Database(tmp_path / "benchmark-history.sqlite3")
    workspace_id = db.workspaces()[0]["id"]
    model_path = tmp_path / "bench.gguf"
    model_path.write_bytes(b"fixture")
    model_id = db.create_model("Benchmark model", model_path, {}, workspace_id)
    run_id = db.save_benchmark({
        "workspace_id": workspace_id,
        "model_id": model_id,
        "runtime_id": None,
        "kind": "native",
        "status": "SUCCEEDED",
        "started_at": "2026-12-24T10:00:00+00:00",
        "config": {"prompt_tokens": 512},
        "result": {"tokens_per_second": 18.5},
        "output_path": str(tmp_path / "benchmark.log"),
    })
    rows = db.benchmark_runs()
    assert rows[0]["id"] == run_id
    assert rows[0]["workspace_name"] == "Default Workspace"
    assert rows[0]["model_label"] == "Benchmark model"
    assert rows[0]["config"]["prompt_tokens"] == 512
    assert rows[0]["result"]["tokens_per_second"] == 18.5


def test_telemetry_snapshots_persist_by_session(tmp_path: Path) -> None:
    db = Database(tmp_path / "telemetry.sqlite3")
    workspace_id = db.workspaces()[0]["id"]
    model_path = tmp_path / "telemetry.gguf"
    model_path.write_bytes(b"fixture")
    model_id = db.create_model("Telemetry model", model_path, {}, workspace_id)
    session_id = db.create_session({
        "workspace_id": workspace_id, "model_id": model_id, "mode": "server",
        "command": ["llama-server"], "config": {}, "log_path": "",
    })
    db.save_telemetry(session_id, {
        "health_status": 200,
        "parsed_metrics": {"llama_prompt_tokens_total": 128.0},
        "process": {"available": True, "VmRSS": "512000 kB"},
    })
    history = db.telemetry_history(session_id)
    assert len(history) == 1
    assert history[0]["measurements"]["health_status"] == 200
    assert history[0]["measurements"]["parsed_metrics"]["llama_prompt_tokens_total"] == 128.0
