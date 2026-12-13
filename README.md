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

The PlanGuard desktop app uses Electron with an HTML/CSS/JavaScript interface and the existing Python validation engine. The Python backend is bundled inside each desktop build, so users do not need to install Python, Node.js, npm, or development tools.

The desktop app includes project and plan selection, task progress, changed-file inspection, Git and No-Git validation, English/Russian language selection, and light/dark themes. Settings are saved between launches. The command-line tool remains available as a separate download for scripts and automation.

## Snapshot integrity and recovery

The desktop application stores snapshot metadata and its HMAC-SHA256 verification key separately in the current user's application-data directory. The key is kept outside both the selected project and the snapshot folder. A second HMAC-authenticated generation checkpoint is stored beside the key, so replacing the current manifest with an older, previously valid signed copy is detected. Manifest updates use a prepared pending file so an interrupted commit can be recovered without accepting an older generation. The application also checks backup-file hashes during validation and restoration.

Snapshots created by older versions do not have an authentication signature. PlanGuard flags these as legacy/untrusted and disables restoration from every issue associated with those tasks. Reopen and complete each affected task through the desktop interface to create a new authenticated baseline.

PlanGuard never creates a trusted baseline merely because a completed task has no snapshot or its title/paths no longer match the saved baseline. Such tasks are reported as missing or untrusted. To deliberately approve a new baseline, reopen the task and then complete it through the desktop task-status control. Editing the plan text or running validation alone cannot establish a replacement baseline.

This improves detection of manifest edits, rollback, and snapshot-store corruption, but it is not operating-system write protection. A process running as the same user that can access both the application-data key/checkpoint and the snapshot store may still replace them. On POSIX systems the key and checkpoint are restricted to owner-only permissions; on Windows they use the inherited application-data directory ACL, and PlanGuard does not install a separate SID-restricted ACL. The desktop key is not a tamper-proof hardware-backed secret. There is no automatic key rotation or recovery flow: loss or compromise of the key makes existing authenticated snapshots unusable until protection storage is reset and new baselines are created. CLI/library callers only get manifest authentication when they explicitly supply an external `integrity_key_file`.

### Recovery after an interrupted or inconsistent snapshot-store update

A checkpoint/manifest mismatch is treated as possible tampering. PlanGuard deliberately does not roll back the checkpoint or silently accept the older manifest. If the valid pending file is unavailable, recovery requires an explicit reset and new baselines. Do not reset the store when you suspect an attacker changed the project; first preserve the evidence and recover from a known-good backup.

1. Close PlanGuard and back up both the project's snapshot directory and its matching key/checkpoint files. Do not delete only one of these files.
2. Locate Electron's current-user `userData` directory (the value returned by `app.getPath("userData")`). The per-project directory name is the SHA-256 of the canonical project path; Windows paths are lower-cased before hashing. Replace both example absolute paths in this script with the actual project and `userData` paths. The script prints the matching locations:

   ```python
   import hashlib
   import os
   from pathlib import Path

   project = Path(r"/absolute/path/to/project").expanduser().resolve()
   user_data = Path(r"/absolute/path/to/userData").expanduser()
   normalized = str(project).lower() if os.name == "nt" else str(project)
   project_key = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
   print("snapshot directory:", user_data / "protection" / project_key)
   print("integrity key:", user_data / "protection-keys" / (project_key + ".key"))
   print("generation checkpoint:", user_data / "protection-keys" / (project_key + ".key.state"))
   ```

3. Only after backing up the old data and reviewing the current workspace, remove the matching snapshot directory, key file, and `.key.state` checkpoint together. This discards all previous protection history for that project.
4. Reopen PlanGuard. For every task that is still marked complete, use the interface to reopen it and then complete it again. Each explicit completion creates a new baseline from the current workspace.

A reset is destructive and makes the current workspace the new trusted starting point. It is not a way to recover the contents of old snapshots. If the current files may already be compromised, restore the project and protection data from a known-good backup instead.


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

### Windows

Download **PlanGuard-Setup.exe** from [the latest release](https://github.com/wertyggqq-cyber/planguard/releases/latest) and run it. The installer includes Electron, the Python backend, and the desktop interface. No separate Python or Node.js installation is required.

The standalone **PlanGuard-CLI.exe** is also available in the release assets for terminal use. Git for Windows is required for Git-based validation; No-Git mode scans the selected project folder.

### Windows — PowerShell (CLI only)

This alternative installs only the command-line tool. It requires Python 3.10+ and Git; it does not install the Electron desktop app. Run:

```powershell
irm https://github.com/wertyggqq-cyber/planguard/releases/latest/download/install.ps1 | iex
```

This installer uses Python 3.10+ already installed on your system and requires Git.

### Linux

Download the **PlanGuard-*.AppImage** file from [the latest release](https://github.com/wertyggqq-cyber/planguard/releases/latest), make it executable, and launch it. A `.tar.gz` package and standalone **PlanGuard-CLI** binary are also provided. The desktop package includes its own Electron and Python runtime.

### macOS

Choose the package matching your Mac: **x64** for Intel Macs or **arm64** for Apple Silicon Macs. Download the matching **.dmg** file from [the latest release](https://github.com/wertyggqq-cyber/planguard/releases/latest). The desktop app includes its own runtime; Python and Node.js are not required. Current macOS builds are not code-signed or notarized, so macOS may ask you to approve the app before the first launch.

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
