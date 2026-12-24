import json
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


def test_workspace_model_labels_tags_and_asset_metadata_are_persisted(tmp_path: Path) -> None:
    db = Database(tmp_path / "model-metadata.sqlite3")
    first_workspace = db.workspaces()[0]["id"]
    second_workspace = db.create_workspace("Second workspace")
    primary = tmp_path / "base.gguf"
    projector = tmp_path / "projector.gguf"
    primary.write_bytes(b"primary")
    projector.write_bytes(b"projector")

    model_id = db.create_model("Global model name", primary, {"architecture": "llama"}, first_workspace)
    db.create_model("Global model name", primary, {"architecture": "llama"}, second_workspace)
    db.update_workspace_model_metadata(
        first_workspace, model_id, "Workspace alias", "A workspace-specific note", ["chat", "research"]
    )

    first = db.models(first_workspace)[0]
    second = db.models(second_workspace)[0]
    assert first["display_label"] == "Workspace alias"
    assert first["notes"] == "A workspace-specific note"
    assert json.loads(first["tags_json"]) == ["chat", "research"]
    assert second["display_label"] == "Global model name"

    asset_id = db.add_model_asset(
        model_id, projector, "mmproj", "Vision projector", {"format": "GGUF", "purpose": "vision"}
    )
    db.update_model_asset(asset_id, "Projector v2", {"format": "GGUF", "purpose": "vision", "revision": 2})
    asset = next(item for item in db.model_assets(model_id) if item["id"] == asset_id)
    assert asset["label"] == "Projector v2"
    assert asset["metadata"]["revision"] == 2
    assert asset["file_path"] == str(projector.resolve())


def test_workspace_model_details_are_isolated_between_workspaces(tmp_path: Path) -> None:
    db = Database(tmp_path / "workspace-models.sqlite3")
    one = db.workspaces()[0]["id"]
    two = db.create_workspace("Workspace two")
    path = tmp_path / "shared.gguf"
    path.write_bytes(b"fixture")
    model_id = db.create_model("Shared base label", path, {}, one)
    db.create_model("Shared base label", path, {}, two)

    db.update_workspace_model_metadata(one, model_id, "One", "First note", ["alpha"])
    db.update_workspace_model_metadata(two, model_id, "Two", "Second note", ["beta"])

    a = db.models(one)[0]
    b = db.models(two)[0]
    assert (a["display_label"], a["notes"], json.loads(a["tags_json"])) == ("One", "First note", ["alpha"])
    assert (b["display_label"], b["notes"], json.loads(b["tags_json"])) == ("Two", "Second note", ["beta"])


def test_database_restore_validates_backup_and_keeps_recovery_copy(tmp_path: Path) -> None:
    db_path = tmp_path / "restore.sqlite3"
    db = Database(db_path)
    original_workspace = db.workspaces()[0]["id"]
    backup = tmp_path / "before-change.sqlite3"
    db.backup(backup)

    db.create_workspace("Temporary workspace")
    assert len(db.workspaces()) == 2
    recovery = db.restore(backup)

    assert recovery.is_file()
    assert len(db.workspaces()) == 1
    assert db.workspaces()[0]["id"] == original_workspace
    assert db.query("PRAGMA quick_check")[0]["quick_check"] == "ok"
    assert db.query("SELECT MAX(version) AS version FROM schema_migrations")[0]["version"] == Database.SCHEMA_VERSION


def test_database_restore_rejects_non_launcher_database_without_mutating_current(tmp_path: Path) -> None:
    db = Database(tmp_path / "current.sqlite3")
    db.create_workspace("Keep me")
    invalid = tmp_path / "not-a-backup.sqlite3"
    invalid.write_text("not sqlite", encoding="utf-8")
    try:
        db.restore(invalid)
    except Exception:
        pass
    else:
        raise AssertionError("A non-database file must not be restored")
    assert any(item["name"] == "Keep me" for item in db.workspaces())


def test_model_asset_file_cannot_be_registered_to_two_models(tmp_path: Path) -> None:
    db = Database(tmp_path / "asset-ownership.sqlite3")
    workspace = db.workspaces()[0]["id"]
    first = tmp_path / "first.gguf"
    second = tmp_path / "second.gguf"
    asset = tmp_path / "shared-mmproj.gguf"
    first.write_bytes(b"first")
    second.write_bytes(b"second")
    asset.write_bytes(b"asset")
    first_id = db.create_model("First", first, {}, workspace)
    second_id = db.create_model("Second", second, {}, workspace)
    db.add_model_asset(first_id, asset, "mmproj")
    try:
        db.add_model_asset(second_id, asset, "mmproj")
    except ValueError as exc:
        assert "another model" in str(exc)
    else:
        raise AssertionError("One asset path must not be owned by two model records")
    assert asset.is_file()


