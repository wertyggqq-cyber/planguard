"""PyInstaller entry point for the PlanGuard Windows executable."""

from planguard.cli import main


if __name__ == "__main__":
    raise SystemExit(main())
