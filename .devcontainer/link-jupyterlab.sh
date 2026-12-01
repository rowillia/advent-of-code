#!/usr/bin/env bash
# Make the project's JupyterLab available to GitHub Codespaces.
#
# "Open in JupyterLab" needs JupyterLab on the container's PATH, but uv
# installs it into the project's .venv, which is only on PATH in an activated
# shell. Link the .venv's launchers into /usr/local/bin so Codespaces finds
# them; they still run with the project's Python, so `aoc` is importable.
set -euo pipefail

venv_bin="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/.venv/bin"

sudo=""
if [ "$(id -u)" -ne 0 ]; then
    sudo="sudo"
fi
$sudo ln -sf "$venv_bin/jupyter" "$venv_bin/jupyter-lab" /usr/local/bin/

# Codespaces serves JupyterLab through its port-forwarding domain. GitHub's
# default codespace image allows any origin for the same reason.
config="$HOME/.jupyter/jupyter_server_config.py"
line="c.ServerApp.allow_origin = '*'"
mkdir -p "$(dirname "$config")"
grep -qxF "$line" "$config" 2>/dev/null || echo "$line" >> "$config"