def test_archived_workspace_can_be_deleted_without_deleting_global_model(tmp_path: Path) -> None:
    db = Database(tmp_path / "workspace-delete.sqlite3")
    first = db.workspaces()[0]["id"]
    archived = db.create_workspace("Archived workspace")
    model_path = tmp_path / "shared-model.gguf"
    model_path.write_bytes(b"fixture")
    model_id = db.create_model("Shared", model_path, {}, archived)
    db.create_model("Shared", model_path, {}, first)

    db.archive_workspace(archived)
    db.delete_archived_workspace(archived)

    assert all(item["id"] != archived for item in db.archived_workspaces())
    assert db.models(first)[0]["id"] == model_id
    assert model_path.is_file()


def test_archived_workspace_delete_preserves_session_and_benchmark_history(tmp_path: Path) -> None:
    db = Database(tmp_path / "workspace-delete-history.sqlite3")
    workspace_id = db.create_workspace("History workspace")
    model_path = tmp_path / "history-model.gguf"
    model_path.write_bytes(b"fixture")
    model_id = db.create_model("History", model_path, {}, workspace_id)
    session_id = db.create_session({
        "workspace_id": workspace_id, "model_id": model_id,
        "mode": "server", "command": ["llama-server"], "config": {},
    })
    db.update_session(session_id, "STOPPED", 0)
    db.archive_workspace(workspace_id)
    try:
        db.delete_archived_workspace(workspace_id)
    except ValueError as exc:
        assert "session or benchmark history" in str(exc)
    else:
        raise AssertionError("A workspace with execution history must not be deleted")
    assert any(item["id"] == workspace_id for item in db.archived_workspaces())


def test_backup_rejects_active_database_as_destination(tmp_path: Path) -> None:
    db_path = tmp_path / "active.sqlite3"
    db = Database(db_path)
    try:
        db.backup(db_path)
    except ValueError as exc:
        assert "other than the active application database" in str(exc)
    else:
        raise AssertionError("The live database must not be used as its own backup destination")
    assert db.workspaces()


def test_invalid_restore_cleans_temporary_copy(tmp_path: Path) -> None:
    db = Database(tmp_path / "current.sqlite3")
    invalid = tmp_path / "invalid.sqlite3"
    invalid.write_bytes(b"not a sqlite database")
    try:
        db.restore(invalid)
    except Exception:
        pass
    else:
        raise AssertionError("Invalid SQLite file must be rejected")
    assert list(tmp_path.glob(".current.sqlite3.restore-*.tmp")) == []


def test_create_model_rejects_file_already_registered_as_companion_asset(tmp_path: Path) -> None:
    db = Database(tmp_path / "asset-primary-conflict.sqlite3")
    workspace_id = db.workspaces()[0]["id"]
    primary = tmp_path / "main-model.gguf"
    companion = tmp_path / "projector.gguf"
    primary.write_bytes(b"main")
    companion.write_bytes(b"companion")
    first_model = db.create_model("Vision model", primary, {}, workspace_id)
    db.add_model_asset(first_model, companion, "mmproj")

    before = len(db.models())
    try:
        db.create_model("Incorrect primary", companion, {}, workspace_id)
    except ValueError as exc:
        assert "already registered as a non-primary asset" in str(exc)
    else:
        raise AssertionError("A companion asset must not become another model's primary file")
    assert len(db.models()) == before
    assert companion.is_file()


def test_schema_v3_migration_adds_assets_and_workspace_metadata(tmp_path: Path) -> None:
    db_path = tmp_path / "schema-v3.sqlite3"
    db = Database(db_path)
    workspace_id = db.workspaces()[0]["id"]
    model_path = tmp_path / "legacy-v3.gguf"
    model_path.write_bytes(b"legacy-model")
    model_id = db.create_model("Legacy v3 model", model_path, {"architecture": "llama"}, workspace_id)

    # Recreate the v3 schema boundary: retain the legacy model row, remove v4+ migrations and asset table.
    db.execute("DELETE FROM schema_migrations WHERE version>=4")
    db.execute("DROP TABLE model_assets")

    migrated = Database(db_path)
    assets = migrated.model_assets(model_id)
    model = migrated.models(workspace_id)[0]

    assert len(assets) == 1
    assert assets[0]["asset_type"] == "primary"
    assert assets[0]["file_path"] == str(model_path.resolve())
    assert assets[0]["label"] == model_path.stem
    assert model["display_label"] == "Legacy v3 model"
    assert model["label_override"] == ""
    assert model["notes"] == ""
    assert json.loads(model["tags_json"]) == []
    assert migrated.query("SELECT MAX(version) AS version FROM schema_migrations")[0]["version"] == 6
