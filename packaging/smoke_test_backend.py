"""Smoke-test a PyInstaller-bundled PlanGuard JSON-lines backend."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from planguard import __version__


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: smoke_test_backend.py PATH_TO_BACKEND")

    executable = Path(sys.argv[1]).resolve()
    if not executable.is_file():
        raise SystemExit(f"Backend executable not found: {executable}")

    request = json.dumps(
        {"id": 1, "method": "get_version", "payload": {}}
    ) + "\n"
    try:
        completed = subprocess.run(
            [str(executable)],
            input=request,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=45,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SystemExit(f"Backend smoke test could not run: {exc}") from exc

    if completed.returncode != 0:
        raise SystemExit(
            "Backend exited with code "
            + str(completed.returncode)
            + ". stderr: "
            + completed.stderr[-2000:]
        )

    lines = [line for line in completed.stdout.splitlines() if line.strip()]
    if len(lines) != 1:
        raise SystemExit(
            "Backend should return exactly one JSON line; got "
            + str(len(lines))
            + ". stdout: "
            + completed.stdout[-2000:]
        )

    try:
        response = json.loads(lines[0])
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Backend returned invalid JSON: {exc}") from exc

    if response.get("id") != 1 or response.get("ok") is not True:
        raise SystemExit(f"Backend returned an unsuccessful response: {response!r}")

    actual_version = response.get("data", {}).get("version")
    if actual_version != __version__:
        raise SystemExit(
            f"Backend version {actual_version!r} does not match package version {__version__!r}."
        )

    print(f"Bundled backend smoke test passed: PlanGuard {actual_version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
