const TEXT = {
  ru: {
    workspace: "РАБОЧАЯ ОБЛАСТЬ", preferences: "НАСТРОЙКИ", overview: "Обзор", settings: "Настройки",
    desktop_ready: "Приложение готово", project_control: "Проект", no_project: "Проект не выбран",
    desktop_app: "DESKTOP APP", overview_label: "РАБОЧАЯ ОБЛАСТЬ ПРОЕКТА",
    overview_subtitle: "Следите за планом и проверяйте изменения в одном месте.",
    project_configuration: "Настройки проекта", project_folder: "Папка проекта", browse: "Обзор",
    plan_file: "Файл плана", choose: "Выбрать", open: "Открыть", create_plan: "Создать PLAN.txt",
    completed: "ВЫПОЛНЕНО", open_tasks: "ОТКРЫТО", total_tasks: "ВСЕГО ЗАДАЧ",
    completed_tasks: "Выполненные задачи", remaining_tasks: "Оставшиеся задачи", defined_in_plan: "Задачи из плана",
    completion: "ВЫПОЛНЕНИЕ", project_progress: "Прогресс проекта", no_tasks_yet: "Пока нет загруженных задач",
    validation_mode: "Режим проверки", git_mode: "Git", no_git_mode: "Без Git", refresh: "Обновить",
    validate_changes: "Проверить изменения", your_plan: "ВАШ ПЛАН", plan_tasks: "Задачи плана",
    status: "Статус", task: "Задача", related_files: "Связанные файлы",
    select_plan_hint: "Выберите PLAN.txt, чтобы увидеть задачи.", working_tree: "РАБОЧАЯ КОПИЯ",
    changed_files: "Изменённые файлы", no_changes_yet: "Пока нет данных о файлах.",
    latest_check: "ПОСЛЕДНЯЯ ПРОВЕРКА", validation_results: "Результаты проверки",
    run_validation_hint: "Запустите проверку, чтобы увидеть результат.",
    ready_to_start: "Готов к работе. Выберите папку проекта.", personalize: "НАСТРОЙКА РАБОЧЕГО ПРОСТРАНСТВА",
    settings_subtitle: "Настройте внешний вид PlanGuard под себя.", language: "Язык интерфейса",
    language_description: "Выберите язык для всех элементов приложения.", appearance: "Оформление",
    theme_description: "Выберите цветовую тему приложения.", dark_theme: "Тёмная тема", light_theme: "Светлая тема",
    settings_saved_automatically: "Настройки сохраняются автоматически",
    settings_persist_description: "Язык и тема будут восстановлены при следующем запуске PlanGuard.",
    loaded: "План загружен", no_git_repository: "Git-репозиторий не найден. Выберите режим «Без Git».",
    no_plan: "Файл плана не найден. Выберите файл или создайте PLAN.txt.",
    no_tasks_in_plan: "В выбранном плане пока нет задач.", no_changes_found: "Изменений не найдено.",
    all_match: "Все изменения соответствуют плану.", validation_finished: "Проверка завершена",
    warning: "Предупреждение", error: "Ошибка", done: "Готово", open_status: "Открыта",
    failed: "Не удалось выполнить действие.", checking: "Выполняется проверка…",
    loading: "Загрузка проекта…", select_project_first: "Сначала выберите папку проекта.",
    plan_created: "Файл плана создан.", plan_exists: "Такой файл уже существует.",
    plan_opened: "Файл плана открыт.", no_project_selected: "Проект не выбран",
    choose_project_title: "Сначала выберите проект", language_saved: "Язык сохранён",
    theme_saved: "Тема сохранена", validation_mode_saved: "Режим проверки сохранён",
    errors: "ошибок", warnings: "предупреждений", changed: "изменений",
    issue_unplanned_file: "Файл '{file}' не указан ни в одной задаче плана",
    issue_completed_task_regression: "Файл '{file}' относится к выполненной задаче #{task_id} '{task_title}'. Возможна регрессия!",
    unknown_validation_issue: "Не удалось отобразить сообщение проверки",
    empty_plan_title: "Нет задач для отображения", empty_files_title: "Изменённых файлов пока нет"
  },
  en: {
    workspace: "WORKSPACE", preferences: "PREFERENCES", overview: "Overview", settings: "Settings",
    desktop_ready: "Desktop ready", project_control: "Project", no_project: "No project selected",
    desktop_app: "DESKTOP APP", overview_label: "PROJECT WORKSPACE",
    overview_subtitle: "Track your plan and validate changes in one place.",
    project_configuration: "Project configuration", project_folder: "Project folder", browse: "Browse",
    plan_file: "Plan file", choose: "Choose", open: "Open", create_plan: "Create PLAN.txt",
    completed: "COMPLETED", open_tasks: "OPEN", total_tasks: "TOTAL TASKS",
    completed_tasks: "Completed tasks", remaining_tasks: "Remaining tasks", defined_in_plan: "Defined in your plan",
    completion: "COMPLETION", project_progress: "Project progress", no_tasks_yet: "No tasks loaded yet",
    validation_mode: "Validation mode", git_mode: "Git", no_git_mode: "No Git", refresh: "Refresh",
    validate_changes: "Validate changes", your_plan: "YOUR PLAN", plan_tasks: "Plan tasks",
    status: "Status", task: "Task", related_files: "Related files",
    select_plan_hint: "Choose PLAN.txt to see its tasks.", working_tree: "WORKING TREE",
    changed_files: "Changed files", no_changes_yet: "No file information yet.",
    latest_check: "LATEST CHECK", validation_results: "Validation results",
    run_validation_hint: "Run validation to see the result.",
    ready_to_start: "Ready. Choose a project folder.", personalize: "PERSONALIZE YOUR WORKSPACE",
    settings_subtitle: "Adjust the PlanGuard appearance to your preference.", language: "Interface language",
    language_description: "Choose the language used throughout the application.", appearance: "Appearance",
    theme_description: "Choose the application color theme.", dark_theme: "Dark theme", light_theme: "Light theme",
    settings_saved_automatically: "Settings are saved automatically",
    settings_persist_description: "Your language and theme will be restored next time you launch PlanGuard.",
    loaded: "Plan loaded", no_git_repository: "Git repository not found. Select No Git mode.",
    no_plan: "Plan file not found. Choose a file or create PLAN.txt.",
    no_tasks_in_plan: "No tasks were found in the selected plan.", no_changes_found: "No changes found.",
    all_match: "All changes match the plan.", validation_finished: "Validation complete",
    warning: "Warning", error: "Error", done: "Done", open_status: "Open",
    failed: "The action could not be completed.", checking: "Validating changes…",
    loading: "Loading project…", select_project_first: "Choose a project folder first.",
    plan_created: "Plan file created.", plan_exists: "A file with that name already exists.",
    plan_opened: "Plan file opened.", no_project_selected: "No project selected",
    choose_project_title: "Choose a project first", language_saved: "Language saved",
    theme_saved: "Theme saved", validation_mode_saved: "Validation mode saved",
    errors: "errors", warnings: "warnings", changed: "changes",
    issue_unplanned_file: "File '{file}' is not listed in any plan task",
    issue_completed_task_regression: "File '{file}' is linked to completed task #{task_id} '{task_title}'. Possible regression!",
    unknown_validation_issue: "Could not display this validation issue",
    empty_plan_title: "No tasks to display", empty_files_title: "No changed files yet"
  }
};

