#!/usr/bin/env bash
set -euo pipefail

RELEASE_ASSET_URL="https://github.com/wertyggqq-cyber/planguard/releases/latest/download/planguard-package.zip"
APP_HOME="${XDG_DATA_HOME:-$HOME/.local/share}/planguard"
BIN_DIR="$HOME/.local/bin"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

if ! command -v git >/dev/null 2>&1; then
  echo "Error: Git is required for PlanGuard verification." >&2
  exit 1
fi

PYTHON=""
for candidate in python3 python; do
  if command -v "$candidate" >/dev/null 2>&1; then
    PYTHON="$candidate"
    break
  fi
done
if [ -z "$PYTHON" ]; then
  echo "Error: Python 3.10 or newer was not found." >&2
  exit 1
fi
if ! "$PYTHON" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)'; then
  echo "Error: PlanGuard requires Python 3.10 or newer." >&2
  exit 1
fi

PACKAGE_ARCHIVE="$TMP_DIR/planguard-package.zip"
if command -v curl >/dev/null 2>&1; then
  curl --fail --location --silent --show-error "$RELEASE_ASSET_URL" --output "$PACKAGE_ARCHIVE"
elif command -v wget >/dev/null 2>&1; then
  wget --quiet "$RELEASE_ASSET_URL" --output-document="$PACKAGE_ARCHIVE"
else
  echo "Error: curl or wget is required to download PlanGuard." >&2
  exit 1
fi

WHEEL_PATH="$("$PYTHON" - "$PACKAGE_ARCHIVE" "$TMP_DIR" <<'PY'
import sys
import zipfile
from pathlib import Path

archive = Path(sys.argv[1])
destination = Path(sys.argv[2])
with zipfile.ZipFile(archive) as package:
    wheels = [name for name in package.namelist() if name.endswith(".whl")]
    if len(wheels) != 1 or Path(wheels[0]).name != wheels[0]:
        raise SystemExit("Release package must contain exactly one wheel at its root.")
    package.extract(wheels[0], destination)
    print(destination / wheels[0])
PY
)"

mkdir -p "$APP_HOME" "$BIN_DIR"
"$PYTHON" -m venv "$APP_HOME/venv"
"$APP_HOME/venv/bin/python" -m pip install --upgrade "$WHEEL_PATH"

printf '#!/bin/sh\nexec "%s" "$@"\n' "$APP_HOME/venv/bin/planguard" > "$BIN_DIR/planguard"
chmod 755 "$BIN_DIR/planguard"

case ":$PATH:" in
  *":$BIN_DIR:"*) PATH_UPDATED=0 ;;
  *)
    PATH_UPDATED=1
    PROFILE="$HOME/.profile"
    if [ -n "${SHELL:-}" ] && [ "$(basename "$SHELL")" = "zsh" ]; then
      PROFILE="$HOME/.zprofile"
    elif [ -n "${SHELL:-}" ] && [ "$(basename "$SHELL")" = "bash" ] && [ -f "$HOME/.bash_profile" ]; then
      PROFILE="$HOME/.bash_profile"
    fi
    touch "$PROFILE"
    if ! grep -Fq '.local/bin' "$PROFILE"; then
      printf '\n# PlanGuard\nexport PATH="$HOME/.local/bin:$PATH"\n' >> "$PROFILE"
    fi
    ;;
esac

echo
echo "PlanGuard installed from the latest GitHub Release."
echo "Command: planguard -help"
if [ "$PATH_UPDATED" -eq 1 ]; then
  echo "Open a new terminal, or run: export PATH=\"$BIN_DIR:\$PATH\""
fi
