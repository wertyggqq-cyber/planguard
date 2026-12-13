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
    issue_completed_task_snapshot_missing: "Задача #{task_id} '{task_title}' отмечена выполненной, но обязательные пути отсутствуют: {missing_paths}. Снимок защиты не создан.",
    issue_protection_baseline_missing: "Для выполненной задачи #{task_id} '{task_title}' нет доверенного снимка. Откройте задачу и завершите её через интерфейс, чтобы создать исходный снимок.",
    issue_protection_baseline_replaced: "Описание или список путей выполненной задачи #{task_id} изменились после создания снимка. Снимок помечен как недоверенный. Откройте задачу и завершите её через интерфейс, чтобы подтвердить новый исходный уровень.",
    issue_protection_manifest_untrusted: "Снимок задачи #{task_id} не имеет подтверждённой подлинности. Откройте задачу и завершите её через интерфейс, чтобы создать доверенный снимок.",
    issue_protection_manifest_invalid: "Манифест защиты задачи #{task_id} повреждён или имеет неверный формат.",
    issue_protection_manifest_invalid_path: "Манифест защиты содержит недопустимый путь для задачи #{task_id}.",
    issue_protected_parent_symlink: "Родительская папка защищённого пути заменена символической ссылкой: '{file}'.",
    issue_protected_path_replaced_by_symlink: "Защищённый путь заменён символической ссылкой: '{file}'.",
    issue_protected_symlink_added: "В защищённой папке появилась символическая ссылка: '{file}'.",
    issue_protection_snapshot_store_invalid: "Хранилище снимка задачи #{task_id} повреждено или содержит недопустимый путь.",
    issue_protection_backup_path_invalid: "Путь резервной копии для защищённого файла недопустим: '{file}'.",
    issue_protection_backup_modified: "Резервная копия защищённого файла изменена или отсутствует: '{file}'.",
    issue_protection_backup_directory_missing: "Папка в снимке защиты отсутствует: '{file}'.",
    tasks_ready_to_mark: "{count} открытых задач имеют все обязательные пути. Отметьте их выполненными, чтобы обновить прогресс.",
    no_tasks_ready: "Пока нет открытых задач со всеми найденными обязательными путями.",
    complete_ready_tasks: "Завершить готовые ({count})",
    batch_completed: "Завершено задач: {count}. Для каждой создан снимок защиты.",
    unknown_validation_issue: "Не удалось отобразить сообщение проверки",
    issue_unplanned_directory: "Папка '{file}' не указана ни в одной задаче плана",
    issue_planned_path_deleted: "Удалён путь из плана: '{file}'. Задача: #{task_id} '{task_title}'",
    issue_unplanned_path_deleted: "Удалён путь, не указанный в плане: '{file}'",
    issue_protected_folder_deleted: "Защищённая папка удалена: '{file}' (задача #{task_id})",
    issue_protected_file_deleted: "Защищённый файл удалён: '{file}' (задача #{task_id})",
    issue_protected_file_modified: "Защищённый файл изменён: '{file}' (задача #{task_id})",
    issue_protected_file_added: "В защищённой папке появился новый файл: '{file}' (задача #{task_id})",
    issue_protected_folder_added: "В защищённой папке создана новая папка: '{file}' (задача #{task_id})",
    restore_snapshot: "Восстановить снимок",
    folder: "Папка", file: "Файл", added: "Добавлен", modified: "Изменён", deleted: "Удалён",
    present: "В проекте",
    edit_plan: "Редактировать план", plan_editor_title: "Редактор плана",
    plan_editor_help: "Редактируйте PLAN.txt напрямую или добавьте задачу с обязательными путями.",
    stage_name: "Этап", new_task_title: "Название задачи", required_paths: "Обязательные файлы/папки",
    add_task: "Добавить задачу", save_plan: "Сохранить PLAN.txt", close_editor: "Закрыть",
    task_completed: "Задача отмечена выполненной; снимок обязательных путей сохранён.",
    task_reopened: "Задача снова открыта.", plan_saved: "PLAN.txt сохранён.",
    auto_refresh: "Автообновление каждые 5 секунд",
    paths_present: "Все обязательные пути найдены", paths_missing: "Не найдены: {paths}",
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
    issue_completed_task_snapshot_missing: "Task #{task_id} '{task_title}' is marked complete, but required paths are missing: {missing_paths}. No protection snapshot was created.",
    issue_protection_baseline_missing: "Completed task #{task_id} '{task_title}' has no trusted snapshot. Reopen the task and complete it through the interface to establish a baseline.",
    issue_protection_baseline_replaced: "The title or paths of completed task #{task_id} changed after its snapshot was created. The snapshot is now untrusted. Reopen the task and complete it through the interface to approve a new baseline.",
    issue_protection_manifest_untrusted: "The snapshot for task #{task_id} has no verified authenticity. Reopen the task and complete it through the interface to create a trusted snapshot.",
    issue_protection_manifest_invalid: "The protection manifest for task #{task_id} is damaged or has an invalid format.",
    issue_protection_manifest_invalid_path: "The protection manifest contains an invalid path for task #{task_id}.",
    issue_protected_parent_symlink: "A parent folder of a protected path was replaced by a symbolic link: '{file}'.",
    issue_protected_path_replaced_by_symlink: "A protected path was replaced by a symbolic link: '{file}'.",
    issue_protected_symlink_added: "A symbolic link appeared inside a protected folder: '{file}'.",
    issue_protection_snapshot_store_invalid: "The snapshot store for task #{task_id} is damaged or contains an invalid path.",
    issue_protection_backup_path_invalid: "The backup path for a protected file is invalid: '{file}'.",
    issue_protection_backup_modified: "A protected file backup was modified or is missing: '{file}'.",
    issue_protection_backup_directory_missing: "A directory is missing from the protection snapshot: '{file}'.",
    tasks_ready_to_mark: "{count} open tasks have all required paths. Mark them complete to update project progress.",
    no_tasks_ready: "No open tasks have all required paths yet.",
    complete_ready_tasks: "Complete ready tasks ({count})",
    batch_completed: "Completed tasks: {count}. A protection snapshot was created for each.",
    unknown_validation_issue: "Could not display this validation issue",
    issue_unplanned_directory: "Folder '{file}' is not listed in any plan task",
    issue_planned_path_deleted: "A planned path was deleted: '{file}'. Task: #{task_id} '{task_title}'",
    issue_unplanned_path_deleted: "A path not listed in the plan was deleted: '{file}'",
    issue_protected_folder_deleted: "A protected folder was deleted: '{file}' (task #{task_id})",
    issue_protected_file_deleted: "A protected file was deleted: '{file}' (task #{task_id})",
    issue_protected_file_modified: "A protected file was modified: '{file}' (task #{task_id})",
    issue_protected_file_added: "A new file appeared inside a protected folder: '{file}' (task #{task_id})",
    issue_protected_folder_added: "A new folder appeared inside a protected folder: '{file}' (task #{task_id})",
    restore_snapshot: "Restore snapshot",
    folder: "Folder", file: "File", added: "Added", modified: "Modified", deleted: "Deleted",
    present: "Present",
    edit_plan: "Edit plan", plan_editor_title: "Plan editor",
    plan_editor_help: "Edit PLAN.txt directly or add a task with required paths.",
    stage_name: "Stage", new_task_title: "Task title", required_paths: "Required files/folders",
    add_task: "Add task", save_plan: "Save PLAN.txt", close_editor: "Close",
    task_completed: "Task marked complete; a snapshot of required paths was saved.",
    task_reopened: "Task reopened.", plan_saved: "PLAN.txt saved.",
    auto_refresh: "Auto-refresh every 5 seconds",
    paths_present: "All required paths are present", paths_missing: "Missing: {paths}",
    empty_plan_title: "No tasks to display", empty_files_title: "No changed files yet"
  }
};

