"""Snapshots for files and folders belonging to completed plan tasks.

The desktop app stores snapshots in its per-user application-data directory,
outside the project workspace. CLI/library callers may omit storage_dir to use
a project-local .planguard directory. Snapshots provide detection and recovery;
they do not prevent another process from writing to project files.
"""
from __future__ import annotations

import hashlib
import json
import ntpath
import os
import shutil
import tempfile
import uuid
from pathlib import Path
from typing import Any


STATE_DIR = ".planguard"
STATE_FILE = "protected.json"
IGNORED_DIRS = {".git", ".planguard", "node_modules", "__pycache__", ".venv", "venv"}


def _inside_project(project: Path, value: str) -> tuple[Path, str]:
    """Return a lexical project path and reject traversal through symlinked parents."""
    raw = str(value or "").strip().replace("\\", "/")
    if not raw:
        raise ValueError("A protected path cannot be empty.")
    project_root = project.resolve()
    candidate = Path(raw).expanduser()
    unresolved = candidate if candidate.is_absolute() else project_root / candidate
    lexical = Path(os.path.abspath(unresolved))
    try:
        relative_path = lexical.relative_to(project_root)
    except ValueError as exc:
        raise ValueError("Protected paths must stay inside the selected project folder.") from exc

    relative = relative_path.as_posix()
    if relative in {"", "."} or relative_path.parts[0] == STATE_DIR:
        raise ValueError("The project root and PlanGuard's own data cannot be protected as task paths.")

    # A final symlink is returned to the caller so validation can report it and
    # restoration can safely unlink it. A symlink in any parent component is
    # rejected because traversing it could redirect a write outside the project.
    current = project_root
    for part in relative_path.parts[:-1]:
        current = current / part
        if current.is_symlink():
            link_relative = current.relative_to(project_root).as_posix()
            raise ValueError("Protected paths cannot traverse a symbolic-link parent: " + link_relative)
    return lexical, relative


def _manifest_project_path(project: Path, value: Any) -> tuple[Path, str]:
    """Validate a path loaded from the protection manifest before using it."""
    if not isinstance(value, str) or not value or "\x00" in value:
        raise ValueError("The protection manifest contains an invalid project path.")
    if "\\" in value or value.startswith("/") or ntpath.splitdrive(value)[0]:
        raise ValueError("The protection manifest contains a non-portable project path.")
    parts = value.split("/")
    if any(part in {"", ".", ".."} or part.endswith((" ", ".")) or ":" in part for part in parts):
        raise ValueError("The protection manifest contains a non-canonical project path.")
    target, relative = _inside_project(project, value)
    if relative != value:
        raise ValueError("The protection manifest contains a non-canonical project path.")
    return target, relative


def _storage_root(project: Path, storage_dir: Path | str | None = None) -> Path:
    """Resolve snapshot storage; desktop callers pass an app-data directory outside the project."""
    project = project.resolve()
    if storage_dir is None:
        root = project / STATE_DIR
        if root.is_symlink():
            raise RuntimeError("PlanGuard's project-local protection directory cannot be a symbolic link.")
        return root

    raw_root = Path(storage_dir).expanduser()
    if raw_root.is_symlink():
        raise RuntimeError("The external protection directory cannot be a symbolic link.")
    root = raw_root.resolve()
    try:
        root.relative_to(project)
    except ValueError:
        return root
    raise ValueError("Protection snapshots must be stored outside the selected project folder.")


def _state_path(project: Path, storage_dir: Path | str | None = None) -> Path:
    return _storage_root(project, storage_dir) / STATE_FILE


def _load_state(project: Path, storage_dir: Path | str | None = None) -> dict[str, Any]:
    path = _state_path(project, storage_dir)
    if path.parent.is_symlink() or path.is_symlink():
        raise RuntimeError("PlanGuard's protection storage cannot contain symbolic links.")
    if not path.is_file():
        return {"tasks": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError("The PlanGuard protection manifest is unreadable.") from exc
    if not isinstance(data, dict) or not isinstance(data.get("tasks", {}), dict):
        raise RuntimeError("The PlanGuard protection manifest has an invalid format.")
    data.setdefault("tasks", {})
    return data


def _write_state(project: Path, state: dict[str, Any], storage_dir: Path | str | None = None) -> None:
    path = _state_path(project, storage_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.parent.is_symlink() or path.is_symlink():
        raise RuntimeError("PlanGuard's protection storage cannot contain symbolic links.")
    temporary_name = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent,
            prefix=".protected-", suffix=".tmp", delete=False
        ) as temporary:
            temporary_name = temporary.name
            json.dump(state, temporary, ensure_ascii=False, indent=2)
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary_name, path)
    finally:
        if temporary_name and os.path.exists(temporary_name):
            os.unlink(temporary_name)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _walk_directory(root: Path, project: Path):
    """Walk without following symlinks, but yield them so protection can flag them."""
    for current, directories, filenames in os.walk(root, followlinks=False):
        current_path = Path(current)
        traversable = []
        for name in sorted(directories):
            if name in IGNORED_DIRS:
                continue
            directory = current_path / name
            if directory.is_symlink():
                yield directory, "symlink"
            else:
                traversable.append(name)
                yield directory, "directory"
        directories[:] = traversable

        for name in sorted(filenames):
            file_path = current_path / name
            yield file_path, "symlink" if file_path.is_symlink() else "file"


