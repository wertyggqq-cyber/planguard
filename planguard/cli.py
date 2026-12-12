"""
CLI интерфейс для PlanGuard.
"""
import argparse
import sys
from pathlib import Path
from .parser import PlanParser
from .validator import PlanValidator, ValidationResult


def cmd_check(args):
    """Команда проверки изменений."""
    plan_path = Path(args.plan)
    if not plan_path.exists():
        print(f"❌ Файл плана не найден: {plan_path}")
        return 1

    parser = PlanParser()
    tasks = parser.parse_file(plan_path)

    if not tasks:
        print("⚠️  В плане не найдено задач")
        return 1

    validator = PlanValidator(tasks)
    changed_files = args.files.split(",") if args.files else []
    changed_files = [f.strip() for f in changed_files if f.strip()]

    if not changed_files:
        print("⚠️  Не указаны измененные файлы (используй --files)")
        return 1

    issues = validator.validate_changes(
        changed_files,
        check_unrelated=not args.skip_unrelated,
        check_regression=not args.skip_regression,
    )

    status_summary = validator.get_task_status_summary()
    print(f"\n📋 Статус плана: {status_summary['progress']} задач выполнено")
    print(f"🔍 Проверяем файлы: {', '.join(changed_files)}\n")

    if not issues:
        print("✅ Все изменения соответствуют плану!")
        return 0

    errors = 0
    warnings = 0

    for issue in issues:
        if issue.level == ValidationResult.ERROR:
            print(f"❌ ОШИБКА: {issue.message}")
            errors += 1
        elif issue.level == ValidationResult.WARNING:
            print(f"⚠️  Предупреждение: {issue.message}")
            warnings += 1

    print(f"\n📊 Итого: {errors} ошибок, {warnings} предупреждений")
    return 1 if errors > 0 else 0


def cmd_status(args):
    """Команда показа статуса плана."""
    plan_path = Path(args.plan)
    if not plan_path.exists():
        print(f"❌ Файл плана не найден: {plan_path}")
        return 1

    parser = PlanParser()
    tasks = parser.parse_file(plan_path)

    if not tasks:
        print("⚠️  В плане не найдено задач")
        return 1

    validator = PlanValidator(tasks)
    summary = validator.get_task_status_summary()

    print(f"\n📊 Статус плана: {summary['progress']}\n")

    for task in tasks:
        status = "✅" if task["done"] else "⬜"
        files = f" [{', '.join(task['files'])}]" if task.get("files") else ""
        print(f"{status} #{task['id']} {task['title']}{files}")

    return 0


def cmd_can_complete(args):
    """Проверка наличия всех файлов задачи в списке изменений."""
    plan_path = Path(args.plan)
    if not plan_path.exists():
        print(f"❌ Файл плана не найден: {plan_path}")
        return 1

    parser = PlanParser()
    tasks = parser.parse_file(plan_path)

    if not tasks:
        print("⚠️  В плане не найдено задач")
        return 1

    validator = PlanValidator(tasks)
    changed_files = args.files.split(",") if args.files else []
    changed_files = [f.strip() for f in changed_files if f.strip()]

    can_complete, reason = validator.can_complete_task(args.task_id, changed_files)

    if can_complete:
        print(f"✅ Задачу #{args.task_id} можно завершить: {reason}")
        return 0

    print(f"❌ Задачу #{args.task_id} нельзя завершить: {reason}")
    return 1


def main():
    parser = argparse.ArgumentParser(
        description="PlanGuard - валидатор планов разработки",
        prog="planguard",
    )
    subparsers = parser.add_subparsers(dest="command", help="Доступные команды")

    check_parser = subparsers.add_parser(
        "check", help="Проверить изменения на соответствие плану"
    )
    check_parser.add_argument("--plan", required=True, help="Путь к файлу плана (PLAN.md)")
    check_parser.add_argument(
        "--files", required=True, help="Список измененных файлов через запятую"
    )
    check_parser.add_argument(
        "--skip-unrelated", action="store_true", help="Не проверять файлы вне плана"
    )
    check_parser.add_argument(
        "--skip-regression", action="store_true", help="Не проверять регрессии"
    )
    check_parser.set_defaults(func=cmd_check)

    status_parser = subparsers.add_parser("status", help="Показать статус плана")
    status_parser.add_argument("--plan", required=True, help="Путь к файлу плана")
    status_parser.set_defaults(func=cmd_status)

    complete_parser = subparsers.add_parser(
        "can-complete", help="Проверить наличие файлов задачи в изменениях"
    )
    complete_parser.add_argument("--plan", required=True, help="Путь к файлу плана")
    complete_parser.add_argument(
        "--task-id", required=True, help="ID задачи (например, 1.1)"
    )
    complete_parser.add_argument(
        "--files", required=True, help="Список измененных файлов через запятую"
    )
    complete_parser.set_defaults(func=cmd_can_complete)

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 1

    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
