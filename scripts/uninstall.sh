#!/usr/bin/env bash
set -euo pipefail
APP_HOME="$HOME/.local/share/local-launcher-linux"
rm -rf "$APP_HOME/venv"
rm -f "$HOME/.local/bin/local-launcher"
rm -f "$HOME/.local/share/applications/local-launcher-linux.desktop"
echo "Application environment and launcher removed."
echo "User database, logs, and managed runtimes were preserved."
