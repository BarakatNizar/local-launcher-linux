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
echo
echo "Checking llama.cpp and native build prerequisites (diagnostic only)..."
for lib in libEGL.so.1 libGL.so.1 libOpenGL.so.0 libxcb-cursor.so.0 libxkbcommon-x11.so.0; do
  if command -v ldconfig >/dev/null 2>&1 && ldconfig -p 2>/dev/null | grep -q "$lib"; then
    echo "  FOUND: $lib"
  else
    echo "  MISSING/UNKNOWN: $lib (Qt GUI may fail to start)"
  fi
done

echo "Checking llama.cpp and native build prerequisites (diagnostic only)..."
for tool in llama-server llama-cli llama-bench; do
  if command -v "$tool" >/dev/null 2>&1; then
    echo "  FOUND: $tool -> $(command -v "$tool")"
  else
    echo "  MISSING: $tool (a managed runtime can be built later)"
  fi
done
for tool in git cmake ninja c++; do
  if command -v "$tool" >/dev/null 2>&1; then
    echo "  FOUND: $tool -> $(command -v "$tool")"
  else
    echo "  MISSING: $tool (required for source-building managed runtimes)"
  fi
done
if command -v vulkaninfo >/dev/null 2>&1; then
  echo "  FOUND: vulkaninfo"
else
  echo "  MISSING: vulkaninfo (optional Vulkan diagnostic tool)"
fi
if [[ -r /usr/include/vulkan/vulkan.h || -r /usr/include/x86_64-linux-gnu/vulkan/vulkan.h ]]; then
  echo "  FOUND: Vulkan development headers"
else
  echo "  MISSING: Vulkan development headers (install libvulkan-dev to build Vulkan runtime)"
fi
if command -v ldconfig >/dev/null 2>&1 && ldconfig -p 2>/dev/null | grep -q 'libvulkan.so.1'; then
  echo "  FOUND: Vulkan loader"
else
  echo "  MISSING/UNKNOWN: Vulkan loader"
fi
echo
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