const state = {
  language: "en",
  theme: "dark",
  projectDir: "",
  planFile: "PLAN.txt",
  mode: "git",
  version: "0.5.2",
  busy: false,
  lastValidation: null
};

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => Array.from(document.querySelectorAll(selector));
const t = (key) => (TEXT[state.language] || TEXT.en)[key] || TEXT.en[key] || key;

function setStatus(message, kind = "normal") {
  $("#status-message").textContent = message;
  const light = $("#status-light");
  light.className = "status-light" + (kind === "error" ? " status-error" : kind === "success" ? " status-success" : "");
}

function setBusy(isBusy, message) {
  state.busy = isBusy;
  $("#refresh-project").disabled = isBusy;
  $("#validate-project").disabled = isBusy;
  $("#create-plan").disabled = isBusy;
  if (message) setStatus(message);
}

function applyTheme() {
  document.documentElement.dataset.theme = state.theme;
  $$("[data-theme-choice]").forEach((button) => {
    button.classList.toggle("selected", button.dataset.themeChoice === state.theme);
  });
}

function applyLanguage() {
  document.documentElement.lang = state.language;
  $$("[data-i18n]").forEach((element) => {
    const key = element.dataset.i18n;
    if (t(key)) element.textContent = t(key);
  });
  $$("[data-language]").forEach((button) => {
    button.classList.toggle("selected", button.dataset.language === state.language);
  });
  $("#validation-mode").value = state.mode;
  $("#top-project-name").textContent = state.projectDir
    ? state.projectDir.split(/[\\/]/).filter(Boolean).pop() || state.projectDir
    : t("no_project");
}