const state = {
  language: "en",
  theme: "dark",
  projectDir: "",
  planFile: "PLAN.txt",
  mode: "git",
  version: "0.6.0",
  busy: false,
  validationInFlight: false,
  lastValidation: null,
  planText: "",
  planEditorDirty: false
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
  $("#complete-ready-tasks").disabled = isBusy || Number($("#complete-ready-tasks").dataset.count || 0) === 0;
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
  $("#progress-readiness").textContent = t("no_tasks_ready");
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
  const readyCount = tasks.filter(task =>
    !task.done && Number(task.paths_required || 0) > 0 && task.paths_present
  ).length;
  $("#progress-readiness").textContent = readyCount
    ? t("tasks_ready_to_mark").replace("{count}", String(readyCount))
    : t("no_tasks_ready");
  const completeReadyButton = $("#complete-ready-tasks");
  completeReadyButton.dataset.count = String(readyCount);
  completeReadyButton.textContent = t("complete_ready_tasks").replace("{count}", String(readyCount));
  completeReadyButton.disabled = state.busy || readyCount === 0;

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
    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.className = "task-completion-toggle";
    checkbox.checked = Boolean(task.done);
    checkbox.setAttribute("aria-label", (task.done ? t("done") : t("open_status")) + " " + (task.title || ""));
    checkbox.addEventListener("change", () => setTaskCompletion(task.id, checkbox.checked));
    const status = document.createElement("span");
    status.className = "task-status" + (task.done ? " done" : "");
    status.textContent = task.done ? t("done") : t("open_status");
    statusCell.append(checkbox, status);

    const idCell = document.createElement("td");
    idCell.textContent = task.id || "";
    const titleCell = document.createElement("td");
    titleCell.textContent = task.title || "";
    const filesCell = document.createElement("td");
    filesCell.className = "task-files-cell";
    const paths = Array.isArray(task.files) ? task.files : [];
    const fileNames = document.createElement("span");
    fileNames.textContent = paths.join(", ");
    filesCell.appendChild(fileNames);
    if (paths.length) {
      const pathState = document.createElement("small");
      pathState.className = "task-path-state " + (task.paths_present ? "ready" : "missing");
      pathState.textContent = task.paths_present
        ? t("paths_present")
        : t("paths_missing").replace("{paths}", (task.missing_paths || []).join(", "));
      filesCell.appendChild(pathState);
      if (!task.done && !task.paths_present) {
        checkbox.disabled = true;
        checkbox.title = pathState.textContent;
      }
    }

    row.append(statusCell, idCell, titleCell, filesCell);
    body.appendChild(row);
  }
}

