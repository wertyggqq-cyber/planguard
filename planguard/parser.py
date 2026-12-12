"""
Парсер планов PlanGuard.
Читает PLAN.md и превращает его в список задач.
"""
import re
from pathlib import Path
from typing import List, Dict, Optional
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
# Старая функция parse_plan (для test_parser.py)
# ============================================================

def parse_plan(text: str) -> Plan:
    """
    Парсит markdown текст плана в структурированный объект Plan.
    Поддерживает заголовки ## для этапов и чеклисты - [ ] / - [x] для задач.
    Также поддерживает теги файлов в квадратных скобках: [files: a.py, b.py]
    """
    lines = text.split('\n')
    plan = Plan(title="")
    current_stage: Optional[Stage] = None

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue

        # Заголовок плана (#)
        if stripped.startswith('# ') and not stripped.startswith('## '):
            plan.title = stripped[2:].strip()
            continue

        # Этап (##)
        if stripped.startswith('## '):
            stage_title = stripped[3:].strip()
            current_stage = Stage(title=stage_title)
            plan.stages.append(current_stage)
            continue

        # Задача (- [ ] или - [x])
        task_match = re.match(r'^- \[([ xX])\]\s+(.+)$', stripped)
        if task_match and current_stage:
            is_done = task_match.group(1).lower() == 'x'
            title = task_match.group(2).strip()

            # Ищем теги файлов [files: ...]
            files = []
            file_match = re.search(r'\[files?:\s*([^\]]+)\]', title, re.IGNORECASE)
            if file_match:
                raw_files = file_match.group(1)
                files = [f.strip() for f in raw_files.split(',') if f.strip()]
                # Убираем тег из названия задачи для чистоты
                title = re.sub(r'\s*\[files?:\s*[^\]]+\]', '', title).strip()

            task_id = f"{len(plan.stages)}-{len(current_stage.tasks)+1}"
            current_stage.tasks.append(Task(
                id=task_id,
                title=title,
                files=files,
                is_done=is_done
            ))

    return plan


# ============================================================
# Новый класс PlanParser (для quick_test.py, cli.py, validator.py)
# Возвращает плоский список словарей:
# [{"id": "1.1", "title": "...", "done": False, "files": ["a.py"]}]
# ============================================================

class PlanParser:
    """Парсер планов, возвращающий плоский список задач."""

    def parse(self, text: str) -> List[Dict]:
        """
        Парсит markdown текст и возвращает список задач.

        Формат каждой задачи:
        {
            "id": "1.1",
            "title": "Создать index.html",
            "done": False,
            "files": ["index.html", "style.css"]
        }
        """
        lines = text.split('\n')
        tasks: List[Dict] = []
        stage_num = 0
        task_num_in_stage = 0

        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue

            # Заголовок плана (#) — пропускаем
            if stripped.startswith('# ') and not stripped.startswith('## '):
                continue

            # Этап (##)
            if stripped.startswith('## '):
                stage_num += 1
                task_num_in_stage = 0
                continue

            # Задача (- [ ] или - [x])
            task_match = re.match(r'^- \[([ xX])\]\s+(.+)$', stripped)
            if task_match:
                task_num_in_stage += 1
                is_done = task_match.group(1).lower() == 'x'
                title = task_match.group(2).strip()

                # Ищем теги файлов [files: ...]
                files: List[str] = []
                file_match = re.search(r'\[files?:\s*([^\]]+)\]', title, re.IGNORECASE)
                if file_match:
                    raw_files = file_match.group(1)
                    files = [f.strip() for f in raw_files.split(',') if f.strip()]
                    # Убираем тег из названия задачи
                    title = re.sub(r'\s*\[files?:\s*[^\]]+\]', '', title).strip()

                task_id = f"{stage_num}.{task_num_in_stage}"
                tasks.append({
                    "id": task_id,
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
    # Тест через dataclass (старый способ)
    p = parse_plan(sample)
    print(f"План (dataclass): {p.title}")
    for s in p.stages:
        print(f"  Этап: {s.title}")
        for t in s.tasks:
            status = "✅" if t.is_done else "⬜"
            print(f"    {status} [{t.id}] {t.title} -> {t.files}")

    # Тест через PlanParser (новый способ)
    print("\n--- PlanParser ---")
    parser = PlanParser()
    tasks = parser.parse(sample)
    for t in tasks:
        status = "✅" if t["done"] else "⬜"
        print(f"  {status} #{t['id']} {t['title']} -> {t['files']}")
