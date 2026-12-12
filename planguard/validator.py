"""
Валидатор PlanGuard — проверяет изменения файлов на соответствие плану.
"""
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


def normalize_file_path(path: str) -> str:
    """Нормализует путь к файлу, не меняя регистр (пути Git регистрозависимы)."""
    value = str(path).strip().replace("\\", "/")
    normalized = posixpath.normpath(value)
    return "" if normalized == "." else normalized


class PlanValidator:
    """Проверяет изменения файлов на соответствие плану."""

    def __init__(self, plan_tasks: List[Dict]):
        """
        plan_tasks: задачи в формате PlanParser:
        [{"id": "1.1", "title": "...", "done": False, "files": ["app.py"]}]
        """
        self.tasks = list(plan_tasks)
        self._build_file_task_map()

    def _build_file_task_map(self) -> None:
        """Строит карту: путь к файлу -> связанные с ним задачи."""
        self.file_to_tasks: Dict[str, List[Dict]] = {}
        for task in self.tasks:
            for file in task.get("files", []):
                normalized = normalize_file_path(file)
                if normalized:
                    self.file_to_tasks.setdefault(normalized, []).append(task)

    def validate_changes(
        self,
        changed_files: List[str],
        check_unrelated: bool = True,
        check_regression: bool = True,
    ) -> List[ValidationIssue]:
        """
        Проверяет список изменённых файлов.

        Файл считается потенциальной регрессией, только если все связанные
        с ним задачи уже отмечены выполненными. Если есть открытая задача,
        тот же файл может изменяться в рамках её выполнения.
        """
        issues: List[ValidationIssue] = []
        unique_files = list(dict.fromkeys(
            normalized
            for file in changed_files
            if file and (normalized := normalize_file_path(file))
        ))

        for file in unique_files:
            related_tasks = self.file_to_tasks.get(file)
            if not related_tasks:
                if check_unrelated:
                    issues.append(ValidationIssue(
                        level=ValidationResult.WARNING,
                        message=f"Файл '{file}' не указан ни в одной задаче плана",
                        file=file,
                    ))
                continue

            if check_regression and all(task.get("done", False) for task in related_tasks):
                completed_task = related_tasks[0]
                issues.append(ValidationIssue(
                    level=ValidationResult.WARNING,
                    message=(
                        f"Файл '{file}' относится к выполненной задаче "
                        f"#{completed_task.get('id', '?')} "
                        f"'{completed_task.get('title', '')}'. Возможна регрессия!"
                    ),
                    file=file,
                    task_id=completed_task.get("id", ""),
                ))

        return issues

    def can_complete_task(self, task_id: str, changed_files: List[str]) -> Tuple[bool, str]:
        """
        Проверяет, присутствуют ли в списке изменений все файлы задачи.

        Эта проверка подтверждает только наличие файлов в diff, а не
        фактическую полноту реализации или прохождение тестов.
        """
        task = next((item for item in self.tasks if item.get("id") == task_id), None)
        if task is None:
            return False, f"Задача #{task_id} не найдена"

        if task.get("done", False):
            return False, f"Задача #{task_id} уже выполнена"

        task_files = {
            normalize_file_path(file)
            for file in task.get("files", [])
            if normalize_file_path(file)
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
        """Возвращает сводку по задачам плана."""
        total = len(self.tasks)
        done = sum(1 for task in self.tasks if task.get("done", False))
        open_tasks = total - done

        return {
            "total": total,
            "done": done,
            "open": open_tasks,
            "progress": f"{done}/{total}" if total else "0/0",
        }
