const { app, BrowserWindow, dialog, ipcMain, shell } = require("electron");
const { spawn } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const readline = require("node:readline");
const os = require("node:os");
const crypto = require("node:crypto");

let mainWindow = null;
let backendProcess = null;
let backendReady = null;
let nextRequestId = 1;
const pendingRequests = new Map();

const DEFAULT_SETTINGS = {
  language: "en",
  theme: "dark",
  projectDir: "",
  planFile: "PLAN.txt",
  mode: "git"
};

function settingsFile() {
  return path.join(app.getPath("userData"), "settings.json");
}

function normalizeSettings(input) {
  const value = input && typeof input === "object" ? input : {};
  return {
    language: ["ru", "en"].includes(value.language) ? value.language : DEFAULT_SETTINGS.language,
    theme: ["dark", "light"].includes(value.theme) ? value.theme : DEFAULT_SETTINGS.theme,
    projectDir: typeof value.projectDir === "string" ? value.projectDir : DEFAULT_SETTINGS.projectDir,
    planFile: typeof value.planFile === "string" ? value.planFile : DEFAULT_SETTINGS.planFile,
    mode: ["git", "nogit"].includes(value.mode) ? value.mode : DEFAULT_SETTINGS.mode
  };
}

async function loadSettings() {
  try {
    const content = await fs.promises.readFile(settingsFile(), "utf8");
    return normalizeSettings(JSON.parse(content));
  } catch {
    return { ...DEFAULT_SETTINGS };
  }
}

async function saveSettings(input) {
  const settings = normalizeSettings(input);
  const target = settingsFile();
  await fs.promises.mkdir(path.dirname(target), { recursive: true });
  await fs.promises.writeFile(target, JSON.stringify(settings, null, 2), "utf8");
  return settings;
}

function backendLaunchSpec() {
  if (app.isPackaged) {
    const filename = process.platform === "win32"
      ? "planguard-backend.exe"
      : "planguard-backend";
    const executable = path.join(process.resourcesPath, "backend", filename);
    if (!fs.existsSync(executable)) {
      throw new Error("The bundled PlanGuard Python backend is missing: " + executable);
    }
    return { command: executable, args: [], cwd: path.dirname(executable) };
  }

  const repoRoot = path.resolve(__dirname, "..", "..");
  const python = process.env.PYTHON || (process.platform === "win32" ? "python" : "python3");
  return {
    command: python,
    args: ["-m", "planguard.electron_backend"],
    cwd: repoRoot
  };
}

function rejectPendingRequests(message) {
  for (const [id, pending] of pendingRequests.entries()) {
    clearTimeout(pending.timer);
    pending.reject(new Error(message));
    pendingRequests.delete(id);
  }
}

function startBackend() {
  if (backendReady) return backendReady;

  backendReady = new Promise((resolve, reject) => {
    let settled = false;
    const spec = backendLaunchSpec();
    backendProcess = spawn(spec.command, spec.args, {
      cwd: spec.cwd,
      stdio: ["pipe", "pipe", "pipe"],
      windowsHide: true,
      env: { ...process.env, PYTHONUNBUFFERED: "1" }
    });

    backendProcess.once("spawn", () => {
      settled = true;
      resolve();
    });

    backendProcess.once("error", (error) => {
      if (!settled) {
        settled = true;
        reject(new Error("Could not start the PlanGuard backend: " + error.message));
      }
      rejectPendingRequests("PlanGuard backend process failed.");
    });

    const output = readline.createInterface({ input: backendProcess.stdout });
    output.on("line", (line) => {
      let response;
      try {
        response = JSON.parse(line);
      } catch {
        if (!app.isPackaged) console.error("Invalid backend response:", line);
        return;
      }

      const pending = pendingRequests.get(response.id);
      if (!pending) return;
      clearTimeout(pending.timer);
      pendingRequests.delete(response.id);

      if (response.ok) pending.resolve(response.data);
      else pending.reject(new Error(response.error || "Backend request failed."));
    });

    backendProcess.stderr.on("data", (chunk) => {
      if (!app.isPackaged) console.error("[PlanGuard backend]", chunk.toString());
    });

    backendProcess.once("exit", (code, signal) => {
      const reason = "PlanGuard backend stopped (code " + code + ", signal " + signal + ").";
      rejectPendingRequests(reason);
      if (!settled) {
        settled = true;
        reject(new Error(reason));
      }
      backendReady = null;
      backendProcess = null;
    });
  });

  return backendReady;
}

