"""JSON-lines backend for the Electron desktop application."""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .cli import (
    PLAN_TEMPLATE,
    find_git_root,
    get_git_change_entries,
    get_local_entries,
)
from .parser import PlanParser
from .project_lock import ProjectLock
from .protection import (
    create_task_snapshot,
    ensure_task_snapshots,
    remove_task_protection,
    restore_protected_path,
    validate_protected_paths,
)
from .validator import PlanValidator, ValidationResult
from .transactions import TransactionManager


def _protection_storage(payload: dict[str, Any], project: Path) -> Path | None:
    """Accept only an external snapshot directory supplied by Electron's main process."""
    value = payload.get("protection_dir")
    if not value:
        return None
    raw = Path(str(value)).expanduser()
    if raw.is_symlink():
        raise ValueError("The protection storage path cannot be a symbolic link.")
    storage = raw.resolve()
    try:
        storage.relative_to(project.resolve())
    except ValueError:
        return storage
    raise ValueError("Protection snapshots must be stored outside the selected project folder.")


def _protection_integrity_key(
    payload: dict[str, Any], project: Path, storage_dir: Path | None
) -> Path | None:
    """Accept an Electron-owned key path outside both the project and snapshot directory."""
    value = payload.get("protection_key_file")
    if not value:
        project_root = project.resolve()
        project_id = hashlib.sha256(
            os.path.normcase(str(project_root)).encode("utf-8")
        ).hexdigest()[:32]
        if storage_dir is not None:
            storage_root = storage_dir.resolve()
            base = storage_root.parent.parent if storage_root.parent.name == "protection" else storage_root.parent
            return base / "protection-keys" / f"{project_id}.key"
        return project_root.parent / ".planguard-keys" / f"{project_id}.key"
    raw = Path(str(value)).expanduser()
    if not raw.is_absolute():
        raise ValueError("Protection integrity key path must be absolute.")
    parent = raw.parent
    # Resolving a key path must be passive: the protection layer creates its
    # parent only when an explicit authenticated write provisions a new key.
    if parent.is_symlink():
        raise ValueError("Protection integrity key directory cannot be a symbolic link.")
    resolved_parent = parent.resolve()
    if os.path.normcase(str(Path(os.path.abspath(parent)))) != os.path.normcase(str(resolved_parent)):
        raise ValueError("Protection integrity key path cannot traverse a symbolic-link directory.")
    key_path = resolved_parent / raw.name
    if key_path.is_symlink():
        raise ValueError("Protection integrity key cannot be a symbolic link.")
    for forbidden, label in (
        (project.resolve(), "project folder"),
        (storage_dir.resolve(), "snapshot storage") if storage_dir is not None else (None, ""),
    ):
        if forbidden is None:
            continue
        try:
            key_path.relative_to(forbidden)
        except ValueError:
            continue
        raise ValueError("Protection integrity key must be outside the " + label + ".")
    return key_path


def _paths(payload: dict[str, Any]) -> tuple[Path, Path]:
    project_value = str(payload.get("project_dir") or "").strip()
    if not project_value:
        raise ValueError("Project folder is required.")
    project = Path(project_value).expanduser().resolve()
    if not project.is_dir():
        raise FileNotFoundError("Project folder does not exist: " + str(project))
    plan_value = str(payload.get("plan_file") or "PLAN.txt").strip() or "PLAN.txt"
    plan = Path(plan_value).expanduser()
    if not plan.is_absolute():
        plan = project / plan_value
    return project, plan.resolve()


def _load_project(payload: dict[str, Any]) -> dict[str, Any]:
    project, plan = _paths(payload)
    if not plan.is_file():
        raise FileNotFoundError("Plan file not found: " + str(plan))
    plan_text = plan.read_text(encoding="utf-8")
    tasks = PlanParser().parse(plan_text)
    if not tasks:
        raise ValueError("No tasks were found in the selected plan file.")
    for task in tasks:
        missing_paths = []
        required_paths = task.get("files") or []
        for value in required_paths:
            raw_path = str(value).strip()
            candidate = Path(raw_path).expanduser()
            candidate = candidate if candidate.is_absolute() else project / candidate
            if candidate.is_symlink():
                missing_paths.append(raw_path)
                continue
            resolved = candidate.resolve()
            try:
                resolved.relative_to(project)
            except ValueError:
                missing_paths.append(raw_path)
                continue
            expects_directory = raw_path.endswith(("/", "\\"))
            if not resolved.exists() or (expects_directory and not resolved.is_dir()):
                missing_paths.append(raw_path)
            elif not (resolved.is_file() or resolved.is_dir()):
                missing_paths.append(raw_path)
        task["paths_present"] = not missing_paths
        task["missing_paths"] = missing_paths
        task["paths_required"] = len(required_paths)

    summary = PlanValidator(tasks, base_dir=project).get_task_status_summary()
    return {
        "version": __version__,
        "project_dir": str(project),
        "plan_file": str(plan),
        "plan_text": plan_text,
        "tasks": tasks,
        "summary": summary,
    }


