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

PlanGuard не требует сторонних зависимостей во время выполнения:

```bash
# Посмотреть статус плана
python -m planguard status --plan examples/PLAN.md

# Проверить изменения
python -m planguard check --plan examples/PLAN.md --files "index.html,style.css"

# Проверить, можно ли завершить задачу
python -m planguard can-complete --plan examples/PLAN.md --task-id 1.1 --files "index.html"
```

### 3. Установка как пакет

```bash
python -m pip install -e .
planguard status --plan examples/PLAN.md
```

### 4. Разработка и тесты

Для запуска тестов установи дополнительную зависимость:

```bash
python -m pip install -e ".[test]"
python -m pytest -q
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

- Используй чекбоксы `- [ ]` (открыто) и `- [x]` (выполнено). Также поддерживаются маркеры `*` и `+`.
- Добавляй `[files: ...]` в задачу, чтобы связать её с файлами.
- Группируй задачи по этапам через заголовки `##`.
- Задачи до первого заголовка `##` попадают в неявный этап «Без этапа».
- Чеклисты внутри fenced code blocks не считаются задачами.

## 🧪 Примеры использования

### Проверка изменений

```bash
# Всё ок - файлы соответствуют задаче
python -m planguard check --plan PLAN.md --files "index.html,style.css"
# ✅ Все изменения соответствуют плану!

# Предупреждение - файл вне плана
python -m planguard check --plan PLAN.md --files "index.html,database.py"
# ⚠️  Предупреждение: Файл 'database.py' не указан ни в одной задаче плана

# Предупреждение - файл связан только с выполненными задачами
python -m planguard check --plan PLAN.md --files "contacts.html"
# ⚠️  Предупреждение: Файл 'contacts.html' относится к выполненной задаче #2.1
```

### Статус плана

```bash
python -m planguard status --plan PLAN.md
```

Пример вывода:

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
# ✅ Задачу #1.1 можно завершить: Все файлы задачи присутствуют в списке изменений
```

**Важно:** `can-complete` проверяет только то, что все файлы, связанные с задачей, присутствуют в переданном списке изменений. Он не проверяет содержимое кода, полноту реализации или прохождение тестов.

## 🔧 Команды

| Команда | Описание |
|---------|----------|
| `status` | Показать статус всех задач плана |
| `check` | Проверить изменения на соответствие плану |
| `can-complete` | Проверить наличие связанных файлов в списке изменений |

### Опции `check`

- `--plan` — путь к файлу плана (обязательно)
- `--files` — список изменённых файлов через запятую (обязательно)
- `--skip-unrelated` — не проверять файлы вне плана
- `--skip-regression` — не проверять регрессии

## 🤖 Интеграция с AI-агентами

PlanGuard можно использовать как "стража" для AI-агентов:

1. **Cursor / Cline / Copilot**: запускай `planguard check` перед коммитом.
2. **GitHub Actions**: используй CLI в CI/CD.
3. **Pre-commit hook**: автоматическая проверка при каждом коммите.

### Пример pre-commit hook

Создай файл `.git/hooks/pre-commit`:

```bash
#!/bin/bash
CHANGED_FILES=$(git diff --cached --name-only | tr '\\n' ',')
python -m planguard check --plan PLAN.md --files "$CHANGED_FILES"
```

## 📦 Структура проекта

```
planguard/
├── planguard/
│   ├── __init__.py
│   ├── __main__.py
│   ├── parser.py
│   ├── validator.py
│   └── cli.py
├── tests/
│   ├── test_parser.py
│   └── test_validator.py
├── examples/
│   └── PLAN.md
├── .github/
│   └── workflows/
│       └── tests.yml
├── pyproject.toml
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
