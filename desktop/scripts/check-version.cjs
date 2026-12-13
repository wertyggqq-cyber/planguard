const fs = require("node:fs");
const path = require("node:path");
const packageJson = require("../package.json");
const root = path.resolve(__dirname, "..", "..");
const pyproject = fs.readFileSync(path.join(root, "pyproject.toml"), "utf8");
const match = pyproject.match(/^version\s*=\s*"([^"]+)"/m);

if (!match) throw new Error("Could not read the Python package version.");
if (match[1] !== packageJson.version) {
  throw new Error("Version mismatch: pyproject.toml is " + match[1] +
    ", desktop/package.json is " + packageJson.version);
}
process.stdout.write("Version check passed: " + match[1] + "\n");
