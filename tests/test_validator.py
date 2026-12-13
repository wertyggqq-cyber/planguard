from planguard.validator import PlanValidator, ValidationResult


def test_unrelated_files_generate_one_warning_each():
    validator = PlanValidator([])

    issues = validator.validate_changes(
        ["notes.txt", "notes.txt", "scripts/run.py"]
    )

    assert len(issues) == 2
    assert all(issue.level is ValidationResult.WARNING for issue in issues)
    assert [issue.file for issue in issues] == ["notes.txt", "scripts/run.py"]
    assert all(issue.code == "unplanned_file" for issue in issues)


def test_unrelated_file_check_can_be_disabled():
    validator = PlanValidator([])

    assert validator.validate_changes(
        ["notes.txt"], check_unrelated=False
    ) == []


def test_changes_to_files_of_completed_tasks_warn_about_regression():
    validator = PlanValidator([
        {
            "id": "1.1",
            "title": "Добавить конфиг",
            "done": True,
            "files": ["config.toml"],
        }
    ])

    issues = validator.validate_changes(["config.toml"])

    assert len(issues) == 1
    assert issues[0].level is ValidationResult.WARNING
    assert issues[0].task_id == "1.1"
    assert issues[0].file == "config.toml"
    assert issues[0].code == "completed_task_regression"
    assert issues[0].task_title == "Добавить конфиг"


def test_open_related_task_suppresses_regression_warning():
    validator = PlanValidator([
        {
            "id": "1.1",
            "title": "Первоначальная настройка",
            "done": True,
            "files": ["config.toml"],
        },
        {
            "id": "1.2",
            "title": "Доработка настроек",
            "done": False,
            "files": ["config.toml"],
        },
    ])

    assert validator.validate_changes(["config.toml"]) == []


def test_regression_check_can_be_disabled():
    validator = PlanValidator([
        {"id": "1.1", "title": "Готово", "done": True, "files": ["app.py"]}
    ])

    assert validator.validate_changes(
        ["app.py"], check_regression=False
    ) == []


def test_can_complete_requires_all_associated_files():
    validator = PlanValidator([
        {
            "id": "2.3",
            "title": "Добавить обработчик",
            "done": False,
            "files": ["src/app.py", "tests/test_app.py"],
        }
    ])

    can_complete, reason = validator.can_complete_task("2.3", ["src/app.py"])

    assert can_complete is False
    assert reason == "Не изменены файлы: tests/test_app.py"


def test_can_complete_sorts_missing_files_deterministically():
    validator = PlanValidator([
        {
            "id": "1.1",
            "title": "Добавить несколько файлов",
            "done": False,
            "files": ["z.py", "a.py"],
        }
    ])

    can_complete, reason = validator.can_complete_task("1.1", [])

    assert can_complete is False
    assert reason == "Не изменены файлы: a.py, z.py"


def test_can_complete_task_without_file_mapping():
    validator = PlanValidator([
        {"id": "1.1", "title": "Исследование", "done": False, "files": []}
    ])

    assert validator.can_complete_task("1.1", []) == (
        True,
        "Нет привязанных файлов, можно завершить",
    )


def test_can_complete_rejects_unknown_and_already_done_tasks():
    validator = PlanValidator([
        {"id": "1.1", "title": "Готово", "done": True, "files": ["app.py"]}
    ])

    assert validator.can_complete_task("9.9", []) == (
        False,
        "Задача #9.9 не найдена",
    )
    assert validator.can_complete_task("1.1", ["app.py"]) == (
        False,
        "Задача #1.1 уже выполнена",
    )


def test_status_summary_handles_normal_and_empty_plans():
    validator = PlanValidator([
        {"id": "1.1", "title": "Готово", "done": True, "files": []},
        {"id": "1.2", "title": "В работе", "done": False, "files": []},
    ])

    assert validator.get_task_status_summary() == {
        "total": 2,
        "done": 1,
        "open": 1,
        "progress": "1/2",
    }
    assert PlanValidator([]).get_task_status_summary() == {
        "total": 0,
        "done": 0,
        "open": 0,
        "progress": "0/0",
    }



def test_file_paths_are_normalized_across_separators_and_dot_segments():
    validator = PlanValidator([
        {
            "id": "1.1",
            "title": "Добавить приложение",
            "done": False,
            "files": [r"src\app.py"],
        }
    ])

    assert validator.validate_changes(["./src/app.py"]) == []
    assert validator.can_complete_task("1.1", [r"src\app.py"]) == (
        True,
        "Все файлы задачи присутствуют в списке изменений",
    )


def test_absolute_windows_plan_paths_match_relative_changed_files():
    validator = PlanValidator(
        [
            {
                "id": "1.1",
                "title": "Create HTML page",
                "done": False,
                "files": [r"C:\\Users\\werty\\project\\index.html"],
            },
            {
                "id": "1.2",
                "title": "Add styles",
                "done": False,
                "files": [r"C:\\Users\\werty\\project\\style.css"],
            },
        ],
        base_dir=r"C:\\Users\\werty\\project",
    )

    assert validator.validate_changes(["index.html", "style.css"]) == []
    assert validator.can_complete_task("1.1", ["index.html"]) == (
        True,
        "Все файлы задачи присутствуют в списке изменений",
    )


def test_deleted_planned_paths_generate_a_specific_warning():
    validator = PlanValidator([
        {"id": "2.1", "title": "Create assets folder", "done": False, "files": ["assets/"]}
    ])

    issues = validator.validate_changes(
        ["assets"],
        change_statuses={"assets": "deleted"},
        path_kinds={"assets": "directory"},
    )

    assert len(issues) == 1
    assert issues[0].code == "planned_path_deleted"
    assert issues[0].task_id == "2.1"


def test_unplanned_deleted_directories_are_reported():
    validator = PlanValidator([])

    issues = validator.validate_changes(
        ["cache"],
        change_statuses={"cache": "deleted"},
        path_kinds={"cache": "directory"},
    )

    assert len(issues) == 1
    assert issues[0].code == "unplanned_path_deleted"



def test_planned_folder_covers_nested_files_and_directories():
    validator = PlanValidator([
        {"id": "1.1", "title": "Prepare assets", "done": False, "files": ["assets/"]}
    ])

    issues = validator.validate_changes(
        ["assets", "assets/logo.svg", "assets/icons"],
        change_statuses={
            "assets": "added",
            "assets/logo.svg": "added",
            "assets/icons": "added",
        },
        path_kinds={
            "assets": "directory",
            "assets/logo.svg": "file",
            "assets/icons": "directory",
        },
    )

    assert issues == []


def test_deleted_file_inside_planned_folder_is_not_unplanned():
    validator = PlanValidator([
        {"id": "1.1", "title": "Prepare assets", "done": False, "files": ["assets/"]}
    ])

    issues = validator.validate_changes(
        ["assets/deleted.svg"],
        change_statuses={"assets/deleted.svg": "deleted"},
        path_kinds={"assets/deleted.svg": "file"},
    )

    assert len(issues) == 1
    assert issues[0].code == "planned_path_deleted"
    assert issues[0].task_id == "1.1"