def create_task_snapshot(project: Path, task: dict[str, Any], storage_dir: Path | str | None = None) -> dict[str, Any] | None:
    """Snapshot all declared files/folders for a task before marking it completed."""
    project = project.resolve()
    declared = list(dict.fromkeys(task.get("files") or []))
    if not declared:
        return None

    targets = []
    missing = []
    for value in declared:
        target, relative = _inside_project(project, value)
        if not target.exists():
            missing.append(relative)
            continue
        if target.is_symlink():
            raise ValueError("Symbolic links cannot be protected: " + relative)
        if not (target.is_file() or target.is_dir()):
            raise ValueError("Unsupported protected path type: " + relative)
        targets.append((target, relative))

    if missing:
        raise FileNotFoundError("Cannot complete this task; required paths are missing: " + ", ".join(missing))

    snapshot_id = uuid.uuid4().hex[:12]
    safe_task_id = "".join(ch if ch.isalnum() else "_" for ch in str(task.get("id", "task")))
    storage_root = _storage_root(project, storage_dir)
    snapshot_rel = f"snapshots/{safe_task_id}/{snapshot_id}"
    snapshot_root = storage_root / snapshot_rel
    data_root = snapshot_root / "files"
    entries: dict[str, dict[str, str]] = {}

    for target, relative in targets:
        candidates = [(target, "directory" if target.is_dir() else "file")]
        if target.is_dir():
            candidates.extend(_walk_directory(target, project))
        for source, kind in candidates:
            rel = source.relative_to(project).as_posix()
            if kind == "symlink":
                raise ValueError("Symbolic links cannot be protected: " + rel)
            entry = {"path": rel, "kind": kind}
            if kind == "directory":
                (data_root / Path(rel)).mkdir(parents=True, exist_ok=True)
            if kind == "file":
                backup_rel = rel
                destination = data_root / Path(backup_rel)
                destination.parent.mkdir(parents=True, exist_ok=True)
                source_hash = _sha256(source)
                shutil.copy2(source, destination)
                backup_hash = _sha256(destination)
                if source_hash != backup_hash:
                    raise RuntimeError("A protected file changed while its snapshot was being created: " + rel)
                entry["sha256"] = backup_hash
                entry["backup"] = (Path("files") / Path(backup_rel)).as_posix()
            entries[rel] = entry

    state = _load_state(project, storage_dir)
    state["tasks"][str(task["id"])] = {
        "title": str(task.get("title") or ""),
        "paths": declared,
        "snapshot": snapshot_rel,
        "entries": [entries[key] for key in sorted(entries)],
    }
    _write_state(project, state, storage_dir)
    return state["tasks"][str(task["id"])]


def ensure_task_snapshots(
    project: Path, tasks: list[dict[str, Any]],
    storage_dir: Path | str | None = None
) -> list[dict[str, Any]]:
    """Create or refresh missing snapshots for tasks already marked complete in PLAN.txt."""
    state = _load_state(project, storage_dir)
    saved_tasks = state.get("tasks", {})
    done_ids = {str(task.get("id")) for task in tasks if task.get("done")}
    stale_ids = [task_id for task_id in saved_tasks if task_id not in done_ids]
    for task_id in stale_ids:
        saved_tasks.pop(task_id, None)
    if stale_ids:
        _write_state(project, state, storage_dir)

    issues: list[dict[str, Any]] = []

    for task in tasks:
        if not task.get("done"):
            continue
        task_id = str(task.get("id", ""))
        declared = list(dict.fromkeys(task.get("files") or []))
        if not declared:
            continue

        current = saved_tasks.get(task_id)
        title = str(task.get("title") or "")
        if current and current.get("title") == title and current.get("paths") == declared:
            continue

        missing = []
        for value in declared:
            try:
                target, relative = _inside_project(project.resolve(), value)
            except ValueError:
                missing.append(str(value))
                continue
            if not target.exists() or target.is_symlink():
                missing.append(relative)

        if missing:
            issues.append({
                "level": "warning",
                "code": "completed_task_snapshot_missing",
                "message": "",
                "file": missing[0],
                "missing_paths": missing,
                "task_id": task_id,
                "task_title": title,
                "restore_available": False,
                "kind": "file",
            })
            continue

        try:
            create_task_snapshot(project, task, storage_dir=storage_dir)
            saved_tasks = _load_state(project, storage_dir).get("tasks", {})
        except (OSError, ValueError) as exc:
            issues.append({
                "level": "warning",
                "code": "completed_task_snapshot_missing",
                "message": str(exc),
                "file": "",
                "missing_paths": [],
                "task_id": task_id,
                "task_title": title,
                "restore_available": False,
                "kind": "file",
            })

    return issues


