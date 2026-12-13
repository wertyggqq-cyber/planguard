from pathlib import Path
import json

import pytest

from planguard.protection import (
    create_task_snapshot,
    ensure_task_snapshots,
    remove_task_protection,
    restore_protected_path,
    validate_protected_paths,
)


def _make_link(link: Path, target: Path, *, directory: bool = False) -> None:
    try:
        link.symlink_to(target, target_is_directory=directory)
    except (NotImplementedError, OSError) as exc:
        pytest.skip(f"Symbolic links are unavailable in this environment: {exc}")


def _snapshot(project: Path, storage: Path, task_id: str, path: str) -> dict:
    task = {"id": task_id, "title": "Protect project output", "done": True, "files": [path]}
    return create_task_snapshot(project, task, storage_dir=storage)


def test_snapshot_rejects_symlinks_nested_in_protected_directory(tmp_path):
    project = tmp_path / "project"
    source = project / "src"
    source.mkdir(parents=True)
    outside = tmp_path / "outside.txt"
    outside.write_text("outside", encoding="utf-8")
    _make_link(source / "linked.txt", outside)

    with pytest.raises(ValueError, match="Symbolic links cannot be protected"):
        _snapshot(project, tmp_path / "state", "1.1", "src")


def test_validation_reports_new_symlinks_in_protected_directory(tmp_path):
    project = tmp_path / "project"
    source = project / "src"
    source.mkdir(parents=True)
    (source / "app.py").write_text("print('ok')", encoding="utf-8")
    storage = tmp_path / "state"

    _snapshot(project, storage, "1.1", "src")
    outside = tmp_path / "outside.txt"
    outside.write_text("outside", encoding="utf-8")
    _make_link(source / "unexpected.txt", outside)

    issues = validate_protected_paths(
        project,
        [{"id": "1.1", "title": "Protect project output", "done": True, "files": ["src"]}],
        storage_dir=storage,
    )
    assert any(issue["code"] == "protected_symlink_added" and issue["file"] == "src/unexpected.txt"
               for issue in issues)


