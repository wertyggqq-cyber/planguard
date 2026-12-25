const path = require("node:path");

const backendName = process.platform === "win32"
  ? "planguard-backend.exe"
  : "planguard-backend";

module.exports = {
  appId: "io.planguard.desktop",
  productName: "PlanGuard",
  directories: {
    output: "release"
  },
  files: [
    "electron/**/*",
    "src/**/*",
    "package.json"
  ],
  extraResources: [
    {
      from: path.resolve(__dirname, "..", "dist", backendName),
      to: path.join("backend", backendName)
    }
  ],
  asar: true,
  artifactName: "PlanGuard-${version}-${arch}.${ext}",
  win: {
    target: [
      {
        target: "nsis",
        arch: ["x64"]
      }
    ]
  },
  nsis: {
    artifactName: "PlanGuard-${version}-windows-${arch}-Setup.${ext}",
    oneClick: false,
    perMachine: false,
    allowToChangeInstallationDirectory: true,
    createDesktopShortcut: true,
    createStartMenuShortcut: true,
    shortcutName: "PlanGuard",
    uninstallDisplayName: "PlanGuard"
  },
  linux: {
    target: ["AppImage", "tar.gz"],
    category: "Development",
    synopsis: "Project plan and change validator",
    description: "Track project plans and validate changed files.",
    artifactName: "PlanGuard-${version}-linux-${arch}.${ext}"
  },
  mac: {
    target: ["dmg", "zip"],
    category: "public.app-category.developer-tools",
    artifactName: "PlanGuard-${version}-macos-${arch}.${ext}"
  }
};
