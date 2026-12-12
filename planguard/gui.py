"""Modern cross-platform desktop interface for PlanGuard."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from . import __version__, cli
from .parser import PlanParser
from .validator import PlanValidator, ValidationResult


STRINGS = {
    "ru": {
        "dashboard": "Обзор", "settings": "Настройки", "workspace": "Рабочая область",
        "project": "Папка проекта", "browse": "Обзор", "plan": "Файл плана",
        "choose": "Выбрать", "open": "Открыть", "create": "Создать PLAN.txt",
        "mode": "Режим проверки", "git": "Git", "nogit": "Без Git",
        "refresh": "Обновить", "verify": "Проверить изменения", "tasks": "Задачи плана",
        "changed": "Изменённые файлы", "results": "Результат проверки",
        "progress": "Прогресс проекта", "completed": "Выполнено", "open_tasks": "Открыто",
        "total": "Всего задач", "welcome": "Контроль проекта под рукой",
        "subtitle": "Следите за планом и проверяйте изменения в одном месте.",
        "status_ready": "Выберите проект и обновите данные.",
        "loaded": "План загружен", "not_loaded": "План не загружен",
        "done": "Выполнена", "pending": "Открыта", "state": "Статус",
        "task_id": "ID", "title": "Задача", "files": "Связанные файлы",
        "language": "Язык интерфейса", "theme": "Оформление", "dark": "Тёмная",
        "light": "Светлая", "system": "Системная", "appearance": "Внешний вид",
        "preferences": "Предпочтения", "save": "Сохранить настройки",
        "saved": "Настройки сохранены", "settings_hint": "Изменения применяются сразу и сохраняются на этом устройстве.",
        "ru_name": "Русский", "en_name": "English", "checking": "Проверка выполняется…",
        "no_changes": "Изменений не найдено.", "ok": "OK: все изменения соответствуют плану.",
        "summary": "Проверка завершена", "errors": "ошибок", "warnings": "предупреждений",
        "no_git": "Git-репозиторий не найден. Выберите режим «Без Git».",
        "plan_missing": "Файл плана не найден", "folder_missing": "Папка проекта не найдена",
        "no_tasks": "В PLAN.txt не найдено задач.", "already_exists": "Файл уже существует",
        "created": "Создан план", "failed": "Проверка не выполнена.",
        "choose_project": "Выберите папку проекта", "select_plan": "Выберите файл плана",
        "error": "Ошибка", "warning": "Предупреждение", "app": "PlanGuard",
    },
    "en": {
        "dashboard": "Overview", "settings": "Settings", "workspace": "Workspace",
        "project": "Project folder", "browse": "Browse", "plan": "Plan file",
        "choose": "Choose", "open": "Open", "create": "Create PLAN.txt",
        "mode": "Validation mode", "git": "Git", "nogit": "No Git",
        "refresh": "Refresh", "verify": "Validate changes", "tasks": "Plan tasks",
        "changed": "Changed files", "results": "Validation results",
        "progress": "Project progress", "completed": "Completed", "open_tasks": "Open",
        "total": "Total tasks", "welcome": "Project control at a glance",
        "subtitle": "Track your plan and validate changes in one place.",
        "status_ready": "Choose a project and refresh its data.",
        "loaded": "Plan loaded", "not_loaded": "Plan not loaded",
        "done": "Completed", "pending": "Open", "state": "Status",
        "task_id": "ID", "title": "Task", "files": "Related files",
        "language": "Interface language", "theme": "Appearance", "dark": "Dark",
        "light": "Light", "system": "System", "appearance": "Appearance",
        "preferences": "Preferences", "save": "Save settings",
        "saved": "Settings saved", "settings_hint": "Changes apply immediately and are saved on this device.",
        "ru_name": "Русский", "en_name": "English", "checking": "Validation in progress…",
        "no_changes": "No changes found.", "ok": "OK: all changes match the plan.",
        "summary": "Validation complete", "errors": "errors", "warnings": "warnings",
        "no_git": "Git repository not found. Select No Git mode.",
        "plan_missing": "Plan file not found", "folder_missing": "Project folder not found",
        "no_tasks": "No tasks found in PLAN.txt.", "already_exists": "File already exists",
        "created": "Plan created", "failed": "Validation failed.",
        "choose_project": "Choose project folder", "select_plan": "Choose plan file",
        "error": "Error", "warning": "Warning", "app": "PlanGuard",
    },
}

PALETTES = {
    "dark": {
        "bg": "#11111d", "sidebar": "#171729", "panel": "#1d1d33",
        "panel2": "#24243d", "text": "#f2f1fb", "muted": "#a3a1bd",
        "accent": "#9b8cff", "accent2": "#d27ce8", "border": "#34334f",
        "success": "#69d5b0", "warning": "#f2bd72", "error": "#ff858f",
        "input": "#24243d",
    },
    "light": {
        "bg": "#f3f2fa", "sidebar": "#ffffff", "panel": "#ffffff",
        "panel2": "#eeecf8", "text": "#24233a", "muted": "#77758f",
        "accent": "#7059d9", "accent2": "#bd63c9", "border": "#e1deee",
        "success": "#168568", "warning": "#a56a18", "error": "#c43d55",
        "input": "#ffffff",
    },
}


class PlanGuardApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.settings_path = self._settings_path()
        self.preferences = self._load_preferences()
        self.language = tk.StringVar(value=self.preferences.get("language", "ru"))
        self.theme = tk.StringVar(value=self.preferences.get("theme", "dark"))
        self.project_dir = tk.StringVar(value=str(Path.cwd()))
        self.plan_file = tk.StringVar(value="PLAN.txt")
        self.mode = tk.StringVar(value="Git")
        self.status_text = tk.StringVar(value=self.t("status_ready"))
        self.progress_text = tk.StringVar(value="0%")
        self.palette = PALETTES["dark"]
        self.root.title(f"PlanGuard {__version__}")
        self.root.geometry("1240x820")
        self.root.minsize(940, 650)
        self._configure_style()
        self._build_shell()
        self.apply_theme()
        self.refresh()

    def _settings_path(self) -> Path:
        if sys.platform == "win32":
            base = Path(os.environ.get("APPDATA", Path.home()))
        elif sys.platform == "darwin":
            base = Path.home() / "Library" / "Application Support"
        else:
            base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
        return base / "planguard" / "settings.json"

    def _load_preferences(self) -> dict:
        try:
            data = json.loads(self.settings_path.read_text(encoding="utf-8"))
            if data.get("language") in STRINGS and data.get("theme") in ("dark", "light"):
                return data
        except (OSError, ValueError, TypeError):
            pass
        return {"language": "ru", "theme": "dark"}

    def t(self, key: str) -> str:
        return STRINGS.get(self.language.get(), STRINGS["ru"]).get(key, key)

    def _configure_style(self) -> None:
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Treeview", rowheight=34, borderwidth=0, font=("Segoe UI", 10))
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"), relief="flat")
        style.configure("TButton", padding=(12, 8), font=("Segoe UI", 9, "bold"))
        style.configure("TEntry", padding=8, font=("Segoe UI", 10))
        style.configure("TCombobox", padding=7, font=("Segoe UI", 10))
        style.configure("TProgressbar", thickness=9)

    def _build_shell(self) -> None:
        self.shell = tk.Frame(self.root, bd=0)
        self.shell.pack(fill="both", expand=True)
        self.sidebar = tk.Frame(self.shell, width=220, padx=18, pady=24)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        self.brand = tk.Label(self.sidebar, text="◈  PlanGuard", font=("Segoe UI", 18, "bold"), anchor="w")
        self.brand.pack(fill="x", pady=(4, 34))
        self.nav_dashboard = tk.Button(self.sidebar, text="▦   " + self.t("dashboard"), anchor="w",
                                       relief="flat", bd=0, padx=14, pady=12,
                                       command=lambda: self.show_page("dashboard"))
        self.nav_dashboard.pack(fill="x", pady=4)
        self.nav_settings = tk.Button(self.sidebar, text="⚙   " + self.t("settings"), anchor="w",
                                      relief="flat", bd=0, padx=14, pady=12,
                                      command=lambda: self.show_page("settings"))
        self.nav_settings.pack(fill="x", pady=4)
        self.sidebar_footer = tk.Label(self.sidebar, text=f"PlanGuard  •  v{__version__}",
                                        font=("Segoe UI", 8), anchor="w")
        self.sidebar_footer.pack(side="bottom", fill="x", pady=8)

        self.content = tk.Frame(self.shell, padx=28, pady=24)
        self.content.pack(side="left", fill="both", expand=True)
        self.header = tk.Frame(self.content)
        self.header.pack(fill="x", pady=(0, 22))
        self.page_title = tk.Label(self.header, text=self.t("dashboard"), font=("Segoe UI", 21, "bold"))
        self.page_title.pack(side="left")
        self.header_hint = tk.Label(self.header, text="PLAN.txt  /  " + __version__, font=("Segoe UI", 9))
        self.header_hint.pack(side="right", pady=8)

        self.pages = {}
        self.dashboard = tk.Frame(self.content)
        self.settings_page = tk.Frame(self.content)
        self.pages["dashboard"] = self.dashboard
        self.pages["settings"] = self.settings_page
        self._build_dashboard()
        self._build_settings()
        self.show_page("dashboard")

    def _card(self, parent, title: str, value: str = "", accent: str | None = None):
        frame = tk.Frame(parent, padx=18, pady=16, bd=0, highlightthickness=1)
        heading = tk.Label(frame, text=title.upper(), font=("Segoe UI", 8, "bold"), anchor="w")
        heading.pack(fill="x")
        value_label = tk.Label(frame, text=value, font=("Segoe UI", 23, "bold"), anchor="w")
        value_label.pack(fill="x", pady=(9, 0))
        frame._heading = heading
        frame._value = value_label
        frame._accent = accent
        return frame

    def _build_dashboard(self) -> None:
        intro = tk.Frame(self.dashboard)
        intro.pack(fill="x", pady=(0, 18))
        self.welcome = tk.Label(intro, text=self.t("welcome"), font=("Segoe UI", 16, "bold"), anchor="w")
        self.welcome.pack(fill="x")
        self.subtitle = tk.Label(intro, text=self.t("subtitle"), font=("Segoe UI", 9), anchor="w")
        self.subtitle.pack(fill="x", pady=(5, 0))

        project_card = tk.Frame(self.dashboard, padx=16, pady=14, highlightthickness=1)
        project_card.pack(fill="x", pady=(0, 14))
        self.project_heading = tk.Label(project_card, text=self.t("workspace").upper(),
                                        font=("Segoe UI", 8, "bold"), anchor="w")
        self.project_heading.pack(fill="x", pady=(0, 9))
        row = tk.Frame(project_card)
        row.pack(fill="x")
        self.project_entry = ttk.Entry(row, textvariable=self.project_dir)
        self.project_entry.pack(side="left", fill="x", expand=True)
        self.browse_button = ttk.Button(row, text=self.t("browse"), command=self.choose_project)
        self.browse_button.pack(side="left", padx=(8, 0))
        planrow = tk.Frame(project_card)
        planrow.pack(fill="x", pady=(10, 0))
        self.plan_heading = tk.Label(planrow, text=self.t("plan"), font=("Segoe UI", 9, "bold"))
        self.plan_heading.pack(side="left")
        self.plan_entry = ttk.Entry(planrow, textvariable=self.plan_file)
        self.plan_entry.pack(side="left", fill="x", expand=True, padx=10)
        self.choose_button = ttk.Button(planrow, text=self.t("choose"), command=self.choose_plan)
        self.choose_button.pack(side="left")
        self.open_button = ttk.Button(planrow, text=self.t("open"), command=self.open_plan)
        self.open_button.pack(side="left", padx=(7, 0))
        self.create_button = ttk.Button(planrow, text=self.t("create"), command=self.create_plan)
        self.create_button.pack(side="left", padx=(7, 0))

        metrics = tk.Frame(self.dashboard)
        metrics.pack(fill="x", pady=(0, 14))
        self.metric_done = self._card(metrics, self.t("completed"), "0", "success")
        self.metric_open = self._card(metrics, self.t("open_tasks"), "0", "warning")
        self.metric_total = self._card(metrics, self.t("total"), "0", "accent")
        for card in (self.metric_done, self.metric_open, self.metric_total):
            card.pack(side="left", fill="both", expand=True, padx=(0, 10))

        progress_card = tk.Frame(self.dashboard, padx=18, pady=14, highlightthickness=1)
        progress_card.pack(fill="x", pady=(0, 14))
        progress_head = tk.Frame(progress_card)
        progress_head.pack(fill="x")
        self.progress_heading = tk.Label(progress_head, text=self.t("progress"), font=("Segoe UI", 10, "bold"))
        self.progress_heading.pack(side="left")
        self.progress_value = tk.Label(progress_head, textvariable=self.progress_text,
                                        font=("Segoe UI", 10, "bold"))
        self.progress_value.pack(side="right")
        self.progress = ttk.Progressbar(progress_card, maximum=100, mode="determinate")
        self.progress.pack(fill="x", pady=(12, 2))

        actions = tk.Frame(self.dashboard)
        actions.pack(fill="x", pady=(0, 14))
        self.mode_label = tk.Label(actions, text=self.t("mode"), font=("Segoe UI", 9, "bold"))
        self.mode_label.pack(side="left")
        self.mode_combo = ttk.Combobox(actions, textvariable=self.mode, values=("Git", "Без Git"),
                                       state="readonly", width=11)
        self.mode_combo.pack(side="left", padx=10)
        self.refresh_button = ttk.Button(actions, text=self.t("refresh"), command=self.refresh)
        self.refresh_button.pack(side="left")
        self.verify_button = ttk.Button(actions, text=self.t("verify"), command=self.verify)
        self.verify_button.pack(side="right")

        split = ttk.Panedwindow(self.dashboard, orient="horizontal")
        split.pack(fill="both", expand=True)
        tasks_frame = tk.Frame(split, padx=12, pady=10, highlightthickness=1)
        files_frame = tk.Frame(split, padx=12, pady=10, highlightthickness=1)
        split.add(tasks_frame, weight=3)
        split.add(files_frame, weight=2)
        self.tasks_heading = tk.Label(tasks_frame, text=self.t("tasks"), font=("Segoe UI", 10, "bold"), anchor="w")
        self.tasks_heading.pack(fill="x", pady=(0, 8))
        columns = ("status", "id", "title", "files")
        self.tasks_tree = ttk.Treeview(tasks_frame, columns=columns, show="headings")
        for key, label, width in (
            ("status", self.t("state"), 92), ("id", self.t("task_id"), 54),
            ("title", self.t("title"), 210), ("files", self.t("files"), 220),
        ):
            self.tasks_tree.heading(key, text=label)
            self.tasks_tree.column(key, width=width, anchor="w")
        task_scroll = ttk.Scrollbar(tasks_frame, orient="vertical", command=self.tasks_tree.yview)
        self.tasks_tree.configure(yscrollcommand=task_scroll.set)
        self.tasks_tree.pack(side="left", fill="both", expand=True)
        task_scroll.pack(side="right", fill="y")
        self.changed_heading = tk.Label(files_frame, text=self.t("changed"), font=("Segoe UI", 10, "bold"), anchor="w")
        self.changed_heading.pack(fill="x", pady=(0, 8))
        self.changed_list = tk.Listbox(files_frame, bd=0, highlightthickness=0, activestyle="none",
                                       font=("Segoe UI", 9))
        self.changed_list.pack(fill="both", expand=True)
        self.result_heading = tk.Label(files_frame, text=self.t("results"), font=("Segoe UI", 10, "bold"), anchor="w")
        self.result_heading.pack(fill="x", pady=(12, 6))
        self.issues = tk.Text(files_frame, height=5, wrap="word", bd=0, highlightthickness=0,
                              state="disabled", font=("Segoe UI", 9))
        self.issues.pack(fill="both", expand=True)
        self.status_bar = tk.Label(self.dashboard, textvariable=self.status_text, anchor="w",
                                   font=("Segoe UI", 8), pady=8)
        self.status_bar.pack(fill="x")

    def _build_settings(self) -> None:
        self.settings_title = tk.Label(self.settings_page, text=self.t("preferences"),
                                       font=("Segoe UI", 16, "bold"), anchor="w")
        self.settings_title.pack(fill="x", pady=(0, 6))
        self.settings_hint = tk.Label(self.settings_page, text=self.t("settings_hint"),
                                      font=("Segoe UI", 9), anchor="w")
        self.settings_hint.pack(fill="x", pady=(0, 22))
        card = tk.Frame(self.settings_page, padx=20, pady=20, highlightthickness=1)
        card.pack(fill="x")
        self.language_label = tk.Label(card, text=self.t("language"), font=("Segoe UI", 10, "bold"), anchor="w")
        self.language_label.pack(fill="x")
        self.language_combo = ttk.Combobox(card, textvariable=self.language, state="readonly",
                                           values=("ru", "en"), width=22)
        self.language_combo.pack(anchor="w", pady=(8, 20))
        self.language_combo.bind("<<ComboboxSelected>>", lambda _event: self.rebuild_text())
        self.theme_label = tk.Label(card, text=self.t("theme"), font=("Segoe UI", 10, "bold"), anchor="w")
        self.theme_label.pack(fill="x")
        self.theme_combo = ttk.Combobox(card, textvariable=self.theme, state="readonly",
                                        values=("dark", "light"), width=22)
        self.theme_combo.pack(anchor="w", pady=(8, 20))
        self.theme_combo.bind("<<ComboboxSelected>>", lambda _event: self.apply_theme())
        self.save_button = ttk.Button(card, text=self.t("save"), command=self.save_preferences)
        self.save_button.pack(anchor="w")
        self.settings_status = tk.Label(self.settings_page, text="", font=("Segoe UI", 9), anchor="w")
        self.settings_status.pack(fill="x", pady=12)

    def show_page(self, name: str) -> None:
        self._active_page = name
        for page in self.pages.values():
            page.pack_forget()
        self.pages[name].pack(fill="both", expand=True)
        self.page_title.configure(text=self.t(name))
        self.nav_dashboard.configure(bg=self.palette["panel2"] if name == "dashboard" else self.palette["sidebar"])
        self.nav_settings.configure(bg=self.palette["panel2"] if name == "settings" else self.palette["sidebar"])

    def apply_theme(self) -> None:
        self.palette = PALETTES.get(self.theme.get(), PALETTES["dark"])
        p = self.palette
        self.root.configure(bg=p["bg"])
        self.shell.configure(bg=p["bg"])
        self.sidebar.configure(bg=p["sidebar"])
        self.content.configure(bg=p["bg"])
        for widget in self.sidebar.winfo_children():
            if isinstance(widget, tk.Label):
                widget.configure(bg=p["sidebar"], fg=p["text"] if widget is self.brand else p["muted"])
            elif isinstance(widget, tk.Button):
                widget.configure(bg=p["sidebar"], fg=p["text"], activebackground=p["panel2"],
                                 activeforeground=p["text"], font=("Segoe UI", 10, "bold"), cursor="hand2")
        self.header.configure(bg=p["bg"])
        self.page_title.configure(bg=p["bg"], fg=p["text"])
        self.header_hint.configure(bg=p["bg"], fg=p["muted"])
        for page in self.pages.values():
            self._paint_tree(page, p)
        style = ttk.Style(self.root)
        style.configure("TButton", background=p["panel2"], foreground=p["text"],
                        bordercolor=p["border"], lightcolor=p["panel2"], darkcolor=p["panel2"])
        style.map("TButton", background=[("active", p["accent"])], foreground=[("active", "#ffffff")])
        style.configure("TEntry", fieldbackground=p["input"], foreground=p["text"],
                        bordercolor=p["border"], insertcolor=p["text"])
        style.configure("TCombobox", fieldbackground=p["input"], foreground=p["text"],
                        background=p["panel2"], arrowcolor=p["text"])
        style.map("TCombobox", fieldbackground=[("readonly", p["input"])],
                  foreground=[("readonly", p["text"])])
        style.configure("Treeview", background=p["panel"], fieldbackground=p["panel"],
                        foreground=p["text"], rowheight=34, bordercolor=p["border"])
        style.configure("Treeview.Heading", background=p["panel2"], foreground=p["muted"])
        style.map("Treeview", background=[("selected", p["accent"])],
                  foreground=[("selected", "#ffffff")])
        style.configure("TProgressbar", troughcolor=p["panel2"], background=p["accent"])
        self.show_page("dashboard" if not hasattr(self, "_active_page") else self._active_page)

    def _paint_tree(self, widget, p) -> None:
        try:
            if isinstance(widget, tk.Frame):
                widget.configure(bg=p["bg"], highlightbackground=p["border"])
            elif isinstance(widget, tk.Label):
                widget.configure(bg=p["bg"], fg=p["text"])
            elif isinstance(widget, tk.Button):
                widget.configure(bg=p["sidebar"], fg=p["text"], activebackground=p["panel2"])
            elif isinstance(widget, tk.Listbox):
                widget.configure(bg=p["panel"], fg=p["text"], selectbackground=p["accent"])
            elif isinstance(widget, tk.Text):
                widget.configure(bg=p["panel"], fg=p["text"], insertbackground=p["text"])
        except tk.TclError:
            pass
        for child in widget.winfo_children():
            self._paint_tree(child, p)
        if hasattr(widget, "_heading"):
            widget.configure(bg=p["panel"], highlightbackground=p["border"])
            widget._heading.configure(bg=p["panel"], fg=p["muted"])
            widget._value.configure(bg=p["panel"], fg=p["accent"])

    def rebuild_text(self) -> None:
        # Keep the active page and rebuild labels in-place.
        active = "settings" if self.settings_page.winfo_ismapped() else "dashboard"
        self._active_page = active
        self.page_title.configure(text=self.t(active))
        self.nav_dashboard.configure(text="▦   " + self.t("dashboard"))
        self.nav_settings.configure(text="⚙   " + self.t("settings"))
        self.welcome.configure(text=self.t("welcome"))
        self.subtitle.configure(text=self.t("subtitle"))
        self.project_heading.configure(text=self.t("workspace").upper())
        self.browse_button.configure(text=self.t("browse"))
        self.plan_heading.configure(text=self.t("plan"))
        self.choose_button.configure(text=self.t("choose"))
        self.open_button.configure(text=self.t("open"))
        self.create_button.configure(text=self.t("create"))
        self.mode_label.configure(text=self.t("mode"))
        self.refresh_button.configure(text=self.t("refresh"))
        self.verify_button.configure(text=self.t("verify"))
        self.progress_heading.configure(text=self.t("progress"))
        self.tasks_heading.configure(text=self.t("tasks"))
        self.changed_heading.configure(text=self.t("changed"))
        self.result_heading.configure(text=self.t("results"))
        self.settings_title.configure(text=self.t("preferences"))
        self.settings_hint.configure(text=self.t("settings_hint"))
        self.language_label.configure(text=self.t("language"))
        self.theme_label.configure(text=self.t("theme"))
        self.save_button.configure(text=self.t("save"))
        for key, label in (("status", self.t("state")), ("id", self.t("task_id")),
                           ("title", self.t("title")), ("files", self.t("files"))):
            self.tasks_tree.heading(key, text=label)
        self.metric_done._heading.configure(text=self.t("completed").upper())
        self.metric_open._heading.configure(text=self.t("open_tasks").upper())
        self.metric_total._heading.configure(text=self.t("total").upper())
        self.mode_combo.configure(values=("Git", self.t("nogit")))
        self.show_page(active)

    def save_preferences(self) -> None:
        self.preferences = {"language": self.language.get(), "theme": self.theme.get()}
        try:
            self.settings_path.parent.mkdir(parents=True, exist_ok=True)
            self.settings_path.write_text(json.dumps(self.preferences, ensure_ascii=False, indent=2),
                                          encoding="utf-8")
            self.settings_status.configure(text=self.t("saved"), fg=self.palette["success"])
        except OSError as exc:
            self.settings_status.configure(text=str(exc), fg=self.palette["error"])

    def _paths(self):
        project = Path(self.project_dir.get()).expanduser().resolve()
        plan = Path(self.plan_file.get()).expanduser()
        if not plan.is_absolute():
            plan = project / plan
        return project, plan.resolve()

    def choose_project(self) -> None:
        selected = filedialog.askdirectory(initialdir=self.project_dir.get() or str(Path.home()),
                                           title=self.t("choose_project"))
        if selected:
            self.project_dir.set(selected)
            self.refresh()

    def choose_plan(self) -> None:
        project, _ = self._paths()
        selected = filedialog.askopenfilename(initialdir=str(project),
            filetypes=((self.t("plan") + " (*.txt)", "*.txt"), ("All files", "*.*")),
            title=self.t("select_plan"))
        if selected:
            self.plan_file.set(str(Path(selected).resolve()))
            self.refresh()

    def open_plan(self) -> None:
        _, plan = self._paths()
        if not plan.is_file():
            messagebox.showerror(self.t("error"), f"{self.t('plan_missing')}:\n{plan}")
            return
        try:
            if sys.platform == "win32":
                os.startfile(str(plan))
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(plan)])
            else:
                subprocess.Popen(["xdg-open", str(plan)])
        except OSError as exc:
            messagebox.showerror(self.t("error"), str(exc))

    def create_plan(self) -> None:
        _, plan = self._paths()
        if plan.exists():
            messagebox.showwarning(self.t("warning"), f"{self.t('already_exists')}:\n{plan}")
            return
        try:
            plan.parent.mkdir(parents=True, exist_ok=True)
            plan.write_text(cli.PLAN_TEMPLATE, encoding="utf-8")
        except OSError as exc:
            messagebox.showerror(self.t("error"), str(exc))
            return
        self.status_text.set(f"{self.t('created')}: {plan}")
        self.refresh()

    def _load(self, project=None, plan=None):
        if project is None or plan is None:
            project, plan = self._paths()
        if not project.is_dir():
            raise ValueError(f"{self.t('folder_missing')}: {project}")
        if not plan.is_file():
            raise FileNotFoundError(f"{self.t('plan_missing')}: {plan}")
        tasks = PlanParser().parse_file(plan)
        if not tasks:
            raise ValueError(self.t("no_tasks"))
        return project, plan, tasks

    def refresh(self) -> None:
        try:
            _project, plan, tasks = self._load()
        except (OSError, UnicodeError, ValueError) as exc:
            self._show_tasks([])
            self._set_metrics(0, 0, 0)
            self.progress.configure(value=0)
            self.progress_text.set("0%")
            self.status_text.set(str(exc))
            return
        self._show_tasks(tasks)
        summary = PlanValidator(tasks).get_task_status_summary()
        self._set_metrics(summary["done"], summary["open"], summary["total"])
        percent = round(summary["done"] / summary["total"] * 100) if summary["total"] else 0
        self.progress.configure(value=percent)
        self.progress_text.set(f"{percent}%")
        self.status_text.set(f"{self.t('loaded')}: {plan}")

    def _set_metrics(self, done: int, opened: int, total: int) -> None:
        self.metric_done._value.configure(text=str(done))
        self.metric_open._value.configure(text=str(opened))
        self.metric_total._value.configure(text=str(total))

    def _show_tasks(self, tasks) -> None:
        self.tasks_tree.delete(*self.tasks_tree.get_children())
        for task in tasks:
            state = self.t("done") if task.get("done") else self.t("pending")
            self.tasks_tree.insert("", "end", values=(state, task.get("id", ""),
                task.get("title", ""), ", ".join(task.get("files", []))))

    def _set_issues(self, lines) -> None:
        self.issues.configure(state="normal")
        self.issues.delete("1.0", "end")
        for line, tag in lines:
            self.issues.insert("end", line + "\n", tag)
        self.issues.tag_configure("ok", foreground=self.palette["success"])
        self.issues.tag_configure("warning", foreground=self.palette["warning"])
        self.issues.tag_configure("error", foreground=self.palette["error"])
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
        self.status_text.set(self.t("checking"))
        threading.Thread(target=self._verify_worker, args=(project, plan, mode), daemon=True).start()

    def _verify_worker(self, project: Path, plan: Path, mode: str) -> None:
        try:
            _project, _plan, tasks = self._load(project, plan)
            if mode == "Git":
                git_root = cli.find_git_root(project)
                if git_root is None:
                    raise RuntimeError(self.t("no_git"))
                changed = cli.get_git_changed_files(git_root)
                base_dir = git_root
            else:
                changed = cli.get_local_files(project, plan)
                base_dir = project
            validator = PlanValidator(tasks, base_dir=base_dir)
            issues = validator.validate_changes(changed)
            summary = validator.get_task_status_summary()
            errors = sum(item.level == ValidationResult.ERROR for item in issues)
            warnings = sum(item.level == ValidationResult.WARNING for item in issues)
            if not changed:
                lines = [(self.t("no_changes"), "ok")]
            elif not issues:
                lines = [(self.t("ok"), "ok")]
            else:
                lines = [(f"{item.level.value.upper()}: {item.message}",
                          "error" if item.level == ValidationResult.ERROR else "warning")
                         for item in issues]
                lines.append((f"{errors} {self.t('errors')}, {warnings} {self.t('warnings')}.", ""))
            status = (f"{self.t('summary')} · {len(changed)} · "
                      f"{summary['done']}/{summary['total']} · {errors} {self.t('errors')}")
            self.root.after(0, self._show_verify_result, changed, lines, status)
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
        self.status_text.set(self.t("failed"))
        self.verify_button.configure(state="normal")


def main() -> None:
    root = tk.Tk()
    PlanGuardApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
