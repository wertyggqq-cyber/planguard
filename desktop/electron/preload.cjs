const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("planGuard", Object.freeze({
  getInfo: () => ipcRenderer.invoke("app:info"),
  loadSettings: () => ipcRenderer.invoke("settings:load"),
  saveSettings: (settings) => ipcRenderer.invoke("settings:save", settings),
  selectProject: (currentPath) => ipcRenderer.invoke("dialog:select-project", currentPath),
  selectPlan: (currentPath) => ipcRenderer.invoke("dialog:select-plan", currentPath),
  openPlan: (payload) => ipcRenderer.invoke("plan:open", payload),
  loadProject: (payload) => ipcRenderer.invoke("plan:load", payload),
  validateProject: (payload) => ipcRenderer.invoke("plan:validate", payload),
  createPlan: (payload) => ipcRenderer.invoke("plan:create", payload),
  savePlan: (payload) => ipcRenderer.invoke("plan:save", payload),
  setTaskStatus: (payload) => ipcRenderer.invoke("plan:task-status", payload),
  completeReadyTasks: (payload) => ipcRenderer.invoke("plan:complete-ready-tasks", payload),
  restoreProtectedPath: (payload) => ipcRenderer.invoke("protection:restore", payload)
}));
