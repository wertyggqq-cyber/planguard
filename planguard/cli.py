"""
Командная строка PlanGuard.
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import List, Optional, Sequence

from . import __version__
from .parser import PlanParser
from .validator import PlanValidator, ValidationResult


PLAN_TEMPLATE = """# Project implementation plan

## Stage 1: First stage
- [ ] Describe the first task [files: path/to/file]

## Stage 2: Next stage
- [ ] Add tests [files: tests/test_feature.py]
- [x] Write documentation [files: README.md]
"""


def find_git_root(start: Optional[Path] = None) -> Optional[Path]:
    """Return the Git repository root for the current directory."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            cwd=str(start or Path.cwd()),
            check=True,
            capture_output=True,
            text=True,
        )
    except (FileNotFoundError, subprocess.CalledProcessError):
        return None
    return Path(result.stdout.strip()).resolve()


def _git_output(args: List[str], root: Path) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=str(root),
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout


def _is_planguard_internal_path(value: str) -> bool:
    parts = value.replace("\\", "/").split("/")
    return any(part == ".planguard" or part.startswith(".planguard-") for part in parts)


def get_git_changed_files(root: Path) -> List[str]:
    """
    Return tracked, staged, and untracked files relative to HEAD.

    Для репозиториев без первого коммита используется сравнение staged и
    unstaged изменений отдельно.
    """
    try:
        try:
            changed = _git_output(["diff", "--name-only", "-z", "HEAD", "--"], root)
        except subprocess.CalledProcessError:
            changed = (
                _git_output(["diff", "--name-only", "-z", "--"], root)
                + _git_output(["diff", "--cached", "--name-only", "-z", "--"], root)
            )
        untracked = _git_output(
            ["ls-files", "--others", "--exclude-standard", "-z"], root
        )
    except (FileNotFoundError, subprocess.CalledProcessError) as exc:
        raise RuntimeError(f"Не удалось получить изменения Git: {exc}") from exc

    paths = changed.split("\0") + untracked.split("\0")
    normalized = {path.replace("\\", "/") for path in paths if path.strip()}
    return sorted(path for path in normalized if not _is_planguard_internal_path(path))


def resolve_plan_path(plan_arg: str, root: Optional[Path] = None) -> Path:
    """Resolve the plan path relative to the working directory or repository root."""
    path = Path(plan_arg).expanduser()
    if path.is_absolute():
        return path
    if path.exists():
        return path.resolve()
    if root is not None:
        return root / path
    return Path.cwd() / path


def load_tasks(plan_path: Path):
    if not plan_path.is_file():
        print(f"Файл плана не найден: {plan_path}", file=sys.stderr)
        return None
    try:
        tasks = PlanParser().parse_file(plan_path)
    except (OSError, UnicodeError) as exc:
        print(f"Не удалось прочитать план: {exc}", file=sys.stderr)
        return None
    if not tasks:
        print("В плане не найдено задач. Добавь задачи в PLAN.txt.", file=sys.stderr)
        return None
    return tasks