async function requestBackend(method, payload = {}) {
  await startBackend();
  if (!backendProcess || !backendProcess.stdin.writable) {
    throw new Error("PlanGuard backend is not available.");
  }

  const id = nextRequestId++;
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => {
      pendingRequests.delete(id);
      reject(new Error("The request took too long. Try again or choose a smaller project folder."));
    }, 120000);

    pendingRequests.set(id, { resolve, reject, timer });
    const line = JSON.stringify({ id, method, payload }) + "\n";
    backendProcess.stdin.write(line, "utf8", (error) => {
      if (!error) return;
      clearTimeout(timer);
      pendingRequests.delete(id);
      reject(error);
    });
  });
}

function withProtectionStorage(payload) {
  if (!payload || typeof payload !== "object" || typeof payload.project_dir !== "string") {
    return payload;
  }
  const projectPath = path.resolve(payload.project_dir);
  const canonicalPath = fs.realpathSync(projectPath);
  const normalizedPath = process.platform === "win32" ? canonicalPath.toLowerCase() : canonicalPath;
  const projectKey = crypto.createHash("sha256").update(normalizedPath, "utf8").digest("hex");
  const userDataDir = app.getPath("userData");
  const protectionDir = path.join(userDataDir, "protection", projectKey);
  const protectionKeyFile = path.join(
    userDataDir, "protection-keys", `${projectKey}.key`
  );
  return {
    ...payload,
    protection_dir: protectionDir,
    protection_key_file: protectionKeyFile
  };
}

let monitoredPlan = null;
let planDeletionTimer = null;
let planDeletionCheckInFlight = false;

const PLAN_DELETION_NOTICE_MARKER = "[PlanGuard PLAN.txt deletion notice]";

async function writePlanDeletionNotice(projectDir) {
  const noticePath = path.join(projectDir, "README.txt");
  const notice = [
    PLAN_DELETION_NOTICE_MARKER,
    "",
    "# PlanGuard: PLAN.txt",
    "",
    "Удалять PLAN.txt нельзя. Этот файл содержит план проекта и необходим для корректной работы PlanGuard.",
    "Если файл был удалён случайно, восстановите его из резервной копии.",
    "",
    "Do not delete PLAN.txt. This file contains the project plan and is required by PlanGuard.",
    "If it was deleted accidentally, restore it from a backup.",
    "",
    "Detected at: " + new Date().toISOString(),
    ""
  ].join("\n");

  try {
    await fs.promises.writeFile(noticePath, notice, { encoding: "utf8", flag: "wx" });
  } catch (error) {
    if (!error || error.code !== "EEXIST") throw error;
    const existing = await fs.promises.readFile(noticePath, "utf8");
    if (!existing.includes(PLAN_DELETION_NOTICE_MARKER)) {
      await fs.promises.appendFile(noticePath, "\n" + notice, "utf8");
    }
  }
}

function checkMonitoredPlan() {
  if (!monitoredPlan || planDeletionCheckInFlight) return;
  const current = monitoredPlan;
  planDeletionCheckInFlight = true;
  fs.promises.stat(current.planPath).then((info) => {
    if (monitoredPlan !== current) return;
    if (!info.isFile()) throw Object.assign(new Error("Plan path is not a file"), { code: "ENOENT" });
    current.wasPresent = true;
  }).catch((error) => {
    if (
      monitoredPlan === current
      && error
      && error.code === "ENOENT"
      && current.wasPresent
      && !current.noticeWritten
    ) {
      current.noticeWritten = true;
      writePlanDeletionNotice(current.projectDir).catch((noticeError) => {
        current.noticeWritten = false;
        if (!app.isPackaged) console.error("Could not create PLAN.txt deletion notice:", noticeError);
      });
    }
  }).finally(() => {
    planDeletionCheckInFlight = false;
  });
}

function startPlanDeletionMonitor(payload) {
  if (planDeletionTimer) clearInterval(planDeletionTimer);
  planDeletionTimer = null;
  monitoredPlan = null;

  if (!payload || typeof payload.project_dir !== "string" || !payload.project_dir.trim()) return;
  const projectDir = path.resolve(payload.project_dir);
  const configuredPlan = typeof payload.plan_file === "string" && payload.plan_file.trim()
    ? payload.plan_file.trim()
    : "PLAN.txt";
  const planPath = path.isAbsolute(configuredPlan)
    ? path.resolve(configuredPlan)
    : path.resolve(projectDir, configuredPlan);

  if (path.basename(planPath).toLowerCase() !== "plan.txt") return;
  try {
    if (!fs.statSync(projectDir).isDirectory() || !fs.statSync(planPath).isFile()) return;
  } catch {
    return;
  }

  monitoredPlan = { projectDir, planPath, wasPresent: true, noticeWritten: false };
  planDeletionTimer = setInterval(checkMonitoredPlan, 500);
  if (typeof planDeletionTimer.unref === "function") planDeletionTimer.unref();
}

