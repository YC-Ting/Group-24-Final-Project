#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

NODE_VERSION="${NODE_VERSION:-22}"
NVM_VERSION="${NVM_VERSION:-v0.40.3}"
NVM_DIR="${NVM_DIR:-$HOME/.nvm}"
VENV_DIR="$ROOT_DIR/.venv"

fail() {
  printf 'Error: %s\n' "$*" >&2
  exit 1
}

BREW_BIN="$(command -v brew || true)"
if [[ -z "$BREW_BIN" ]]; then
  for candidate in /opt/homebrew/bin/brew /usr/local/bin/brew; do
    if [[ -x "$candidate" ]]; then
      BREW_BIN="$candidate"
      break
    fi
  done
fi

NVM_SCRIPT=""
if [[ -s "$NVM_DIR/nvm.sh" ]]; then
  NVM_SCRIPT="$NVM_DIR/nvm.sh"
elif [[ -n "$BREW_BIN" ]]; then
  BREW_PREFIX="$("$BREW_BIN" --prefix)"
  if [[ -s "$BREW_PREFIX/opt/nvm/nvm.sh" ]]; then
    NVM_SCRIPT="$BREW_PREFIX/opt/nvm/nvm.sh"
  fi
fi

if [[ -z "$NVM_SCRIPT" ]]; then
  [[ ! -e "$NVM_DIR" ]] || fail "$NVM_DIR exists but does not contain nvm.sh; inspect it and set NVM_DIR to another path."
  command -v git >/dev/null 2>&1 || fail "Git is required to install nvm locally."
  printf 'Installing nvm %s into %s (Homebrew is optional)...\n' "$NVM_VERSION" "$NVM_DIR"
  git clone --depth 1 --branch "$NVM_VERSION" https://github.com/nvm-sh/nvm.git "$NVM_DIR"
  NVM_SCRIPT="$NVM_DIR/nvm.sh"
fi

mkdir -p "$NVM_DIR"
export NVM_DIR
# nvm is a shell function, so load it into this process.
# shellcheck disable=SC1090
source "$NVM_SCRIPT"
nvm install "$NODE_VERSION"
nvm use "$NODE_VERSION"
command -v npm >/dev/null 2>&1 || fail "npm is missing after installing Node.js $NODE_VERSION."

if [[ ! -x "$VENV_DIR/bin/python" ]]; then
  command -v python3 >/dev/null 2>&1 || fail "Python 3.11+ is required; install it and rerun make."
  python3 -m venv "$VENV_DIR"
fi
"$VENV_DIR/bin/python" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' \
  || fail "Python 3.11+ is required. Install a newer Python and recreate .venv."

for port in 8000 5173; do
  if ! "$VENV_DIR/bin/python" - "$port" <<'PY'
import socket
import sys

with socket.socket() as connection:
    connection.settimeout(0.5)
    try:
        connection.connect(("127.0.0.1", int(sys.argv[1])))
    except OSError:
        sys.exit(0)
    else:
        sys.exit(1)
PY
  then
    fail "Port $port is already in use. Stop the existing service and rerun make."
  fi
done

if [[ ! -f "$VENV_DIR/.requirements-installed" \
      || react_app/requirements.txt -nt "$VENV_DIR/.requirements-installed" ]]; then
  "$VENV_DIR/bin/python" -m pip install -r react_app/requirements.txt
  touch "$VENV_DIR/.requirements-installed"
fi

if [[ ! -x react_app/node_modules/.bin/vite \
      || ! -f react_app/node_modules/.package-lock.json \
      || react_app/package.json -nt react_app/node_modules/.package-lock.json \
      || react_app/package-lock.json -nt react_app/node_modules/.package-lock.json ]]; then
  npm --prefix react_app ci
fi

if [[ ! -f react_app/.env.local ]]; then
  cp react_app/.env.example react_app/.env.local
  printf 'Created react_app/.env.local from the example; add your local Supabase settings if needed.\n'
fi

if [[ -n "${VITE_API_BASE:-}" ]] || "$VENV_DIR/bin/python" - <<'PY'
from pathlib import Path
import sys

for line in Path("react_app/.env.local").read_text(encoding="utf-8").splitlines():
    key, separator, value = line.partition("=")
    if separator and key.strip() == "VITE_API_BASE":
        value = value.split("#", 1)[0].strip().strip("\"'")
        if value:
            sys.exit(0)
sys.exit(1)
PY
then
  fail "VITE_API_BASE must be empty for local development; clear it in react_app/.env.local and rerun make."
fi

BACKEND_PID=""
FRONTEND_PID=""
cleanup() {
  local status=$?
  trap - EXIT INT TERM
  for pid in "$FRONTEND_PID" "$BACKEND_PID"; do
    if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
      kill -TERM "$pid" 2>/dev/null || true
    fi
  done
  for pid in "$FRONTEND_PID" "$BACKEND_PID"; do
    if [[ -n "$pid" ]]; then
      wait "$pid" 2>/dev/null || true
    fi
  done
  exit "$status"
}
trap cleanup EXIT
trap 'printf "\nStopping both servers...\n"; exit 0' INT
trap 'exit 143' TERM

printf 'Backend:  http://127.0.0.1:8000\nFrontend: http://127.0.0.1:5173\nPress Ctrl+C to stop both.\n'
"$VENV_DIR/bin/python" -m uvicorn react_app.server:app --reload --host 127.0.0.1 &
BACKEND_PID=$!
(cd "$ROOT_DIR/react_app" && exec node node_modules/vite/bin/vite.js --host 127.0.0.1) &
FRONTEND_PID=$!

while kill -0 "$BACKEND_PID" 2>/dev/null && kill -0 "$FRONTEND_PID" 2>/dev/null; do
  sleep 1
done

if ! kill -0 "$BACKEND_PID" 2>/dev/null; then
  if wait "$BACKEND_PID"; then
    status=0
  else
    status=$?
  fi
  printf 'Backend stopped (exit %s).\n' "$status" >&2
  exit "$status"
fi

if wait "$FRONTEND_PID"; then
  status=0
else
  status=$?
fi
printf 'Frontend stopped (exit %s).\n' "$status" >&2
exit "$status"
