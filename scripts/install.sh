#!/usr/bin/env bash
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
APP_HOME="${XDG_DATA_HOME:-$HOME/.local/share}/local-launcher-linux"
BIN_DIR="$HOME/.local/bin"
DESKTOP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
PYTHON_BIN="python3"

command -v "$PYTHON_BIN" >/dev/null 2>&1 || {
  echo "Python 3.11+ is required. Install python3 and python3-venv with your package manager."
  exit 1
}
"$PYTHON_BIN" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3,11) else 1)' || {
  echo "Python 3.11 or newer is required."
  exit 1
}
mkdir -p "$APP_HOME" "$BIN_DIR" "$DESKTOP_DIR"
if [[ ! -x "$APP_HOME/venv/bin/python" ]]; then
  "$PYTHON_BIN" -m venv "$APP_HOME/venv" || {
    echo "Could not create venv. On Kali/Debian install the matching python3-venv package."
    exit 1
  }
fi
"$APP_HOME/venv/bin/python" -m pip install --upgrade pip
"$APP_HOME/venv/bin/python" -m pip install "$ROOT_DIR"
cat > "$BIN_DIR/local-launcher" <<EOF
#!/usr/bin/env bash
exec "$APP_HOME/venv/bin/local-launcher" "\$@"
EOF
chmod 755 "$BIN_DIR/local-launcher"
cat > "$DESKTOP_DIR/local-launcher-linux.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Local Launcher Linux
Comment=Manage local llama.cpp models and runtimes
Exec=$BIN_DIR/local-launcher
Icon=applications-science
Terminal=false
Categories=Development;Utility;
StartupNotify=true
EOF
chmod 644 "$DESKTOP_DIR/local-launcher-linux.desktop"
echo "Installed. Launch with: $BIN_DIR/local-launcher"
echo "Application environment: $APP_HOME"
