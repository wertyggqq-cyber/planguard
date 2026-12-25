# PlanGuard

Keep code changes aligned with your project plan.

A cross-platform project-plan checker with a desktop GUI and CLI. Connect plain-text tasks to project files, check Git changes, track progress, and flag work that falls outside the plan. Works for both human developers and AI coding agents.

[![Tests](https://github.com/wertyggqq-cyber/planguard/actions/workflows/tests.yml/badge.svg)](https://github.com/wertyggqq-cyber/planguard/actions)
[![Latest release](https://img.shields.io/github/v/release/wertyggqq-cyber/planguard)](https://github.com/wertyggqq-cyber/planguard/releases/latest)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

![PlanGuard desktop app](1planguard.jpg)

[Desktop app](#desktop-app) · [Why PlanGuard?](#why-planguard) · [Installation](#installation) · [Quick start](#quick-start) · [PLAN.txt format](#plantxt-format) · [Commands](#commands) · [MCP server](#mcp-server)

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

## MCP server

PlanGuard can run as an [MCP](https://modelcontextprotocol.io) server over stdio, so an AI coding agent can check its own changes against the plan and tick tasks off as it goes:

```bash
planguard mcp
```

Register it in any MCP client as a local stdio server:

```json
{
  "mcpServers": {
    "planguard": {
      "command": "planguard",
      "args": ["mcp"]
    }
  }
}
```

The server uses only the Python standard library (`planguard mcp` needs no extra dependencies and no network access) and exposes four tools:

| Tool | What it does |
| --- | --- |
| `validate_changes` | Validate changed files against `PLAN.txt` — Git working-tree changes by default, an explicit `files` list, or a directory scan with `mode: "directory"`. Returns the same issues and counts as `planguard verify --json` (plus `strict` to treat warnings as failures). |
| `list_tasks` | Return the progress summary and tasks with their linked files; filter with `status`: `all`, `open`, or `done`. |
| `can_complete_task` | Check whether every file linked to a task is present in the current changes (like `planguard can-complete`). |
| `complete_task` | Tick a task's checkbox in `PLAN.txt` once its linked files have changed. Refuses with `changed: false` and a reason when the task is not ready; `force: true` bypasses the file check. |

Validation stays file-level, exactly like the CLI: the MCP server does not run tests, does not inspect code quality, and does not create protection snapshots — the desktop app remains responsible for those.
