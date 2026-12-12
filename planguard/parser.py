"""
Парсер планов PlanGuard.
Читает PLAN.md и превращает его в список задач.
"""
import re
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass, field


# ============================================================
# Dataclass-ы (используются в test_parser.py для обратной совместимости)
# ============================================================

@dataclass
class Task:
    id: str
    title: str
    files: List[str] = field(default_factory=list)
    is_done: bool = False


@dataclass
class Stage:
    title: str
    tasks: List[Task] = field(default_factory=list)


@dataclass
class Plan:
    title: str
    stages: List[Stage] = field(default_factory=list)


# ============================================================
# Вспомогательные функции Markdown
# ============================================================

_FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_FENCE_CLOSE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})[ \t]*$")
_TASK_RE = re.compile(r"^[-*+]\s+\[([ xX])\]\s+(.+)$")
_FILE_TAG_RE = re.compile(r"\[files?:\s*([^\]]+)\]", re.IGNORECASE)


def _iter_non_code_lines(text: str):
    """Возвращает строки Markdown, пропуская содержимое fenced code blocks."""
    fence_char: Optional[str] = None
    fence_length = 0

    for line in text.splitlines():
        if fence_char is not None:
            closing_match = _FENCE_CLOSE_RE.match(line)
            if closing_match:
                marker = closing_match.group(1)
                if marker[0] == fence_char and len(marker) >= fence_length:
                    fence_char = None
                    fence_length = 0
            continue

        opening_match = _FENCE_OPEN_RE.match(line)
        if opening_match:
            marker, info_string = opening_match.groups()
            # По правилам Markdown строка с backtick внутри info string
            # не является корректным открывающим fence из backticks.
            if marker[0] == "`" and "`" in info_string:
                yield line
                continue
            fence_char = marker[0]
            fence_length = len(marker)
            continue

        yield line


def _parse_task_line(line: str):
    """Извлекает статус, название и связанные файлы из строки чеклиста."""
    match = _TASK_RE.match(line.strip())
    if not match:
        return None

    is_done = match.group(1).lower() == "x"
    title = match.group(2).strip()
    file_match = _FILE_TAG_RE.search(title)
    files: List[str] = []

    if file_match:
        files = [item.strip() for item in file_match.group(1).split(",") if item.strip()]
        title = _FILE_TAG_RE.sub("", title).strip()

    return is_done, title, files


# ============================================================
# Старая функция parse_plan (для обратной совместимости)
# ============================================================

def parse_plan(text: str) -> Plan:
    """
    Парсит Markdown-текст плана в структурированный объект Plan.

    Поддерживает заголовки ## для этапов, чеклисты Markdown и теги
    файлов [files: a.py, b.py]. Задачи до первого ## попадают
    в неявный этап «Без этапа».
    """
    plan = Plan(title="")
    current_stage: Optional[Stage] = None

    for line in _iter_non_code_lines(text):
        stripped = line.strip()
        if not stripped:
            continue

        # Заголовок плана (#)
        if stripped.startswith("# ") and not stripped.startswith("## "):
            plan.title = stripped[2:].strip()
            continue

        # Этап (##)
        if stripped.startswith("## "):
            current_stage = Stage(title=stripped[3:].strip())
            plan.stages.append(current_stage)
            continue

        parsed_task = _parse_task_line(stripped)
        if parsed_task is None:
            continue

        if current_stage is None:
            current_stage = Stage(title="Без этапа")
            plan.stages.append(current_stage)

        is_done, title, files = parsed_task
        task_id = f"{len(plan.stages)}-{len(current_stage.tasks) + 1}"
        current_stage.tasks.append(
            Task(id=task_id, title=title, files=files, is_done=is_done)
        )

    return plan


# ============================================================
# Новый класс PlanParser (плоский список задач для CLI/validator)
# ============================================================

class PlanParser:
    """Парсер Markdown-планов, возвращающий плоский список задач."""

    def parse(self, text: str) -> List[Dict]:
        """
        Возвращает задачи в формате:
        {
            "id": "1.1",
            "title": "Создать index.html",
            "done": False,
            "files": ["index.html"]
        }
        """
        tasks: List[Dict] = []
        stage_num = 0
        task_num_in_stage = 0

        for line in _iter_non_code_lines(text):
            stripped = line.strip()
            if not stripped:
                continue

            # Заголовок плана (#) — пропускаем
            if stripped.startswith("# ") and not stripped.startswith("## "):
                continue

            # Этап (##)
            if stripped.startswith("## "):
                stage_num += 1
                task_num_in_stage = 0
                continue

            parsed_task = _parse_task_line(stripped)
            if parsed_task is None:
                continue

            # Задачи до первого заголовка образуют неявный этап №1.
            if stage_num == 0:
                stage_num = 1

            task_num_in_stage += 1
            is_done, title, files = parsed_task
            tasks.append({
                "id": f"{stage_num}.{task_num_in_stage}",
                "title": title,
                "done": is_done,
                "files": files,
            })

        return tasks

    def parse_file(self, path: Path) -> List[Dict]:
        """Читает файл плана и парсит его."""
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Файл плана не найден: {path}")
        text = path.read_text(encoding="utf-8")
        return self.parse(text)


if __name__ == "__main__":
    sample = """
# Мой проект

## Этап 1: Главная
- [ ] Сделать index.html [files: index.html, style.css]
- [x] Написать README

## Этап 2: Бэкенд
- [ ] API пользователей [files: api/users.py]
"""
    plan = parse_plan(sample)
    print(f"План: {plan.title}")
    for stage in plan.stages:
        print(f"  Этап: {stage.title}")
        for task in stage.tasks:
            status = "✅" if task.is_done else "⬜"
            print(f"    {status} [{task.id}] {task.title} -> {task.files}")

    print("\n--- PlanParser ---")
    for task in PlanParser().parse(sample):
        status = "✅" if task["done"] else "⬜"
        print(f"  {status} #{task['id']} {task['title']} -> {task['files']}")
