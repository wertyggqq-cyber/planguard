# PlanGuard

Keep code changes aligned with your project plan.

A cross-platform project-plan checker with a desktop GUI and CLI. Connect plain-text tasks to project files, check Git changes, track progress, and flag work that falls outside the plan. Works for both human developers and AI coding agents.

[![Tests](https://github.com/wertyggqq-cyber/planguard/actions/workflows/tests.yml/badge.svg)](https://github.com/wertyggqq-cyber/planguard/actions)
[![Latest release](https://img.shields.io/github/v/release/wertyggqq-cyber/planguard)](https://github.com/wertyggqq-cyber/planguard/releases/latest)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

![PlanGuard desktop app](1planguard.jpg)

[Desktop app](#desktop-app) · [Why PlanGuard?](#why-planguard) · [Installation](#installation) · [Quick start](#quick-start) · [PLAN.txt format](#plantxt-format) · [Commands](#commands)

## Why PlanGuard?

AI coding agents and developers can make changes that drift away from the original implementation plan. PlanGuard adds a simple, file-aware validation step:

- **Plan-aware checks** — map each task to the files it is expected to touch.
- **Git integration** — detect staged, unstaged, and untracked files automatically.
- **No-Git mode** — scan the current directory when working outside a Git repository.
- **Regression warnings** — flag changes to files that belong only to completed tasks.
- **Progress tracking** — see completed and remaining tasks at a glance.
- **Automation-friendly output** — use JSON output and strict mode in scripts and CI.
- **Cross-platform** — works on Windows, Linux, and macOS.

> **Scope note:** PlanGuard is a **file-level** tracker. It checks file-to-task relationships and flags drift. It does **not** inspect code quality, prove that a task is fully implemented, or run your test suite.

## How it works

```text
         PLAN.txt
            │
            ▼
  Tasks mapped to files
            │
            ▼
   Changed files detected
    ┌───────┴────────┐
    │                │
 Git mode         No-Git mode
staged / unstaged  directory scan
/ untracked             │
    └───────┬────────┘
            ▼
   PlanGuard validation
            │
   ┌────────┼─────────┐
   ▼        ▼         ▼
In-plan   Unplanned  Completed-task
change     file       change
   │        │         │
   ▼        ▼         ▼
  OK      Warning   Warning
```

## Installation

**Requirements:** Python 3.10+ (CLI), Git (optional, for Git mode).

### Desktop app

Download the latest build for your platform from the [Releases](https://github.com/wertyggqq-cyber/planguard/releases/latest) page:

- Windows (`.exe` / installer)
- Linux (`.AppImage` / `.deb`)
- macOS (`.dmg`)

The desktop app bundles its own Python sidecar — no separate Python installation is required.

### CLI from source

```bash
git clone https://github.com/wertyggqq-cyber/planguard.git
cd planguard
pip install -e .
```

Verify the installation:

```bash
planguard --version
```

## Quick start

1. **Create a plan** in the root of your project:

   ```bash
   planguard init
   ```

   This generates a starter `PLAN.txt`. Edit it to describe your tasks and the files each task is expected to touch.

2. **Run a check**:

   ```bash
   planguard check
   ```

3. **Review the output**:

   ```text
   ✔ In-plan change      src/auth.py        (Task: Add authentication)
   ⚠ Unplanned file      src/experiment.py  (not mapped to any task)
   ⚠ Regression          src/legacy.py      (Task: Remove legacy API — done)
   ```

4. **Use it in automation**:

   ```bash
   planguard check --json --strict
   ```

## PLAN.txt format

`PLAN.txt` is a plain-text file that maps tasks to the files they are expected to touch. Tasks are declared with `## Task:` headers, followed by a `status` and a `files` list.

```text
# Project plan

## Task: Add authentication
status: done
files:
  - src/auth.py
  - src/models/user.py

## Task: Build dashboard
status: in-progress
files:
  - src/dashboard.py
  - src/templates/dashboard.html

## Task: Remove legacy API
status: done
files:
  - src/legacy.py
```

**Fields**

| Field    | Required | Description                                              |
| -------- | -------- | -------------------------------------------------------- |
| `## Task: <name>` | yes | Task title. Used in reports and warnings.        |
| `status` | yes      | One of `todo`, `in-progress`, `done`.                    |
| `files`  | yes      | List of file paths (relative to the project root).       |

**Validation rules**

- A changed file mapped to a `todo` or `in-progress` task → **OK**.
- A changed file not mapped to any task → **Unplanned file** warning.
- A changed file mapped only to a `done` task → **Regression** warning.

## Commands

| Command                          | Description                                              |
| -------------------------------- | -------------------------------------------------------- |
| `planguard init`                 | Create a starter `PLAN.txt` in the current directory.    |
| `planguard check`                | Validate changed files against the plan (Git mode).      |
| `planguard check --no-git`       | Scan the current directory instead of using Git.         |
| `planguard check --json`         | Print the report as JSON.                                |
| `planguard check --strict`       | Exit with a non-zero code on any warning.                |
| `planguard tasks`                | List tasks and their statuses.                           |
| `planguard --version`            | Print the installed version.                             |

**Exit codes**

| Code | Meaning                                      |
| ---- | -------------------------------------------- |
| `0`  | No warnings (or warnings without `--strict`).|
| `1`  | Warnings found in `--strict` mode.           |
| `2`  | Error (invalid `PLAN.txt`, missing file, etc.)|

## Desktop app

The desktop app is an Electron shell around the same Python engine used by the CLI.

- **Local only** — no network ports are opened, no telemetry is sent.
- **Isolated renderer** — `contextIsolation` and `sandbox` are enabled; the renderer has no direct Node.js access.
- **Bundled sidecar** — the Python engine ships with the app, so no separate install is needed.
- **Same rules as CLI** — the GUI and CLI share the same validation logic and `PLAN.txt` format.

To build the desktop app from source, see [`desktop/README.md`](desktop/README.md).

## Use in CI

```yaml
- name: PlanGuard check
  run: planguard check --strict --json > planguard-report.json
```

PlanGuard exits with code `1` when `--strict` is set and any warning is found, which makes it easy to gate a pipeline.

## Contributing

Issues and pull requests are welcome. Please open an issue first to discuss larger changes.

1. Fork the repository.
2. Create a feature branch: `git checkout -b feature/my-change`.
3. Run the test suite locally.
4. Open a pull request with a clear description of the change.

## License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

Copyright (c) 2026 PlanGuard contributors
