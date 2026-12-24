#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
APP_HOME="${XDG_DATA_HOME:-$HOME/.local/share}/local-launcher-linux"
BIN_DIR="$HOME/.local/bin"
DESKTOP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
PYTHON_BIN="python3"

echo "Local Launcher Linux installer"
echo "Repository: $ROOT_DIR"

if [[ "$(uname -s)" != "Linux" ]]; then
  echo "This installer supports Linux only." >&2
  exit 1
fi

ARCH="$(uname -m)"
if [[ "$ARCH" != "x86_64" ]]; then
  echo "This build currently targets Linux x86_64; detected: $ARCH" >&2
  exit 1
fi

if [[ -r /etc/os-release ]]; then
  # shellcheck disable=SC1091
  . /etc/os-release
  printf 'Distribution: %s (%s)\n' "${PRETTY_NAME:-unknown}" "${ID:-unknown}"
  if [[ "${ID:-}" != "kali" ]]; then
    echo "NOTICE: Kali Linux is the primary target. Other distributions are not yet release-validated."
  fi
fi
printf 'Kernel: %s\n\n' "$(uname -r)"

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "Python 3 is required. Install python3 and python3-venv with your package manager." >&2
  exit 1
fi

if ! "$PYTHON_BIN" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3,11) else 1)'; then
  echo "Python 3.11 or newer is required." >&2
  exit 1
fi

if ! "$PYTHON_BIN" -m venv --help >/dev/null 2>&1; then
  echo "Python venv support is unavailable. On Kali install python3-venv." >&2
  exit 1
fi

has_library() {
  local library="$1"
  command -v ldconfig >/dev/null 2>&1 || return 1
  ldconfig -p 2>/dev/null | grep -F "$library" >/dev/null
}

echo "Checking existing llama.cpp executables (non-fatal)..."
for tool in llama-server llama-cli llama-bench; do
  if command -v "$tool" >/dev/null 2>&1; then
    printf '  FOUND: %s -> %s\n' "$tool" "$(command -v "$tool")"
  else
    printf '  MISSING: %s (a managed runtime can be built later)\n' "$tool"
  fi
done

echo
echo "Checking source-build tools (required only for managed runtime builds)..."
for tool in git cmake ninja c++; do
  if command -v "$tool" >/dev/null 2>&1; then
    printf '  FOUND: %s -> %s\n' "$tool" "$(command -v "$tool")"
  else
    printf '  MISSING: %s\n' "$tool"
  fi
done

echo
echo "Checking native Qt libraries (required to display the desktop GUI)..."
for library in libEGL.so.1 libGL.so.1 libOpenGL.so.0 libxcb-cursor.so.0 libxkbcommon-x11.so.0; do
  if has_library "$library"; then
    printf '  FOUND: %s\n' "$library"
  else
    printf '  MISSING/UNKNOWN: %s (install the matching Kali/Debian package)\n' "$library"
  fi
done

echo
echo "Checking Vulkan support (optional; CPU runtime does not require Vulkan)..."
if [[ -r /usr/include/vulkan/vulkan.h || -r /usr/include/x86_64-linux-gnu/vulkan/vulkan.h ]]; then
  echo "  FOUND: Vulkan development headers"
else
  echo "  MISSING: Vulkan development headers (libvulkan-dev)"
fi
if has_library libvulkan.so.1; then
  echo "  FOUND: Vulkan loader"
else
  echo "  MISSING/UNKNOWN: Vulkan loader"
fi
if command -v vulkaninfo >/dev/null 2>&1; then
  echo "  FOUND: vulkaninfo"
else
  echo "  MISSING: vulkaninfo (optional diagnostic tool)"
fi

if [[ "$EUID" -eq 0 ]]; then
  echo
  echo "Refusing to install as root. Run this installer from your normal desktop user account." >&2
  exit 1
fi

echo
echo "Creating/updating isolated application environment..."
mkdir -p "$APP_HOME" "$BIN_DIR" "$DESKTOP_DIR"
if [[ ! -x "$APP_HOME/venv/bin/python" ]]; then
  "$PYTHON_BIN" -m venv "$APP_HOME/venv" || {
    echo "Could not create the isolated venv. On Kali install python3-venv." >&2
    exit 1
  }
fi

"$APP_HOME/venv/bin/python" -m pip install --upgrade pip
"$APP_HOME/venv/bin/python" -m pip install --upgrade "$ROOT_DIR"

echo "Validating installed Python package and Qt startup..."
"$APP_HOME/venv/bin/python" -c 'from PySide6.QtWidgets import QApplication; from local_launcher import __version__; print("Installed Local Launcher", __version__)'
QT_QPA_PLATFORM=offscreen "$APP_HOME/venv/bin/python" -c 'from PySide6.QtWidgets import QApplication; app=QApplication([]); print("Qt offscreen startup check passed")'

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

echo
echo "Installation complete."
echo "Launch with: $BIN_DIR/local-launcher"
echo "Application environment: $APP_HOME"
echo "No OS packages were installed and system Python was not modified."