def _collect_changed_entries(project: Path, plan: Path, mode: str) -> tuple[list[dict], Path]:
    normalized_mode = str(mode or "git").strip().lower()
    if normalized_mode == "git":
        git_root = find_git_root(project)
        if git_root is None:
            raise RuntimeError("Git repository not found. Select No Git mode to scan the project folder.")
        return get_git_change_entries(git_root), git_root
    if normalized_mode in {"nogit", "no-git", "no_git"}:
        return get_local_entries(project, plan), project
    raise ValueError("Unknown validation mode: " + normalized_mode)


def _validate_project(payload: dict[str, Any]) -> dict[str, Any]:
    project, plan = _paths(payload)
    loaded = _load_project({"project_dir": str(project), "plan_file": str(plan)})
    entries, base_dir = _collect_changed_entries(
        project, plan, str(payload.get("mode") or "git")
    )
    changed_files = [entry["path"] for entry in entries]
    change_statuses = {entry["path"]: entry["status"] for entry in entries}
    path_kinds = {entry["path"]: entry["kind"] for entry in entries}
    validator = PlanValidator(loaded["tasks"], base_dir=base_dir)
    issues = validator.validate_changes(
        changed_files,
        change_statuses=change_statuses,
        path_kinds=path_kinds,
    )

    protection_dir = _protection_storage(payload, project)
    integrity_key_file = _protection_integrity_key(payload, project, protection_dir)
    snapshot_issues = ensure_task_snapshots(
        project, loaded["tasks"], storage_dir=protection_dir,
        integrity_key_file=integrity_key_file,
    )
    protected_issues = validate_protected_paths(
        project, loaded["tasks"], storage_dir=protection_dir,
        integrity_key_file=integrity_key_file,
    )
    protected_paths = {item["file"] for item in protected_issues}
    issues = [
        issue for issue in issues
        if not (
            issue.code in {"completed_task_regression", "planned_path_deleted"}
            and issue.file in protected_paths
        )
    ]
    issue_items = [
        {
            "level": issue.level.value,
            "message": issue.message,
            "file": issue.file,
            "task_id": issue.task_id,
            "code": issue.code,
            "task_title": issue.task_title,
            "restore_available": False,
            "kind": path_kinds.get(issue.file, "file"),
        }
        for issue in issues
    ] + snapshot_issues + protected_issues
    errors = sum(item["level"] == ValidationResult.ERROR.value for item in issue_items)
    warnings = sum(item["level"] == ValidationResult.WARNING.value for item in issue_items)

    return {
        **loaded,
        "mode": str(payload.get("mode") or "git"),
        "changed_entries": entries,
        "changed_files": changed_files,
        "issues": issue_items,
        "counts": {"errors": errors, "warnings": warnings},
        "ok": errors == 0,
    }


def _write_plan(plan: Path, content: str) -> None:
    plan.parent.mkdir(parents=True, exist_ok=True)
    temporary = plan.with_name(plan.name + ".planguard-tmp")
    temporary.write_text(content, encoding="utf-8")
    os.replace(temporary, plan)


def _save_plan(
    payload: dict[str, Any], *, baseline_task_ids: set[str] | None = None
) -> dict[str, Any]:
    project, plan = _paths(payload)
    content = payload.get("text")
    if not isinstance(content, str):
        raise ValueError("Plan content must be text.")
    if len(content.encode("utf-8")) > 2_000_000:
        raise ValueError("Plan file is too large (maximum 2 MB).")
    new_tasks = PlanParser().parse(content)
    if not new_tasks:
        raise ValueError("The plan must contain at least one task.")

    if not plan.is_file():
        raise FileNotFoundError("Plan file not found: " + str(plan))
    old_plan_bytes = plan.read_bytes()
    old_plan_text = old_plan_bytes.decode("utf-8")
    expected_plan_sha256 = hashlib.sha256(old_plan_bytes).hexdigest()
    old_tasks = PlanParser().parse(old_plan_text)
    old_by_id = {task["id"]: task for task in old_tasks}
    authorized_baselines = {str(task_id) for task_id in (baseline_task_ids or set())}
    newly_completed = [
        task for task in new_tasks
        if (
            task["done"]
            and str(task["id"]) in authorized_baselines
            and not old_by_id.get(task["id"], {}).get("done", False)
        )
    ]
    reopened = [
        task for task in old_tasks
        if task["done"] and not next(
            (new_task for new_task in new_tasks if new_task["id"] == task["id"] and new_task["done"]),
            None,
        )
    ]

    protection_dir = _protection_storage(payload, project)
    integrity_key_file = _protection_integrity_key(payload, project, protection_dir)
    manager = TransactionManager(
        project, plan, protection_dir, integrity_key_file
    )
    manager.save_plan(
        content,
        newly_completed,
        reopened,
        expected_plan_sha256=expected_plan_sha256,
    )

    return _load_project({"project_dir": str(project), "plan_file": str(plan)})


