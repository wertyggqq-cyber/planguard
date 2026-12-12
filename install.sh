#!/usr/bin/env bash
set -euo pipefail

REPOSITORY_URL="https://github.com/wertyggqq-cyber/planguard.git"
APP_HOME="${XDG_DATA_HOME:-$HOME/.local/share}/planguard"
BIN_DIR="$HOME/.local/bin"

if ! command -v git >/dev/null 2>&1; then
  echo "Ошибка: для установки из GitHub требуется Git." >&2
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
  echo "Ошибка: Python 3.10 или новее не найден." >&2
  exit 1
fi

"$PYTHON" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' || {
  echo "Ошибка: требуется Python 3.10 или новее." >&2
  exit 1
}

mkdir -p "$APP_HOME" "$BIN_DIR"
"$PYTHON" -m venv "$APP_HOME/venv"
"$APP_HOME/venv/bin/python" -m pip install --upgrade "git+$REPOSITORY_URL"

printf '#!/bin/sh\nexec "%s" "$@"\n' "$APP_HOME/venv/bin/planguard" > "$BIN_DIR/planguard"
chmod 755 "$BIN_DIR/planguard"

case ":$PATH:" in
  *":$BIN_DIR:"*)
    PATH_UPDATED=0
    ;;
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
echo "PlanGuard установлен."
echo "Путь к команде: $BIN_DIR/planguard"
if [ "$PATH_UPDATED" -eq 1 ]; then
  echo "Открой новый терминал или выполни: export PATH=\"$BIN_DIR:\$PATH\""
else
  echo "Запусти: planguard -help"
fi
