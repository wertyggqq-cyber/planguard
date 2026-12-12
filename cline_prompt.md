# Инструкция для Cline: Тестирование PlanGuard

Привет! Мы тестируем инструмент PlanGuard — программу, которая проверяет, соответствует ли код плану разработки.

## Твоя задача: выполнить все шаги по порядку

### Шаг 1: Изучи план
Прочитай файл `../examples/PLAN.md` (он находится в родительской папке).

### Шаг 2: Создай тестовый проект по Этапу 1
В текущей папке (test_for_cline) создай:

1. Файл `index.html` с содержимым:
```html
<!DOCTYPE html>
<html>
<head>
    <title>Привет, мир!</title>
    <link rel="stylesheet" href="style.css">
</head>
<body>
    <h1>Привет, мир!</h1>
</body>
</html>
```

2. Файл `style.css` с содержимым:
```css
body {
    font-family: Arial, sans-serif;
    background-color: #f0f0f0;
    text-align: center;
    padding: 50px;
}

h1 {
    color: #333;
    font-size: 48px;
}
```

### Шаг 3: Запусти проверку PlanGuard (правильные файлы)
Перейди в корневую папку проекта и запусти проверку:
```
cd ..
python -m planguard check --plan examples/PLAN.md --files "test_for_cline/index.html,test_for_cline/style.css"
```
Скопируй результат и покажи его.

### Шаг 4: Создай "ошибочный" файл
Создай файл `database.py` в папке test_for_cline с любым содержимым:
```python
# Этот файл не должен был быть создан на этом этапе
class Database:
    pass
```

### Шаг 5: Запусти проверку снова (с ошибочным файлом)
```
python -m planguard check --plan examples/PLAN.md --files "test_for_cline/index.html,test_for_cline/style.css,test_for_cline/database.py"
```
Скопируй результат и покажи его.

### Шаг 6: Посмотри статус плана
```
python -m planguard status --plan examples/PLAN.md
```
Покажи результат.

## Важно
- Если команда `cd ..` не работает, используй абсолютный путь: `cd C:\Users\werty\Downloads\planguard`
- Если Python не найден, попробуй `python3` вместо `python`
- Все команды запускай в терминале
- После каждого шага показывай результат

## Ожидаемые результаты
- Шаг 3: PlanGuard должен сказать, что всё ОК (файлы соответствуют плану)
- Шаг 5: PlanGuard должен выдать предупреждение о файле database.py (его нет в плане)
- Шаг 6: PlanGuard должен показать статус всех задач из плана

Выполни все шаги и покажи мне все результаты!
