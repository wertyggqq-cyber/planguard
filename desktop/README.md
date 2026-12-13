# PlanGuard Desktop

The desktop application uses Electron for the window and HTML/CSS/JavaScript interface. The existing Python parser, Git integration, and validator run in a bundled PyInstaller sidecar process.

## Developer setup

Requirements for contributors only:

- Python 3.12+
- Node.js 24+
- npm

From the repository root:

```bash
python -m pip install -e .
python -m pip install pyinstaller
python -m PyInstaller --clean --noconfirm --onefile --console --name planguard-backend --paths . packaging/electron_backend_entry.py
cd desktop
npm install
npm run check
npm start
```

In development, Electron starts the backend with the local Python interpreter. Release packages instead include the PyInstaller backend under Electron resources and do not require Python or Node.js on the user's computer.

## Package locally

Build the Python backend first, then run one command on the target operating system:

```bash
npm run dist:win
npm run dist:linux
npm run dist:mac
```

electron-builder uses the host platform and architecture. The release workflow builds Windows x64, Linux x64, macOS Intel x64, and macOS Apple Silicon arm64 on native runners.

## Architecture and security

- The renderer has no Node.js integration.
- Context isolation and sandboxing are enabled.
- The preload script exposes a small, explicit API; it does not expose raw IPC.
- The renderer communicates with the Python process through request/response JSON lines on stdin/stdout. No local HTTP listener or open port is created.
- The Python process supports only plan loading, plan creation, and project validation operations.
- Settings are stored in Electron's per-user application data directory.