def remove_task_protection(
    project: Path, task_id: str, storage_dir: Path | str | None = None
) -> None:
    """Stop monitoring a task that was reopened; keep old snapshot files as history."""
    state = _load_state(project, storage_dir)
    state.get("tasks", {}).pop(str(task_id), None)
    _write_state(project, state, storage_dir)


def validate_protected_paths(
    project: Path, tasks: list[dict[str, Any]], storage_dir: Path | str | None = None
) -> list[dict[str, Any]]:
    """Report missing, modified, or newly added paths under completed task snapshots."""
    project = project.resolve()
    state = _load_state(project, storage_dir)
    done_ids = {str(task.get("id")) for task in tasks if task.get("done")}
    issues: list[dict[str, Any]] = []

    reported_parent_symlinks: set[str] = set()
    for task_id, record in state.get("tasks", {}).items():
        if task_id not in done_ids:
            continue
        raw_entries = record.get("entries", []) if isinstance(record, dict) else None
        if not isinstance(raw_entries, list):
            issues.append({
                "level": "error", "code": "protection_manifest_invalid",
                "file": "", "task_id": task_id, "task_title": "",
                "restore_available": False, "kind": "manifest",
            })
            continue

        entries = []
        for raw_entry in raw_entries:
            if not isinstance(raw_entry, dict) or raw_entry.get("kind") not in {"file", "directory"}:
                issues.append({
                    "level": "error", "code": "protection_manifest_invalid",
                    "file": "", "task_id": task_id,
                    "task_title": record.get("title", "") if isinstance(record, dict) else "",
                    "restore_available": False, "kind": "manifest",
                })
                continue
            try:
                _target, safe_relative = _manifest_project_path(project, raw_entry.get("path"))
            except (TypeError, ValueError) as exc:
                message = str(exc)
                if "symbolic-link parent" in message:
                    marker = message.rsplit(": ", 1)[-1]
                    if marker not in reported_parent_symlinks:
                        reported_parent_symlinks.add(marker)
                        issues.append({
                            "level": "error", "code": "protected_parent_symlink",
                            "file": marker, "task_id": task_id,
                            "task_title": record.get("title", ""),
                            "restore_available": False, "kind": "directory",
                        })
                else:
                    issues.append({
                        "level": "error", "code": "protection_manifest_invalid_path",
                        "file": "", "task_id": task_id,
                        "task_title": record.get("title", ""),
                        "restore_available": False, "kind": raw_entry.get("kind", "manifest"),
                    })
                continue
            entries.append({**raw_entry, "path": safe_relative})

        missing_directories = set()
        directory_roots = [entry["path"] for entry in entries if entry.get("kind") == "directory"]

        for entry in entries:
            relative = entry["path"]
            kind = entry.get("kind")
            try:
                target, _ = _manifest_project_path(project, relative)
            except ValueError as exc:
                message = str(exc)
                marker = message.rsplit(": ", 1)[-1]
                if "symbolic-link parent" in message and marker not in reported_parent_symlinks:
                    reported_parent_symlinks.add(marker)
                    issues.append({
                        "level": "error", "code": "protected_parent_symlink",
                        "file": marker, "task_id": task_id, "task_title": record.get("title", ""),
                        "restore_available": False, "kind": "directory",
                    })
                continue

            if target.is_symlink():
                issues.append({
                    "level": "error", "code": "protected_path_replaced_by_symlink",
                    "file": relative, "task_id": task_id, "task_title": record.get("title", ""),
                    "restore_available": True, "kind": kind or "file",
                })
                continue
            if kind == "directory":
                if any(relative.startswith(folder.rstrip("/") + "/") for folder in missing_directories):
                    continue
                if not target.is_dir():
                    missing_directories.add(relative)
                    issues.append({
                        "level": "error", "code": "protected_folder_deleted",
                        "file": relative, "task_id": task_id, "task_title": record.get("title", ""),
                        "restore_available": True, "kind": "directory",
                    })
                continue

            if any(relative.startswith(folder.rstrip("/") + "/") for folder in missing_directories):
                continue
            if not target.is_file():
                issues.append({
                    "level": "error", "code": "protected_file_deleted",
                    "file": relative, "task_id": task_id, "task_title": record.get("title", ""),
                    "restore_available": True, "kind": "file",
                })
            elif _sha256(target) != entry.get("sha256"):
                issues.append({
                    "level": "warning", "code": "protected_file_modified",
                    "file": relative, "task_id": task_id, "task_title": record.get("title", ""),
                    "restore_available": True, "kind": "file",
                })

        expected_files = {
            entry["path"] for entry in entries if entry.get("kind") == "file"
        }
        expected_directories = {
            entry["path"] for entry in entries if entry.get("kind") == "directory"
        }
        seen_added_files = set()
        seen_added_directories = set()
        for folder in directory_roots:
            folder_path = project / Path(folder)
            if not folder_path.is_dir() or folder_path.is_symlink():
                continue
            for source, kind in _walk_directory(folder_path, project):
                relative = source.relative_to(project).as_posix()
                if kind == "symlink":
                    if relative not in expected_files and relative not in expected_directories:
                        issues.append({
                            "level": "warning", "code": "protected_symlink_added",
                            "file": relative, "task_id": task_id, "task_title": record.get("title", ""),
                            "restore_available": False, "kind": "symlink",
                        })
                    continue
                if kind == "directory":
                    if (
                        relative not in expected_directories
                        and relative not in seen_added_directories
                        and not any(relative.startswith(parent + "/") for parent in seen_added_directories)
                    ):
                        seen_added_directories.add(relative)
                        issues.append({
                            "level": "warning", "code": "protected_folder_added",
                            "file": relative, "task_id": task_id, "task_title": record.get("title", ""),
                            "restore_available": False, "kind": "directory",
                        })
                    continue
                if (
                    relative not in expected_files
                    and relative not in seen_added_files
                    and not any(relative.startswith(folder + "/") for folder in seen_added_directories)
                ):
                    seen_added_files.add(relative)
                    issues.append({
                        "level": "warning", "code": "protected_file_added",
                        "file": relative, "task_id": task_id, "task_title": record.get("title", ""),
                        "restore_available": False, "kind": "file",
                    })

    return issues


