"""Tkinter desktop interface for PlanGuard."""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import __version__
from . import cli
from .parser import PlanParser
from .validator import PlanValidator, ValidationResult


class PlanGuardApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(f"PlanGuard {__version__}")
        self.root.geometry("1080x720")
        self.root.minsize(820, 560)

        self.project_dir = tk.StringVar(value=str(Path.cwd()))
        self.plan_file = tk.StringVar(value="PLAN.txt")
        self.mode = tk.StringVar(value="Git")
        self.status_text = tk.StringVar(value="Выберите папку проекта и нажмите «Обновить».")
        self.progress_text = tk.StringVar(value="0/0 задач")
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        style = ttk.Style()
        try:
            style.theme_use("vista" if sys.platform == "win32" else "clam")
        except tk.TclError:
            pass
        style.configure("Header.TLabel", font=("Segoe UI", 16, "bold"))
        style.configure("Metric.TLabel", font=("Segoe UI", 11, "bold"))
        style.configure("Treeview", rowheight=27)
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))

        outer = ttk.Frame(self.root, padding=16)
        outer.pack(fill="both", expand=True)

        header = ttk.Frame(outer)
        header.pack(fill="x", pady=(0, 14))
        ttk.Label(header, text="PlanGuard", style="Header.TLabel").pack(side="left")
        ttk.Label(header, text=f"v{__version__}", foreground="#777").pack(side="left", padx=10)

        project = ttk.LabelFrame(outer, text="Проект", padding=10)
        project.pack(fill="x", pady=(0, 10))
        ttk.Entry(project, textvariable=self.project_dir).pack(side="left", fill="x", expand=True)
        ttk.Button(project, text="Обзор…", command=self.choose_project).pack(side="left", padx=(8, 0))

        plan_row = ttk.Frame(outer)
        plan_row.pack(fill="x", pady=(0, 10))
        ttk.Label(plan_row, text="Файл плана:").pack(side="left")
        ttk.Entry(plan_row, textvariable=self.plan_file, width=34).pack(side="left", padx=8)
        ttk.Button(plan_row, text="Выбрать…", command=self.choose_plan).pack(side="left")
        ttk.Button(plan_row, text="Открыть план", command=self.open_plan).pack(side="left", padx=8)
        ttk.Button(plan_row, text="Создать PLAN.txt", command=self.create_plan).pack(side="left")

        actions = ttk.Frame(outer)
        actions.pack(fill="x", pady=(0, 12))
        ttk.Label(actions, text="Режим проверки:").pack(side="left")
        ttk.Combobox(
            actions, textvariable=self.mode, values=("Git", "Без Git"),
            state="readonly", width=10,
        ).pack(side="left", padx=8)
        ttk.Button(actions, text="Обновить", command=self.refresh).pack(side="left")
        self.verify_button = ttk.Button(actions, text="Проверить изменения", command=self.verify)
        self.verify_button.pack(side="left", padx=8)

        metrics = ttk.Frame(outer)
        metrics.pack(fill="x", pady=(0, 10))
        self.progress = ttk.Progressbar(metrics, mode="determinate", maximum=100)
        self.progress.pack(side="left", fill="x", expand=True, padx=(0, 12))
        ttk.Label(metrics, textvariable=self.progress_text, style="Metric.TLabel").pack(side="right")

        tasks_frame = ttk.LabelFrame(outer, text="Задачи плана", padding=8)
        tasks_frame.pack(fill="both", expand=True, pady=(0, 10))
        task_columns = ("status", "id", "title", "files")
        self.tasks_tree = ttk.Treeview(tasks_frame, columns=task_columns, show="headings", height=9)
        for key, title, width in (
            ("status", "Статус", 90), ("id", "ID", 70),
            ("title", "Задача", 390), ("files", "Связанные файлы", 390),
        ):
            self.tasks_tree.heading(key, text=title)
            self.tasks_tree.column(key, width=width, anchor="w")
        task_scroll = ttk.Scrollbar(tasks_frame, orient="vertical", command=self.tasks_tree.yview)
        self.tasks_tree.configure(yscrollcommand=task_scroll.set)
        self.tasks_tree.pack(side="left", fill="both", expand=True)
        task_scroll.pack(side="right", fill="y")

        bottom = ttk.Panedwindow(outer, orient="horizontal")
        bottom.pack(fill="both", expand=True)
        changed_frame = ttk.LabelFrame(bottom, text="Изменённые файлы", padding=8)
        issues_frame = ttk.LabelFrame(bottom, text="Результат проверки", padding=8)
        bottom.add(changed_frame, weight=1)
        bottom.add(issues_frame, weight=1)
        self.changed_list = tk.Listbox(changed_frame, height=7, activestyle="none")
        self.changed_list.pack(fill="both", expand=True)
        self.issues = tk.Text(issues_frame, height=7, wrap="word", state="disabled")
        self.issues.pack(fill="both", expand=True)
        self.issues.tag_configure("ok", foreground="#16803c")
        self.issues.tag_configure("warning", foreground="#a15c00")
        self.issues.tag_configure("error", foreground="#c62828")

        ttk.Label(outer, textvariable=self.status_text, anchor="w").pack(fill="x", pady=(10, 0))

    def _paths(self):
        project = Path(self.project_dir.get()).expanduser().resolve()
        plan = Path(self.plan_file.get()).expanduser()
        if not plan.is_absolute():
            plan = project / plan
        return project, plan.resolve()

    def choose_project(self) -> None:
        selected = filedialog.askdirectory(initialdir=self.project_dir.get() or str(Path.home()))
        if selected:
            self.project_dir.set(selected)
            self.refresh()

    def choose_plan(self) -> None:
        project, _ = self._paths()
        selected = filedialog.askopenfilename(
            initialdir=str(project),
            filetypes=(("Текстовые планы", "*.txt"), ("Все файлы", "*.*")),
        )
        if selected:
            self.plan_file.set(str(Path(selected).resolve()))
            self.refresh()

    def open_plan(self) -> None:
        _, plan = self._paths()
        if not plan.is_file():
            messagebox.showerror("PlanGuard", f"Файл плана не найден:\n{plan}")
            return
        try:
            if sys.platform == "win32":
                os.startfile(str(plan))
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(plan)])
            else:
                subprocess.Popen(["xdg-open", str(plan)])
        except OSError as exc:
            messagebox.showerror("Не удалось открыть файл", str(exc))

    def create_plan(self) -> None:
        _, plan = self._paths()
        if plan.exists():
            messagebox.showwarning("PlanGuard", f"Файл уже существует:\n{plan}")
            return
        try:
            plan.parent.mkdir(parents=True, exist_ok=True)
            plan.write_text(cli.PLAN_TEMPLATE, encoding="utf-8")
        except OSError as exc:
            messagebox.showerror("Ошибка", str(exc))
            return
        self.status_text.set(f"Создан план: {plan}")
        self.refresh()

    def _load(self, project=None, plan=None):
        if project is None or plan is None:
            project, plan = self._paths()
        if not project.is_dir():
            raise ValueError(f"Папка проекта не найдена: {project}")
        if not plan.is_file():
            raise FileNotFoundError(f"Файл плана не найден: {plan}")
        tasks = PlanParser().parse_file(plan)
        if not tasks:
            raise ValueError("В PLAN.txt не найдено задач.")
        return project, plan, tasks

    def refresh(self) -> None:
        try:
            _project, plan, tasks = self._load()
        except (OSError, UnicodeError, ValueError) as exc:
            self._show_tasks([])
            self.progress.configure(value=0)
            self.progress_text.set("План не загружен")
            self.status_text.set(str(exc))
            return
        self._show_tasks(tasks)
        summary = PlanValidator(tasks).get_task_status_summary()
        percent = round(summary["done"] / summary["total"] * 100) if summary["total"] else 0
        self.progress.configure(value=percent)
        self.progress_text.set(
            f"{summary['done']}/{summary['total']} задач · {percent}% · открыто: {summary['open']}"
        )
        self.status_text.set(f"План загружен: {plan}")

    def _show_tasks(self, tasks) -> None:
        self.tasks_tree.delete(*self.tasks_tree.get_children())
        for task in tasks:
            state = "Выполнена" if task.get("done") else "Открыта"
            self.tasks_tree.insert(
                "", "end",
                values=(state, task.get("id", ""), task.get("title", ""),
                        ", ".join(task.get("files", []))),
            )

    def _set_issues(self, lines) -> None:
        self.issues.configure(state="normal")
        self.issues.delete("1.0", "end")
        for text, tag in lines:
            self.issues.insert("end", text + "\n", tag)
        self.issues.configure(state="disabled")

    def verify(self) -> None:
        try:
            project, plan = self._paths()
            mode = self.mode.get()
            self._load(project, plan)
        except (OSError, UnicodeError, ValueError) as exc:
            self._show_verify_error(str(exc))
            return
        self.verify_button.configure(state="disabled")
        self.status_text.set("Проверка выполняется…")
        threading.Thread(
            target=self._verify_worker, args=(project, plan, mode), daemon=True
        ).start()

    def _verify_worker(self, project: Path, plan: Path, mode: str) -> None:
        try:
            _project, _plan, tasks = self._load(project, plan)
            if mode == "Без Git":
                changed = cli.get_local_files(project, plan)
                base_dir = project
            else:
                git_root = cli.find_git_root(project)
                if git_root is None:
                    raise RuntimeError("Git-репозиторий не найден. Выберите режим «Без Git».")
                changed = cli.get_git_changed_files(git_root)
                base_dir = git_root

            validator = PlanValidator(tasks, base_dir=base_dir)
            issues = validator.validate_changes(changed)
            summary = validator.get_task_status_summary()
            errors = sum(item.level == ValidationResult.ERROR for item in issues)
            warnings = sum(item.level == ValidationResult.WARNING for item in issues)
            result_lines = []
            if not changed:
                result_lines.append(("Изменений не найдено.", "ok"))
            elif not issues:
                result_lines.append(("OK: все изменения соответствуют плану.", "ok"))
            else:
                for issue in issues:
                    tag = "error" if issue.level == ValidationResult.ERROR else "warning"
                    result_lines.append((f"{issue.level.value.upper()}: {issue.message}", tag))
                result_lines.append((f"Итого: {errors} ошибок, {warnings} предупреждений.", ""))
            status = (
                f"Проверка завершена · {len(changed)} файлов · "
                f"{summary['done']}/{summary['total']} задач · "
                f"{errors} ошибок · {warnings} предупреждений"
            )
            self.root.after(0, self._show_verify_result, changed, result_lines, status)
        except Exception as exc:
            self.root.after(0, self._show_verify_error, str(exc))

    def _show_verify_result(self, changed, lines, status) -> None:
        self.changed_list.delete(0, "end")
        for path in changed:
            self.changed_list.insert("end", path)
        self._set_issues(lines)
        self.status_text.set(status)
        self.verify_button.configure(state="normal")

    def _show_verify_error(self, message) -> None:
        self._set_issues([(message, "error")])
        self.status_text.set("Проверка не выполнена.")
        self.verify_button.configure(state="normal")


def main() -> None:
    root = tk.Tk()
    PlanGuardApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
