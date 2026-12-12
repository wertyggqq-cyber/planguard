import re
from dataclasses import dataclass, field
from typing import List, Optional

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

def parse_plan(text: str) -> Plan:
    """
    Парсит markdown текст плана в структурированный объект.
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

if __name__ == "__main__":
    sample = """
# Мой проект

## Этап 1: Главная
- [ ] Сделать index.html [files: index.html, style.css]
- [x] Написать README

## Этап 2: Бэкенд
- [ ] API пользователей [files: api/users.py]
"""
    p = parse_plan(sample)
    print(f"План: {p.title}")
    for s in p.stages:
        print(f"  Этап: {s.title}")
        for t in s.tasks:
            status = "✅" if t.is_done else "⬜"
            print(f"    {status} [{t.id}] {t.title} -> {t.files}")