function registerIpcHandlers() {
  ipcMain.handle("app:info", () => ({
    version: app.getVersion(),
    platform: process.platform,
    architecture: process.arch
  }));

  ipcMain.handle("settings:load", () => loadSettings());
  ipcMain.handle("settings:save", (_event, input) => saveSettings(input));

  ipcMain.handle("dialog:select-project", async (_event, currentPath) => {
    const result = await dialog.showOpenDialog(mainWindow, {
      title: "Choose project folder",
      defaultPath: typeof currentPath === "string" ? currentPath : os.homedir(),
      properties: ["openDirectory", "createDirectory"]
    });
    return result.canceled ? null : result.filePaths[0];
  });

  ipcMain.handle("dialog:select-plan", async (_event, currentPath) => {
    const result = await dialog.showOpenDialog(mainWindow, {
      title: "Choose plan file",
      defaultPath: typeof currentPath === "string" && currentPath ? currentPath : os.homedir(),
      properties: ["openFile"],
      filters: [
        { name: "Plan files", extensions: ["txt", "md"] },
        { name: "All files", extensions: ["*"] }
      ]
    });
    return result.canceled ? null : result.filePaths[0];
  });

  ipcMain.handle("plan:load", async (_event, payload) => {
    const result = await requestBackend("load_project", payload);
    startPlanDeletionMonitor(payload);
    return result;
  });
  ipcMain.handle("plan:validate", (_event, payload) =>
    requestBackend("validate_project", withProtectionStorage(payload)));
  ipcMain.handle("plan:create", (_event, payload) => requestBackend("create_plan", payload));
  ipcMain.handle("plan:save", (_event, payload) =>
    requestBackend("save_plan", withProtectionStorage(payload)));
  ipcMain.handle("plan:task-status", (_event, payload) =>
    requestBackend("set_task_status", withProtectionStorage(payload)));
  ipcMain.handle("plan:complete-ready-tasks", (_event, payload) =>
    requestBackend("complete_ready_tasks", withProtectionStorage(payload)));
  ipcMain.handle("protection:restore", (_event, payload) =>
    requestBackend("restore_protected_path", withProtectionStorage(payload)));

  ipcMain.handle("plan:open", async (_event, input) => {
    if (!input || typeof input !== "object" || typeof input.planFile !== "string") {
      throw new Error("Select a valid plan file first.");
    }

    const projectDir = typeof input.projectDir === "string" ? input.projectDir : "";
    const planFile = path.isAbsolute(input.planFile)
      ? path.resolve(input.planFile)
      : path.resolve(projectDir || app.getPath("documents"), input.planFile);

    if (!fs.existsSync(planFile) || !fs.statSync(planFile).isFile()) {
      throw new Error("Plan file not found: " + planFile);
    }

    const error = await shell.openPath(planFile);
    if (error) throw new Error(error);
    return { opened: true, planFile };
  });
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1440,
    height: 940,
    minWidth: 1080,
    minHeight: 720,
    show: false,
    backgroundColor: "#0d1020",
    title: "PlanGuard",
    webPreferences: {
      preload: path.join(__dirname, "preload.cjs"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true
    }
  });

  mainWindow.webContents.setWindowOpenHandler(() => ({ action: "deny" }));
  mainWindow.webContents.on("will-navigate", (event, url) => {
    if (!url.startsWith("file://")) event.preventDefault();
  });
  mainWindow.loadFile(path.join(__dirname, "..", "src", "index.html"));
  mainWindow.once("ready-to-show", () => mainWindow.show());
  mainWindow.on("closed", () => {
    mainWindow = null;
  });
}

const hasLock = app.requestSingleInstanceLock();
if (!hasLock) {
  app.quit();
} else {
  app.on("second-instance", () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore();
      mainWindow.focus();
    }
  });

  registerIpcHandlers();

  app.whenReady().then(async () => {
    try {
      await startBackend();
      const backendInfo = await requestBackend("get_version");
      if (backendInfo.version !== app.getVersion()) {
        throw new Error(
          "Desktop/backend version mismatch: " + app.getVersion() + " vs " + backendInfo.version
        );
      }
      createWindow();
    } catch (error) {
      await dialog.showMessageBox({
        type: "error",
        title: "PlanGuard could not start",
        message: "The application could not start its Python component.",
        detail: error.message,
        buttons: ["Close"]
      });
      app.quit();
    }
  });

  app.on("before-quit", () => {
    if (planDeletionTimer) clearInterval(planDeletionTimer);
    planDeletionTimer = null;
    monitoredPlan = null;
    if (backendProcess && !backendProcess.killed) backendProcess.kill();
  });

  app.on("window-all-closed", () => {
    if (process.platform !== "darwin") app.quit();
  });

  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0 && backendProcess) createWindow();
  });
}
