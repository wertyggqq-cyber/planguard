"""Snapshots for files and folders belonging to completed plan tasks.

The desktop app stores snapshots in its per-user application-data directory,
outside the project workspace. CLI/library callers may omit storage_dir to use
a project-local .planguard directory. Snapshots provide detection and recovery;
they do not prevent another process from writing to project files.
"""
from __future__ import annotations

import hashlib
import json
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
    raw = str(value or "").strip().replace("\\", "/")
    if not raw:
        raise ValueError("A protected path cannot be empty.")
    candidate = Path(raw).expanduser()
    unresolved = candidate if candidate.is_absolute() else project / candidate
    if unresolved.is_symlink():
        raise ValueError("Symbolic links cannot be protected or restored: " + str(value))
    target = unresolved.resolve()
    try:
        relative = target.relative_to(project.resolve()).as_posix()
    except ValueError as exc:
        raise ValueError("Protected paths must stay inside the selected project folder.") from exc
    if relative in {"", "."} or relative.split("/")[0] == STATE_DIR:
        raise ValueError("The project root and PlanGuard's own data cannot be protected as task paths.")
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
    for current, directories, filenames in os.walk(root, followlinks=False):
        current_path = Path(current)
        directories[:] = [
            name for name in sorted(directories)
            if name not in IGNORED_DIRS and not (current_path / name).is_symlink()
        ]
        for name in directories:
            directory = current_path / name
            yield directory, "directory"
        for name in sorted(filenames):
            file_path = current_path / name
            if not file_path.is_symlink():
                yield file_path, "file"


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
            entry = {"path": rel, "kind": kind}
            if kind == "directory":
                (data_root / Path(rel)).mkdir(parents=True, exist_ok=True)
            if kind == "file":
                backup_rel = rel
                destination = data_root / Path(backup_rel)
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, destination)
                entry["sha256"] = _sha256(source)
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

    for task_id, record in state.get("tasks", {}).items():
        if task_id not in done_ids:
            continue
        entries = record.get("entries", [])
        missing_directories = set()
        directory_roots = [entry["path"] for entry in entries if entry.get("kind") == "directory"]

        for entry in entries:
            relative = entry["path"]
            target, _ = _inside_project(project, relative)
            kind = entry.get("kind")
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
            if not folder_path.is_dir():
                continue
            for source, kind in _walk_directory(folder_path, project):
                relative = source.relative_to(project).as_posix()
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

    target, relative = _inside_project(project, relative_path)
    entry = next((item for item in record.get("entries", []) if item.get("path") == relative), None)
    if not entry or not entry.get("backup") and entry.get("kind") != "directory":
        raise FileNotFoundError("The requested path is not present in the saved snapshot: " + relative)

    protection_root = storage_root.resolve()
    snapshot_root = (storage_root / Path(record["snapshot"])).resolve()
    try:
        snapshot_root.relative_to(protection_root)
    except ValueError as exc:
        raise ValueError("The saved snapshot path is outside PlanGuard's protection storage.") from exc
    if entry.get("kind") == "directory":
        source = (snapshot_root / "files" / Path(relative)).resolve()
        try:
            source.relative_to(snapshot_root)
        except ValueError as exc:
            raise ValueError("The requested backup path is invalid.") from exc
        if not source.is_dir():
            raise FileNotFoundError("The folder snapshot is missing: " + relative)
        if target.is_file():
            target.unlink()
        target.mkdir(parents=True, exist_ok=True)
        for current, directories, filenames in os.walk(source):
            relative_current = Path(current).relative_to(source)
            destination_dir = target / relative_current
            destination_dir.mkdir(parents=True, exist_ok=True)
            for name in filenames:
                file_source = Path(current) / name
                if file_source.is_symlink():
                    continue
                shutil.copy2(file_source, destination_dir / name)
    else:
        source = (snapshot_root / Path(entry["backup"])).resolve()
        try:
            source.relative_to(snapshot_root)
        except ValueError as exc:
            raise ValueError("The requested backup path is invalid.") from exc
        if target.is_dir():
            shutil.rmtree(target)
        if not source.is_file():
            raise FileNotFoundError("The file snapshot is missing: " + relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)

    return relative
