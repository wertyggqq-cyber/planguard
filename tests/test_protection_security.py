from pathlib import Path
import json

import pytest

from planguard.protection import (
    create_task_snapshot,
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