def _validate(
    plan_path: Path,
    changed_files: List[str],
    strict: bool = False,
    json_output: bool = False,
    project_root: Optional[Path] = None,
) -> int:
    tasks = load_tasks(plan_path)
    if tasks is None:
        if json_output:
            print(json.dumps({
                "ok": False,
                "plan": str(plan_path),
                "error": "План не удалось загрузить или в нём нет задач.",
            }, ensure_ascii=False))
        return 1

    validator = PlanValidator(tasks, base_dir=project_root or plan_path.parent)
    issues = validator.validate_changes(changed_files)
    summary = validator.get_task_status_summary()
    errors = sum(issue.level == ValidationResult.ERROR for issue in issues)
    warnings = sum(issue.level == ValidationResult.WARNING for issue in issues)
    exit_code = 1 if errors or (strict and warnings) else 0

    if json_output:
        payload = {
            "ok": exit_code == 0,
            "plan": str(plan_path),
            "summary": summary,
            "changed_files": changed_files,
            "issues": [
                {
                    "level": issue.level.value,
                    "message": issue.message,
                    "file": issue.file,
                    "task_id": issue.task_id,
                    "code": issue.code,
                    "task_title": issue.task_title,
                }
                for issue in issues
            ],
            "counts": {"errors": errors, "warnings": warnings},
            "exit_code": exit_code,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return exit_code

    print(f"План: {plan_path}")
    print(
        f"Прогресс: {summary['done']}/{summary['total']} задач "
        f"({summary['open']} открыто)"
    )
    print(f"Изменённые файлы: {len(changed_files)}")
    if changed_files:
        for path in changed_files:
            print(f"  - {path}")
    else:
        print("Изменений не найдено.")
        return 0

    if not issues:
        print("\nOK: все изменения соответствуют плану.")
        return 0

    print("\nРезультат проверки:")
    for issue in issues:
        print(f"  {issue.level.value.upper()}: {issue.message}")

    print(f"\nИтого: {errors} ошибок, {warnings} предупреждений.")
    return exit_code


def _report_error(message: str, exit_code: int, json_output: bool = False) -> int:
    """Print a diagnostic message and, optionally, a JSON error payload."""
    print(message, file=sys.stderr)
    if json_output:
        print(json.dumps({
            "ok": False,
            "error": message,
            "exit_code": exit_code,
        }, ensure_ascii=False))
    return exit_code


def get_local_entries(root: Path, plan_path: Path) -> List[dict]:
    """Return project files and directories for No-Git validation."""
    ignored_dirs = {
        ".git", ".venv", "venv", "env", "__pycache__", ".pytest_cache",
        ".mypy_cache", ".ruff_cache", ".tox", "node_modules", ".planguard",
    }
    # Build/output folders are visible as paths but not recursively scanned.
    # This still detects an unexpected folder without walking huge build trees.
    pruned_dirs = {"dist", "build"}
    root = Path(root).resolve()
    plan_resolved = Path(plan_path).resolve()
    entries = []

    for current, directories, filenames in os.walk(root, followlinks=False):
        current_path = Path(current)
        visible_directories = sorted(
            name for name in directories
            if name not in ignored_dirs
            and not name.startswith(".planguard-")
            and not (current_path / name).is_symlink()
        )
        for name in visible_directories:
            path = current_path / name
            entries.append({"path": path.relative_to(root).as_posix(), "kind": "directory", "status": "present"})
        directories[:] = [name for name in visible_directories if name not in pruned_dirs]
        for name in filenames:
            path = current_path / name
            if (
                path.is_symlink()
                or path.resolve() == plan_resolved
                or path.suffix == ".pyc"
                or name.startswith(".planguard-")
            ):
                continue
            entries.append({"path": path.relative_to(root).as_posix(), "kind": "file", "status": "present"})

    return sorted(entries, key=lambda item: (item["path"].casefold(), item["kind"]))


def get_local_files(root: Path, plan_path: Path) -> List[str]:
    """Return project files (excluding directories) for CLI compatibility."""
    return [
        item["path"] for item in get_local_entries(root, plan_path)
        if item["kind"] == "file"
    ]


def get_git_change_entries(root: Path) -> List[dict]:
    """Return Git working-tree changes with status and inferred new/deleted directories."""
    root = Path(root).resolve()
    output = _git_output(
        ["status", "--porcelain=v1", "-z", "--untracked-files=all"],
        root,
    )
    tokens = output.split("\0")
    entries = {}
    index = 0

    while index < len(tokens):
        token = tokens[index]
        index += 1
        if not token:
            continue
        if len(token) < 4:
            continue

        status_code = token[:2]
        path = token[3:].replace("\\", "/")
        if not path:
            continue

        if "R" in status_code or "C" in status_code:
            entries[path] = {"path": path, "kind": "file", "status": "added"}
            if index < len(tokens) and tokens[index]:
                old_path = tokens[index].replace("\\", "/")
                entries[old_path] = {"path": old_path, "kind": "file", "status": "deleted"}
                index += 1
            continue

        if "D" in status_code:
            status = "deleted"
        elif "A" in status_code or status_code == "??":
            status = "added"
        elif "?" in status_code:
            status = "added"
        else:
            status = "modified"
        entries[path] = {"path": path, "kind": "file", "status": status}

    # .planguard is reserved for local recovery metadata and must never appear
    # as a user change, even in repositories that do not ignore it.
    entries = {
        path: item for path, item in entries.items()
        if not _is_planguard_internal_path(path)
    }

    tracked_output = _git_output(["ls-files", "-z"], root)
    tracked_dirs = set()
    for tracked in (item for item in tracked_output.split("\0") if item):
        parent = Path(tracked.replace("\\", "/")).parent
        while str(parent) not in {".", ""}:
            tracked_dirs.add(parent.as_posix())
            parent = parent.parent

    expanded = dict(entries)
    for item in list(entries.values()):
        parent = Path(item["path"]).parent
        while str(parent) not in {".", ""}:
            parent_name = parent.as_posix()
            absolute = root / Path(parent_name)
            if item["status"] == "added" and parent_name not in tracked_dirs and absolute.is_dir():
                expanded.setdefault(parent_name, {"path": parent_name, "kind": "directory", "status": "added"})
            elif item["status"] == "deleted" and not absolute.exists():
                expanded.setdefault(parent_name, {"path": parent_name, "kind": "directory", "status": "deleted"})
            parent = parent.parent

    return sorted(expanded.values(), key=lambda item: (item["path"].casefold(), item["kind"]))


def cmd_verify(args) -> int:
    """Validate Git changes or every directory file in --nogit mode."""
    root = None if args.nogit else find_git_root()
    if args.nogit:
        plan_path = resolve_plan_path(args.plan)
        changed_files = get_local_files(Path.cwd(), plan_path)
        return _validate(plan_path, changed_files, strict=args.strict, json_output=args.json, project_root=Path.cwd())

    if root is None:
        return _report_error(
            "Git-репозиторий не найден. Запусти verify внутри Git-проекта "
            "или используй planguard check --files ... .",
            2,
            args.json,
        )

    plan_path = resolve_plan_path(args.plan, root)
    try:
        changed_files = get_git_changed_files(root)
    except RuntimeError as exc:
        return _report_error(str(exc), 2, args.json)

    return _validate(plan_path, changed_files, strict=args.strict, json_output=args.json, project_root=root)


def cmd_check(args) -> int:
    """Validate the supplied files or automatically collect Git changes."""
    root = find_git_root()
    plan_path = resolve_plan_path(args.plan, root)

    if args.files:
        changed_files = [item.strip() for item in args.files.split(",") if item.strip()]
    else:
        if root is None:
            return _report_error(
                "Не указаны --files и Git-репозиторий не найден.",
                2,
                args.json,
            )
        try:
            changed_files = get_git_changed_files(root)
        except RuntimeError as exc:
            return _report_error(str(exc), 2, args.json)

    return _validate(plan_path, changed_files, strict=args.strict, json_output=args.json, project_root=root or plan_path.parent)


def cmd_status(args) -> int:
    """Display plan progress and its tasks."""
    plan_path = resolve_plan_path(args.plan, find_git_root())
    tasks = load_tasks(plan_path)
    if tasks is None:
        return 1

    summary = PlanValidator(tasks).get_task_status_summary()
    percentage = round(summary["done"] / summary["total"] * 100)
    print(f"PlanGuard — {plan_path}")
    print(
        f"Прогресс: {summary['done']}/{summary['total']} "
        f"({percentage}%), открыто: {summary['open']}\n"
    )
    for task in tasks:
        marker = "[x]" if task["done"] else "[ ]"
        files = f" — {', '.join(task['files'])}" if task.get("files") else ""
        print(f"{marker} {task['id']}  {task['title']}{files}")
    return 0


def cmd_task(args) -> int:
    """Display details for a task by its ID."""
    plan_path = resolve_plan_path(args.plan, find_git_root())
    tasks = load_tasks(plan_path)
    if tasks is None:
        return 1

    task = next((item for item in tasks if item["id"] == args.task_id), None)
    if task is None:
        print(f"Задача {args.task_id} не найдена.", file=sys.stderr)
        return 1

    status = "выполнена" if task["done"] else "не выполнена"
    print(f"Задача {task['id']}: {task['title']}")
    print(f"Статус: {status}")
    print("Связанные файлы:")
    if task.get("files"):
        for path in task["files"]:
            print(f"  - {path}")
    else:
        print("  (файлы не указаны)")
    return 0


def cmd_can_complete(args) -> int:
    """Check whether a task files appear in Git changes or an explicit file list."""
    root = find_git_root()
    plan_path = resolve_plan_path(args.plan, root)
    tasks = load_tasks(plan_path)
    if tasks is None:
        return 1

    if args.files:
        changed_files = [item.strip() for item in args.files.split(",") if item.strip()]
    elif root is not None:
        try:
            changed_files = get_git_changed_files(root)
        except RuntimeError as exc:
            print(str(exc), file=sys.stderr)
            return 2
    else:
        print(
            "Не указаны --files и Git-репозиторий не найден.",
            file=sys.stderr,
        )
        return 2

    can_complete, reason = PlanValidator(
        tasks, base_dir=root or plan_path.parent
    ).can_complete_task(args.task_id, changed_files)
    prefix = "OK" if can_complete else "ERROR"
    print(f"{prefix}: задача {args.task_id}: {reason}")
    return 0 if can_complete else 1


def cmd_init(args) -> int:
    """Create a starter PLAN.txt in the current directory."""
    target = Path(args.plan).expanduser()
    if target.exists() and not args.force:
        print(
            f"{target} уже существует. Используй --force, чтобы заменить файл.",
            file=sys.stderr,
        )
        return 1
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(PLAN_TEMPLATE, encoding="utf-8")
    except OSError as exc:
        print(f"Не удалось создать план: {exc}", file=sys.stderr)
        return 1
    print(f"Создан план: {target.resolve()}")
    print("Замени пример задачи своими задачами и связанными файлами.")
    return 0


def cmd_version(_args) -> int:
    print(f"PlanGuard {__version__}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="planguard",
        description="PlanGuard — проверка изменений проекта по плану разработки.",
        epilog=(
            "Примеры:\n"
            "  planguard -verify\n"
            "  planguard -status\n"
            "  planguard -init\n"
            "  planguard -task 1.1"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command")

    help_parser = commands.add_parser("help", help="показать список команд")
    help_parser.set_defaults(func=lambda _args: parser.print_help() or 0)

    verify = commands.add_parser("verify", help="проверить все изменения Git автоматически")
    verify.add_argument("--plan", default="PLAN.txt", help="путь к PLAN.txt (по умолчанию: PLAN.txt)")
    verify.add_argument("--strict", action="store_true", help="завершать проверку с ошибкой при предупреждениях")
    verify.add_argument("--json", action="store_true", help="вывести результат в JSON")
    verify.add_argument("-nogit", "--nogit", action="store_true", help="проверить все файлы текущей папки без Git")
    verify.set_defaults(func=cmd_verify)

    check = commands.add_parser("check", help="проверить указанные файлы или Git diff")
    check.add_argument("--plan", default="PLAN.txt", help="путь к PLAN.txt")
    check.add_argument("--files", default="", help="изменённые файлы через запятую")
    check.add_argument("--strict", action="store_true", help="завершать проверку с ошибкой при предупреждениях")
    check.add_argument("--json", action="store_true", help="вывести результат в JSON")
    check.set_defaults(func=cmd_check)

    status = commands.add_parser("status", help="показать прогресс выполнения плана")
    status.add_argument("--plan", default="PLAN.txt", help="путь к PLAN.txt")
    status.set_defaults(func=cmd_status)

    task = commands.add_parser("task", help="показать подробности задачи")
    task.add_argument("task_id", help="ID задачи, например 1.1")
    task.add_argument("--plan", default="PLAN.txt", help="путь к PLAN.txt")
    task.set_defaults(func=cmd_task)

    complete = commands.add_parser("can-complete", help="проверить наличие файлов задачи в изменениях")
    complete.add_argument("--plan", default="PLAN.txt", help="путь к PLAN.txt")
    complete.add_argument("--task-id", required=True, help="ID задачи, например 1.1")
    complete.add_argument("--files", default="", help="изменённые файлы через запятую; по умолчанию берутся из Git")
    complete.set_defaults(func=cmd_can_complete)

    init = commands.add_parser("init", help="создать шаблон PLAN.txt")
    init.add_argument("--plan", default="PLAN.txt", help="путь создаваемого файла")
    init.add_argument("--force", action="store_true", help="перезаписать существующий файл")
    init.set_defaults(func=cmd_init)

    version = commands.add_parser("version", help="показать версию PlanGuard")
    version.set_defaults(func=cmd_version)
    return parser


_COMMAND_FLAGS = {
    "-verify": "verify",
    "--verify": "verify",
    "-check": "check",
    "--check": "check",
    "-status": "status",
    "--status": "status",
    "-task": "task",
    "--task": "task",
    "-init": "init",
    "--init": "init",
    "-version": "version",
    "--version-command": "version",
    "-can-complete": "can-complete",
}


def _configure_output_encoding() -> None:
    """Avoid UnicodeEncodeError in Windows consoles with legacy code pages."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(errors="backslashreplace")
        except (OSError, TypeError, ValueError):
            # Wrapped or captured streams may not support reconfiguration.
            pass


def main(argv: Optional[Sequence[str]] = None) -> int:
    _configure_output_encoding()
    raw_args = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()

    if not raw_args:
        parser.print_help()
        return 0

    if raw_args[0] == "-help":
        parser.print_help()
        return 0

    raw_args[0] = _COMMAND_FLAGS.get(raw_args[0], raw_args[0])
    args = parser.parse_args(raw_args)
    if not args.command:
        parser.print_help()
        return 0
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
