"""
PlanGuard validator — checks whether file changes match the project plan.
"""
import ntpath
import os
import posixpath
from dataclasses import dataclass
from enum import Enum
from typing import Dict, List, Tuple


class ValidationResult(Enum):
    OK = "ok"
    WARNING = "warning"
    ERROR = "error"


@dataclass
class ValidationIssue:
    level: ValidationResult
    message: str
    file: str = ""
    task_id: str = ""
    code: str = ""
    task_title: str = ""


def normalize_file_path(path: str) -> str:
    """Normalize a file path without changing case (Git paths are case-sensitive)."""
    value = str(path).strip().replace("\\", "/")
    normalized = posixpath.normpath(value)
    return "" if normalized == "." else normalized


class PlanValidator:
    """Validate file changes against the project plan."""

    def __init__(self, plan_tasks: List[Dict], base_dir=None):
        """
        plan_tasks: tasks in the PlanParser format:
        [{"id": "1.1", "title": "...", "done": False, "files": ["app.py"]}]
        """
        self.tasks = list(plan_tasks)
        self.base_dir = str(base_dir) if base_dir is not None else None
        self._build_file_task_map()

    def _normalize_plan_file(self, file: str) -> str:
        """Resolve absolute plan paths relative to the project root."""
        value = str(file).strip().replace("\\", "/")
        if self.base_dir and ntpath.isabs(value):
            try:
                value = ntpath.relpath(value, self.base_dir)
            except ValueError:
                return normalize_file_path(file)
        elif self.base_dir and os.path.isabs(value):
            try:
                value = os.path.relpath(value, self.base_dir)
            except ValueError:
                return normalize_file_path(file)
        return normalize_file_path(value)

    def _build_file_task_map(self) -> None:
        """Build a map from file paths to their related tasks."""
        self.file_to_tasks: Dict[str, List[Dict]] = {}
        self.directory_to_tasks: Dict[str, List[Dict]] = {}
        for task in self.tasks:
            for file in task.get("files", []):
                raw_path = str(file).strip().replace("\\", "/")
                normalized = self._normalize_plan_file(file)
                if not normalized:
                    continue
                target = self.directory_to_tasks if raw_path.endswith("/") else self.file_to_tasks
                target.setdefault(normalized, []).append(task)

    def _related_tasks_for_path(self, path: str) -> List[Dict]:
        """Match exact file paths and descendants of explicitly declared folders."""
        related = list(self.file_to_tasks.get(path, []))
        for directory, tasks in self.directory_to_tasks.items():
            if path == directory or path.startswith(directory.rstrip("/") + "/"):
                related.extend(tasks)
        unique = []
        seen = set()
        for task in related:
            identity = id(task)
            if identity not in seen:
                seen.add(identity)
                unique.append(task)
        return unique

    def validate_changes(
        self,
        changed_files: List[str],
        check_unrelated: bool = True,
        check_regression: bool = True,
        change_statuses: Dict[str, str] | None = None,
        path_kinds: Dict[str, str] | None = None,
    ) -> List[ValidationIssue]:
        """Validate changed paths, including deletions and directory entries."""
        issues: List[ValidationIssue] = []
        change_statuses = change_statuses or {}
        path_kinds = path_kinds or {}
        unique_files = list(dict.fromkeys(
            normalized
            for file in changed_files
            if file and (normalized := normalize_file_path(file))
        ))

        for file in unique_files:
            related_tasks = self._related_tasks_for_path(file)
            status = change_statuses.get(file)
            kind = path_kinds.get(file, "file")
            path_label = "Папка" if kind == "directory" else "Файл"

            if status == "deleted":
                if related_tasks:
                    task = related_tasks[0]
                    issues.append(ValidationIssue(
                        level=ValidationResult.WARNING,
                        message=f"{path_label} '{file}' удалена, хотя указана в плане",
                        file=file,
                        task_id=task.get("id", ""),
                        code="planned_path_deleted",
                        task_title=str(task.get("title", "")),
                    ))
                elif check_unrelated:
                    issues.append(ValidationIssue(
                        level=ValidationResult.WARNING,
                        message=f"Удалена не указанная в плане {path_label.lower()}: '{file}'",
                        file=file,
                        code="unplanned_path_deleted",
                    ))
                continue

            if not related_tasks:
                if check_unrelated:
                    issues.append(ValidationIssue(
                        level=ValidationResult.WARNING,
                        message=f"{path_label} '{file}' не указана ни в одной задаче плана",
                        file=file,
                        code="unplanned_directory" if kind == "directory" else "unplanned_file",
                    ))
                continue

            if (
                check_regression
                and status != "present"
                and all(task.get("done", False) for task in related_tasks)
            ):
                completed_task = related_tasks[0]
                issues.append(ValidationIssue(
                    level=ValidationResult.WARNING,
                    message=(
                        f"{path_label} '{file}' относится к выполненной задаче "
                        f"#{completed_task.get('id', '?')} "
                        f"'{completed_task.get('title', '')}'. Возможна регрессия!"
                    ),
                    file=file,
                    task_id=completed_task.get("id", ""),
                    code="completed_task_regression",
                    task_title=str(completed_task.get("title", "")),
                ))

        return issues

    def can_complete_task(self, task_id: str, changed_files: List[str]) -> Tuple[bool, str]:
        """
        Check whether every file associated with a task appears in the change list.

        Эта проверка подтверждает только наличие файлов в diff, а не
        фактическую полноту реализации или прохождение тестов.
        """
        task = next((item for item in self.tasks if item.get("id") == task_id), None)
        if task is None:
            return False, f"Задача #{task_id} не найдена"

        if task.get("done", False):
            return False, f"Задача #{task_id} уже выполнена"

        task_files = {
            self._normalize_plan_file(file)
            for file in task.get("files", [])
            if self._normalize_plan_file(file)
        }
        if not task_files:
            return True, "Нет привязанных файлов, можно завершить"

        changed_set = {
            normalize_file_path(file)
            for file in changed_files
            if file and normalize_file_path(file)
        }
        missing = sorted(task_files - changed_set)

        if missing:
            return False, f"Не изменены файлы: {', '.join(missing)}"

        return True, "Все файлы задачи присутствуют в списке изменений"

    def get_task_status_summary(self) -> Dict:
        """Return a summary of plan task statuses."""
        total = len(self.tasks)
        done = sum(1 for task in self.tasks if task.get("done", False))
        open_tasks = total - done

        return {
            "total": total,
            "done": done,
            "open": open_tasks,
            "progress": f"{done}/{total}" if total else "0/0",
        }