function renderChangedFiles(files) {
  const entries = (files || []).map(item => typeof item === "string"
    ? { path: item, kind: "file", status: "modified" }
    : item);
  const container = $("#changed-files");
  container.replaceChildren();
  $("#changed-count").textContent = String(entries.length);
  if (!entries.length) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.textContent = t("no_changes_found");
    container.appendChild(empty);
    return;
  }

  for (const entry of entries) {
    const row = document.createElement("div");
    row.className = "file-item";
    const icon = document.createElement("span");
    icon.className = "file-item-icon";
    icon.textContent = entry.kind === "directory" ? "▰" : "▤";
    const name = document.createElement("span");
    name.className = "file-item-name";
    name.textContent = entry.path;
    const meta = document.createElement("span");
    meta.className = "file-item-status " + (entry.status || "present");
    meta.textContent = t(entry.status || "modified");
    row.append(icon, name, meta);
    container.appendChild(row);
  }
}

function formatValidationIssue(issue) {
  const values = {
    file: String(issue.file || ""),
    task_id: String(issue.task_id || "?"),
    task_title: String(issue.task_title || ""),
    missing_paths: Array.isArray(issue.missing_paths) ? issue.missing_paths.join(", ") : ""
  };
  const templates = {
    unplanned_file: "issue_unplanned_file",
    unplanned_directory: "issue_unplanned_directory",
    planned_path_deleted: "issue_planned_path_deleted",
    unplanned_path_deleted: "issue_unplanned_path_deleted",
    protected_folder_deleted: "issue_protected_folder_deleted",
    protected_file_deleted: "issue_protected_file_deleted",
    protected_file_modified: "issue_protected_file_modified",
    protected_file_added: "issue_protected_file_added",
    protected_folder_added: "issue_protected_folder_added",
    completed_task_regression: "issue_completed_task_regression",
    completed_task_snapshot_missing: "issue_completed_task_snapshot_missing",
    protection_baseline_missing: "issue_protection_baseline_missing",
    protection_baseline_replaced: "issue_protection_baseline_replaced",
    protection_manifest_untrusted: "issue_protection_manifest_untrusted",
    protection_manifest_invalid: "issue_protection_manifest_invalid",
    protection_manifest_invalid_path: "issue_protection_manifest_invalid_path",
    protected_parent_symlink: "issue_protected_parent_symlink",
    protected_path_replaced_by_symlink: "issue_protected_path_replaced_by_symlink",
    protected_symlink_added: "issue_protected_symlink_added",
    protection_snapshot_store_invalid: "issue_protection_snapshot_store_invalid",
    protection_backup_path_invalid: "issue_protection_backup_path_invalid",
    protection_backup_modified: "issue_protection_backup_modified",
    protection_backup_directory_missing: "issue_protection_backup_directory_missing"
  };
  const key = templates[issue.code];
  if (key) {
    return t(key).replace(/\{(file|task_id|task_title|missing_paths)\}/g, (_match, name) => values[name]);
  }
  return issue.message || t("unknown_validation_issue");
}