def restore_protected_path(
    project: Path, task_id: str, relative_path: str,
    storage_dir: Path | str | None = None
) -> str:
    """Restore one previously snapshotted file or folder without deleting other content."""
    project = project.resolve()
    storage_root = _storage_root(project, storage_dir)
    state = _load_state(project, storage_dir)
    record = state.get("tasks", {}).get(str(task_id))
    if not record:
        raise FileNotFoundError("No protection snapshot exists for task " + str(task_id))
    if not isinstance(record, dict) or not isinstance(record.get("entries"), list):
        raise RuntimeError("The protection manifest contains an invalid task snapshot.")

    target, relative = _inside_project(project, relative_path)
    validated_entries = []
    for raw_entry in record["entries"]:
        if not isinstance(raw_entry, dict) or raw_entry.get("kind") not in {"file", "directory"}:
            raise RuntimeError("The protection manifest contains an invalid snapshot entry.")
        _entry_target, safe_entry_path = _manifest_project_path(project, raw_entry.get("path"))
        validated_entries.append({**raw_entry, "path": safe_entry_path})
    entry = next((item for item in validated_entries if item.get("path") == relative), None)
    if not entry or not entry.get("backup") and entry.get("kind") != "directory":
        raise FileNotFoundError("The requested path is not present in the saved snapshot: " + relative)

    protection_root = storage_root.resolve()
    snapshot_raw = record.get("snapshot")
    if (
        not isinstance(snapshot_raw, str)
        or not snapshot_raw
        or "\\" in snapshot_raw
        or ntpath.splitdrive(snapshot_raw)[0]
        or snapshot_raw.startswith("/")
    ):
        raise ValueError("The saved snapshot path is invalid.")
    snapshot_value = Path(snapshot_raw)
    if (
        snapshot_value.is_absolute()
        or any(part in {"", ".", ".."} for part in snapshot_value.parts)
        or not snapshot_value.parts
        or snapshot_value.parts[0] != "snapshots"
    ):
        raise ValueError("The saved snapshot path is invalid.")
    snapshot_root = storage_root
    for part in snapshot_value.parts:
        snapshot_root = snapshot_root / part
        if snapshot_root.is_symlink():
            raise RuntimeError("The saved snapshot contains a symbolic link.")
    try:
        snapshot_root.resolve().relative_to(protection_root)
    except ValueError as exc:
        raise ValueError("The saved snapshot path is outside PlanGuard's protection storage.") from exc

    def safe_snapshot_path(value: str | Path) -> Path:
        if not isinstance(value, (str, Path)):
            raise ValueError("The requested backup path is invalid.")
        raw_backup = value.as_posix() if isinstance(value, Path) else value
        if (
            not raw_backup
            or "\\" in raw_backup
            or raw_backup.startswith("/")
            or ntpath.splitdrive(raw_backup)[0]
        ):
            raise ValueError("The requested backup path is invalid.")
        relative_backup = Path(raw_backup)
        if relative_backup.is_absolute() or any(part in {"", ".", ".."} for part in relative_backup.parts):
            raise ValueError("The requested backup path is invalid.")
        candidate = snapshot_root
        for part in relative_backup.parts:
            candidate = candidate / part
            if candidate.is_symlink():
                raise RuntimeError("The saved snapshot contains a symbolic link: " + str(relative_backup))
        try:
            candidate.resolve().relative_to(snapshot_root.resolve())
        except ValueError as exc:
            raise ValueError("The requested backup path is outside the saved snapshot.") from exc
        return candidate

    def verify_backup(entry_item: dict[str, Any], source_item: Path) -> None:
        if not source_item.is_file() or source_item.is_symlink():
            raise FileNotFoundError("The saved backup is missing: " + str(entry_item.get("path", "")))
        expected_hash = entry_item.get("sha256")
        if not isinstance(expected_hash, str) or _sha256(source_item) != expected_hash:
            raise RuntimeError("Snapshot integrity check failed for: " + str(entry_item.get("path", "")))

    def ensure_directory_without_symlinks(directory: Path) -> None:
        relative_directory = directory.relative_to(project)
        current = project
        for part in relative_directory.parts:
            current = current / part
            if current.is_symlink():
                current.unlink()
            elif current.exists() and not current.is_dir():
                current.unlink()
            current.mkdir(exist_ok=True)

    def remove_destination_file(destination: Path) -> None:
        if destination.is_symlink():
            destination.unlink()
        elif destination.is_dir():
            shutil.rmtree(destination)
        elif destination.exists():
            destination.unlink()

    if entry.get("kind") == "directory":
        prefix = relative.rstrip("/") + "/"
        directory_entries = [
            item for item in validated_entries
            if item.get("kind") == "directory"
            and (item.get("path") == relative or item["path"].startswith(prefix))
        ]
        file_entries = [
            item for item in validated_entries
            if item.get("kind") == "file" and item["path"].startswith(prefix)
        ]

        # Verify the entire requested folder snapshot before changing the project.
        root_backup = safe_snapshot_path(Path("files") / Path(relative))
        if not root_backup.is_dir():
            raise FileNotFoundError("The folder snapshot is missing: " + relative)
        for directory_entry in directory_entries:
            backup_directory = safe_snapshot_path(Path("files") / Path(directory_entry["path"]))
            if not backup_directory.is_dir():
                raise FileNotFoundError("The folder snapshot is missing: " + str(directory_entry["path"]))

        verified_files: list[tuple[dict[str, Any], Path]] = []
        for file_entry in file_entries:
            expected_backup = (Path("files") / Path(file_entry["path"])).as_posix()
            if file_entry.get("backup") != expected_backup:
                raise ValueError("The protection manifest backup path does not match its project path.")
            source = safe_snapshot_path(file_entry.get("backup", ""))
            verify_backup(file_entry, source)
            verified_files.append((file_entry, source))

        for directory_entry in sorted(directory_entries, key=lambda item: len(Path(item["path"]).parts)):
            ensure_directory_without_symlinks(project / Path(directory_entry["path"]))

        for file_entry, source in verified_files:
            destination = project / Path(file_entry["path"])
            ensure_directory_without_symlinks(destination.parent)
            remove_destination_file(destination)
            shutil.copy2(source, destination)
    else:
        expected_backup = (Path("files") / Path(relative)).as_posix()
        if entry.get("backup") != expected_backup:
            raise ValueError("The protection manifest backup path does not match its project path.")
        source = safe_snapshot_path(entry.get("backup", ""))
        verify_backup(entry, source)
        ensure_directory_without_symlinks(target.parent)
        remove_destination_file(target)
        shutil.copy2(source, target)

    return relative
