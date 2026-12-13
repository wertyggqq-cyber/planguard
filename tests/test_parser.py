from planguard.parser import PlanParser, parse_plan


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
    assert plan.stages[0].tasks[0].is_done is False
    assert plan.stages[0].tasks[1].is_done is True


def test_file_tags():
    text = """
## Код
- [ ] Рефакторинг [files: main.py, utils.py]
"""
    plan = parse_plan(text)
    task = plan.stages[0].tasks[0]
    assert task.files == ["main.py", "utils.py"]
    assert task.title == "Рефакторинг"


def test_checklists_inside_fenced_code_blocks_are_ignored():
    text = '''
# План

```markdown
## Это пример, а не этап
- [ ] Не настоящая задача [files: fake.py]
```

## Реальный этап
- [ ] Реальная задача [files: app.py]
'''
    plan = parse_plan(text)
    tasks = PlanParser().parse(text)

    assert len(plan.stages) == 1
    assert plan.stages[0].title == "Реальный этап"
    assert len(plan.stages[0].tasks) == 1
    assert [task["title"] for task in tasks] == ["Реальная задача"]
    assert tasks[0]["id"] == "1.1"


def test_tilde_fences_and_long_closing_fence_are_supported():
    text = """
## Этап
~~~~python
- [ ] Не задача
~~~~~~~~
- [ ] Настоящая задача
"""
    tasks = PlanParser().parse(text)
    assert [task["title"] for task in tasks] == ["Настоящая задача"]


def test_tasks_before_first_stage_use_implicit_stage():
    text = """
# План
- [ ] Подготовить конфиг [files: config.toml]

## Реальный этап
- [ ] Реализовать функцию [files: app.py]
"""
    plan = parse_plan(text)
    tasks = PlanParser().parse(text)

    assert [stage.title for stage in plan.stages] == ["Без этапа", "Реальный этап"]
    assert [task.id for stage in plan.stages for task in stage.tasks] == ["1-1", "2-1"]
    assert [task["id"] for task in tasks] == ["1.1", "2.1"]


def test_bullet_markers_and_heading_levels():
    text = """
### Это заголовок третьего уровня, не этап
* [ ] Первая задача
+ [x] Вторая задача
"""
    tasks = PlanParser().parse(text)
    assert [task["id"] for task in tasks] == ["1.1", "1.2"]
    assert [task["done"] for task in tasks] == [False, True]


def test_empty_plan_has_no_tasks():
    assert PlanParser().parse("# Пустой план\n\nОбычный текст") == []


def test_quoted_single_file_tag():
    text = """
## Frontend
- [ ] Create HTML page [file:"index.html"]
"""
    tasks = PlanParser().parse(text)
    assert tasks[0]["files"] == ["index.html"]


def test_quoted_multiple_files_tag():
    text = """
## Backend
- [ ] Add API [files:"src/api.py, tests/test_api.py"]
"""
    tasks = PlanParser().parse(text)
    assert tasks[0]["files"] == ["src/api.py", "tests/test_api.py"]



def test_parser_returns_original_plan_line_numbers():
    text = """# Plan

\x60\x60\x60markdown
- [ ] Fake task
\x60\x60\x60

## Stage
- [ ] Real task [files: app.py]
"""
    tasks = PlanParser().parse(text)
    assert len(tasks) == 1
    assert tasks[0]["line"] == 8
