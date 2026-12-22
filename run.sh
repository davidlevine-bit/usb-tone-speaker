#!/usr/bin/env bash
# Entry point for the usb-tone-speaker Viam module.
# On first run it creates a local venv and installs deps, then execs the module.
# viam-server passes the module socket path as the first argument.
set -euo pipefail

cd "$(dirname "$0")"

VENV=.venv
# a completion sentinel, not just directory existence -- a prior attempt
# that got killed mid-install would otherwise leave behind a .venv with a
# working pip but no actual packages installed, and every later retry
# would keep reusing that same broken venv forever instead of ever
# finishing the install.
if [ ! -f "$VENV/.installed" ]; then
    rm -rf "$VENV"
    python3 -m venv "$VENV"
    "$VENV/bin/pip" install --upgrade pip
    "$VENV/bin/pip" install -r requirements.txt
    touch "$VENV/.installed"
fi

exec "$VENV/bin/python" src/main.py "$@"