def test_restore_replaces_final_symlink_without_writing_through_it(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    protected_file = project / "app.py"
    protected_file.write_text("original", encoding="utf-8")
    outside = tmp_path / "outside.py"
    outside.write_text("must stay untouched", encoding="utf-8")
    storage = tmp_path / "state"

    _snapshot(project, storage, "1.1", "app.py")
    protected_file.unlink()
    _make_link(protected_file, outside)

    restored = restore_protected_path(project, "1.1", "app.py", storage_dir=storage)

    assert restored == "app.py"
    assert not protected_file.is_symlink()
    assert protected_file.read_text(encoding="utf-8") == "original"
    assert outside.read_text(encoding="utf-8") == "must stay untouched"


def test_restore_refuses_corrupted_snapshot_before_modifying_project(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    protected_file = project / "app.py"
    protected_file.write_text("original", encoding="utf-8")
    storage = tmp_path / "state"

    snapshot = _snapshot(project, storage, "1.1", "app.py")
    backup = storage / snapshot["snapshot"] / snapshot["entries"][0]["backup"]
    backup.write_text("tampered backup", encoding="utf-8")
    protected_file.write_text("current project data", encoding="utf-8")

    with pytest.raises(RuntimeError, match="Snapshot integrity check failed"):
        restore_protected_path(project, "1.1", "app.py", storage_dir=storage)

    assert protected_file.read_text(encoding="utf-8") == "current project data"


def test_validation_reports_parent_symlink_and_restore_fails_closed(tmp_path):
    project = tmp_path / "project"
    folder = project / "src"
    folder.mkdir(parents=True)
    source_file = folder / "app.py"
    source_file.write_text("original", encoding="utf-8")
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "app.py").write_text("outside", encoding="utf-8")
    storage = tmp_path / "state"

    _snapshot(project, storage, "1.1", "src/app.py")
    source_file.unlink()
    folder.rmdir()
    _make_link(folder, outside, directory=True)

    issues = validate_protected_paths(
        project,
        [{"id": "1.1", "title": "Protect project output", "done": True, "files": ["src/app.py"]}],
        storage_dir=storage,
    )
    assert any(issue["code"] == "protected_parent_symlink" and issue["file"] == "src"
               for issue in issues)

    with pytest.raises(ValueError, match="symbolic-link parent"):
        restore_protected_path(project, "1.1", "src/app.py", storage_dir=storage)


def test_directory_restore_preflights_all_backups_before_writing(tmp_path):
    project = tmp_path / "project"
    source = project / "src"
    source.mkdir(parents=True)
    (source / "a.py").write_text("original a", encoding="utf-8")
    (source / "b.py").write_text("original b", encoding="utf-8")
    storage = tmp_path / "state"

    snapshot = _snapshot(project, storage, "1.1", "src")
    file_entry = next(item for item in snapshot["entries"] if item["path"] == "src/b.py")
    backup = storage / snapshot["snapshot"] / file_entry["backup"]
    backup.write_text("tampered backup", encoding="utf-8")

    (source / "a.py").write_text("modified a", encoding="utf-8")
    (source / "b.py").write_text("modified b", encoding="utf-8")

    with pytest.raises(RuntimeError, match="Snapshot integrity check failed"):
        restore_protected_path(project, "1.1", "src", storage_dir=storage)

    assert (source / "a.py").read_text(encoding="utf-8") == "modified a"
    assert (source / "b.py").read_text(encoding="utf-8") == "modified b"


def test_restore_rejects_traversal_in_directory_manifest_entry(tmp_path):
    project = tmp_path / "project"
    source = project / "src"
    source.mkdir(parents=True)
    (source / "app.py").write_text("original", encoding="utf-8")
    outside = tmp_path / "outside.txt"
    outside.write_text("must remain untouched", encoding="utf-8")
    storage = tmp_path / "state"

    _snapshot(project, storage, "1.1", "src")
    manifest_path = storage / "protected.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    file_entry = next(
        entry for entry in manifest["tasks"]["1.1"]["entries"]
        if entry["kind"] == "file"
    )
    file_entry["path"] = "src/../../outside.txt"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(ValueError, match="non-canonical project path"):
        restore_protected_path(project, "1.1", "src", storage_dir=storage)

    assert outside.read_text(encoding="utf-8") == "must remain untouched"


def test_validation_rejects_traversal_in_manifest_directory_root(tmp_path):
    project = tmp_path / "project"
    source = project / "src"
    source.mkdir(parents=True)
    (source / "app.py").write_text("original", encoding="utf-8")
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "unexpected.txt").write_text("outside project", encoding="utf-8")
    storage = tmp_path / "state"

    _snapshot(project, storage, "1.1", "src")
    manifest_path = storage / "protected.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    directory_entry = next(
        entry for entry in manifest["tasks"]["1.1"]["entries"]
        if entry["kind"] == "directory"
    )
    directory_entry["path"] = "../outside"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    issues = validate_protected_paths(
        project,
        [{"id": "1.1", "title": "Protect project output", "done": True, "files": ["src"]}],
        storage_dir=storage,
    )

    assert any(issue["code"] == "protection_manifest_invalid_path" for issue in issues)
    assert not any(issue["file"] == "../outside/unexpected.txt" for issue in issues)


