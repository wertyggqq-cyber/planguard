"""PlanGuard MCP server (stdio transport).

Exposes PlanGuard checks to AI coding agents over the Model Context Protocol
using newline-delimited JSON-RPC 2.0 on stdin/stdout. The server uses only the
Python standard library, so it needs no extra dependencies and no network.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import __version__
from .cli import (
    find_git_root,
    get_git_change_entries,
    get_git_changed_files,
    get_local_entries,
)
from .parser import PlanParser
from .validator import PlanValidator, ValidationIssue, ValidationResult


SERVER_NAME = "planguard"

# Newest first: if the client asks for a version we do not know, we answer with
# the newest one we implement.
SUPPORTED_PROTOCOL_VERSIONS = (
    "2025-11-25",
    "2025-06-18",
    "2025-03-26",
    "2024-11-05",
)

INSTRUCTIONS = (
    "PlanGuard validates file changes against a plain-text PLAN.txt. "
    "Call validate_changes before finishing work to detect files outside the "
    "plan and changes touching completed tasks. Use list_tasks to inspect "
    "progress, can_complete_task to check readiness, and complete_task to tick "
    "a task in PLAN.txt once its files have changed. Validation is file-level "
    "only: it does not run tests or inspect code quality."
)


class ToolArgumentError(ValueError):
    """Malformed tool arguments — reported as a JSON-RPC Invalid params error."""


class PlanError(Exception):
    """A user-facing problem with the plan or project (e.g. missing PLAN.txt)."""


TOOLS: List[Dict[str, Any]] = [
    {
        "name": "validate_changes",
        "description": (
            "Validate changed files against a PlanGuard plan (PLAN.txt). "
            "Returns issues and counts for files outside the plan and for "
            "changes touching tasks that are already completed. When files "
            "are omitted, working-tree changes are collected from Git, or from "
            "a directory scan with mode=\"directory\". Validation is "
            "file-level: it does not run tests or check code quality."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "files": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": (
                        "Changed file paths relative to the project root. "
                        "When omitted, changes come from Git (or from the "
                        "directory scan in mode=\"directory\")."
                    ),
                },
                "plan": {
                    "type": "string",
                    "description": "Path to the plan file (default: PLAN.txt).",
                    "default": "PLAN.txt",
                },
                "strict": {
                    "type": "boolean",
                    "description": (
                        "Treat warnings as failures (ok=false), like "
                        "`planguard verify --strict`."
                    ),
                    "default": False,
                },
                "mode": {
                    "type": "string",
                    "enum": ["git", "directory"],
                    "description": (
                        "How to collect changes when files is omitted: git "
                        "working-tree changes (default) or every file in the "
                        "project directory (like `planguard verify --nogit`)."
                    ),
                    "default": "git",
                },
                "project_root": {
                    "type": "string",
                    "description": (
                        "Project directory. Defaults to the current working "
                        "directory of the server process."
                    ),
                },
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "list_tasks",
        "description": (
            "List plan tasks with their status and linked files, plus the "
            "overall progress summary. Use the optional status filter to show "
            "only open or completed tasks."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "plan": {
                    "type": "string",
                    "description": "Path to the plan file (default: PLAN.txt).",
                    "default": "PLAN.txt",
                },
                "status": {
                    "type": "string",
                    "enum": ["all", "open", "done"],
                    "description": "Filter tasks by completion status (default: all).",
                    "default": "all",
                },
                "project_root": {
                    "type": "string",
                    "description": "Project directory. Defaults to the current working directory.",
                },
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "can_complete_task",
        "description": (
            "Check whether all files linked to a plan task appear in the "
            "current changes (Git working tree by default, or the files "
            "argument). Mirrors `planguard can-complete`."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {
                    "type": "string",
                    "description": "Task ID, for example \"1.1\".",
                },
                "files": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": (
                        "Changed file paths. When omitted, Git working-tree "
                        "changes are used."
                    ),
                },
                "plan": {
                    "type": "string",
                    "description": "Path to the plan file (default: PLAN.txt).",
                    "default": "PLAN.txt",
                },
                "project_root": {
                    "type": "string",
                    "description": "Project directory. Defaults to the current working directory.",
                },
            },
            "required": ["task_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "complete_task",
        "description": (
            "Mark a plan task as done by ticking its checkbox in PLAN.txt. "
            "Unless force is true, the task's linked files must be present in "
            "the current changes first. Returns changed=false with a reason "
            "when the task is not ready; does not run tests."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "task_id": {
                    "type": "string",
                    "description": "Task ID, for example \"1.1\".",
                },
                "files": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": (
                        "Changed file paths to check before completing. When "
                        "omitted, Git working-tree changes are used."
                    ),
                },
                "force": {
                    "type": "boolean",
                    "description": "Skip the file readiness check and complete anyway.",
                    "default": False,
                },
                "plan": {
                    "type": "string",
                    "description": "Path to the plan file (default: PLAN.txt).",
                    "default": "PLAN.txt",
                },
                "project_root": {
                    "type": "string",
                    "description": "Project directory. Defaults to the current working directory.",
                },
            },
            "required": ["task_id"],
            "additionalProperties": False,
        },
    },
]


# ---------------------------------------------------------------------------
# Argument and path helpers
# ---------------------------------------------------------------------------


def _project_root(arguments: Dict[str, Any]) -> Tuple[Path, bool]:
    """Return (resolved project root, whether the caller passed it explicitly)."""
    raw = arguments.get("project_root")
    if raw is None or raw == "":
        return Path.cwd().resolve(), False
    if not isinstance(raw, str):
        raise ToolArgumentError("project_root must be a string")
    root = Path(raw).expanduser()
    if not root.is_absolute():
        root = Path.cwd() / root
    root = root.resolve()
    if not root.is_dir():
        raise ToolArgumentError(f"project_root is not a directory: {root}")
    return root, True


def _plan_path(arguments: Dict[str, Any], root: Path, explicit_root: bool) -> Path:
    raw = arguments.get("plan", "PLAN.txt")
    if raw is None or raw == "":
        raw = "PLAN.txt"
    if not isinstance(raw, str):
        raise ToolArgumentError("plan must be a string")
    path = Path(raw).expanduser()
    if path.is_absolute():
        return path
    candidate = root / path
    if explicit_root or candidate.exists():
        return candidate
    git_root = find_git_root(root)
    if git_root is not None:
        return git_root / path
    return candidate


def _resolve_context(arguments: Dict[str, Any]) -> Tuple[Path, Path]:
    root, explicit_root = _project_root(arguments)
    return root, _plan_path(arguments, root, explicit_root)


def _explicit_files(arguments: Dict[str, Any]) -> Optional[List[str]]:
    if "files" not in arguments or arguments.get("files") is None:
        return None
    value = arguments["files"]
    if isinstance(value, str):
        return [part.strip() for part in value.split(",") if part.strip()]
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return [item.strip() for item in value if item.strip()]
    raise ToolArgumentError("files must be an array of strings")


def _bool_arg(arguments: Dict[str, Any], name: str, default: bool = False) -> bool:
    value = arguments.get(name, default)
    if not isinstance(value, bool):
        raise ToolArgumentError(f"{name} must be a boolean")
    return value


def _task_id(arguments: Dict[str, Any]) -> str:
    value = arguments.get("task_id")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        value = str(value)
    if not isinstance(value, str) or not value.strip():
        raise ToolArgumentError('task_id is required (a string such as "1.1")')
    return value.strip()


def _load_plan(plan: Path) -> Tuple[str, List[Dict[str, Any]]]:
    if not plan.is_file():
        raise PlanError(f"Файл плана не найден: {plan}")
    try:
        text = plan.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise PlanError(f"Не удалось прочитать план: {exc}") from exc
    tasks = PlanParser().parse(text)
    if not tasks:
        raise PlanError("В плане не найдено задач. Добавь задачи в PLAN.txt.")
    return text, tasks


def _collect_changes(
    arguments: Dict[str, Any], root: Path, plan: Path
) -> Tuple[List[str], Optional[Dict[str, str]], Optional[Dict[str, str]], str, Path]:
    """Return (paths, statuses, path kinds, source, base_dir) for validation."""
    files = _explicit_files(arguments)
    if files is not None:
        return files, None, None, "files", root

    mode = arguments.get("mode", "git")
    if mode not in ("git", "directory"):
        raise ToolArgumentError("mode must be 'git' or 'directory'")

    if mode == "directory":
        entries = get_local_entries(root, plan)
        paths = [entry["path"] for entry in entries]
        kinds = {entry["path"]: entry["kind"] for entry in entries}
        return paths, None, kinds, "directory", root

    git_root = find_git_root(root)
    if git_root is None:
        raise PlanError(
            "Git-репозиторий не найден. Передайте files или используйте mode=\"directory\"."
        )
    try:
        entries = get_git_change_entries(git_root)
    except Exception as exc:  # noqa: BLE001 - surfaced to the tool caller.
        raise PlanError(f"Не удалось получить изменения Git: {exc}") from exc
    paths = [entry["path"] for entry in entries]
    statuses = {entry["path"]: entry["status"] for entry in entries}
    kinds = {entry["path"]: entry["kind"] for entry in entries}
    return paths, statuses, kinds, "git", git_root


def _changed_files_for_task(
    arguments: Dict[str, Any], root: Path
) -> Tuple[List[str], Path]:
    files = _explicit_files(arguments)
    if files is not None:
        return files, root
    git_root = find_git_root(root)
    if git_root is None:
        raise PlanError("Не указаны files и Git-репозиторий не найден.")
    try:
        return get_git_changed_files(git_root), git_root
    except RuntimeError as exc:
        raise PlanError(str(exc)) from exc


def _issue_dict(issue: ValidationIssue) -> Dict[str, Any]:
    return {
        "level": issue.level.value,
        "message": issue.message,
        "file": issue.file,
        "task_id": issue.task_id,
        "code": issue.code,
        "task_title": issue.task_title,
    }


def _write_plan(plan: Path, content: str) -> None:
    temporary = plan.with_name(plan.name + ".planguard-tmp")
    try:
        temporary.write_text(content, encoding="utf-8")
        os.replace(temporary, plan)
    except OSError as exc:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        raise PlanError(f"Не удалось сохранить план: {exc}") from exc


# ---------------------------------------------------------------------------
# Tool handlers
# ---------------------------------------------------------------------------


def _tool_validate_changes(arguments: Dict[str, Any]) -> Dict[str, Any]:
    root, plan = _resolve_context(arguments)
    strict = _bool_arg(arguments, "strict", False)
    _, tasks = _load_plan(plan)
    paths, statuses, kinds, source, base_dir = _collect_changes(arguments, root, plan)

    validator = PlanValidator(tasks, base_dir=base_dir)
    issues = validator.validate_changes(paths, change_statuses=statuses, path_kinds=kinds)
    errors = sum(issue.level == ValidationResult.ERROR for issue in issues)
    warnings = sum(issue.level == ValidationResult.WARNING for issue in issues)
    ok = errors == 0 and not (strict and warnings)

    return {
        "ok": ok,
        "plan": str(plan),
        "source": source,
        "summary": validator.get_task_status_summary(),
        "changed_files": paths,
        "issues": [_issue_dict(issue) for issue in issues],
        "counts": {"errors": errors, "warnings": warnings},
        "strict": strict,
    }


def _tool_list_tasks(arguments: Dict[str, Any]) -> Dict[str, Any]:
    root, plan = _resolve_context(arguments)
    status = arguments.get("status", "all")
    if status not in ("all", "open", "done"):
        raise ToolArgumentError("status must be 'all', 'open' or 'done'")
    _, tasks = _load_plan(plan)

    validator = PlanValidator(tasks, base_dir=root)
    summary = validator.get_task_status_summary()
    if status == "open":
        selected = [task for task in tasks if not task.get("done")]
    elif status == "done":
        selected = [task for task in tasks if task.get("done")]
    else:
        selected = tasks

    return {
        "ok": True,
        "plan": str(plan),
        "summary": summary,
        "count": len(selected),
        "tasks": [
            {
                "id": task["id"],
                "title": task["title"],
                "done": bool(task.get("done", False)),
                "files": list(task.get("files", [])),
            }
            for task in selected
        ],
    }


def _tool_can_complete_task(arguments: Dict[str, Any]) -> Dict[str, Any]:
    task_id = _task_id(arguments)
    root, plan = _resolve_context(arguments)
    _, tasks = _load_plan(plan)
    files, base_dir = _changed_files_for_task(arguments, root)

    validator = PlanValidator(tasks, base_dir=base_dir)
    can_complete, reason = validator.can_complete_task(task_id, files)
    return {
        "ok": can_complete,
        "task_id": task_id,
        "can_complete": can_complete,
        "reason": reason,
        "checked_files": files,
    }


def _tool_complete_task(arguments: Dict[str, Any]) -> Dict[str, Any]:
    task_id = _task_id(arguments)
    force = _bool_arg(arguments, "force", False)
    root, plan = _resolve_context(arguments)
    text, tasks = _load_plan(plan)
    task = next((item for item in tasks if item["id"] == task_id), None)
    if task is None:
        raise PlanError(f"Задача #{task_id} не найдена")

    summary = PlanValidator(tasks).get_task_status_summary()
    if task.get("done"):
        return {
            "ok": True,
            "task_id": task_id,
            "title": task["title"],
            "changed": False,
            "already_done": True,
            "plan": str(plan),
            "summary": summary,
        }

    if not force:
        files, base_dir = _changed_files_for_task(arguments, root)
        validator = PlanValidator(tasks, base_dir=base_dir)
        can_complete, reason = validator.can_complete_task(task_id, files)
        if not can_complete:
            return {
                "ok": False,
                "task_id": task_id,
                "title": task["title"],
                "changed": False,
                "can_complete": False,
                "reason": reason,
                "plan": str(plan),
                "summary": summary,
            }

    lines = text.splitlines(keepends=True)
    index = int(task["line"]) - 1
    if index < 0 or index >= len(lines):
        raise PlanError("Не удалось найти строку задачи в PLAN.txt")
    checkbox = re.compile(r"^(\s*[-*+]\s+\[)[ xX](\]\s+.*)$")
    updated_line, count = checkbox.subn(
        lambda match: match.group(1) + "x" + match.group(2),
        lines[index],
        count=1,
    )
    if count != 1:
        raise PlanError("Не удалось обновить чекбокс задачи в PLAN.txt")
    lines[index] = updated_line
    content = "".join(lines)
    _write_plan(plan, content)

    new_tasks = PlanParser().parse(content)
    new_summary = PlanValidator(new_tasks).get_task_status_summary()
    return {
        "ok": True,
        "task_id": task_id,
        "title": task["title"],
        "changed": True,
        "done": True,
        "plan": str(plan),
        "summary": new_summary,
    }


_TOOL_HANDLERS = {
    "validate_changes": _tool_validate_changes,
    "list_tasks": _tool_list_tasks,
    "can_complete_task": _tool_can_complete_task,
    "complete_task": _tool_complete_task,
}


# ---------------------------------------------------------------------------
# JSON-RPC / MCP plumbing
# ---------------------------------------------------------------------------


def _result_response(request_id: Any, result: Dict[str, Any]) -> Dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _error_response(
    request_id: Any, code: int, message: str
) -> Dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "error": {"code": code, "message": message},
    }


def _initialize_result(params: Dict[str, Any]) -> Dict[str, Any]:
    requested = params.get("protocolVersion")
    if isinstance(requested, str) and requested in SUPPORTED_PROTOCOL_VERSIONS:
        version = requested
    else:
        version = SUPPORTED_PROTOCOL_VERSIONS[0]
    return {
        "protocolVersion": version,
        "capabilities": {"tools": {"listChanged": False}},
        "serverInfo": {"name": SERVER_NAME, "version": __version__},
        "instructions": INSTRUCTIONS,
    }


def call_tool(name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    """Run one tool and return an MCP CallToolResult-shaped dictionary."""
    handler = _TOOL_HANDLERS.get(name)
    if handler is None:
        raise ToolArgumentError(f"Unknown tool: {name}")
    try:
        payload = handler(arguments)
    except PlanError as exc:
        payload = {"ok": False, "error": str(exc)}
        is_error = True
    else:
        is_error = False
    return {
        "content": [
            {"type": "text", "text": json.dumps(payload, ensure_ascii=False, indent=2)}
        ],
        "isError": is_error,
    }


def handle_message(message: Any) -> Optional[Dict[str, Any]]:
    """Handle one JSON-RPC message; return a response or None for notifications."""
    if not isinstance(message, dict):
        return _error_response(None, -32600, "Invalid Request")

    method = message.get("method")
    if not isinstance(method, str) or not method:
        if "id" in message:
            return _error_response(message.get("id"), -32600, "Invalid Request")
        return None

    # Notifications carry no id and never receive a response.
    if "id" not in message:
        return None

    request_id = message.get("id")
    params = message.get("params")
    if params is None:
        params = {}
    if not isinstance(params, dict):
        return _error_response(request_id, -32602, "Invalid params")
    if method == "initialize":
        return _result_response(request_id, _initialize_result(params))
    if method == "ping":
        return _result_response(request_id, {})
    if method == "tools/list":
        return _result_response(request_id, {"tools": TOOLS})
    if method == "tools/call":
        name = params.get("name")
        if not isinstance(name, str) or name not in _TOOL_HANDLERS:
            return _error_response(request_id, -32602, f"Unknown tool: {name}")
        arguments = params.get("arguments")
        if arguments is None:
            arguments = {}
        if not isinstance(arguments, dict):
            return _error_response(
                request_id, -32602, "tools/call arguments must be an object"
            )
        try:
            result = call_tool(name, arguments)
        except ToolArgumentError as exc:
            return _error_response(request_id, -32602, str(exc))
        except Exception as exc:  # noqa: BLE001 - keep the stdio loop alive.
            return _error_response(request_id, -32603, f"Internal error: {exc}")
        return _result_response(request_id, result)
    return _error_response(request_id, -32601, f"Method not found: {method}")


def serve(
    input_stream: Optional[Any] = None,
    output_stream: Optional[Any] = None,
) -> int:
    """Serve newline-delimited JSON-RPC messages until stdin closes."""
    reader = input_stream if input_stream is not None else sys.stdin.buffer
    writer = output_stream if output_stream is not None else sys.stdout.buffer

    for raw_line in reader:
        if isinstance(raw_line, str):
            raw_line = raw_line.encode("utf-8")
        line = raw_line.strip()
        if not line:
            continue
        try:
            message = json.loads(line.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            response: Optional[Dict[str, Any]] = _error_response(
                None, -32700, "Parse error"
            )
        else:
            response = handle_message(message)
        if response is None:
            continue
        encoded = json.dumps(response, ensure_ascii=False, separators=(",", ":"))
        writer.write(encoded.encode("utf-8") + b"\n")
        writer.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(serve())