def _set_task_status(payload: dict[str, Any]) -> dict[str, Any]:
    project, plan = _paths(payload)
    task_id = str(payload.get("task_id") or "").strip()
    done = payload.get("done")
    if not task_id or not isinstance(done, bool):
        raise ValueError("Task ID and a boolean completion status are required.")
    content = plan.read_text(encoding="utf-8")
    tasks = PlanParser().parse(content)
    task = next((item for item in tasks if item["id"] == task_id), None)
    if task is None:
        raise ValueError("Task not found: " + task_id)
    if task["done"] == done:
        return _load_project({"project_dir": str(project), "plan_file": str(plan)})

    lines = content.splitlines(keepends=True)
    line_index = int(task["line"]) - 1
    if line_index < 0 or line_index >= len(lines):
        raise RuntimeError("Could not locate the task line in PLAN.txt.")
    pattern = re.compile(r"^(\s*[-*+]\s+\[)[ xX](\]\s+.*)$")
    updated, count = pattern.subn(
        lambda match: match.group(1) + ("x" if done else " ") + match.group(2),
        lines[line_index],
        count=1,
    )
    if count != 1:
        raise RuntimeError("Could not update the task checkbox in PLAN.txt.")
    lines[line_index] = updated
    return _save_plan(
        {
            "project_dir": str(project),
            "plan_file": str(plan),
            "text": "".join(lines),
            "protection_dir": payload.get("protection_dir"),
            "protection_key_file": payload.get("protection_key_file"),
        },
        baseline_task_ids={task_id} if done else set(),
    )



def _complete_ready_tasks(payload: dict[str, Any]) -> dict[str, Any]:
    """Complete every open task whose required paths are present, in one save."""
    project, plan = _paths(payload)
    loaded = _load_project({**payload, "project_dir": str(project), "plan_file": str(plan)})
    ready_tasks = [
        task for task in loaded["tasks"]
        if not task["done"] and task["paths_required"] > 0 and task["paths_present"]
    ]
    if not ready_tasks:
        loaded["completed_count"] = 0
        return loaded

    content = loaded["plan_text"]
    lines = content.splitlines(keepends=True)
    baseline_task_ids = set()
    for task in ready_tasks:
        line_index = int(task["line"]) - 1
        if line_index < 0 or line_index >= len(lines):
            raise RuntimeError("Could not locate task line in PLAN.txt: " + str(task["id"]))
        line = lines[line_index]
        checkbox_start = line.find("[")
        if (
            checkbox_start < 0
            or checkbox_start + 2 >= len(line)
            or line[checkbox_start + 2] != "]"
            or line[checkbox_start + 1] not in {" ", "x", "X"}
        ):
            raise RuntimeError("Could not update task checkbox in PLAN.txt: " + str(task["id"]))
        lines[line_index] = line[:checkbox_start + 1] + "x" + line[checkbox_start + 2:]
        baseline_task_ids.add(str(task["id"]))

    result = _save_plan(
        {
            "project_dir": str(project),
            "plan_file": str(plan),
            "text": "".join(lines),
            "protection_dir": payload.get("protection_dir"),
            "protection_key_file": payload.get("protection_key_file"),
        },
        baseline_task_ids=baseline_task_ids,
    )
    result["completed_count"] = len(ready_tasks)
    return result

def _restore_path(payload: dict[str, Any]) -> dict[str, str]:
    project, _plan = _paths(payload)
    task_id = str(payload.get("task_id") or "").strip()
    relative = str(payload.get("path") or "").strip()
    protection_dir = _protection_storage(payload, project)
    integrity_key_file = _protection_integrity_key(payload, project, protection_dir)
    restored = restore_protected_path(
        project, task_id, relative, storage_dir=protection_dir,
        integrity_key_file=integrity_key_file,
    )
    return {"restored": restored}


