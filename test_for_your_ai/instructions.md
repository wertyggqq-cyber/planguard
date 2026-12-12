# Инструкция для тестирования PlanGuard

Привет! Этот файл содержит пошаговую инструкцию для тестирования PlanGuard — инструмента, который проверяет, соответствует ли код плану разработки.

## Что мы будем делать

1. Создадим тестовые файлы по плану
2. Запустим проверку PlanGuard (должна пройти успешно)
3. Создадим файл, которого нет в плане
4. Запустим проверку снова (должна выдать предупреждение)

## Шаг 1: Создай файлы по плану

Создай в этой папке два файла:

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

## Шаг 2: Запусти первую проверку

Открой терминал в этой папке и выполни:

```powershell
cd ..
python -m planguard check --plan examples/PLAN.md --files "test_for_your_ai/index.html,test_for_your_ai/style.css"
```

**Ожидаемый результат:** PlanGuard должен сказать, что всё ок — файлы соответствуют плану.

## Шаг 3: Создай "ошибочный" файл

Создай файл database.py (его нет в плане):

```python
# Этот файл не должен был быть создан!
# PlanGuard должен это заметить.

def connect_to_database():
    print("Подключение к базе данных...")
    return True
```

## Шаг 4: Запусти вторую проверку

Выполни в терминале:

```powershell
python -m planguard check --plan examples/PLAN.md --files "test_for_your_ai/index.html,test_for_your_ai/style.css,test_for_your_ai/database.py"
```

**Ожидаемый результат:** PlanGuard должен выдать предупреждение, что database.py не указан в плане!

## Шаг 5: Покажи результаты

Скопируй вывод обеих проверок и покажи разработчику.

---

## Что это демонстрирует?

✅ **Шаг 2** показывает, что PlanGuard пропускает правильные изменения
⚠️ **Шаг 4** показывает, что PlanGuard блокирует изменения вне плана

Это и есть суть PlanGuard — контроль над AI-агентами и разработчиками, чтобы они следовали плану!
