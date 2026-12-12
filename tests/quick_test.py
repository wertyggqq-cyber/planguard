"""
Быстрый тест PlanGuard - запусти этот файл, чтобы проверить, что всё работает.
"""
import sys
from pathlib import Path

# Добавляем родительскую директорию в путь
sys.path.insert(0, str(Path(__file__).parent.parent))

from planguard.parser import PlanParser
from planguard.validator import PlanValidator


def test_parser():
    """Тест парсера планов."""
    print("🧪 Тест 1: Парсер планов")
    
    # Создаем тестовый план
    test_plan = """
# Тестовый план

## Этап 1
- [ ] Задача 1.1 [files: file1.py, file2.py]
- [x] Задача 1.2 [files: file3.py]

## Этап 2
- [ ] Задача 2.1 [files: file4.py]
"""
    
    parser = PlanParser()
    tasks = parser.parse(test_plan)
    
    assert len(tasks) == 3, f"Ожидалось 3 задачи, получено {len(tasks)}"
    assert tasks[0]["id"] == "1.1"
    assert tasks[0]["done"] == False
    assert tasks[0]["files"] == ["file1.py", "file2.py"]
    assert tasks[1]["done"] == True
    
    print("✅ Парсер работает корректно!\n")


def test_validator():
    """Тест валидатора."""
    print("🧪 Тест 2: Валидатор изменений")
    
    tasks = [
        {"id": "1.1", "title": "Задача 1", "done": False, "files": ["file1.py", "file2.py"]},
        {"id": "1.2", "title": "Задача 2", "done": True, "files": ["file3.py"]},
    ]
    
    validator = PlanValidator(tasks)
    
    # Тест 1: Всё ок
    issues = validator.validate_changes(["file1.py", "file2.py"])
    assert len(issues) == 0, f"Ожидалось 0 проблем, получено {len(issues)}"
    print("✅ Проверка корректных изменений: ОК")
    
    # Тест 2: Файл вне плана
    issues = validator.validate_changes(["file1.py", "unknown.py"])
    assert len(issues) == 1, f"Ожидалось 1 предупреждение, получено {len(issues)}"
    print("✅ Обнаружение файлов вне плана: ОК")
    
    # Тест 3: Регрессия в выполненной задаче
    issues = validator.validate_changes(["file3.py"])
    assert len(issues) == 1, f"Ожидалось 1 предупреждение о регрессии, получено {len(issues)}"
    print("✅ Обнаружение регрессий: ОК")
    
    print()


def test_can_complete():
    """Тест проверки завершения задачи."""
    print("🧪 Тест 3: Проверка завершения задачи")
    
    tasks = [
        {"id": "1.1", "title": "Задача 1", "done": False, "files": ["file1.py", "file2.py"]},
    ]
    
    validator = PlanValidator(tasks)
    
    # Все файлы изменены
    can_complete, reason = validator.can_complete_task("1.1", ["file1.py", "file2.py"])
    assert can_complete == True, f"Ожидалось True, получено {can_complete}: {reason}"
    print("✅ Завершение задачи со всеми файлами: ОК")
    
    # Не все файлы изменены
    can_complete, reason = validator.can_complete_task("1.1", ["file1.py"])
    assert can_complete == False, f"Ожидалось False, получено {can_complete}"
    print("✅ Блокировка при неполных изменениях: ОК")
    
    print()


def main():
    print("=" * 50)
    print("🛡️  PlanGuard - Быстрый тест")
    print("=" * 50)
    print()
    
    try:
        test_parser()
        test_validator()
        test_can_complete()
        
        print("=" * 50)
        print("🎉 Все тесты пройдены! PlanGuard готов к работе.")
        print("=" * 50)
        return 0
    except AssertionError as e:
        print(f"❌ Тест провален: {e}")
        return 1
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