async function persistSettings() {
  const values = {
    language: state.language,
    theme: state.theme,
    projectDir: state.projectDir,
    planFile: state.planFile,
    mode: state.mode
  };
  await window.planGuard.saveSettings(values);
}

function payload() {
  return {
    project_dir: state.projectDir,
    plan_file: state.planFile || "PLAN.txt",
    mode: state.mode
  };
}

function clearProjectView() {
  $("#metric-done").textContent = "0";
  $("#metric-open").textContent = "0";
  $("#metric-total").textContent = "0";
  $("#progress-value").innerHTML = "0<span>%</span>";
  $("#progress-fill").style.width = "0%";
  $("#progress-caption").textContent = t("no_tasks_yet");
  $("#progress-ratio").textContent = "0 / 0";
  $("#task-count").textContent = "0";
  $("#tasks-body").innerHTML = "";
  const row = document.createElement("tr");
  row.className = "empty-row";
  const cell = document.createElement("td");
  cell.colSpan = 4;
  cell.textContent = t("select_plan_hint");
  row.appendChild(cell);
  $("#tasks-body").appendChild(row);
  $("#changed-files").innerHTML = '<div class="empty-state"></div>';
  $("#changed-files .empty-state").textContent = t("no_changes_yet");
  $("#changed-count").textContent = "0";
  $("#validation-results").innerHTML = '<div class="empty-state"></div>';
  $("#validation-results .empty-state").textContent = t("run_validation_hint");
  $("#result-indicator").className = "result-indicator";
  state.lastValidation = null;
}

function renderTasks(tasks, summary) {
  const total = Number(summary.total || 0);
  const done = Number(summary.done || 0);
  const opened = Number(summary.open || 0);
  const percent = total ? Math.round((done / total) * 100) : 0;

  $("#metric-done").textContent = String(done);
  $("#metric-open").textContent = String(opened);
  $("#metric-total").textContent = String(total);
  $("#task-count").textContent = String(total);
  $("#progress-value").innerHTML = String(percent) + "<span>%</span>";
  $("#progress-fill").style.width = String(percent) + "%";
  $("#progress-caption").textContent = state.language === "ru"
    ? done + " из " + total + " задач выполнено"
    : done + " of " + total + " tasks completed";
  $("#progress-ratio").textContent = done + " / " + total;

  const body = $("#tasks-body");
  body.replaceChildren();
  if (!tasks.length) {
    const row = document.createElement("tr");
    row.className = "empty-row";
    const cell = document.createElement("td");
    cell.colSpan = 4;
    cell.textContent = t("empty_plan_title");
    row.appendChild(cell);
    body.appendChild(row);
    return;
  }

  for (const task of tasks) {
    const row = document.createElement("tr");
    const statusCell = document.createElement("td");
    const status = document.createElement("span");
    status.className = "task-status" + (task.done ? " done" : "");
    status.textContent = task.done ? t("done") : t("open_status");
    statusCell.appendChild(status);

    const idCell = document.createElement("td");
    idCell.textContent = task.id || "";
    const titleCell = document.createElement("td");
    titleCell.textContent = task.title || "";
    const filesCell = document.createElement("td");
    filesCell.textContent = Array.isArray(task.files) ? task.files.join(", ") : "";

    row.append(statusCell, idCell, titleCell, filesCell);
    body.appendChild(row);
  }
}

function renderChangedFiles(files) {
  const container = $("#changed-files");
  container.replaceChildren();
  $("#changed-count").textContent = String(files.length);
  if (!files.length) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.textContent = t("no_changes_found");
    container.appendChild(empty);
    return;
  }

  for (const file of files) {
    const row = document.createElement("div");
    row.className = "file-item";
    const icon = document.createElement("span");
    icon.className = "file-item-icon";
    icon.textContent = "▤";
    const name = document.createElement("span");
    name.textContent = file;
    row.append(icon, name);
    container.appendChild(row);
  }
}

