const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("planGuard", Object.freeze({
  getInfo: () => ipcRenderer.invoke("app:info"),
  loadSettings: () => ipcRenderer.invoke("settings:load"),
  saveSettings: (settings) => ipcRenderer.invoke("settings:save", settings),
  selectProject: (currentPath) => ipcRenderer.invoke("dialog:select-project", currentPath),
  selectPlan: (currentPath) => ipcRenderer.invoke("dialog:select-plan", currentPath),
  openPlan: (planFile) => ipcRenderer.invoke("plan:open", planFile),
  loadProject: (payload) => ipcRenderer.invoke("plan:load", payload),
  validateProject: (payload) => ipcRenderer.invoke("plan:validate", payload),
  createPlan: (payload) => ipcRenderer.invoke("plan:create", payload)
}));
