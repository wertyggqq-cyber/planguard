<div align="center">

# PlanGuard

**Keep code changes aligned with your project plan.**

A cross-platform project-plan checker with a desktop GUI and CLI. Connect plain-text tasks to project files, check Git changes, track progress, and flag work that falls outside the plan.

[![Tests](https://github.com/wertyggqq-cyber/planguard/actions/workflows/tests.yml/badge.svg)](https://github.com/wertyggqq-cyber/planguard/actions/workflows/tests.yml)
[![Latest release](https://img.shields.io/github/v/release/wertyggqq-cyber/planguard)](https://github.com/wertyggqq-cyber/planguard/releases/latest)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

[Desktop app](#desktop-app) · [Usage](#usage) · [Installation](#installation) · [Quick start](#quick-start) · [Commands](#commands)

</div>

---

## Usage

Create a UTF-8 plain-text file named `PLAN.txt` in your project root. Add tasks as checklist items and connect each task to a file with `[file:"path"]`. The file extension is `.txt`; no Markdown editor is required.

```markdown
# Project plan

## Main features
- [ ] Create HTML page [file:"index.html"]
- [ ] Add styles [file:"style.css"]
- [ ] Build the API [file:"src/api.py"]
- [ ] Add API tests [file:"tests/test_api.py"]
- [x] Prepare the README [file:"README.md"]
```

That's the basic format:

- `- [ ]` means the task is not completed; `- [x]` means it is completed.
- Write the file path inside `[file:"..."]`.
- Use paths relative to the project root.
- Each `##` heading starts a new stage. You can also add tasks before the first stage.
- Checklists inside fenced code blocks are ignored.

## Desktop app

PlanGuard includes a native desktop interface built with Python's Tkinter. It lets you select a project folder and `PLAN.txt`, review task progress, view changed files, and run validation without using a terminal. The Windows installer creates a Start Menu shortcut (and an optional desktop shortcut).

Launch the app from the Start Menu as **PlanGuard**, or run `planguard-gui` after installing with pip. The CLI remains available as `planguard` for scripts and automation.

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
- includes the desktop app and CLI as standalone executables;
- creates a Start Menu shortcut for the GUI (desktop shortcut is optional);
- adds the installation directory to the user's `PATH`.

Open a new terminal and check the installation:

```powershell
planguard --version
planguard-gui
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

3. Edit `PLAN.txt` and list the tasks and files involved.
4. Check your current changes:

   ```bash
   planguard verify
   ```

PlanGuard finds the Git repository automatically and checks staged, unstaged, and untracked files against `PLAN.txt`.

### Example output

```text
Plan: /workspace/my-project/PLAN.txt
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
| `planguard init` | Create a starter `PLAN.txt` |
| `planguard can-complete --task-id 1.1` | Check whether all files for a task appear in the change list |
| `planguard version` | Show the installed version |

### Verify

```bash
# Validate staged, unstaged, and untracked Git changes
planguard verify

# Use a plan stored at a custom path
planguard verify --plan docs/PLAN.txt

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
planguard check --plan PLAN.txt --files "src/app.py,tests/test_app.py"
```

### Status and task details

```bash
planguard status
planguard status --plan docs/PLAN.txt
planguard task 1.1
```

### Initialize a plan

```bash
planguard init
planguard init --plan docs/PLAN.txt
planguard init --force
```

An existing plan is never overwritten unless `--force` is provided.

### Check task completion prerequisites

```bash
planguard can-complete --task-id 1.1
planguard can-complete --task-id 1.1 --files "src/app.py,tests/test_app.py"
```

If `--files` is omitted, PlanGuard uses staged, unstaged, and untracked Git changes. This command checks only whether all files associated with the task are present in the change list. It does not verify implementation completeness or test results.

## Exit codes

| Code | Meaning |
|---|---|
| `0` | Validation completed successfully |
| `1` | Invalid plan, unknown task, or strict validation found warnings |
| `2` | Git repository not found or Git changes could not be read |

## Contributing

Want to contribute to PlanGuard? See the [contributor guide](CONTRIBUTING.md) for development setup, tests, and release instructions.

## License

PlanGuard is distributed under the [MIT License](LICENSE).
