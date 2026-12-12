"""
Quick PlanGuard test — run this file to verify that everything works.
"""
import sys
from pathlib import Path

# Add the repository root to the import path
sys.path.insert(0, str(Path(__file__).parent.parent))

from planguard.parser import PlanParser
from planguard.validator import PlanValidator


def test_parser():
    """Test the plan parser."""
    print("🧪 Test 1: Plan parser")
    
    # Create a sample plan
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
    """Test the validator."""
    print("🧪 Test 2: Change validator")
    
    tasks = [
        {"id": "1.1", "title": "Задача 1", "done": False, "files": ["file1.py", "file2.py"]},
        {"id": "1.2", "title": "Задача 2", "done": True, "files": ["file3.py"]},
    ]
    
    validator = PlanValidator(tasks)
    
    # Test 1: Valid changes
    issues = validator.validate_changes(["file1.py", "file2.py"])
    assert len(issues) == 0, f"Ожидалось 0 проблем, получено {len(issues)}"
    print("✅ Проверка корректных изменений: ОК")
    
    # Test 2: File not listed in the plan
    issues = validator.validate_changes(["file1.py", "unknown.py"])
    assert len(issues) == 1, f"Ожидалось 1 предупреждение, получено {len(issues)}"
    print("✅ Обнаружение файлов вне плана: ОК")
    
    # Test 3: Change to a completed task file
    issues = validator.validate_changes(["file3.py"])
    assert len(issues) == 1, f"Ожидалось 1 предупреждение о регрессии, получено {len(issues)}"
    print("✅ Обнаружение регрессий: ОК")
    
    print()


def test_can_complete():
    """Test task completion prerequisites."""
    print("🧪 Test 3: Task completion prerequisites")
    
    tasks = [
        {"id": "1.1", "title": "Задача 1", "done": False, "files": ["file1.py", "file2.py"]},
    ]
    
    validator = PlanValidator(tasks)
    
    # All required files are present
    can_complete, reason = validator.can_complete_task("1.1", ["file1.py", "file2.py"])
    assert can_complete == True, f"Ожидалось True, получено {can_complete}: {reason}"
    print("✅ Завершение задачи со всеми файлами: ОК")
    
    # Some required files are missing
    can_complete, reason = validator.can_complete_task("1.1", ["file1.py"])
    assert can_complete == False, f"Ожидалось False, получено {can_complete}"
    print("✅ Блокировка при неполных изменениях: ОК")
    
    print()


def main():
    print("=" * 50)
    print("🛡️  PlanGuard — Quick test")
    print("=" * 50)
    print()
    
    try:
        test_parser()
        test_validator()
        test_can_complete()
        
        print("=" * 50)
        print("🎉 All tests passed! PlanGuard is ready to use.")
        print("=" * 50)
        return 0
    except AssertionError as e:
        print(f"❌ Test failed: {e}")
        return 1
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