function formatValidationIssue(issue) {
  const file = String(issue.file || "");
  if (issue.code === "unplanned_file") {
    return t("issue_unplanned_file").replace("{file}", () => file);
  }
  if (issue.code === "completed_task_regression") {
    const values = {
      file,
      task_id: String(issue.task_id || "?"),
      task_title: String(issue.task_title || "")
    };
    return t("issue_completed_task_regression").replace(
      /\{(file|task_id|task_title)\}/g,
      (_match, key) => values[key]
    );
  }
  return issue.message || t("unknown_validation_issue");
}

function renderValidation(issues, changedFiles, counts) {
  state.lastValidation = { issues, changedFiles, counts };
  const container = $("#validation-results");
  container.replaceChildren();
  const indicator = $("#result-indicator");
  indicator.className = "result-indicator";

  if (!changedFiles.length) {
    const empty = document.createElement("div");
    empty.className = "result-item ok";
    empty.textContent = t("no_changes_found");
    container.appendChild(empty);
    indicator.classList.add("ok");
    return;
  }

  if (!issues.length) {
    const row = document.createElement("div");
    row.className = "result-item ok";
    const badge = document.createElement("span");
    badge.className = "result-badge";
    badge.textContent = "✓";
    const message = document.createElement("span");
    message.textContent = t("all_match");
    row.append(badge, message);
    container.appendChild(row);
    indicator.classList.add("ok");
    return;
  }

  const hasError = Number(counts.errors || 0) > 0;
  indicator.classList.add(hasError ? "error" : "warning");
  for (const issue of issues) {
    const row = document.createElement("div");
    row.className = "result-item " + (issue.level || "warning");
    const badge = document.createElement("span");
    badge.className = "result-badge";
    badge.textContent = issue.level === "error" ? "!" : "!";
    const message = document.createElement("span");
    message.textContent = formatValidationIssue(issue);
    row.append(badge, message);
    container.appendChild(row);
  }
  const summary = document.createElement("div");
  summary.className = "empty-state";
  summary.textContent = Number(counts.errors || 0) + " " + t("errors") + ", " +
    Number(counts.warnings || 0) + " " + t("warnings");
  container.appendChild(summary);
}

async function refreshProject() {
  if (!state.projectDir) {
    clearProjectView();
    setStatus(t("select_project_first"), "normal");
    return;
  }
  setBusy(true, t("loading"));
  try {
    const result = await window.planGuard.loadProject(payload());
    renderTasks(result.tasks || [], result.summary || {});
    $("#top-project-name").textContent = state.projectDir.split(/[\\/]/).filter(Boolean).pop() || state.projectDir;
    setStatus(t("loaded") + ": " + result.plan_file, "success");
  } catch (error) {
    clearProjectView();
    const message = error.message || t("failed");
    setStatus(message, "error");
  } finally {
    setBusy(false);
  }
}

async function validateProject() {
  if (!state.projectDir) {
    setStatus(t("select_project_first"), "error");
    return;
  }
  setBusy(true, t("checking"));
  try {
    const result = await window.planGuard.validateProject(payload());
    renderTasks(result.tasks || [], result.summary || {});
    renderChangedFiles(result.changed_files || []);
    renderValidation(result.issues || [], result.changed_files || [], result.counts || {});
    const count = (result.changed_files || []).length;
    const message = count + " " + t("changed") + " · " +
      Number(result.counts?.errors || 0) + " " + t("errors") + " · " +
      Number(result.counts?.warnings || 0) + " " + t("warnings");
    setStatus(t("validation_finished") + ": " + message, result.ok ? "success" : "error");
  } catch (error) {
    renderValidation([{ level: "error", message: error.message || t("failed") }], ["error"], { errors: 1, warnings: 0 });
    setStatus(error.message || t("failed"), "error");
  } finally {
    setBusy(false);
  }
}

async function chooseProject() {
  try {
    const selected = await window.planGuard.selectProject(state.projectDir);
    if (!selected) return;
    state.projectDir = selected;
    state.planFile = "PLAN.txt";
    $("#project-path").value = selected;
    $("#plan-path").value = state.planFile;
    applyLanguage();
    await persistSettings();
    await refreshProject();
  } catch (error) {
    setStatus(error.message || t("failed"), "error");
  }
}

