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
