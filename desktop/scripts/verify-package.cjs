const fs = require("node:fs");
const path = require("node:path");

const releaseDir = path.join(__dirname, "..", "release");
const backendName = process.platform === "win32"
  ? "planguard-backend.exe"
  : "planguard-backend";

function findFile(directory, filename) {
  if (!fs.existsSync(directory)) return null;
  for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
    const candidate = path.join(directory, entry.name);
    if (entry.isFile() && entry.name === filename) return candidate;
    if (entry.isDirectory()) {
      const match = findFile(candidate, filename);
      if (match) return match;
    }
  }
  return null;
}

const backend = findFile(releaseDir, backendName);
if (!backend) {
  throw new Error("Packaged Python backend was not found in the Electron application.");
}
if (fs.statSync(backend).size < 1024 * 1024) {
  throw new Error("Packaged Python backend is unexpectedly small.");
}
process.stdout.write("Verified bundled backend: " + backend + "\n");