def _create_plan(payload: dict[str, Any]) -> dict[str, str]:
    project_value = str(payload.get("project_dir") or "").strip()
    if not project_value:
        raise ValueError("Project folder is required.")
    project = Path(project_value).expanduser().resolve()
    if not project.is_dir():
        raise FileNotFoundError("Project folder does not exist: " + str(project))
    plan_value = str(payload.get("plan_file") or "PLAN.txt").strip() or "PLAN.txt"
    plan = Path(plan_value).expanduser()
    if not plan.is_absolute():
        plan = project / plan_value
    plan = plan.resolve()
    if plan.exists():
        raise FileExistsError("Plan file already exists: " + str(plan))
    plan.parent.mkdir(parents=True, exist_ok=True)
    plan.write_text(PLAN_TEMPLATE, encoding="utf-8")
    return {"plan_file": str(plan), "created": True}


def _dispatch_unlocked(method: str, payload: dict[str, Any] | None = None) -> Any:
    """Dispatch one explicitly supported desktop operation."""
    payload = payload or {}
    if not isinstance(payload, dict):
        raise ValueError("Request payload must be an object.")
    if method == "get_version":
        return {"version": __version__}
    if method == "load_project":
        return _load_project(payload)
    if method == "validate_project":
        return _validate_project(payload)
    if method == "create_plan":
        return _create_plan(payload)
    if method == "save_plan":
        return _save_plan(payload)
    if method == "set_task_status":
        return _set_task_status(payload)
    if method == "complete_ready_tasks":
        return _complete_ready_tasks(payload)
    if method == "restore_protected_path":
        return _restore_path(payload)
    raise ValueError("Unsupported backend operation: " + str(method))



def dispatch(method: str, payload: dict[str, Any] | None = None) -> Any:
    """Serialize every project operation through one persistent project lock.

    This is the backend's service boundary: reads and writes share the same
    exclusive gate, so nested protection helpers cannot race one another.
    Recovery is added to this gate when the transaction manager is integrated.
    """
    payload = payload or {}
    if method == "get_version":
        return _dispatch_unlocked(method, payload)

    project_value = str(payload.get("project_dir") or "").strip()
    if not project_value:
        return _dispatch_unlocked(method, payload)

    project = Path(project_value).expanduser().resolve()
    if not project.is_dir():
        return _dispatch_unlocked(method, payload)

    protection_dir_value = payload.get("protection_dir")
    project_id = hashlib.sha256(
        os.path.normcase(str(project)).encode("utf-8")
    ).hexdigest()[:32]
    if protection_dir_value:
        storage = _protection_storage(payload, project)
        assert storage is not None
        # Do not create a missing integrity-key parent merely to obtain a lock.
        lock_root = storage.parent / ".locks"
    else:
        lock_root = project / ".planguard" / "locks"

    lock_path = lock_root / f"{project_id}.lock"
    with ProjectLock(lock_path):
        plan_value = str(payload.get("plan_file") or "PLAN.txt").strip() or "PLAN.txt"
        plan_path = Path(plan_value).expanduser()
        if not plan_path.is_absolute():
            plan_path = project / plan_value
        plan_path = plan_path.resolve()
        protection_dir = _protection_storage(payload, project)
        integrity_key_file = _protection_integrity_key(payload, project, protection_dir)
        TransactionManager(
            project, plan_path, protection_dir, integrity_key_file
        ).recover_if_needed()
        return _dispatch_unlocked(method, payload)


def handle_request(request: Any) -> dict[str, Any]:
    """Convert one JSON request into a JSON-safe response."""
    request_id = request.get("id") if isinstance(request, dict) else None
    try:
        if not isinstance(request, dict):
            raise ValueError("Request must be a JSON object.")
        method = request.get("method")
        if not isinstance(method, str) or not method:
            raise ValueError("Request method is required.")
        result = dispatch(method, request.get("payload"))
        return {"id": request_id, "ok": True, "data": result}
    except Exception as exc:  # noqa: BLE001 - errors are returned to the desktop client.
        return {"id": request_id, "ok": False, "error": str(exc)}


def main() -> int:
    """Serve newline-delimited JSON over stdin/stdout."""
    for raw_line in sys.stdin.buffer:
        try:
            request = json.loads(raw_line.decode("utf-8"))
            response = handle_request(request)
        except (UnicodeDecodeError, json.JSONDecodeError):
            response = {
                "id": None,
                "ok": False,
                "error": "Invalid JSON request.",
            }
        encoded = json.dumps(response, ensure_ascii=False, separators=(",", ":"))
        sys.stdout.buffer.write(encoded.encode("utf-8") + b"\n")
        sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