async function choosePlan() {
  try {
    const selected = await window.planGuard.selectPlan(state.projectDir);
    if (!selected) return;
    state.planFile = selected;
    $("#plan-path").value = selected;
    await persistSettings();
    await refreshProject();
  } catch (error) {
    setStatus(error.message || t("failed"), "error");
  }
}

async function createPlan() {
  if (!state.projectDir) {
    setStatus(t("select_project_first"), "error");
    return;
  }
  try {
    const result = await window.planGuard.createPlan(payload());
    state.planFile = result.plan_file;
    $("#plan-path").value = result.plan_file;
    await persistSettings();
    await refreshProject();
    setStatus(t("plan_created") + " " + result.plan_file, "success");
  } catch (error) {
    setStatus(error.message || t("failed"), "error");
  }
}

async function openPlan() {
  const planFile = $("#plan-path").value.trim();
  if (!planFile) {
    setStatus(t("no_plan"), "error");
    return;
  }
  try {
    await window.planGuard.openPlan({ projectDir: state.projectDir, planFile });
    setStatus(t("plan_opened"), "success");
  } catch (error) {
    setStatus(error.message || t("failed"), "error");
  }
}

function showPage(name) {
  $$(".page").forEach((page) => page.classList.remove("active"));
  const target = $("#page-" + name);
  if (target) target.classList.add("active");
  $$(".nav-item").forEach((button) => button.classList.toggle("active", button.dataset.page === name));
}

async function updateLanguage(language) {
  state.language = language;
  applyLanguage();
  if (state.lastValidation) {
    const { issues, changedFiles, counts } = state.lastValidation;
    renderValidation(issues, changedFiles, counts);
  }
  await persistSettings();
}

async function updateTheme(theme) {
  state.theme = theme;
  applyTheme();
  await persistSettings();
}

async function initialize() {
  try {
    const [settings, info] = await Promise.all([
      window.planGuard.loadSettings(),
      window.planGuard.getInfo()
    ]);
    state.language = settings.language || "en";
    state.theme = settings.theme || "dark";
    state.projectDir = settings.projectDir || "";
    state.planFile = settings.planFile || "PLAN.txt";
    state.mode = settings.mode || "git";
    state.version = info.version || "0.5.2";

    $("#sidebar-version").textContent = state.version;
    $("#top-version").textContent = "v" + state.version;
    $("#footer-version").textContent = "PlanGuard · v" + state.version;
    $("#project-path").value = state.projectDir;
    $("#plan-path").value = state.planFile;
    $("#validation-mode").value = state.mode;
    applyLanguage();
    applyTheme();

    if (state.projectDir) await refreshProject();
    else {
      clearProjectView();
      setStatus(t("ready_to_start"));
    }
  } catch (error) {
    setStatus(error.message || t("failed"), "error");
  }
}

$("#browse-project").addEventListener("click", chooseProject);
$("#choose-plan").addEventListener("click", choosePlan);
$("#open-plan").addEventListener("click", openPlan);
$("#create-plan").addEventListener("click", createPlan);
$("#refresh-project").addEventListener("click", refreshProject);
$("#validate-project").addEventListener("click", validateProject);
$("#validation-mode").addEventListener("change", async (event) => {
  state.mode = event.target.value;
  await persistSettings();
  setStatus(t("validation_mode_saved"), "success");
});
$("#project-path").addEventListener("change", async (event) => {
  state.projectDir = event.target.value.trim();
  await persistSettings();
  await refreshProject();
});
$("#plan-path").addEventListener("change", async (event) => {
  state.planFile = event.target.value.trim() || "PLAN.txt";
  await persistSettings();
  await refreshProject();
});
$$("[data-page]").forEach((button) => button.addEventListener("click", () => showPage(button.dataset.page)));
$$("[data-language]").forEach((button) => button.addEventListener("click", () => updateLanguage(button.dataset.language)));
$$("[data-theme-choice]").forEach((button) => button.addEventListener("click", () => updateTheme(button.dataset.themeChoice)));

applyLanguage();
applyTheme();
initialize();
