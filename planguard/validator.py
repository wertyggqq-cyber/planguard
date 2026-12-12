"""
Валидатор PlanGuard - проверяет изменения кода на соответствие плану.
"""
from typing import List, Dict, Set, Tuple
from dataclasses import dataclass
from enum import Enum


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


class PlanValidator:
    """Проверяет изменения файлов на соответствие плану."""
    
    def __init__(self, plan_tasks: List[Dict]):
        """
        plan_tasks: список задач из парсера, формат:
        [
            {
                "id": "1.1",
                "title": "Создать index.html",
                "done": False,
                "files": ["index.html"]
            },
            ...
        ]
        """
        self.tasks = plan_tasks
        self._build_file_task_map()
    
    def _build_file_task_map(self):
        """Строит карту: файл -> список задач, где он используется."""
        self.file_to_tasks: Dict[str, List[Dict]] = {}
        for task in self.tasks:
            for file in task.get("files", []):
                if file not in self.file_to_tasks:
                    self.file_to_tasks[file] = []
                self.file_to_tasks[file].append(task)
    
    def validate_changes(
        self, 
        changed_files: List[str],
        check_unrelated: bool = True,
        check_regression: bool = True
    ) -> List[ValidationIssue]:
        """
        Проверяет список измененных файлов.
        
        Args:
            changed_files: список измененных файлов
            check_unrelated: проверять файлы вне плана
            check_regression: проверять изменения в выполненных задачах
        
        Returns:
            Список проблем (пустой = всё ок)
        """
        issues = []
        
        for file in changed_files:
            # 1. Проверяем, есть ли файл в плане
            if file not in self.file_to_tasks:
                if check_unrelated:
                    issues.append(ValidationIssue(
                        level=ValidationResult.WARNING,
                        message=f"Файл '{file}' не указан ни в одной задаче плана",
                        file=file
                    ))
                continue
            
            # 2. Проверяем задачи, связанные с файлом
            related_tasks = self.file_to_tasks[file]
            has_open_task = any(not t["done"] for t in related_tasks)
            has_done_task = any(t["done"] for t in related_tasks)
            
            # 3. Проверяем регрессию (изменение в выполненной задаче)
            if check_regression and has_done_task and not has_open_task:
                task = related_tasks[0]
                issues.append(ValidationIssue(
                    level=ValidationResult.WARNING,
                    message=f"Файл '{file}' относится к выполненной задаче #{task['id']} '{task['title']}'. Возможна регрессия!",
                    file=file,
                    task_id=task["id"]
                ))
        
        # 4. Проверяем полноту выполнения задач
        for task in self.tasks:
            if task["done"]:
                continue  # Уже выполнена
            
            task_files = set(task.get("files", []))
            if not task_files:
                continue  # Нет привязанных файлов
            
            changed_set = set(changed_files)
            touched_files = task_files & changed_set
            
            # Если тронуты файлы задачи, но не все - это не ошибка, просто инфо
            # (пользователь может делать задачу в несколько коммитов)
        
        return issues
    
    def can_complete_task(self, task_id: str, changed_files: List[str]) -> Tuple[bool, str]:
        """
        Проверяет, можно ли отметить задачу как выполненную.
        
        Returns:
            (можно_завершить, причина)
        """
        task = next((t for t in self.tasks if t["id"] == task_id), None)
        if not task:
            return False, f"Задача #{task_id} не найдена"
        
        if task["done"]:
            return False, f"Задача #{task_id} уже выполнена"
        
        task_files = set(task.get("files", []))
        if not task_files:
            return True, "Нет привязанных файлов, можно завершить"
        
        changed_set = set(changed_files)
        missing = task_files - changed_set
        
        if missing:
            return False, f"Не изменены файлы: {', '.join(missing)}"
        
        return True, "Все файлы задачи изменены"
    
    def get_task_status_summary(self) -> Dict:
        """Возвращает сводку по задачам."""
        total = len(self.tasks)
        done = sum(1 for t in self.tasks if t["done"])
        open_tasks = total - done
        
        return {
            "total": total,
            "done": done,
            "open": open_tasks,
            "progress": f"{done}/{total}" if total > 0 else "0/0"
        }
