import pytest
from planguard.parser import parse_plan

def test_basic_parsing():
    text = """
# Тестовый план

## Первый этап
- [ ] Задача один
- [x] Задача два
"""
    plan = parse_plan(text)
    assert plan.title == "Тестовый план"
    assert len(plan.stages) == 1
    assert plan.stages[0].title == "Первый этап"
    assert len(plan.stages[0].tasks) == 2
    assert plan.stages[0].tasks[0].is_done == False
    assert plan.stages[0].tasks[1].is_done == True

def test_file_tags():
    text = """
## Код
- [ ] Рефакторинг [files: main.py, utils.py]
"""
    plan = parse_plan(text)
    task = plan.stages[0].tasks[0]
    assert "main.py" in task.files
    assert "utils.py" in task.files
    assert "Рефакторинг" in task.title
    assert "[files:" not in task.title