function renderValidation(issues, changedFiles, counts) {
  state.lastValidation = { issues, changedFiles, counts };
  const container = $("#validation-results");
  container.replaceChildren();
  const indicator = $("#result-indicator");
  indicator.className = "result-indicator";

  if (!changedFiles.length && !issues.length) {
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
    if (issue.restore_available) {
      const restore = document.createElement("button");
      restore.type = "button";
      restore.className = "button button-tertiary restore-snapshot-button";
      restore.textContent = t("restore_snapshot");
      restore.addEventListener("click", async () => {
        restore.disabled = true;
        try {
          await window.planGuard.restoreProtectedPath({
            project_dir: state.projectDir,
            plan_file: state.planFile,
            task_id: issue.task_id,
            path: issue.file
          });
          await validateProject({ silent: true });
        } catch (error) {
          setStatus(error.message || t("failed"), "error");
          restore.disabled = false;
        }
      });
      row.appendChild(restore);
    }
    container.appendChild(row);
  }
  const summary = document.createElement("div");
  summary.className = "empty-state";
  summary.textContent = Number(counts.errors || 0) + " " + t("errors") + ", " +
    Number(counts.warnings || 0) + " " + t("warnings");
  container.appendChild(summary);
}

async function refreshProject(options = {}) {
  if (!state.projectDir) {
    clearProjectView();
    setStatus(t("select_project_first"), "normal");
    return;
  }
  setBusy(true, t("loading"));
  try {
    const result = await window.planGuard.loadProject(payload());
    state.planText = result.plan_text || "";
    if (!state.planEditorDirty) $("#plan-source").value = state.planText;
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

async function validateProject(options = {}) {
  const silent = Boolean(options.silent);
  if (!state.projectDir || state.busy || state.validationInFlight || state.planEditorDirty) return;
  state.validationInFlight = true;
  setBusy(true, silent ? undefined : t("checking"));
  try {
    const result = await window.planGuard.validateProject(payload());
    state.planText = result.plan_text || state.planText;
    if (!state.planEditorDirty && $("#plan-source")) $("#plan-source").value = state.planText;
    renderTasks(result.tasks || [], result.summary || {});
    renderChangedFiles(result.changed_entries || result.changed_files || []);
    renderValidation(result.issues || [], result.changed_files || [], result.counts || {});
    const count = (result.changed_entries || result.changed_files || []).length;
    const message = count + " " + t("changed") + " · " +
      Number(result.counts?.errors || 0) + " " + t("errors") + " · " +
      Number(result.counts?.warnings || 0) + " " + t("warnings");
    if (!silent) setStatus(t("validation_finished") + ": " + message, result.ok ? "success" : "error");
  } catch (error) {
    if (!silent) {
      renderValidation([{ level: "error", message: error.message || t("failed") }], ["error"], { errors: 1, warnings: 0 });
      setStatus(error.message || t("failed"), "error");
    }
  } finally {
    state.validationInFlight = false;
    setBusy(false);
  }
}

async function setTaskCompletion(taskId, done) {
  if (!state.projectDir) return;
  try {
    setBusy(true, t("checking"));
    const result = await window.planGuard.setTaskStatus({
      project_dir: state.projectDir,
      plan_file: state.planFile,
      task_id: taskId,
      done
    });
    state.planText = result.plan_text || state.planText;
    renderTasks(result.tasks || [], result.summary || {});
    if (!state.planEditorDirty) $("#plan-source").value = state.planText;
    setStatus(done ? t("task_completed") : t("task_reopened"), "success");
  } catch (error) {
    setStatus(error.message || t("failed"), "error");
    await refreshProject();
  } finally {
    setBusy(false);
  }
  await validateProject({ silent: true });
}


async function completeReadyTasks() {
  if (!state.projectDir || state.busy) return;
  const readyCount = Number($("#complete-ready-tasks").dataset.count || 0);
  if (!readyCount) return;
  try {
    setBusy(true, t("checking"));
    const result = await window.planGuard.completeReadyTasks({
      project_dir: state.projectDir,
      plan_file: state.planFile
    });
    state.planText = result.plan_text || state.planText;
    renderTasks(result.tasks || [], result.summary || {});
    if (!state.planEditorDirty) $("#plan-source").value = state.planText;
    setStatus(
      t("batch_completed").replace("{count}", String(result.completed_count || 0)),
      "success"
    );
  } catch (error) {
    setStatus(error.message || t("failed"), "error");
    await refreshProject();
  } finally {
    setBusy(false);
  }
  await validateProject({ silent: true });
}

function openPlanEditor() {
  if (!state.projectDir) {
    setStatus(t("select_project_first"), "error");
    return;
  }
  $("#plan-source").value = state.planText;
  state.planEditorDirty = false;
  $("#plan-editor").hidden = false;
  $("#plan-editor").scrollIntoView({ behavior: "smooth", block: "start" });
}

function closePlanEditor() {
  $("#plan-editor").hidden = true;
  state.planEditorDirty = false;
  $("#plan-source").value = state.planText;
}

function addPlanTask() {
  const title = $("#new-task-title").value.trim().replace(/[\r\n]+/g, " ");
  const stage = $("#new-task-stage").value.trim().replace(/[\r\n]+/g, " ");
  const paths = $("#new-task-paths").value.split(",").map(value => value.trim()).filter(Boolean);
  if (!title || !paths.length) {
    setStatus(t("new_task_title") + " / " + t("required_paths") + " — " + t("failed"), "error");
    return;
  }
  if (paths.some(value => value.startsWith("/") || /^[A-Za-z]:/.test(value) || value.split(/[\\/]/).includes(".."))) {
    setStatus(t("required_paths") + " — " + t("failed"), "error");
    return;
  }
  const textarea = $("#plan-source");
  const lines = textarea.value.replace(/\s*$/, "").split(/\r?\n/);
  let lastStage = "";
  for (let i = lines.length - 1; i >= 0; i--) {
    const match = lines[i].match(/^\s*##\s+(.+)\s*$/);
    if (match) { lastStage = match[1].trim(); break; }
  }
  if (stage && stage !== lastStage) lines.push("", "## " + stage);
  else if (!lastStage) lines.push("", "## " + (stage || (state.language === "ru" ? "Дополнительные задачи" : "Additional tasks")));
  lines.push("- [ ] " + title + " [files: " + paths.join(", ") + "]");
  textarea.value = lines.join("\n") + "\n";
  state.planEditorDirty = true;
  $("#new-task-title").value = "";
  $("#new-task-paths").value = "";
}

async function savePlanEditor() {
  if (!state.projectDir) return;
  try {
    setBusy(true, t("checking"));
    const result = await window.planGuard.savePlan({
      project_dir: state.projectDir,
      plan_file: state.planFile,
      text: $("#plan-source").value
    });
    state.planText = result.plan_text || $("#plan-source").value;
    state.planEditorDirty = false;
    $("#plan-source").value = state.planText;
    renderTasks(result.tasks || [], result.summary || {});
    setStatus(t("plan_saved"), "success");
  } catch (error) {
    setStatus(error.message || t("failed"), "error");
  } finally {
    setBusy(false);
  }
  await validateProject({ silent: true });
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
    state.version = info.version || "0.6.0";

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
$("#complete-ready-tasks").addEventListener("click", completeReadyTasks);
$("#edit-plan").addEventListener("click", openPlanEditor);
$("#close-plan-editor").addEventListener("click", closePlanEditor);
$("#add-plan-task").addEventListener("click", addPlanTask);
$("#save-plan").addEventListener("click", savePlanEditor);
$("#plan-source").addEventListener("input", () => { state.planEditorDirty = true; });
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

window.setInterval(() => {
  if (!state.busy && state.projectDir && !state.planEditorDirty &&
      document.visibilityState === "visible") {
    validateProject({ silent: true });
  }
}, 5000);
