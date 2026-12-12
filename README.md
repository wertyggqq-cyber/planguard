# PlanGuard

**CLI-инструмент для проверки изменений проекта на соответствие плану разработки.**

PlanGuard связывает задачи из Markdown-плана с файлами проекта, проверяет Git-изменения, показывает прогресс и предупреждает о файлах вне плана или изменениях в файлах завершённых задач.

## Возможности

- Автоматически находит Git-репозиторий и изменённые файлы.
- Поддерживает проверку всех файлов текущей папки без Git через `planguard verify -nogit`.
- Учитывает staged, unstaged и untracked файлы.
- Проверяет изменения по связям файлов с задачами в PLAN.md.
- Показывает общий статус и подробности задач.
- Поддерживает JSON-вывод результатов для скриптов и AI-агентов.
- Создаёт шаблон плана.
- Работает в Windows, Linux и macOS.

## Установка

Требуется Python 3.10+ и Git.

### Windows (установщик)

Скачай **PlanGuard-Setup.exe** из [GitHub Releases](https://github.com/wertyggqq-cyber/planguard/releases/latest) и запусти его. Установщик:

- устанавливает PlanGuard в профиль текущего пользователя;
- добавляет команду `planguard` в пользовательский PATH;
- включает Python в сам исполняемый файл — отдельно устанавливать Python не нужно.

Для команд проверки Git-изменений нужен установленный **Git for Windows**.

После установки открой новый терминал:

```powershell
planguard -help
```

### Windows (PowerShell, альтернативный способ)

Если удобнее установить через PowerShell, выполни:

```powershell
irm https://github.com/wertyggqq-cyber/planguard/releases/latest/download/install.ps1 | iex
```

Этот вариант использует установленный в системе Python 3.10+ и Git.

### Linux

```bash
curl -fsSL https://github.com/wertyggqq-cyber/planguard/releases/latest/download/install.sh | bash
```

### macOS

```bash
curl -fsSL https://github.com/wertyggqq-cyber/planguard/releases/latest/download/install.sh | bash
```

Установщик Linux/macOS создаёт отдельное окружение в `~/.local/share/planguard`, устанавливает wheel из последнего GitHub Release, добавляет команду в `~/.local/bin` и обновляет профиль shell при необходимости. Открой новый терминал после установки.

### Установка вручную

Из клонированного репозитория:

```bash
python -m pip install .
```

Или непосредственно из GitHub:

```bash
python -m pip install git+https://github.com/wertyggqq-cyber/planguard.git
```

Для разработки и запуска тестов:

```bash
python -m pip install -e ".[test]"
python -m pytest -q
```

## Публикация релизов

При отправке тега, совпадающего с версией в `pyproject.toml` (например, `v0.2.0` для текущей версии), GitHub Actions запускает тесты, собирает Python wheel и Windows-установщик `PlanGuard-Setup.exe`, затем создаёт GitHub Release с четырьмя assets: `PlanGuard-Setup.exe`, `install.ps1`, `install.sh` и `planguard-package.zip`. Windows-установщик собирается из standalone EXE с включённым Python и добавляет каталог установки в пользовательский PATH. Для проверки Git-изменений всё ещё нужен Git. Скрипты установщиков хранятся в репозитории как исходники, а пользователи скачивают опубликованные версии из Releases. Перед каждым новым релизом обнови версию одновременно в `pyproject.toml` и `planguard/__init__.py`.

Пример:

```bash
git tag v0.2.0
git push origin v0.2.0
```

## Быстрый старт

Перейди в корень своего Git-проекта и создай план:

```bash
planguard -init
```

Отредактируй PLAN.md: добавь реальные задачи и файлы, которые они затрагивают. Затем запускай автоматическую проверку:

```bash
planguard -verify
```

PlanGuard сам определит корень Git-репозитория и проверит staged, unstaged и untracked изменения относительно HEAD.

## Команды

Команды доступны как в привычном формате с именем, так и в коротком формате с одним дефисом. Например, `planguard verify` и `planguard -verify` выполняют одно и то же.

| Команда | Назначение |
|---|---|
| `planguard -help` или `planguard --help` | Список команд и подсказки |
| `planguard -verify` | Автоматическая проверка Git-изменений |
| `planguard verify --json` | Результат проверки в JSON |
| `planguard verify -nogit` | Проверить все файлы папки без Git |
| `planguard -status` | Прогресс и список задач |
| `planguard -task 1.1` | Подробности конкретной задачи |
| `planguard -check` | Проверка файлов из Git diff или заданного списка |
| `planguard -init` | Создать шаблон PLAN.md |
| `planguard -can-complete` | Проверить наличие файлов для завершения задачи |
| `planguard -version` | Показать версию |

### verify

```bash
planguard -verify
planguard verify --plan docs/PLAN.md
planguard verify --strict
planguard verify --json
planguard verify -nogit
```

Флаг `-nogit` отключает поиск Git-репозитория и проверяет все файлы текущей папки, кроме `PLAN.md`, служебных каталогов и кэшей. В этом режиме PlanGuard не может определить реальные изменённые файлы, поэтому проверяет весь найденный набор. По умолчанию предупреждения выводятся, но команда завершается с кодом `0`. Флаг `--strict` возвращает ненулевой код при наличии предупреждений. Это позволяет CI отклонить проверку, но само по себе не блокирует изменение файлов. Флаг `--json` выводит структурированный результат без текстового форматирования.

### check

Автоматически получает изменённые файлы из Git, если `--files` не передан:

```bash
planguard -check
planguard check --plan PLAN.md --files "src/app.py,tests/test_app.py"
```

### status и task

```bash
planguard -status
planguard status --plan docs/PLAN.md
planguard -task 1.1
```

### init

Создаёт PLAN.md и не перезаписывает существующий файл без явного подтверждения через флаг:

```bash
planguard -init
planguard init --plan docs/PLAN.md
planguard init --force
```

### can-complete

```bash
planguard can-complete --task-id 1.1
planguard can-complete --task-id 1.1 --files "src/app.py,tests/test_app.py"
```

Если `--files` не указан, PlanGuard автоматически получает изменения из Git (staged, unstaged и untracked). Команда проверяет только наличие связанных с задачей файлов в списке изменений. Она не анализирует содержимое кода и не подтверждает прохождение тестов.

## Формат PLAN.md

```markdown
# План разработки

## Этап 1: Основные функции
- [ ] Создать API [files: src/api.py]
- [ ] Добавить тесты [files: tests/test_api.py]

## Этап 2: Документация
- [x] Подготовить README [files: README.md]
```

Правила:

- Используй чекбоксы `- [ ]` и `- [x]`. Также поддерживаются маркеры `*` и `+`.
- Указывай связанные файлы через `[files: path/to/file]`.
- Пути указывай относительно корня проекта; PlanGuard нормализует `\` и `/`, но сохраняет регистр имён.
- Заголовки второго уровня `##` обозначают этапы.
- Задачи до первого этапа попадают в неявный этап «Без этапа».
- Чеклисты внутри fenced code blocks не считаются задачами.

## Коды завершения

- `0` — проверка выполнена успешно.
- `1` — ошибка плана, неизвестная задача или строгая проверка с предупреждениями.
- `2` — Git-репозиторий не найден или не удалось прочитать Git-изменения.

## Разработка

```bash
python -m pip install -e ".[test]"
python -m pytest -q
```

CI проверяет Python 3.10–3.13 на Ubuntu, Windows и macOS, а также собирает wheel-пакет.

## License

MIT. Полный текст лицензии находится в файле `LICENSE`.
