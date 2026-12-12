<div align="center">

# PlanGuard

**Keep code changes aligned with your project plan.**

A lightweight CLI that connects Markdown tasks to project files, checks Git changes, tracks progress, and flags work that falls outside the plan.

[![Tests](https://github.com/wertyggqq-cyber/planguard/actions/workflows/tests.yml/badge.svg)](https://github.com/wertyggqq-cyber/planguard/actions/workflows/tests.yml)
[![Latest release](https://img.shields.io/github/v/release/wertyggqq-cyber/planguard)](https://github.com/wertyggqq-cyber/planguard/releases/latest)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

[Installation](#installation) · [Quick start](#quick-start) · [Commands](#commands) · [Plan format](#planmd-format)

</div>

---

## Why PlanGuard?

AI coding agents and developers can make changes that drift away from the original implementation plan. PlanGuard adds a simple, file-aware validation step:

- **Plan-aware checks** — map each task to the files it is expected to touch.
- **Git integration** — detect staged, unstaged, and untracked files automatically.
- **No-Git mode** — scan the current directory when working outside a Git repository.
- **Regression warnings** — flag changes to files that belong only to completed tasks.
- **Progress tracking** — see completed and remaining tasks at a glance.
- **Automation-friendly output** — use JSON output and strict mode in scripts and CI.
- **Cross-platform** — works on Windows, Linux, and macOS.

## How it works

```text
             PLAN.md
                │
                ▼
      Tasks mapped to files
                │
                ▼
       Changed files detected
        ┌───────┴────────┐
        │                │
     Git mode         No-Git mode
   staged / unstaged   directory scan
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

PlanGuard checks file-to-task relationships. It does **not** inspect code quality, prove that a task is fully implemented, or run your test suite.

## Installation

The latest stable release is available on [GitHub Releases](https://github.com/wertyggqq-cyber/planguard/releases/latest).

### Windows — recommended

Download **PlanGuard-Setup.exe** from [the latest release](https://github.com/wertyggqq-cyber/planguard/releases/latest) and run it.

The installer:

- installs PlanGuard for the current Windows user;
- includes Python in the standalone executable;
- adds the installation directory to the user's `PATH`.

Open a new terminal and check the installation:

```powershell
planguard --version
planguard --help
```

Git for Windows is required for commands that inspect Git changes. The `verify -nogit` mode scans files without invoking Git.

### Windows — PowerShell

Alternatively, run:

```powershell
irm https://github.com/wertyggqq-cyber/planguard/releases/latest/download/install.ps1 | iex
```

This installer uses Python 3.10+ already installed on your system and requires Git.

### Linux

```bash
curl -fsSL https://github.com/wertyggqq-cyber/planguard/releases/latest/download/install.sh | bash
```

### macOS

```bash
curl -fsSL https://github.com/wertyggqq-cyber/planguard/releases/latest/download/install.sh | bash
```

The Linux/macOS installer creates an isolated environment under `~/.local/share/planguard`, installs the wheel from the latest release, and adds the `planguard` command to `~/.local/bin`. It requires Python 3.10+ and Git. Open a new terminal after installation.

### Install with pip

From a local clone:

```bash
python -m pip install .
```

Directly from GitHub:

```bash
python -m pip install git+https://github.com/wertyggqq-cyber/planguard.git
```

## Quick start

1. Open the root directory of your project.
2. Create a starter plan:

   ```bash
   planguard init
   ```

3. Edit `PLAN.md` and list the tasks and files involved.
4. Check your current changes:

   ```bash
   planguard verify
   ```

PlanGuard finds the Git repository automatically and checks staged, unstaged, and untracked files against `PLAN.md`.

### Example output

```text
Plan: /workspace/my-project/PLAN.md
Progress: 3/5 tasks (2 open)
Changed files: 2
  - src/api.py
  - tests/test_api.py

OK: all changes match the plan.
```

## Commands

Commands are available in both named form (for example, `planguard verify`) and legacy single-dash form (for example, `planguard -verify`).

| Command | Description |
|---|---|
| `planguard --help` | Show available commands and options |
| `planguard verify` | Validate changed Git files |
| `planguard verify --json` | Print validation results as JSON |
| `planguard verify --strict` | Return a non-zero exit code when warnings are found |
| `planguard verify -nogit` | Scan files in the current directory without Git |
| `planguard status` | Show plan progress and task list |
| `planguard task 1.1` | Show details for a task |
| `planguard check` | Validate Git changes or an explicit file list |
| `planguard init` | Create a starter `PLAN.md` |
| `planguard can-complete --task-id 1.1` | Check whether all files for a task appear in the change list |
| `planguard version` | Show the installed version |

### Verify

```bash
# Validate staged, unstaged, and untracked Git changes
planguard verify

# Use a plan stored at a custom path
planguard verify --plan docs/PLAN.md

# Treat warnings as a failing result
planguard verify --strict

# Produce machine-readable output
planguard verify --json

# Scan the current directory without Git
planguard verify -nogit
```

The `-nogit` option skips Git discovery and scans files under the current directory. It excludes the selected plan file, common virtual environments, caches, build directories, `node_modules`, and Python bytecode. Because no diff is available in this mode, every discovered file is checked.

Warnings do not fail the command by default. Add `--strict` to return exit code `1` when warnings are present.

### Check

When `--files` is omitted, `check` reads the changed-file list from Git:

```bash
planguard check
planguard check --plan PLAN.md --files "src/app.py,tests/test_app.py"
```

### Status and task details

```bash
planguard status
planguard status --plan docs/PLAN.md
planguard task 1.1
```

### Initialize a plan

```bash
planguard init
planguard init --plan docs/PLAN.md
planguard init --force
```

An existing plan is never overwritten unless `--force` is provided.

### Check task completion prerequisites

```bash
planguard can-complete --task-id 1.1
planguard can-complete --task-id 1.1 --files "src/app.py,tests/test_app.py"
```

If `--files` is omitted, PlanGuard uses staged, unstaged, and untracked Git changes. This command checks only whether all files associated with the task are present in the change list. It does not verify implementation completeness or test results.

## PLAN.md format

Use Markdown headings for stages and checklist items for tasks. Associate files with a task using the `[files: ...]` tag.

```markdown
# Project implementation plan

## Stage 1: Core features
- [ ] Create the API [files: src/api.py]
- [ ] Add API tests [files: tests/test_api.py]

## Stage 2: Documentation
- [x] Write the README [files: README.md]
```

### Formatting rules

- Use `- [ ]` for open tasks and `- [x]` for completed tasks. The `*` and `+` list markers are also supported.
- Add related paths with `[files: path/to/file]`. The singular form `[file: ...]` is supported too.
- Paths are relative to the project root. Both `\\` and `/` separators are normalized; filename case is preserved.
- Second-level headings (`##`) start a new stage.
- Tasks before the first stage heading are placed in an implicit stage.
- Checklists inside fenced code blocks are ignored.

## Exit codes

| Code | Meaning |
|---|---|
| `0` | Validation completed successfully |
| `1` | Invalid plan, unknown task, or strict validation found warnings |
| `2` | Git repository not found or Git changes could not be read |

## Development

Clone the repository and install the development dependencies:

```bash
python -m pip install -e ".[test]"
python -m pytest -q
```

The CI workflow runs the test suite on Python 3.10–3.13 across Ubuntu, Windows, and macOS. It also builds the Python wheel and smoke-tests the Windows installer.

## Releases

A release is built when a tag matching the version in `pyproject.toml` is pushed (for example, `v0.2.1`). Keep the version in `pyproject.toml` and `planguard/__init__.py` in sync.

```bash
git tag v0.2.1
git push origin v0.2.1
```

GitHub Actions runs the tests, builds the wheel and Windows setup installer, and publishes these release assets:

- `PlanGuard-Setup.exe`
- `planguard-package.zip`
- `install.ps1`
- `install.sh`

## License

PlanGuard is distributed under the [MIT License](LICENSE).
