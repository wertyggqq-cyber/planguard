"""PyInstaller entry point for the Electron Python sidecar."""
from planguard.electron_backend import main


if __name__ == "__main__":
    raise SystemExit(main())
