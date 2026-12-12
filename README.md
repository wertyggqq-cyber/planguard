# PlanGuard 🛡️

**Умный валидатор планов разработки для AI-агентов и команд.**

PlanGuard проверяет, что изменения кода соответствуют вашему плану. Он не дает агенту (или разработчику) лезть не в те файлы, забывать задачи или ломать уже сделанное.

## 🎯 Что умеет

- ✅ Читает планы в формате Markdown (чеклисты GitHub Issues)
- ✅ Проверяет изменения файлов на соответствие задачам
- ✅ Предупреждает о "левых" файлах вне плана
- ✅ Detects регрессии в выполненных задачах
- ✅ Показывает статус выполнения плана
- ✅ Проверяет, можно ли завершить задачу

## 🚀 Быстрый старт

### 1. Клонируй репозиторий

```bash
git clone https://github.com/wertyggqq-cyber/planguard.git
cd planguard
```

### 2. Запуск без установки

PlanGuard работает на чистом Python — никаких зависимостей!

```bash
# Посмотреть статус плана
python -m planguard status --plan examples/PLAN.md

# Проверить изменения
python -m planguard check --plan examples/PLAN.md --files "index.html,style.css"

# Проверить, можно ли завершить задачу
python -m planguard can-complete --plan examples/PLAN.md --task-id 1.1 --files "index.html"
```

### 3. (Опционально) Установить как пакет

```bash
pip install -e .
planguard status --plan examples/PLAN.md
```

## 📝 Формат плана

Создай файл `PLAN.md` в корне проекта:

```markdown
# План разработки

## Этап 1: Главная страница
- [ ] Создать index.html [files: index.html]
- [ ] Добавить стили [files: style.css]

## Этап 2: Контакты
- [x] Создать contacts.html [files: contacts.html]
- [ ] Добавить форму [files: contacts.html, form.js]
```

**Правила:**
- Используй чекбоксы `- [ ]` (открыто) и `- [x]` (выполнено)
- Добавляй `[files: ...]` в конце задачи, чтобы привязать файлы
- Группируй задачи по этапам через заголовки `##`

## 🧪 Примеры использования

### Проверка изменений

```bash
# Всё ок - файлы соответствуют задаче
python -m planguard check --plan PLAN.md --files "index.html,style.css"
# ✅ Все изменения соответствуют плану!

# Предупреждение - файл вне плана
python -m planguard check --plan PLAN.md --files "index.html,database.py"
# ⚠️  Предупреждение: Файл 'database.py' не указан ни в одной задаче плана

# Ошибка - регрессия в выполненной задаче
python -m planguard check --plan PLAN.md --files "contacts.html"
# ⚠️  Предупреждение: Файл 'contacts.html' относится к выполненной задаче #2.1
```

### Статус плана

```bash
python -m planguard status --plan PLAN.md
```

Вывод:
```
📊 Статус плана: 1/6

⬜ #1.1 Создать index.html [index.html]
⬜ #1.2 Добавить стили [style.css]
✅ #2.1 Создать contacts.html [contacts.html]
⬜ #2.2 Добавить форму [contacts.html, form.js]
⬜ #3.1 Написать тесты для главной [tests/test_main.py]
⬜ #3.2 Написать тесты для формы [tests/test_form.py]
```

### Проверка завершения задачи

```bash
python -m planguard can-complete --plan PLAN.md --task-id 1.1 --files "index.html"
# ✅ Задачу #1.1 можно завершить: Все файлы задачи изменены
```

## 🔧 Команды

| Команда | Описание |
|---------|----------|
| `status` | Показать статус всех задач плана |
| `check` | Проверить изменения на соответствие плану |
| `can-complete` | Проверить, можно ли завершить задачу |

### Опции `check`

- `--plan` — путь к файлу плана (обязательно)
- `--files` — список измененных файлов через запятую (обязательно)
- `--skip-unrelated` — не проверять файлы вне плана
- `--skip-regression` — не проверять регрессии

## 🤖 Интеграция с AI-агентами

PlanGuard можно использовать как "стража" для AI-агентов:

1. **Cursor / Cline / Copilot**: Запускай `planguard check` перед коммитом
2. **GitHub Actions**: Добавь шаг проверки в CI/CD (скоро будет готовый action)
3. **Pre-commit hook**: Автоматическая проверка при каждом коммите

### Пример pre-commit hook

Создай `.git/hooks/pre-commit`:

```bash
#!/bin/bash
CHANGED_FILES=$(git diff --cached --name-only | tr '\n' ',')
python -m planguard check --plan PLAN.md --files "$CHANGED_FILES"
```

## 📦 Структура проекта

```
planguard/
├── planguard/
│   ├── __init__.py
│   ├── __main__.py      # Точка входа
│   ├── parser.py        # Парсер Markdown-планов
│   ├── validator.py     # Логика проверки
│   └── cli.py           # CLI интерфейс
├── tests/
│   └── test_parser.py   # Тесты парсера
├── examples/
│   └── PLAN.md          # Пример плана
└── README.md
```

## 🗺️ Roadmap

- [ ] GitHub Action для автоматической проверки PR
- [ ] Поддержка нескольких языков (не только Python)
- [ ] Интеграция с GitHub API через MCP
- [ ] Web UI для визуализации плана
- [ ] Поддержка кастомных правил валидации

## 🤝 Contributing

Pull requests приветствуются! Для крупных изменений сначала открой issue.

## 📄 License

MIT

---

**Сделано с помощью AI-агента Qwen + GitHub MCP** 🤖