def test_authenticated_manifest_detects_metadata_tampering(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    source = project / "app.py"
    source.write_text("print('trusted')", encoding="utf-8")
    storage = tmp_path / "user-data" / "protection" / "project"
    key_file = tmp_path / "user-data" / "protection-keys" / "project.key"
    task = {"id": "1.1", "title": "Protect app", "done": True, "files": ["app.py"]}

    create_task_snapshot(project, task, storage_dir=storage, integrity_key_file=key_file)
    assert key_file.is_file()
    assert len(key_file.read_bytes()) == 32
    if __import__("os").name == "posix":
        assert key_file.stat().st_mode & 0o777 == 0o600

    manifest_path = storage / "protected.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["tasks"]["1.1"]["title"] = "Tampered task title"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(RuntimeError, match="manifest integrity check failed"):
        validate_protected_paths(
            project, [task], storage_dir=storage, integrity_key_file=key_file
        )


def test_authenticated_manifest_detects_removed_task_record(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("print('trusted')", encoding="utf-8")
    storage = tmp_path / "user-data" / "protection" / "project"
    key_file = tmp_path / "user-data" / "protection-keys" / "project.key"
    task = {"id": "1.1", "title": "Protect app", "done": True, "files": ["app.py"]}

    create_task_snapshot(project, task, storage_dir=storage, integrity_key_file=key_file)
    manifest_path = storage / "protected.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["tasks"].pop("1.1")
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(RuntimeError, match="manifest integrity check failed"):
        restore_protected_path(
            project, "1.1", "app.py", storage_dir=storage, integrity_key_file=key_file
        )


def test_signed_manifest_requires_its_original_key(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("print('trusted')", encoding="utf-8")
    storage = tmp_path / "user-data" / "protection" / "project"
    key_file = tmp_path / "user-data" / "protection-keys" / "project.key"
    task = {"id": "1.1", "title": "Protect app", "done": True, "files": ["app.py"]}

    create_task_snapshot(project, task, storage_dir=storage, integrity_key_file=key_file)
    key_file.unlink()

    with pytest.raises(RuntimeError, match="integrity key is missing"):
        restore_protected_path(
            project, "1.1", "app.py", storage_dir=storage, integrity_key_file=key_file
        )


def test_key_must_be_outside_project_and_snapshot_storage(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("print('trusted')", encoding="utf-8")
    task = {"id": "1.1", "title": "Protect app", "done": True, "files": ["app.py"]}
    storage = tmp_path / "user-data" / "protection" / "project"

    with pytest.raises(ValueError, match="outside the project folder"):
        create_task_snapshot(
            project, task, storage_dir=storage,
            integrity_key_file=project / "protection.key",
        )

    with pytest.raises(ValueError, match="outside the snapshot storage"):
        create_task_snapshot(
            project, task, storage_dir=storage,
            integrity_key_file=storage / "protection.key",
        )


def test_legacy_manifest_is_flagged_and_requires_a_new_snapshot(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    source = project / "app.py"
    source.write_text("print('legacy')", encoding="utf-8")
    storage = tmp_path / "user-data" / "protection" / "project"
    key_file = tmp_path / "user-data" / "protection-keys" / "project.key"
    task = {"id": "1.1", "title": "Protect app", "done": True, "files": ["app.py"]}

    # Simulate a manifest created by the previous, unauthenticated version.
    create_task_snapshot(project, task, storage_dir=storage)
    issues = validate_protected_paths(
        project, [task], storage_dir=storage, integrity_key_file=key_file
    )
    assert any(issue["code"] == "protection_manifest_untrusted" for issue in issues)

    with pytest.raises(RuntimeError, match="not authenticated"):
        restore_protected_path(
            project, "1.1", "app.py", storage_dir=storage, integrity_key_file=key_file
        )

    # Re-completing the task creates a fresh authenticated baseline for this task.
    create_task_snapshot(project, task, storage_dir=storage, integrity_key_file=key_file)
    issues = validate_protected_paths(
        project, [task], storage_dir=storage, integrity_key_file=key_file
    )
    assert not any(issue["code"] == "protection_manifest_untrusted" for issue in issues)
    assert restore_protected_path(
        project, "1.1", "app.py", storage_dir=storage, integrity_key_file=key_file
    ) == "app.py"


def test_legacy_manifest_keeps_other_tasks_untrusted_when_one_is_resealed(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "a.py").write_text("a", encoding="utf-8")
    (project / "b.py").write_text("b", encoding="utf-8")
    storage = tmp_path / "user-data" / "protection" / "project"
    key_file = tmp_path / "user-data" / "protection-keys" / "project.key"
    task_a = {"id": "1.1", "title": "Protect A", "done": True, "files": ["a.py"]}
    task_b = {"id": "1.2", "title": "Protect B", "done": True, "files": ["b.py"]}

    create_task_snapshot(project, task_a, storage_dir=storage)
    create_task_snapshot(project, task_b, storage_dir=storage)

    create_task_snapshot(project, task_a, storage_dir=storage, integrity_key_file=key_file)
    issues = validate_protected_paths(
        project, [task_a, task_b], storage_dir=storage, integrity_key_file=key_file
    )
    assert [issue["task_id"] for issue in issues if issue["code"] == "protection_manifest_untrusted"] == ["1.2"]


def test_authenticated_manifest_refuses_restore_when_key_is_omitted(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("print('trusted')", encoding="utf-8")
    storage = tmp_path / "user-data" / "protection" / "project"
    key_file = tmp_path / "user-data" / "protection-keys" / "project.key"
    task = {"id": "1.1", "title": "Protect app", "done": True, "files": ["app.py"]}

    create_task_snapshot(project, task, storage_dir=storage, integrity_key_file=key_file)
    with pytest.raises(RuntimeError, match="verification key was not supplied"):
        restore_protected_path(project, "1.1", "app.py", storage_dir=storage)


def test_validation_reports_modified_authenticated_backup(tmp_path):
    project = tmp_path / "project"
    source = project / "src"
    source.mkdir(parents=True)
    source_file = source / "app.py"
    source_file.write_text("original", encoding="utf-8")
    storage = tmp_path / "user-data" / "protection" / "project"
    key_file = tmp_path / "user-data" / "protection-keys" / "project.key"
    task = {"id": "1.1", "title": "Protect source", "done": True, "files": ["src"]}

    snapshot = create_task_snapshot(
        project, task, storage_dir=storage, integrity_key_file=key_file
    )
    file_entry = next(item for item in snapshot["entries"] if item["kind"] == "file")
    backup = storage / snapshot["snapshot"] / file_entry["backup"]
    backup.write_text("modified backup", encoding="utf-8")

    issues = validate_protected_paths(
        project, [task], storage_dir=storage, integrity_key_file=key_file
    )
    assert any(
        issue["code"] == "protection_backup_modified"
        and issue["file"] == "src/app.py"
        and issue["level"] == "error"
        for issue in issues
    )


def test_deleting_authenticated_manifest_is_detected(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("print('trusted')", encoding="utf-8")
    storage = tmp_path / "user-data" / "protection" / "project"
    key_file = tmp_path / "user-data" / "protection-keys" / "project.key"
    task = {"id": "1.1", "title": "Protect app", "done": True, "files": ["app.py"]}

    create_task_snapshot(project, task, storage_dir=storage, integrity_key_file=key_file)
    (storage / "protected.json").unlink()

    with pytest.raises(RuntimeError, match="manifest is missing"):
        validate_protected_paths(
            project, [task], storage_dir=storage, integrity_key_file=key_file
        )


def test_removing_manifest_signature_is_detected_when_key_exists(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("print('trusted')", encoding="utf-8")
    storage = tmp_path / "user-data" / "protection" / "project"
    key_file = tmp_path / "user-data" / "protection-keys" / "project.key"
    task = {"id": "1.1", "title": "Protect app", "done": True, "files": ["app.py"]}

    create_task_snapshot(project, task, storage_dir=storage, integrity_key_file=key_file)
    manifest_path = storage / "protected.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest.pop("integrity")
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(RuntimeError, match="authentication metadata is missing"):
        validate_protected_paths(
            project, [task], storage_dir=storage, integrity_key_file=key_file
        )


def test_validation_reports_missing_directory_inside_authenticated_snapshot(tmp_path):
    project = tmp_path / "project"
    source = project / "src"
    nested = source / "empty"
    nested.mkdir(parents=True)
    (source / "app.py").write_text("print('safe')", encoding="utf-8")
    storage = tmp_path / "user-data" / "protection" / "project"
    key_file = tmp_path / "user-data" / "protection-keys" / "project.key"
    task = {"id": "1.1", "title": "Protect source", "done": True, "files": ["src"]}

    snapshot = create_task_snapshot(
        project, task, storage_dir=storage, integrity_key_file=key_file
    )
    saved_empty_dir = storage / snapshot["snapshot"] / "files" / "src" / "empty"
    saved_empty_dir.rmdir()

    issues = validate_protected_paths(
        project, [task], storage_dir=storage, integrity_key_file=key_file
    )
    assert any(
        issue["code"] == "protection_backup_directory_missing"
        and issue["file"] == "src/empty"
        for issue in issues
    )


def test_untrusted_legacy_task_disables_restore_for_all_issues(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    protected_file = project / "app.py"
    protected_file.write_text("legacy", encoding="utf-8")
    storage = tmp_path / "user-data" / "protection" / "project"
    key_file = tmp_path / "user-data" / "protection-keys" / "project.key"
    task = {"id": "1.1", "title": "Protect app", "done": True, "files": ["app.py"]}

    create_task_snapshot(project, task, storage_dir=storage)
    protected_file.unlink()

    issues = validate_protected_paths(
        project, [task], storage_dir=storage, integrity_key_file=key_file
    )
    untrusted = next(issue for issue in issues if issue["code"] == "protection_manifest_untrusted")
    deleted = next(issue for issue in issues if issue["code"] == "protected_file_deleted")
    assert untrusted["restore_available"] is False
    assert deleted["restore_available"] is False


def test_authenticated_manifest_rollback_is_detected(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    source = project / "app.py"
    source.write_text("snapshot A", encoding="utf-8")
    storage = tmp_path / "user-data" / "protection" / "project"
    key_file = tmp_path / "user-data" / "protection-keys" / "project.key"
    task = {"id": "1.1", "title": "Protect app", "done": True, "files": ["app.py"]}

    create_task_snapshot(project, task, storage_dir=storage, integrity_key_file=key_file)
    old_manifest = (storage / "protected.json").read_bytes()

    source.write_text("snapshot B", encoding="utf-8")
    create_task_snapshot(project, task, storage_dir=storage, integrity_key_file=key_file)
    (storage / "protected.json").write_bytes(old_manifest)

    with pytest.raises(RuntimeError, match="rollback or snapshot-store modification"):
        validate_protected_paths(
            project, [task], storage_dir=storage, integrity_key_file=key_file
        )


def test_interrupted_authenticated_manifest_commit_recovers_from_pending(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    source = project / "app.py"
    source.write_text("snapshot A", encoding="utf-8")
    storage = tmp_path / "user-data" / "protection" / "project"
    key_file = tmp_path / "user-data" / "protection-keys" / "project.key"
    task = {"id": "1.1", "title": "Protect app", "done": True, "files": ["app.py"]}

    create_task_snapshot(project, task, storage_dir=storage, integrity_key_file=key_file)
    old_manifest = (storage / "protected.json").read_bytes()

    source.write_text("snapshot B", encoding="utf-8")
    create_task_snapshot(project, task, storage_dir=storage, integrity_key_file=key_file)
    new_manifest = (storage / "protected.json").read_bytes()

    # Simulate a process interruption after checkpoint replacement but before
    # promoting the prepared manifest to protected.json.
    (storage / ".protected.pending").write_bytes(new_manifest)
    (storage / "protected.json").write_bytes(old_manifest)

    validate_protected_paths(
        project, [task], storage_dir=storage, integrity_key_file=key_file
    )
    assert (storage / "protected.json").read_bytes() == new_manifest
    assert not (storage / ".protected.pending").exists()


def test_manifest_rejects_unsupported_format_version(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("content", encoding="utf-8")
    storage = tmp_path / "state"
    task = {"id": "1.1", "title": "Protect app", "done": True, "files": ["app.py"]}

    snapshot = create_task_snapshot(project, task, storage_dir=storage)
    manifest_path = storage / "protected.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["format_version"] = 999
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(RuntimeError, match="unsupported format version"):
        validate_protected_paths(project, [task], storage_dir=storage)


def test_interrupted_first_authenticated_manifest_commit_recovers_from_pending(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    source = project / "app.py"
    source.write_text("initial snapshot", encoding="utf-8")
    storage = tmp_path / "user-data" / "protection" / "project"
    key_file = tmp_path / "user-data" / "protection-keys" / "project.key"
    task = {"id": "1.1", "title": "Protect app", "done": True, "files": ["app.py"]}

    create_task_snapshot(project, task, storage_dir=storage, integrity_key_file=key_file)
    committed_manifest = (storage / "protected.json").read_bytes()

    # Simulate interruption after the first generation checkpoint was committed.
    (storage / ".protected.pending").write_bytes(committed_manifest)
    (storage / "protected.json").unlink()

    validate_protected_paths(
        project, [task], storage_dir=storage, integrity_key_file=key_file
    )
    assert (storage / "protected.json").read_bytes() == committed_manifest
    assert not (storage / ".protected.pending").exists()


def test_changed_completed_task_definition_marks_baseline_untrusted(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("baseline", encoding="utf-8")
    (project / "new.py").write_text("new path", encoding="utf-8")
    storage = tmp_path / "user-data" / "protection" / "project"
    key_file = tmp_path / "user-data" / "protection-keys" / "project.key"
    original = {"id": "1.1", "title": "Original task", "done": True, "files": ["app.py"]}

    snapshot = create_task_snapshot(
        project, original, storage_dir=storage, integrity_key_file=key_file
    )
    original_snapshot = snapshot["snapshot"]
    changed = {"id": "1.1", "title": "Renamed task", "done": True, "files": ["new.py"]}

    issues = ensure_task_snapshots(
        project, [changed], storage_dir=storage, integrity_key_file=key_file
    )
    assert issues == []
    state = json.loads((storage / "protected.json").read_text(encoding="utf-8"))
    assert state["tasks"]["1.1"]["snapshot"] == original_snapshot
    assert state["untrusted_tasks"] == ["1.1"]
    assert state["baseline_replaced_tasks"] == ["1.1"]

    validation = validate_protected_paths(
        project, [changed], storage_dir=storage, integrity_key_file=key_file
    )
    replaced = next(issue for issue in validation if issue["code"] == "protection_baseline_replaced")
    assert replaced["restore_available"] is False


def test_done_task_without_snapshot_is_not_silently_baselined(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("workspace content", encoding="utf-8")
    storage = tmp_path / "user-data" / "protection" / "project"
    key_file = tmp_path / "user-data" / "protection-keys" / "project.key"
    task = {"id": "1.1", "title": "Imported completed task", "done": True, "files": ["app.py"]}

    issues = ensure_task_snapshots(
        project, [task], storage_dir=storage, integrity_key_file=key_file
    )
    assert len(issues) == 1
    assert issues[0]["code"] == "protection_baseline_missing"
    assert issues[0]["restore_available"] is False
    assert not (storage / "protected.json").exists()
    assert not (storage / "snapshots").exists()


def test_explicit_recompletion_reseals_a_baseline_replaced_task(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    (project / "app.py").write_text("old baseline", encoding="utf-8")
    storage = tmp_path / "user-data" / "protection" / "project"
    key_file = tmp_path / "user-data" / "protection-keys" / "project.key"
    old_task = {"id": "1.1", "title": "Original", "done": True, "files": ["app.py"]}
    create_task_snapshot(project, old_task, storage_dir=storage, integrity_key_file=key_file)

    changed = {"id": "1.1", "title": "Updated", "done": True, "files": ["app.py"]}
    ensure_task_snapshots(project, [changed], storage_dir=storage, integrity_key_file=key_file)
    untrusted = validate_protected_paths(
        project, [changed], storage_dir=storage, integrity_key_file=key_file
    )
    assert any(issue["code"] == "protection_baseline_replaced" for issue in untrusted)

    remove_task_protection(project, "1.1", storage_dir=storage, integrity_key_file=key_file)
    create_task_snapshot(project, changed, storage_dir=storage, integrity_key_file=key_file)
    trusted = validate_protected_paths(
        project, [changed], storage_dir=storage, integrity_key_file=key_file
    )
    assert not any(issue["code"] in {"protection_baseline_replaced", "protection_manifest_untrusted"} for issue in trusted)



def test_passive_key_lookup_does_not_create_missing_parent_directories(tmp_path):
    from planguard.protection import _get_integrity_key

    project = tmp_path / "project"
    project.mkdir()
    storage = tmp_path / "user-data" / "protection" / "project"
    key_file = tmp_path / "never" / "created" / "keys" / "project.key"

    with pytest.raises(RuntimeError, match="integrity key is missing"):
        _get_integrity_key(project, storage, key_file, create=False)

    assert not (tmp_path / "never").exists()
    assert not storage.exists()
