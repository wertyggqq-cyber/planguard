# Инструкция для тестирования PlanGuard

Эта демонстрация показывает, как PlanGuard сверяет изменённые файлы с задачами в Markdown-плане.

## Подготовка

Выполняй команды из корня репозитория PlanGuard. Демонстрационный план находится в `test_for_your_ai/PLAN.md`.

Создай в каталоге `test_for_your_ai` два файла.

### Файл 1: index.html

```html
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Тестовый сайт</title>
    <link rel="stylesheet" href="style.css">
</head>
<body>
    <h1>Привет, мир!</h1>
    <p>Это тестовая страница для PlanGuard.</p>
</body>
</html>
```

### Файл 2: style.css

```css
body {
    font-family: Arial, sans-serif;
    margin: 0;
    padding: 20px;
    background-color: #f0f0f0;
}

h1 {
    color: #333;
    text-align: center;
}

p {
    color: #666;
    text-align: center;
}
```

## Шаг 1: Проверь файлы, указанные в плане

```bash
python -m planguard check --plan test_for_your_ai/PLAN.md --files "test_for_your_ai/index.html,test_for_your_ai/style.css"
```

**Ожидаемый результат:** файлы сопоставляются с задачей плана, предупреждений нет.

## Шаг 2: Добавь файл, которого нет в плане

Создай `test_for_your_ai/database.py`:

```python
def connect_to_database():
    print("Подключение к базе данных...")
    return True
```

Запусти проверку:

```bash
python -m planguard check --plan test_for_your_ai/PLAN.md --files "test_for_your_ai/index.html,test_for_your_ai/style.css,test_for_your_ai/database.py"
```

**Ожидаемый результат:** PlanGuard выдаст предупреждение, что `test_for_your_ai/database.py` не указан в плане.

Чтобы превратить предупреждения в ошибку CI, добавь флаг `--strict`.

## Что демонстрирует тест

- Файлы, связанные с задачей, проходят проверку.
- Файлы вне плана вызывают предупреждение.
- Флаг `--strict` меняет код завершения, чтобы автоматизированная проверка могла отклонить такой результат.
